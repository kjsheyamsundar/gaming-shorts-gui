import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import json, time, re, importlib.util
from concurrent.futures import ThreadPoolExecutor
from publish import SCOPES, PRIVACY, Limit, validate_text, connect, upload
from local_metadata import draft

def send_and_cleanup(home,session,row,a,b,privacy,report,enabled):
    detail=upload(home,session,row,a,b,privacy,report)
    if enabled:
        try:
            from recycle_export import cleanup
            report('Recycling export')
            result=cleanup(home,row['digest'])
        except Exception:
            result='Check local file and Recycle Bin'
        return detail+' | '+result
    return detail

class Panel:
    def __init__(self,root,home,db,current,watch,notify):
        self.root,self.home,self.db,self.current,self.watch,self.notify=root,home,db,current,watch,notify
        self.report=lambda *args:None
        self.session=self.limit=self.task=None
        self.executor=ThreadPoolExecutor(1)
        self.caption=tk.StringVar()
        self.auto_on=tk.BooleanVar(value=False)
        db.execute('CREATE TABLE IF NOT EXISTS preferences(name TEXT PRIMARY KEY,value INTEGER)')
        setting=db.execute("SELECT value FROM preferences WHERE name='recycle'").fetchone()
        self.recycle=tk.BooleanVar(value=bool(setting[0]) if setting else True)
        self.recycle.trace_add('write',lambda *_:db.execute("INSERT OR REPLACE INTO preferences VALUES('recycle',?)",(int(self.recycle.get()),)))
        self.paint()

    def paint(self):
        self.auto_on.set(self.limit is not None)
        text='YouTube  •  Disconnected'
        if self.session:
            text=self.session[2][:20]+'  •  '+(f'Private auto ({self.limit.left} left)' if self.limit else 'Auto off')
        if self.task: text='Connecting…' if not self.session else 'Uploading…'
        self.caption.set(text)

    def stop(self):
        self.limit=None
        self.paint()

    def poll(self):
        if self.limit and time.monotonic()>=self.limit.until: self.stop()
        if self.task and self.task.done():
            task,self.task=self.task,None
            try:
                result=task.result()
                if self.session:
                    self.report('Uploaded',100)
                    self.notify('Uploaded • '+result)
                else:
                    self.report('Connected',100)
                    self.session=result
                    self.notify('Verified '+result[2]+'  /  '+result[1]+'. Uploads are off.')
            except Exception:
                self.report('Check status',0)
                self.stop()
                self.notify('Upload unavailable or uncertain. Check queue and Studio before any further action.' if self.session
                            else 'Disconnected. Check desktop client, consent and expected channel ID.')
            self.paint()

    def setup(self):
        if self.task:
            if self.limit: self.stop()
            return messagebox.showinfo('YouTube','Wait for the current operation. Future automatic uploads are off.')
        if self.session:
            if self.limit:
                self.stop()
                self.notify('Watch uploads stopped. Local watching is unchanged.')
                return
            if messagebox.askyesno('Disconnect?',f'{self.session[2]}\n{self.session[1]}\nForget this connection? This does not revoke Google consent.',default='no'):
                self.session=None
                self.paint()
            return
        if any(importlib.util.find_spec(pkg) is None for pkg in ('google_auth_oauthlib','googleapiclient')):
            return messagebox.showerror('Disconnected','Google libraries unavailable. Follow the optional YouTube setup in README.md and restart Start.cmd.')
        channel=simpledialog.askstring('Verify destination','Expected YouTube channel ID (UC… not a handle)',parent=self.root)
        if not channel: return
        channel=channel.strip()
        if not re.fullmatch('UC[A-Za-z0-9_-]{22}',channel):
            return messagebox.showerror('Invalid ID','Use the 24-character ID beginning with UC.')
        client=filedialog.askopenfilename(title='Choose your Google desktop OAuth client outside the project',filetypes=[('Desktop client','*.json')])
        if not client: return
        if Path(client).resolve().is_relative_to(self.home.resolve()):
            return messagebox.showerror('Private file','Keep the client outside this project.')
        if not messagebox.askyesno('Open Google authorization?',f'Expected channel: {channel}\n\nView your YouTube account to verify the channel\n{SCOPES[0]}\n\nManage your YouTube videos for uploading\n{SCOPES[1]}\n\nSession only. No upload starts on connection. Continue to Google?',default='no'): return
        self.report('Connecting')
        self.task=self.executor.submit(connect,client,channel)
        self.paint()

    def send(self,row,a,b,privacy):
        self.task=self.executor.submit(send_and_cleanup,self.home,self.session,row,a,b,privacy,self.report,self.recycle.get())
        self.paint()

    def manual(self):
        if not self.session or self.task or self.limit:
            return messagebox.showinfo('Manual upload','Connect first, stop automatic uploads and wait for any transfer to finish.')
        row,a,b=self.current()
        if not row or row['state']!='Ready':
            return messagebox.showinfo('Choose a clip','Select one Ready video in the queue.')
        win=tk.Toplevel(self.root)
        win.title('Review one upload')
        win.transient(self.root)
        win.grab_set()
        def label(text):
            ttk.Label(win,text=text,wraplength=590).pack(anchor='w',padx=16,pady=5)
        label(self.session[2]+'  /  '+self.session[1]+'\n'+Path(row['output']).name)
        label('Video title')
        title=ttk.Entry(win,width=74)
        title.insert(0,a)
        title.pack(padx=16)
        label('Description')
        body=tk.Text(win,width=68,height=8,wrap='word')
        body.insert('1.0',b)
        body.pack(padx=16)
        label('Visibility')
        privacy=ttk.Combobox(win,state='readonly',values=PRIVACY)
        privacy.current(0)
        privacy.pack(anchor='w',padx=16)
        def confirm():
            t,d,v=title.get().strip(),body.get('1.0','end-1c'),privacy.get()
            try: validate_text(t,d,v)
            except ValueError as e: return messagebox.showerror('Review',str(e),parent=win)
            if simpledialog.askstring('Confirm one upload',f'{t}\n{self.session[2]} • {v.upper()}\nType UPLOAD to send this video.',parent=win)!='UPLOAD': return
            win.destroy()
            self.send(row,t,d,v)
        ttk.Button(win,text='Confirm selected upload…',command=confirm).pack(pady=12)

    def arm(self):
        if self.limit:
            self.stop()
            return self.notify('Automatic uploads off. An active transfer can finish.')
        folder=self.watch()
        if not folder or not self.session or self.task:
            return messagebox.showinfo('Automatic uploads off','Connect and start local watching first. Wait for any active operation.')
        try:
            cfg=json.loads((self.home/'metadata.json').read_text(encoding='utf-8-sig'))
            if not cfg['enabled']: raise ValueError()
            preview=draft(dict(source=str(folder/'example.mp4'),seconds=10,selection=None),cfg)
            validate_text(*preview,'private')
        except Exception:
            return messagebox.showerror('Automatic uploads off','Check the local metadata template.')
        note=(f'Folder: {folder}\nChannel: {self.session[2]} / {self.session[1]}\n'
              'PRIVATE ONLY • up to 3 NEW MP4s • next 30 minutes\n'
              'No subfolders, existing files or manual selections. No per-video review.\n'
              'Template may include recording date and time. Example:\n\n'+'\n'.join(preview)+
              '\n\nType PRIVATE to enable. Click Automatic uploads again to stop.')
        if simpledialog.askstring('Enable automatic uploads?',note,parent=self.root)=='PRIVATE' and self.watch()==folder and folder.is_dir():
            self.limit=Limit(folder,folder.glob('*.mp4'),cfg)
            self.paint()

    def ticket(self,p):
        if self.limit and self.limit.accepts(p):
            self.limit.excluded.add(p)
            return (self.limit,p)

    def finished(self,key,ticket):
        if not ticket or not key or not self.limit or ticket[0] is not self.limit: return
        lim,p=ticket
        if self.task or self.watch()!=lim.folder or time.monotonic()>=lim.until or lim.left<=0:
            self.notify('Watch upload skipped. Review locally.')
            return
        row=self.db.execute("SELECT * FROM clips WHERE digest=? AND state='Ready'",(key,)).fetchone()
        if not row or Path(row['source'])!=p or p.resolve()!=p or row['selection']: return
        try:
            a,b=draft(row,lim.config)
            validate_text(a,b,'private')
        except Exception:
            self.stop()
            return self.notify('Check metadata. Automatic uploads stopped.')
        lim.left-=1
        if not lim.left: self.stop()
        self.send(row,a,b,'private')
