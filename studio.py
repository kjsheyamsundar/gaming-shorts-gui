"""Local-first GamingShorts desktop app."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor
from collections import deque
from queue import SimpleQueue, Empty
from pathlib import Path
import os, time, json
from shorts import OUT, ROOT, db, convert, probe, millis, validate, stamp
from local_metadata import draft
from youtube_panel import Panel

pool=ThreadPoolExecutor(max_workers=1)
waiting=deque()
job=None
watch=None
pending={}
files=[]
rows={}
db.execute("CREATE TABLE IF NOT EXISTS notes(digest TEXT PRIMARY KEY,title TEXT,body TEXT)")

def warn(e):
    messagebox.showerror('GamingShorts',str(e),parent=root)

def choose():
    selected=filedialog.askopenfilenames(filetypes=[('MP4 recordings','*.mp4')])
    if selected: select(selected)

def select(paths):
    global files
    files=list(map(Path,paths))
    label.set(files[0].name if len(files)==1 else f'{len(files)} recordings selected')
    if len(files)==1:
        try: label.set(label.get()+f"   /   {float(probe(files[0])['format']['duration']):.3f} s")
        except Exception as e: warn(e)

def preview_clip():
    from preview import Preview
    if len(files)!=1:
        chosen=filedialog.askopenfilename(title='Preview one recording',filetypes=[('MP4 recordings','*.mp4')])
        if not chosen:return
        select([chosen])
        trim.set(False)
        mode()
    span=None
    if trim.get():
        try:span=(millis(start.get()),millis(end.get()))
        except ValueError:pass
    def apply_range(a,b):
        trim.set(True)
        start.set(a)
        end.set(b)
        mode()
        status.set('Range selected. Click Create Short to convert.')
    try:return Preview(root,files[0],span,apply_range)
    except Exception as e:warn(e)

def enqueue():
    try:
        if not files: raise ValueError('Choose an MP4 recording first.')
        span=None
        if trim.get():
            if len(files)!=1: raise ValueError('Choose one MP4 to trim.')
            span=(millis(start.get()),millis(end.get()))
            validate(span,float(probe(files[0])['format']['duration']))
        for p in files:
            if p.resolve().is_relative_to(OUT.resolve()): raise ValueError('Choose originals outside Shorts.')
        waiting.extend((p,span,None) for p in files)
        pump()
    except Exception as e: warn(e)

def pump():
    global job,ticket
    yt.poll()
    if job and job.done():
        try:
            key=job.result()
            if key:
                local_meter.report('Converted',100)
                status.set('Conversion complete. See the queue for details.')
            else:
                local_meter.report('Skipped / review',0)
                status.set('Already queued or flagged for review. See queue details.')
            yt.finished(key,ticket)
        except Exception as e:
            local_meter.report('Failed',0)
            status.set('Error • '+str(e)[:150])
        job=None
    if not job and waiting:
        p,span,ticket=waiting.popleft()
        local_meter.report('Starting')
        job=pool.submit(convert,p,span,local_meter.report)
        status.set('Processing   '+p.name)
    count.set(f'{len(waiting)} waiting')
    refresh()

def snapshot(folder):
    if not folder.is_dir(): raise OSError('Folder unavailable')
    result={}
    for p in folder.glob('*.mp4'):
        try:
            if p.is_file(): result[p]=stamp(p)
        except OSError: pass
    return result

def toggle():
    global watch,seen
    if watch:
        yt.stop()
        watch=None
        pending.clear()
        watcher.configure(text='Start watch')
        if not job: local_meter.report('Watch stopped',0)
        foldertext.set('Stopped. Queued conversions will finish.')
        return
    chosen=filedialog.askdirectory(title='Watch new MP4s in one game folder')
    if not chosen: return
    try:
        folder=Path(chosen).resolve()
        if folder.is_relative_to(OUT.resolve()): raise ValueError('Choose a source folder outside Shorts.')
        seen=snapshot(folder)
        watch=folder
        if not job: local_meter.report('Watching',0)
        foldertext.set(str(folder))
        watcher.configure(text='Stop watch')
    except Exception as e: warn(e)

def scan():
    global seen
    if not watch: return
    try:
        current=snapshot(watch)
        for p in set(pending)-set(current): pending.pop(p)
        for p,s in current.items():
            if seen.get(p)!=s: pending[p]=time.monotonic()
            elif p in pending and time.monotonic()-pending[p]>=15:
                waiting.append((p,None,yt.ticket(p)))
                pending.pop(p)
        if not job and not waiting:
            if pending:
                left=max(0,15-int(time.monotonic()-min(pending.values())))
                local_meter.report(f'File check {left}s',int((15-left)*100/15))
            else:
                local_meter.report('Watching',0)
        seen=current
    except OSError as exc:
        toggle()
        status.set(str(exc))

def refresh():
    for row in db.execute('SELECT * FROM clips ORDER BY id'):
        key=str(row['id'])
        if key in rows and rows[key]==row: continue
        rows[key]=row
        span=json.loads(row['selection'] or 'null')
        values=(key,row['state'],Path(row['source']).name,
                f'{span[0]/1000:g} – {span[1]/1000:g}' if span else 'Whole',
                f"{row['seconds']:.3f}" if row['seconds'] else '…')
        if table.exists(key):
            table.item(key,values=values)
            if table.selection()==(key,): detail.set(row['detail'])
        else: table.insert('',0,iid=key,values=values)

def selected():
    if table.selection(): return rows[table.selection()[0]]

def show(event=None,reset=False):
    r=selected()
    if not r: return
    detail.set(r['detail'])
    saved=db.execute('SELECT title,body FROM notes WHERE digest=?',(r['digest'],)).fetchone()
    try:
        a,b=saved if saved and not reset else draft(r) if r['seconds'] else ('','')
        title.set(a)
        body.delete('1.0','end')
        body.insert('1.0',b)
    except Exception as e: warn(e)

def save():
    r=selected()
    if not r: return warn('Select a queue row first.')
    db.execute('INSERT OR REPLACE INTO notes VALUES (?,?,?)',(r['digest'],title.get(),body.get('1.0','end-1c')))
    status.set('Draft saved locally for clip '+str(r['id']))

def play():
    r=selected()
    if r and 'Recycle Bin' in r['detail'] and not Path(r['output']).is_file():
        return messagebox.showinfo('Uploaded','The generated Short was moved to the Windows Recycle Bin. Restore it there to play locally.')
    if not r or not Path(r['output']).is_file(): return warn('Choose a completed video.')
    os.startfile(r['output'])

def mode():
    for box in (left,right): box.configure(state='normal' if trim.get() else 'disabled')
    try:
        length=(millis(end.get())-millis(start.get()))/1000
        hint.set((f'{length:g} s' if 0<length<=180 else 'Check range') if trim.get() else 'Full length')
    except ValueError: hint.set('Check times')

def close():
    if yt.task: return warn('Wait for YouTube to finish or time out.')
    yt.stop()
    if job or waiting: return warn('Please wait for conversions to finish before closing.')
    yt.executor.shutdown()
    pool.shutdown()
    db.close()
    root.destroy()

def tick():
    pump()
    root.after(300,tick)

def poll():
    scan()
    root.after(3000,poll)

root=tk.Tk()
root.title('Sneaky Squid  •  GamingShorts')
root.minsize(850,680)
root.geometry('1000x720')
root.configure(bg='#eef3f5')
root.option_add('*Font','{Segoe UI} 10')
style=ttk.Style()
style.theme_use('clam')
navy='#102638'
mint='#5ae5be'
style.configure('.',font=('Segoe UI',10),background='#eef3f5',foreground=navy)
style.configure('TButton',background='white',padding=(11,6),borderwidth=0)
style.configure('Go.TButton',background=mint,font=('Segoe UI',10,'bold'))
style.map('TButton',background=[('active','#c7f5ee')])
style.configure('Treeview',rowheight=29,fieldbackground='white',background='white')
style.configure('Treeview.Heading',font=('Segoe UI',10,'bold'),padding=5)
style.map('Treeview',background=[('selected','#146c70')],foreground=[('selected','white')])
label=tk.StringVar(value='Select one or more MP4 files')
start=tk.StringVar(value='00:00')
end=tk.StringVar(value='00:10')
trim=tk.BooleanVar()
title=tk.StringVar()
hint=tk.StringVar()
status=tk.StringVar(value='Ready to convert')
count=tk.StringVar()
detail=tk.StringVar(value='Select a queue row to preview or edit its metadata.')
foldertext=tk.StringVar(value='New and changed MP4s only   •   One folder, no subfolders')
def bar(parent=root):
    f=ttk.Frame(parent)
    f.pack(fill='x',padx=20,pady=5)
    return f
def button(f,text,action,primary=False,side='left'):
    b=ttk.Button(f,text=text,command=action,style='Go.TButton' if primary else 'TButton')
    b.pack(side=side,padx=3)
    return b
head=tk.Frame(root,bg=navy)
head.pack(fill='x',pady=(0,7))
tk.Label(head,text='Sneaky Squid   /   GamingShorts',bg=navy,fg='white',font=('Segoe UI',16,'bold')).pack(side='left',padx=22,pady=10)
yt=Panel(root,ROOT,db,lambda:(selected(),title.get(),body.get('1.0','end-1c')),lambda:watch,status.set)
ttk.Button(head,textvariable=yt.caption,command=yt.setup).pack(side='right',padx=12)

button(head,'Upload selected…',yt.manual,side='right')
f=bar()
button(f,'Choose MP4s…',choose)
button(f,'Preview & trim…',preview_clip)
button(f,'Create Short',enqueue,True,'right')
ttk.Label(f,textvariable=label).pack(side='left',padx=10)
f=bar()
for value,name in [(False,'Whole clips'),(True,'Trim one clip')]:
    ttk.Radiobutton(f,text=name,variable=trim,value=value,command=mode).pack(side='left',padx=5)
def field(name,v):
    ttk.Label(f,text=name).pack(side='left',padx=(12,4))
    box=ttk.Entry(f,width=11,textvariable=v)
    box.pack(side='left')
    return box
left=field('Start',start)
right=field('End',end)
ttk.Label(f,textvariable=hint).pack(side='left',padx=10)
ttk.Label(f,text='mm:ss or seconds   •   3 min max').pack(side='left')
for v in (start,end): v.trace_add('write',lambda *_:mode())
mode()
f=bar()
watcher=button(f,'Start watch',toggle)
auto_button=tk.Button(f,command=yt.arm,font=('Segoe UI',10,'bold'),relief='flat',
                      cursor='hand2',padx=12,pady=5,highlightthickness=1)
auto_button.pack(side='right',padx=3)
def show_auto(*_):
    active=yt.auto_on.get()
    color=mint if active else '#d6e1e7'
    auto_button.configure(text='Automatic uploads   '+('ON  •  Private' if active else 'OFF'),
                          bg=color,activebackground=color,fg=navy,activeforeground=navy)
yt.auto_on.trace_add('write',show_auto)
show_auto()
ttk.Label(f,textvariable=foldertext).pack(side='left',padx=10)
f=bar()
ttk.Label(f,text='Conversion queue',font=('Segoe UI',13,'bold')).pack(side='left')
ttk.Checkbutton(f,text='Recycle Short after upload',variable=yt.recycle).pack(side='right',padx=6)
button(f,'Open Shorts folder',lambda:os.startfile(OUT),side='right')
button(f,'Play selected',play,side='right')
ttk.Label(f,textvariable=count).pack(side='left',padx=12)
f=ttk.Frame(root)
f.pack(fill='both',expand=True,padx=20)
cols=['ID','Status','Recording','Range (s)','Length (s)']
table=ttk.Treeview(f,columns=cols,show='headings',selectmode='browse',height=4)
for c,w in zip(cols,[50,105,385,130,110]):
    table.heading(c,text=c,anchor='w')
    table.column(c,width=w,stretch=c=='Recording')
scroll=ttk.Scrollbar(f,command=table.yview)
table.configure(yscrollcommand=scroll.set)
scroll.pack(side='right',fill='y')
table.pack(fill='both',expand=True)
table.bind('<<TreeviewSelect>>',show)
ttk.Label(bar(),textvariable=detail).pack(anchor='w')
f=bar()
ttk.Label(f,text='Video title',width=13).pack(side='left')
ttk.Entry(f,textvariable=title).pack(fill='x',expand=True)
f=bar()
ttk.Label(f,text='Description',width=13).pack(side='left',anchor='n')
body=tk.Text(f,height=4,wrap='word',relief='flat',padx=6,pady=4)
body.pack(fill='x',expand=True)
f=bar()
button(f,'Save draft',save,True)
button(f,'Reload template',lambda:show(reset=True))
ttk.Label(f,text='Save changes before selecting another clip.').pack(side='left',padx=10)
class Meter:
    def __init__(self,parent,initial):
        self.events=SimpleQueue()
        self.busy=False
        self.caption=ttk.Label(parent,width=24,text=initial)
        self.caption.pack(side='left',padx=(8,2))
        self.bar=ttk.Progressbar(parent,maximum=100,length=120,style='Task.Horizontal.TProgressbar')
        self.bar.pack(side='left',fill='x',expand=True,padx=(0,8))
        self.refresh()

    def report(self,stage,value=None):
        self.events.put((stage,value))

    def refresh(self):
        try:
            while True:
                stage,value=self.events.get_nowait()
                if self.busy:
                    self.bar.stop()
                self.busy=value is None
                self.caption.configure(text=stage if self.busy else f'{stage}  {value}%')
                if self.busy:
                    self.bar.configure(mode='indeterminate',value=0)
                    self.bar.start(14)
                else:
                    self.bar.configure(mode='determinate',value=value)
        except Empty:
            pass
        root.after(90,self.refresh)

style.configure('Task.Horizontal.TProgressbar',background='#087974',troughcolor='#d5e2e6',thickness=12)
progress_row=bar()
local_meter=Meter(progress_row,'Conversion idle')
online_meter=Meter(progress_row,'YouTube idle')
yt.report=online_meter.report
tk.Label(root,textvariable=status,bg=navy,fg='white',anchor='w',padx=20,pady=6).pack(fill='x',side='bottom')
root.protocol('WM_DELETE_WINDOW',close)
if __name__=='__main__':
    tick()
    poll()
    root.mainloop()
