"""In-app range editor. Decodes source frames only, never writes media."""
import tkinter as tk
from tkinter import ttk
import queue, subprocess as sp, threading, time, shutil
from local_metadata import timestamp
from shorts import probe,validate

BG='#102638'
MINT='#5ae5be'
GOLD='#ffcd76'
FPS=20

class Preview(tk.Toplevel):
    def __init__(self,parent,path,span,apply):
        duration=float(probe(path)['format']['duration'])
        self.total=int(duration*1000)
        if self.total<100: raise ValueError('Recording is too short to preview.')
        super().__init__(parent)
        self.duration,self.path,self.apply=duration,path,apply
        self.title('GamingShorts   /   Preview & trim')
        self.transient(parent)
        self.configure(bg=BG)
        self.resizable(False,False)
        self.w=800 if self.winfo_screenheight()>=820 else 672
        self.h=self.w*9//16
        self.lo,self.hi=0,self.total
        self.a,self.b=0,min(self.total,180000)
        if span:
            try:validate(span,duration)
            except ValueError:pass
            else:self.a,self.b=span
        self.pos=self.a
        self.pending=self.reader=self.audio=None
        self.playing=False
        self.frames=queue.Queue()
        self.photo=None
        self.sound=tk.BooleanVar(value=False)
        self.drag=None
        tk.Label(self,text=path.name,anchor='w',width=1,bg=BG,fg='white',font=('Segoe UI',11,'bold')).pack(fill='x',padx=16,pady=7)
        self.screen=tk.Canvas(self,width=self.w,height=self.h,bg='black',highlightthickness=0)
        self.screen.pack()
        self.image=self.screen.create_image(0,0,anchor='nw')
        self.msg=self.screen.create_text(self.w/2,self.h/2,text='Loading preview…',fill='white')
        controls=ttk.Frame(self,padding=6)
        controls.pack(fill='x')
        def btn(text,cmd):
            b=ttk.Button(controls,text=text,command=cmd)
            b.pack(side='left',padx=2)
            return b
        self.playbtn=btn('▶ Play',self.play)
        btn('Play range',self.play_range)
        btn('Set start  [I]',lambda:self.mark('start'))
        btn('Set end  [O]',lambda:self.mark('end'))
        self.clock=ttk.Label(controls)
        self.clock.pack(side='right',padx=4)
        if shutil.which('ffplay'):
            ttk.Checkbutton(controls,text='Sound',variable=self.sound,command=self.sound_change).pack(side='left')
        self.line=tk.Canvas(self,width=self.w,height=96,bg=BG,highlightthickness=0,cursor='hand2')
        self.line.pack()
        self.line.bind('<Button-1>',self.press)
        self.line.bind('<B1-Motion>',self.motion)
        self.line.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
        self.info=tk.Label(self,bg=BG,fg='white',font=('Segoe UI',10,'bold'))
        self.info.pack(pady=(0,5))
        controls=ttk.Frame(self,padding=6)
        controls.pack(fill='x')
        btn('Zoom in',self.zoom)
        btn('Fit timeline',self.fit)
        btn('Reset',self.reset)
        ttk.Button(controls,text='Use selection',command=self.accept,style='Go.TButton').pack(side='right',padx=3)
        ttk.Button(controls,text='Cancel',command=self.close).pack(side='right')
        tk.Label(self,text='Drag START and END or click to seek   •   ← / →  0.1 s   •   Space  Play / pause',bg=BG,fg='#c7d9e5').pack(pady=5)
        for key,fn in [('i',lambda:self.mark('start')),('o',lambda:self.mark('end')),('Left',lambda:self.seek(self.pos-100)),('Right',lambda:self.seek(self.pos+100)),('Escape',self.close),('space',self.play)]:
            self.bind(key,lambda e,f=fn:(f(),'break')[1])
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.grab_set()
        self.focus_set()
        self.seek(self.a)
        self.tick()

    def x(self,ms):
        return 36+(ms-self.lo)*(self.w-72)/(self.hi-self.lo)

    def draw(self):
        c=self.line
        c.delete('all')
        w=self.w
        c.create_rectangle(36,34,w-36,58,fill='#355064',width=0)
        a,b=self.x(self.a),self.x(self.b)
        c.create_rectangle(max(36,min(w-36,a)),34,max(36,min(w-36,b)),58,fill='#117972',width=0)
        for i in range(5):
            t=round(self.lo+(self.hi-self.lo)*i/4)
            x=self.x(t)
            c.create_line(x,58,x,64,fill='#98acbb')
            c.create_text(x,81,text=timestamp(t),fill='#c7d9e5',font=('Segoe UI',8))
        for x,name,color in [(a,'START',MINT),(b,'END',GOLD)]:
            if 35<=x<=w-35:
                c.create_rectangle(x-6,30,x+6,62,fill=color,width=0)
                c.create_text(x,15,text=name,fill=color,font=('Segoe UI',9,'bold'))
        x=self.x(self.pos)
        c.create_line(x,26,x,66,fill='white',width=2)
        c.create_polygon(x-5,23,x+5,23,x,30,fill='white')
        self.clock.configure(text=timestamp(self.pos))
        self.info.configure(text=f'Start  {timestamp(self.a)}      /      End  {timestamp(self.b)}      /      Length  {(self.b-self.a)/1000:.2f} s     •     180 s max')

    def press(self,e):
        self.drag='seek'
        if e.y<65:
            for k,t in sorted([('start',self.a),('end',self.b)],key=lambda kv:abs(self.x(kv[1])-e.x)):
                if abs(self.x(t)-e.x)<(24 if e.y<26 else 10):
                    self.drag=k
                    return
        self.motion(e)

    def motion(self,e):
        t=max(self.lo,min(self.hi,round(self.lo+(e.x-36)*(self.hi-self.lo)/(self.w-72))))
        if self.drag=='seek':self.seek(t)
        elif self.drag:self.mark(self.drag,t)

    def mark(self,k,t=None):
        t=self.pos if t is None else t
        gap=min(100,self.b-self.a)
        if k=='start':
            self.a=max(0,min(t,self.b-gap))
            self.b=min(self.b,self.a+180000)
            self.seek(self.a)
        else:
            self.b=min(self.total,max(t,self.a+gap))
            self.a=max(self.a,self.b-180000)
            self.seek(self.b)

    def fit(self):
        self.lo,self.hi=0,self.total
        self.draw()

    def zoom(self):
        size=min(self.total,max(2000,(self.hi-self.lo)//4))
        self.lo=max(0,min(self.total-size,self.pos-size//2))
        self.hi=self.lo+size
        self.draw()

    def reset(self):
        self.a,self.b=0,min(180000,self.total)
        self.fit()
        self.seek(0)

    def stop(self):
        self.playing=False
        self.playbtn.configure(text='▶ Play')
        if self.pending:self.after_cancel(self.pending)
        self.pending=None
        for proc in (self.reader,self.audio):
            if proc and proc.poll() is None:proc.terminate()
        self.audio=self.reader=None
        self.frames=queue.Queue()

    def seek(self,t):
        self.stop()
        self.pos=min(self.total,max(0,t))
        if not self.lo<=self.pos<=self.hi:self.fit()
        self.draw()
        self.pending=self.after(80,lambda:self.decode(False))

    def play_range(self):
        self.stop()
        self.pos=self.a
        self.limit=self.b
        self.decode(True)

    def play(self):
        if self.playing:
            self.stop()
            return
        self.stop()
        if self.pos>=self.total-1:self.pos=0
        self.limit=self.total
        self.decode(True)

    def sound_change(self):
        if self.playing:
            self.stop()
            self.decode(True)

    def decode(self,moving):
        self.pending=None
        self.playing=moving
        self.origin=min(self.pos,self.total-80)
        self.started=None
        vf=f'scale={self.w}:{self.h}:force_original_aspect_ratio=decrease,pad={self.w}:{self.h}:(ow-iw)/2:(oh-ih)/2'
        args=['ffmpeg','-nostdin','-v','error','-ss',str(self.origin/1000),'-i',str(self.path),'-an']
        if moving:
            self.playbtn.configure(text='Ⅱ Pause')
            args+=['-t',str((self.limit-self.origin)/1000)]
            vf=f'fps={FPS},'+vf
        else:args+=['-frames:v','1']
        try:
            proc=self.reader=sp.Popen(args+['-vf',vf,'-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=sp.PIPE,stderr=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)
        except OSError:
            self.stop()
            self.screen.itemconfigure(self.msg,text='Cannot start FFmpeg')
            return
        q=self.frames=queue.Queue(4)
        size=self.w*self.h*3
        def read():
            try:
                with proc.stdout:
                    while q is self.frames:
                        data=proc.stdout.read(size)
                        item=data if len(data)==size else None
                        while q is self.frames:
                            try:q.put(item,timeout=.1);break
                            except queue.Full:pass
                        if item is None:break
            finally:proc.wait()
        threading.Thread(target=read,daemon=True).start()
        self.n=0

    def tick(self):
        now=time.monotonic()
        data=None
        while self.reader and (self.started is None or now>=self.started+self.n/FPS):
            try:frame=self.frames.get_nowait()
            except queue.Empty:break
            if frame is None:
                if not self.n:self.screen.itemconfigure(self.msg,text='No frame available. Seek earlier.')
                if self.playing:self.pos=self.limit
                self.stop()
                self.draw()
                break
            if self.started is None:
                self.started=now
                if self.playing and self.sound.get():
                    try:self.audio=sp.Popen(['ffplay','-v','quiet','-nodisp','-autoexit','-ss',str(self.origin/1000),'-t',str((self.limit-self.origin)/1000),str(self.path)],creationflags=sp.CREATE_NO_WINDOW)
                    except OSError:self.sound.set(False)
            data=frame
            if self.playing:self.pos=min(self.limit,self.origin+self.n*50)
            self.n+=1
        if data:
            self.photo=tk.PhotoImage(data=f'P6\n{self.w} {self.h}\n255\n'.encode()+data,format='PPM')
            self.screen.itemconfigure(self.image,image=self.photo)
            self.screen.itemconfigure(self.msg,text='')
            if self.pos>self.hi or self.pos<self.lo:self.fit()
            else:self.draw()
        self.timer=self.after(15,self.tick)

    def accept(self):
        validate((self.a,self.b),self.duration)
        self.apply(timestamp(self.a),timestamp(self.b))
        self.close()

    def close(self):
        self.stop()
        self.after_cancel(self.timer)
        self.destroy()
