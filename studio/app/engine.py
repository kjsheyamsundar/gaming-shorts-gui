import protected_login as vault
from shorts import *
import publish,media,recycle_export,local_metadata
import threading,queue,webbrowser,urllib.request,urllib.error,datetime,ctypes,re,winreg,secrets,copy
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

def savefile(path,obj):
    tmp=path.with_suffix('.new')
    tmp.write_text(json.dumps(obj,indent=2),encoding='utf8')
    tmp.replace(path)
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
settings=ROOT/'settings.json'
cfg=dict(theme='Liquid Glass Dark',accent='#acfc44',blur=20,opacity=76,animations=True,tray=True,
    approval=True,limit=3,interval=120,privacy='private',folders=[],games='',presets={},options=dict(brand=True,volume=100),**{})
cfg.update(read(settings))
state=dict(avatar="",channelReview=None,refreshing=False,saved=vault.location(ROOT).exists(),connecting=False,watching=False,auto=False,channel='',message='Ready',phase='Idle',progress=0,analytics={},updates='',pending=0,monitor='',api=0)
db.executescript("""
CREATE TABLE IF NOT EXISTS metadata(k TEXT PRIMARY KEY,title TEXT,body TEXT,privacy TEXT,whenAt REAL DEFAULT 0,channel TEXT,stamp REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS library(path TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS counter(day TEXT PRIMARY KEY,n INTEGER);
UPDATE clips SET state='Check YouTube' WHERE state='Uploading';
UPDATE clips SET state='Interrupted' WHERE state='Working';
UPDATE metadata SET whenAt=0;
CREATE TABLE IF NOT EXISTS automatic(content TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS first_run(id INTEGER PRIMARY KEY CHECK(id=1));
""")
def complete_welcome():
    db.execute('INSERT OR IGNORE INTO first_run(id) VALUES(1)')
    state['welcome']=False

state['welcome']=db.execute('SELECT id FROM first_run WHERE id=1').fetchone() is None
if state['welcome'] and state['saved']:
    complete_welcome()

session=None
active=False
busy=False
quit_event=threading.Event()
actions=queue.Queue()
files={}
locker=threading.RLock()
pool=ThreadPoolExecutor(2)
def note(msg):
    state['message']=str(msg)[:240]
    print('NOTICE '+str(msg).replace('\n',' ')[:110],flush=True) if cfg.get('notify') else None
def report(phase,pct=0):
    state.update(phase=phase,progress=pct)
def token(p):
    path=Path(p)
    key=hashlib.sha256(str(path).encode()).hexdigest()[:24]
    files[key]=path
    return key
def register(p):
    p=Path(p).resolve()
    if p.suffix.lower()!='.mp4' or not p.is_file() or OUT.resolve() in p.parents:raise ValueError('Choose an original MP4')
    db.execute('INSERT OR IGNORE INTO library VALUES(?)',(str(p),))
    return token(p)
def pick(kind):
    code="""import tkinter as t,json,sys
from tkinter import filedialog as d
r=t.Tk();r.withdraw();r.attributes('-topmost',True)
kind=sys.argv[1]
fn={'mp4':('MP4','*.mp4'),'logo':('Picture','*.png *.jpg *.jpeg'),'image':('Picture','*.png *.jpg *.jpeg'),'model':('Whisper','*.bin'),'client':('Google desktop client','*.json'),'restore':('Studio settings','*.json')}
print(json.dumps(d.askdirectory(parent=r) if kind=='folder' else d.asksaveasfilename(parent=r,defaultextension='.json',filetypes=[fn['restore']]) if kind=='backup' else d.askopenfilename(parent=r,filetypes=[fn[kind]],multiple=kind=='mp4')))"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code,kind],creationflags=subprocess.CREATE_NO_WINDOW))
def rows():
    return [dict(r) for r in db.execute('SELECT clips.*,title,body,privacy,whenAt,channel,stamp FROM clips LEFT JOIN metadata ON k=digest ORDER BY id DESC')]
def row(k):
    return next(r for r in rows() if r['digest']==k)
def folderfiles(f):
    base=Path(f['path'])
    if not base.is_dir() or base.resolve()!=base or base.parent==base:return {}
    found={}
    for p in (base.rglob('*.mp4') if f.get('recursive') else base.glob('*.mp4')):
        try:
            if p.is_file() and p.resolve()==p and ROOT not in p.parents and base in p.parents:found[p]=stamp(p)
        except OSError:pass
    return found
watch={}
def stop():
    state.update(watching=False,auto=False,monitor='')
    watch.clear()
    for k in list(pending):
        if pending.get(k,('',))[0]:cancel(k)
def start(auto=False):
    stop()
    if auto and not session:raise ValueError('Connect and verify a channel first')
    for f in cfg['folders']:
        if not f.get('enabled'):continue
        p=Path(f['path'])
        if not p.is_dir() or p.parent==p or ROOT==p or ROOT in p.parents:raise ValueError('Choose an available recording folder')
        if any(p==q or p in q.parents or q in p.parents for q in watch):raise ValueError('Avoid overlapping watch folders')
        current=folderfiles(f)
        watch[p]=(copy.deepcopy(f),set() if f.get('existing') else set(current),{},set(current))
    if not watch:raise ValueError('Select a recording folder first')
    state.update(watching=True,auto=auto,monitor='Watching '+str(len(watch))+' folders',run=secrets.token_hex(8))
def scan():
    for base,(f,seen,prev,old) in list(watch.items()):
        if not base.is_dir() or base.resolve()!=base:
            stop();note('Monitoring stopped • folder unavailable');return
        current=folderfiles(f)
        for p,s in current.items():
            if s[0] and p not in seen and prev.get(p)==s and time.time()-s[1]/1e9>6:
                register(p)
                actions.put(('render',(p,None,f,state['run'] if state['auto'] and p not in old else '',s)))
                seen.add(p)
        prev.clear();prev.update(current)
def options(f):
    d=cfg['presets'].get(f.get('preset'),cfg['options']).copy()
    if d.get('captions'):d.update(model=cfg.get('model',''))
    if 'brand' in f:d['brand']=f['brand']
    return d
def render(p,span,f,run='',st=None):
    if st and (not state['watching'] or stamp(p)!=st or p.resolve()!=p):return
    fingerprint=digest(p) if run else None
    if run and db.execute('SELECT 1 FROM automatic WHERE content=?',(fingerprint,)).fetchone():
        note('Already processed for automatic upload • '+p.name);return
    k=convert(p,span,report,options(f))
    if not k:note('Duplicate skipped or clip needs review • '+p.name);return
    r=row(k)
    meta=read(APP/'metadata.json')
    for field in ['title','description']:
        if f.get(field):meta[field]=f[field]
    meta['games'][p.parent.name]=f.get('game') or p.parent.name
    try:t,b=local_metadata.draft(r,meta)
    except (KeyError,ValueError,IndexError,AttributeError):
        t,b=p.parent.name,'#Shorts'
        run=''
        note('Invalid metadata template • manual review required')
    priv=f.get('privacy',cfg['privacy'])
    db.execute("INSERT OR REPLACE INTO metadata(k,title,body,privacy) VALUES(?,?,?,?)",(k,t,b,priv))
    note('Ready for review • '+p.name)
    if run and run==state.get('run') and state['auto'] and not cfg['approval'] and f.get('auto',True):
        if stamp(p)!=st or not db.execute('INSERT OR IGNORE INTO automatic VALUES(?)',(fingerprint,)).rowcount:return
        schedule(k,t,b,priv,max(time.time(),cfg.get('first',0)),run,f.get('clean',False))
pending={}
def schedule(k,t,b,priv,when,run='',clean=True):
    if not session or row(k)['state']!='Ready' or k in pending:raise ValueError('Connect a verified channel and select a ready export')
    publish.validate_text(t,b,priv)
    db.execute("UPDATE metadata SET title=?,body=?,privacy=?,whenAt=?,channel=? WHERE k=?",(t,b,priv,when,session[1],k))
    pending[k]=(run,clean)
def cancel(k):
    pending.pop(k,None)
    db.execute('UPDATE metadata SET whenAt=0 WHERE k=?',(k,))
def count(n):
    day=time.strftime('%Y-%m-%d')
    db.execute('INSERT INTO counter VALUES(?,?) ON CONFLICT(day) DO UPDATE SET n=n+excluded.n',(day,n))
    state['api']=db.execute('SELECT n FROM counter WHERE day=?',(day,)).fetchone()[0]
def dispatch():
    global busy
    if not session:return
    for r in sorted(rows(),key=lambda r:r['whenAt'] or 0):
        k=r['digest']
        if k not in pending:continue
        run,clean=pending.get(k,('',False))
        if session[1]!=r['channel'] or (run and (not state['auto'] or state['run']!=run or cfg['approval'])):
            cancel(k);continue
        if r['whenAt']>time.time():continue
        sent=[i['stamp'] for i in rows() if i['stamp']]
        today=datetime.datetime.now().replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
        if sum(i>=today for i in sent)>=cfg['limit'] or max(sent,default=0)+60*cfg['interval']>time.time():
            state['monitor']='Waiting for upload limit or interval';return
        if time.time()<state.get('retry',0):return
        busy=True
        try:
            authorized=session
            report('Confirming channel')
            try:
                count(1);publish.verify(*authorized[:2])
            except (OSError,TimeoutError):
                state['retry']=time.time()+60;note('Offline • retrying verification in a minute');return
            except Exception:
                cancel(k);raise ValueError('Verify channel or reconnect before retrying')
            if k not in pending or session is not authorized or (run and not state['auto']):return
            if k not in pending:return
            cancel(k)
            count(1)
            db.execute('UPDATE metadata SET stamp=? WHERE k=?',(time.time(),k))
            result=publish.upload(ROOT,authorized,r,r['title'],r['body'],r['privacy'],report)
            note('Uploaded • '+result)
            if clean and cfg.get('cleanup') and result.endswith('• '+r['privacy']):
                note(result+' • '+recycle_export.cleanup(ROOT,k))
        finally:
            busy=False;report('Idle')
        break
def gaming():
    if not cfg.get('gaming'):return False
    games=[g.strip().lower() for g in cfg.get('games','').split(',') if g.strip()]
    if not games:return False
    out=subprocess.check_output(['tasklist.exe','/fo','csv','/nh'],creationflags=subprocess.CREATE_NO_WINDOW).decode(errors='ignore').lower()
    return any('"'+g+'"' in out for g in games)
# One confirmed or pending channel per session. No disk cache or URL in status.
photo=None
def update_photo(channel,thumbs):
    global photo
    picture=publish.profile_image(thumbs) if thumbs else None
    if picture:
        mime,body=picture
        photo=(channel,'photo-'+hashlib.sha256(body).hexdigest(),mime,body)
    elif not thumbs or not photo or photo[0]!=channel:
        photo=None
    return photo[1] if photo else ''

def clear_photo():
    global photo
    photo=None
    state['avatar']=''

review_event=threading.Event()
review_accepted=False

def approve_detected(verified,handle,persist,avatar="",timeout=300):
    global review_accepted
    # Credentials stay on this worker's stack until the user approves the channel.
    with locker:
        review_event.clear()
        review_accepted=False
        state['channelReview']=dict(request=secrets.token_hex(16),channel=verified[1],
                                    title=verified[2],handle=handle,remember=persist,avatar=avatar)
    report('Confirm your YouTube channel')
    try:
        if not review_event.wait(timeout):
            raise publish.ChannelDiscoveryError('Channel confirmation expired. Please sign in again.')
        if not review_accepted:
            raise publish.ChannelDiscoveryError('Connection canceled. No account was saved.')
    finally:
        with locker:state['channelReview']=None

def decide_channel(request,accept):
    global review_accepted
    with locker:
        review=state['channelReview']
        if not review or request!=review['request'] or review_event.is_set():
            raise ValueError('Channel confirmation is no longer active.')
        review_accepted=accept is True
        review_event.set()

def signin(op,args):
    global session
    stop()
    clear_photo()
    state.update(connecting=True,auto=False,watching=False)
    try:
        if op=='resume':
            report('Checking saved YouTube account')
            data=vault.read(ROOT,publish.SCOPES)
            verified,cred=publish.reconnect(data)
            persist=True
        else:
            report('Waiting for Google consent')
            verified,cred,handle,thumbs=publish.connect(*args)
            persist=args[1]
        count(1)
        if op=='connect':
            report('Loading channel picture')
            avatar=update_photo(verified[1],thumbs)
            approve_detected(verified,handle,persist,avatar)
            state['avatar']=avatar
        if persist:
            vault.save(ROOT,verified[1],cred,publish.SCOPES)
        if state['welcome']:complete_welcome()
        session=verified
        state.update(channel=verified[2]+' • '+verified[1],saved=persist)
        note('Channel verified • '+('Remembered on this PC' if persist else 'Session only'))
    except Exception as exc:
        session=None
        clear_photo()
        state.update(channel='',analytics={},saved=vault.location(ROOT).exists())
        if op=='connect' and isinstance(exc,publish.ChannelDiscoveryError):
            note(str(exc))
            return
        note('Saved sign-in unavailable. Retry or forget and reconnect.' if op=='resume' else 'Sign-in incomplete. Check both permissions and the channel, then retry.')
    finally:state['connecting']=False

def queue_login(op,args):
    with locker:
        if session or state['connecting'] or busy or active or not actions.empty():
            raise ValueError('Finish the active task or disconnect first.')
        stop()
        state['connecting']=True
        actions.put((op,args))

def channel_analytics(client,channel):
    """Only return a total for a complete, verified snapshot of the uploads playlist."""
    def request(call):
        count(1)
        return call.execute(num_retries=0)

    report('Checking uploads')
    info=request(client.channels().list(part='statistics,contentDetails,snippet',id=channel,
        fields='items(id,statistics,contentDetails/relatedPlaylists/uploads,snippet/thumbnails)'))['items'][0]
    if info['id']!=channel:raise RuntimeError('Channel mismatch')
    if session and session[0] is client and session[1]==channel:
        state['avatar']=update_photo(channel,info.get('snippet',{}).get('thumbnails',{}))
    playlist=info['contentDetails']['relatedPlaylists']['uploads']

    def scan(size):
        token=None
        tokens=set()
        ids={}
        total=None
        while True:
            result=request(client.playlistItems().list(part='contentDetails',playlistId=playlist,
                maxResults=size,pageToken=token,
                fields='nextPageToken,pageInfo/totalResults,items(contentDetails/videoId)'))
            expected=int(result['pageInfo']['totalResults'])
            if total is not None and expected!=total:
                raise RuntimeError('Playlist changed during refresh')
            total=expected
            for item in result.get('items',[]):
                vid=item.get('contentDetails',{}).get('videoId')
                if vid:ids[vid]=None
            report('Checking uploads',min(36,int(len(ids)*36/max(total,1))))
            token=result.get('nextPageToken')
            if not token:break
            if token in tokens:raise RuntimeError('Playlist page repeated')
            tokens.add(token)
        return ids,total

    ids,total=scan(50)
    # Occasionally the first result of a new page repeats a previous video.
    # Move the page boundaries and use a fresh complete listing when possible.
    if len(ids)!=total:
        alternate,expected=scan(49)
        if total!=expected:raise RuntimeError('Playlist changed during refresh')
        if len(alternate)==total:ids=alternate
        else:ids.update(alternate)
    if len(ids)>total:raise RuntimeError('Playlist changed during refresh')
    keys=list(ids)
    recent=[]
    included=likes=0
    for offset in range(0,len(keys),50):
        batch=keys[offset:offset+50]
        first=offset==0
        # Older videos only need a like count, not titles or other metadata.
        result=request(client.videos().list(id=','.join(batch),
            part='statistics,snippet' if first else 'statistics',
            fields='items(id,snippet/title,statistics(viewCount,likeCount))' if first else 'items(id,statistics/likeCount)'))
        by_id={v['id']:v for v in result.get('items',[])}
        for vid in batch:
            if vid not in by_id:continue
            video=by_id[vid]
            stats=video.get('statistics',{})
            value=stats.get('likeCount')
            if value is not None:
                likes+=int(value)
                included+=1
            if first:
                recent.append(dict(id=vid,title=video.get('snippet',{}).get('title','Untitled'),
                    views=int(stats.get('viewCount',0)),likes=value if value is not None else '—'))
        report('Counting likes',36+int(64*(offset+len(batch))/len(keys)))
    return dict(info['statistics'],videos=sorted(recent,key=lambda v:-v['views']),
        likeSum=likes,likeCoverage=included,uploadCount=total,complete=included==total,
        refreshed=time.time())



def request_stats():
    # This work runs only on the authenticated API worker. Never start a watcher
    # or sign in interactively as a side effect of opening a window.
    with locker:
        if session is None or state['connecting'] or state['refreshing']:
            return False
        state['refreshing']=True
        return True

def refresh_stats():
    current=session
    try:
        if not current:return
        result=channel_analytics(*current[:2])
        if session is current:
            state['analytics']=result
            note('Channel refreshed' if result['complete'] else 'Some likes unavailable • retry refresh')
    except Exception:
        if session is current:
            state['analytics']=dict(state['analytics'],failed=True,attempt=time.time())
            note('Refresh failed • check connection and retry')
    finally:
        state['refreshing']=False

def worker():
    global active,session,busy
    while not quit_event.wait(.4):
        try:
            if state['refreshing']:
                active=True
                refresh_stats()
                continue
            if pending:dispatch()
            if actions.empty():continue
            if not state["connecting"] and gaming():
                report('Waiting for game to close');quit_event.wait(4);continue
            op,args=actions.get()
            active=True
            if op=='render':render(*args)
            elif op in ('connect','resume'):
                signin(op,args)
                if session is not None:request_stats()
        except Exception as e:note(str(e) if type(e)==ValueError else 'Task failed • check queue or connection')
        finally:
            if active:report('Idle');active=False
def monitor():
    while not quit_event.wait(5):
        if state['watching']:
            try:
                with locker:scan()
            except Exception:stop();note('Monitoring paused • check source folder')


def updates():
    state['updates']='Checking…'
    try:
        with urllib.request.urlopen('https://api.github.com/repos/kjsheyamsundar/gaming-shorts-gui/releases/latest',timeout=8) as res:
            tag=json.load(res)['tag_name']
            ver=tuple(map(int,re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',tag).groups()))
            state['updates']='New release '+tag if ver>(0,1,1) else 'Up to date'
    except Exception as e:state['updates']='No release yet' if getattr(e,'code',0)==404 else 'Check unavailable'
def integrate(old,new):
    exe=APP.parent/'SquidStudio.exe'
    for key,sub,value,data in [('startup',r'Software\Microsoft\Windows\CurrentVersion\Run','GamingShortsStudio',f'"{exe}"'),('menu',r'Software\Classes\SystemFileAssociations\.mp4\shell\GamingShortsStudio\command','',f'"{exe}" "%1"')]:
        if bool(old.get(key))==bool(new.get(key)):continue
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,sub) as reg:
            if new.get(key):winreg.SetValueEx(reg,value,0,winreg.REG_SZ,data)
            else:
                try:winreg.DeleteValue(reg,value)
                except FileNotFoundError:pass
        if key=='menu':
            parent=sub.rsplit('\\',1)[0]
            if new.get(key):
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER,parent) as reg:winreg.SetValueEx(reg,'',0,winreg.REG_SZ,'Create Short with Squid Studio')
            else:
                for path in (sub,parent):
                    try:winreg.DeleteKey(winreg.HKEY_CURRENT_USER,path)
                    except OSError:pass
def api(q):
    global cfg,session
    op=q['op']
    k=q.get('key')
    if op=='status':
        data=rows()
        for r in data:
            path=Path(r['output'])
            try:
                if path.is_file():
                    r['bytes']=path.stat().st_size
                    r['video']=token(path)
            except OSError:pass
        return dict(state,rows=data,waiting=actions.qsize(),pending=len(pending),free=round(shutil.disk_usage(ROOT).free/2**30,1),library=[dict(id=token(p),name=Path(p).name,game=Path(p).parent.name) for p, in db.execute('select path from library order by rowid desc')])
    if op=='welcomeDone':
        complete_welcome()
        return True
    if op=='cfg':return cfg
    if op=='save':
        new=q['cfg']
        new['limit']=min(100,max(1,int(new['limit'])))
        new['interval']=min(1440,max(0,int(new['interval'])))
        with locker:
            stop()
            integrate(cfg,new)
            savefile(settings,new);cfg=new
        note('Settings saved • monitoring paused')
    elif op=='pick':
        choice=pick(k)
        if k=='mp4':return [register(p) for p in choice]
        return str(Path(choice).resolve()) if choice else ''
    elif op=='backup':
        name=pick('backup')
        if name and name.lower().endswith('.json'):
            Path(name).write_text(json.dumps({k:v for k,v in cfg.items() if k not in ['menu','startup','cleanup']},indent=2),encoding='utf8')
    elif op=='restore':
        name=pick('restore')
        if name:
            data=read(Path(name))
            return {**cfg,**{k:v for k,v in data.items() if k in cfg and k not in ('menu','startup','cleanup')},'approval':True,'cleanup':False}
    elif op=='info':return media.inspect(files[k])
    elif op=='strip':
        import base64
        p=files[k]
        duration=media.inspect(p)['duration']
        image=media.run('-i',p,'-vf',f'fps={10/duration}:start_time=0,scale=160:90,tile=10x1','-frames:v','1','-c:v','mjpeg','-f','image2pipe','-')
        return base64.b64encode(image).decode()
    elif op=='analyze':return media.analyze(files[k])
    elif op=='batch':
        for t in q['ids']:
            p=files[t]
            f=next((f for f in cfg['folders'] if p.parent==Path(f['path'])),{})
            for span in q['ranges']:actions.put(('render',(p,span,f)))
        note('Added to render queue')
    elif op=='watch':
        with locker:
            if k=='stop':stop()
            else:start(k=='auto')
    elif op=='confirmChannel':
        decide_channel(k,q.get('accept'))
    elif op=='connect':
        if vault.location(ROOT).exists():raise ValueError('Forget the saved account before switching.')
        folder=Path.home()/'Documents'/'GamingShortsPrivate'
        choices=[x for x in folder.glob('client_secret_*.json') if x.is_file() and x.resolve()==x]
        client=str(choices[0]) if len(choices)==1 else pick('client')
        if client:queue_login('connect',(client,q.get('remember') is True))
        return bool(client)
    elif op=='resume':
        if not state['saved']:raise ValueError('No saved connection')
        queue_login('resume',())
    elif op=='disconnect':
        if active or busy or state['connecting'] or not actions.empty():raise ValueError('Finish current task first')
        stop()
        for x in list(pending):cancel(x)
        session=None
        clear_photo()
        state.update(channel='',analytics={},refreshing=False)
        try:vault.forget(ROOT)
        finally:state['saved']=vault.location(ROOT).exists()
        note('Disconnected • no saved login on this PC')
    elif op=='stats':
        if not session:raise ValueError('Connect first')
        request_stats()
    elif op=='plan':
        schedule(k,q['title'],q['body'],q['privacy'],q['when'])
    elif op=='edit':
        if k in pending or row(k)['state']!='Ready':raise ValueError('Cancel schedule before editing')
        publish.validate_text(q['title'],q['body'],q['privacy'])
        db.execute('INSERT OR REPLACE INTO metadata(k,title,body,privacy) VALUES(?,?,?,?)',(k,q['title'],q['body'],q['privacy']))
    elif op=='cancel':cancel(k)
    elif op=='retry':
        r=row(k)
        if r['state'] not in ['Failed','Interrupted'] or Path(r['output']).exists():raise ValueError('Cannot retry this job')
        db.execute('DELETE FROM clips WHERE digest=?',(k,))
        actions.put(('render',(Path(r['source']),json.loads(r['selection'] or 'null'),{})))
    elif op=='recycle':note(recycle_export.cleanup(ROOT,k))
    elif op=='folder':os.startfile(OUT)
    elif op=='updates':pool.submit(updates)
    elif op=='stopAuto':
        state['auto']=False
        for x in list(pending):
            if pending.get(x,('',))[0]:cancel(x)
    elif op=='tray':print('HIDE',flush=True)
    elif op=='exit':
        if active or busy or not actions.empty():raise ValueError('Wait for the current task before exiting')
        quit_event.set()
    else:raise ValueError('Unknown action')
import shutil
