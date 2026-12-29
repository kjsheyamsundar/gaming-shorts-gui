import math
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
UPDATE metadata SET whenAt=0,channel=NULL;
CREATE TABLE IF NOT EXISTS automatic(content TEXT PRIMARY KEY);
PRAGMA secure_delete=ON;
CREATE TABLE IF NOT EXISTS policy(version TEXT PRIMARY KEY,accepted INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS first_run(id INTEGER PRIMARY KEY CHECK(id=1));
""")
def complete_welcome():
    db.execute('INSERT OR IGNORE INTO first_run(id) VALUES(1)')
    state['welcome']=False

state['welcome']=db.execute('SELECT id FROM first_run WHERE id=1').fetchone() is None
if state['welcome'] and state['saved']:
    complete_welcome()

# This receipt is separate from settings so backups cannot grant consent.
POLICY_VERSION=hashlib.sha256((APP/'privacy.html').read_bytes()).hexdigest()
def accepted():
    return db.execute("SELECT 1 FROM policy WHERE version=?", (POLICY_VERSION,)).fetchone() is not None

session=None
credential=None
started=False
pending_file=None
revoking=False
state['revocationPending']=(ROOT/'check-google-access').exists()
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
review_ticket=None
def stop():
    global review_ticket
    review_ticket=None
    state.update(watching=False,auto=False,autoUntil=0,monitor='')
    watch.clear()
    for k in list(pending):
        if pending.get(k,('',))[0]:cancel(k)
def upload_scope():
    # Bind one consent to the verified channel and the exact saved folder rules.
    if not session:raise ValueError('Verify the channel first')
    rules=[f for f in cfg['folders'] if f.get('enabled') and f.get('auto') is True]
    if not rules:raise ValueError('Choose an upload folder')
    if cfg.get('approval') is False:
        for f in rules:
            if f.get('privacy') not in publish.PRIVACY or f.get('audience') not in ('Made for kids','Not made for kids'):
                raise ValueError('Choose privacy and audience for every upload folder')
    return hashlib.sha256(json.dumps([session[1],cfg],sort_keys=True).encode()).hexdigest()

def start(auto=False,scope=None):
    if auto and (not accepted() or not review_ticket or not scope or scope!=review_ticket[0]
                 or review_ticket[1]!=upload_scope() or time.monotonic()>review_ticket[2]):
        raise ValueError('Review the current channel and folder rules again')
    stop()
    if auto and not session:raise ValueError('Connect and verify a channel first')
    for f in cfg['folders']:
        if not f.get('enabled'):continue
        p=Path(f['path'])
        if not p.is_dir() or p.resolve()!=p or p.parent==p or ROOT==p or ROOT in p.parents:raise ValueError('Choose an available recording folder')
        if any(p==q or p in q.parents or q in p.parents for q in watch):raise ValueError('Avoid overlapping watch folders')
        current=folderfiles(f)
        watch[p]=(copy.deepcopy(f),set() if f.get('existing') else set(current),{},set(current))
    if not watch:raise ValueError('Select a recording folder first')
    state.update(autoUntil=time.time()+3600 if auto else 0)
    state.update(watching=True,auto=auto,monitor='Watching '+str(len(watch))+' folders',run=secrets.token_hex(8))
def scan():
    for base,(f,seen,prev,old) in list(watch.items()):
        if not base.is_dir() or base.resolve()!=base:
            stop();note('Monitoring stopped • folder unavailable');return
        current=folderfiles(f)
        for p,s in current.items():
            if s[0] and p not in seen and prev.get(p)==s and time.time()-s[1]/1e9>6:
                register(p)
                actions.put(('render',(p,None,f,state['run'] if state['auto'] and f.get('auto') is True and p not in old else '',s)))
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
    if run and run==state.get('run') and state['auto'] and cfg.get('approval') is False and f.get('auto') is True and time.time()<state['autoUntil']:
        if stamp(p)!=st or not db.execute('INSERT OR IGNORE INTO automatic VALUES(?)',(fingerprint,)).rowcount:return
        schedule(k,t,b,priv,max(time.time(),cfg.get('first',0)),f['audience'],run,f.get('clean',False))
pending={}
def schedule(k,t,b,priv,when,audience,run='',clean=True):
    if not accepted() or revoking:raise ValueError('Review privacy first')
    if audience not in ('Made for kids','Not made for kids'):raise ValueError('Choose an audience')
    if not isinstance(when,(int,float)) or not math.isfinite(when):raise ValueError('Invalid time')
    if run and (not state['auto'] or run!=state.get('run') or when>=state['autoUntil']):
        raise ValueError('Outside automatic upload window. Review this export manually.')
    if not session or row(k)['state']!='Ready' or k in pending:raise ValueError('Connect a verified channel and select a ready export')
    publish.validate_text(t,b,priv)
    db.execute("UPDATE metadata SET title=?,body=?,privacy=?,whenAt=?,channel=? WHERE k=?",(t,b,priv,when,session[1],k))
    pending[k]=(run,clean,audience=="Made for kids",secrets.token_hex(12))
def cancel(k):
    pending.pop(k,None)
    db.execute('UPDATE metadata SET whenAt=0,channel=NULL WHERE k=?',(k,))
def count(n):
    day=time.strftime('%Y-%m-%d')
    db.execute('INSERT INTO counter VALUES(?,?) ON CONFLICT(day) DO UPDATE SET n=n+excluded.n',(day,n))
    state['api']=db.execute('SELECT n FROM counter WHERE day=?',(day,)).fetchone()[0]
def dispatch():
    global busy
    if not accepted() or not session or revoking:return
    for r in sorted(rows(),key=lambda r:r['whenAt'] or 0):
        k=r['digest']
        if k not in pending:continue
        consent=pending.get(k)
        if not consent:continue
        run,clean,kids,_=consent
        if session[1]!=r['channel'] or (run and (not state['auto'] or state['run']!=run or cfg['approval'] or time.time()>=state['autoUntil'])):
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
            except Exception as exc:
                if invalid_grant(exc):
                    authorization_lost()
                    return
                cancel(k);raise ValueError('Verify channel or reconnect before retrying')
            with locker:
                if pending.get(k) is not consent or session is not authorized or revoking or not accepted():return
                if run and (not state['auto'] or run!=state['run'] or time.time()>=state['autoUntil']):
                    cancel(k);return
                cancel(k)
            count(1)
            db.execute('UPDATE metadata SET stamp=? WHERE k=?',(time.time(),k))
            result=publish.upload(ROOT,authorized,r,r['title'],r['body'],r['privacy'],report,made_for_kids=kids)
            note('Upload confirmed on YouTube')
            if clean and cfg.get('cleanup') and result.endswith('• '+r['privacy']):
                note('Upload confirmed • '+recycle_export.cleanup(ROOT,k))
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

def invalid_grant(exc):
    # Network failures and channel mismatches must not erase a valid saved login.
    from google.auth.exceptions import RefreshError
    return isinstance(exc,RefreshError) and any(
        (isinstance(arg,dict) and arg.get('error')=='invalid_grant') or
        (isinstance(arg,str) and arg.split(':',1)[0]=='invalid_grant') for arg in exc.args)

def authorization_lost():
    global session,credential
    with locker:
        stop()
        for k in list(pending):cancel(k)
        session=credential=None
        purge_links(True)
        vault.forget(ROOT)
        state.update(saved=False,refreshing=False)
        note('Authorization expired or removed. Sign in again to reconnect.')

def signin(op,args):
    global session,credential
    if not accepted() or revoking:raise ValueError('Review privacy first')
    credential=None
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
        credential=cred
        session=verified
        state.update(channel=verified[2]+' • '+verified[1],saved=persist)
        note('Channel verified • '+('Remembered on this PC' if persist else 'Session only'))
    except Exception as exc:
        session=None
        clear_photo()
        state.update(channel='',analytics={},saved=vault.location(ROOT).exists())
        if op=='resume' and invalid_grant(exc):
            authorization_lost()
            return
        if op=='connect' and isinstance(exc,publish.ChannelDiscoveryError):
            note(str(exc))
            return
        note('Saved sign-in unavailable. Retry or forget and reconnect.' if op=='resume' else 'Sign-in incomplete. Check both permissions and the channel, then retry.')
    finally:state['connecting']=False

def queue_login(op,args):
    if state['revocationPending']:raise ValueError('Check Google permissions before connecting')
    with locker:
        if not accepted() or revoking or session or state['connecting'] or busy or active or not actions.empty():
            raise ValueError('Finish the active task or disconnect first.')
        stop()
        state['connecting']=True
        actions.put((op,args))

def channel_analytics(client,channel):
    """Show YouTube fields directly. No cross-video sums, inferred counts or scores."""
    def request(call):
        count(1)
        return call.execute(num_retries=0)
    report('Refreshing YouTube statistics')
    info=request(client.channels().list(part='statistics,contentDetails,snippet',id=channel,
        fields='items(id,statistics,contentDetails/relatedPlaylists/uploads,snippet/thumbnails)'))['items'][0]
    if info['id']!=channel:raise RuntimeError('Channel mismatch')
    if session and session[0] is client and session[1]==channel:
        state['avatar']=update_photo(channel,info.get('snippet',{}).get('thumbnails',{}))
    playlist=info['contentDetails']['relatedPlaylists']['uploads']
    page=request(client.playlistItems().list(part='contentDetails',playlistId=playlist,
                 maxResults=50,fields='items(contentDetails/videoId)'))
    ids=list(dict.fromkeys(i['contentDetails']['videoId'] for i in page.get('items',[])))
    items={}
    if ids:
        result=request(client.videos().list(id=','.join(ids),part='statistics,snippet',
                       fields='items(id,snippet/title,statistics(viewCount,likeCount))'))
        items={v['id']:v for v in result.get('items',[])}
    recent=[]
    for vid in ids:
        if vid not in items:continue
        v=items[vid]
        stats=v.get('statistics',{})
        recent.append(dict(id=vid,title=v.get('snippet',{}).get('title','Untitled'),
                           views=stats.get('viewCount'),likes=stats.get('likeCount')))
    stats=info['statistics']
    return dict(viewCount=stats.get('viewCount'),videoCount=stats.get('videoCount'),
                subscriberCount=None if stats.get('hiddenSubscriberCount') else stats.get('subscriberCount'),
                videos=recent,refreshed=time.time())


def request_stats():
    # This work runs only on the authenticated API worker. Never start a watcher
    # or sign in interactively as a side effect of opening a window.
    with locker:
        if not accepted() or revoking or session is None or state['connecting'] or state['refreshing']:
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
            note('Channel refreshed')
    except Exception as exc:
        if session is current and invalid_grant(exc):
            authorization_lost()
            return
        if session is current:
            state['analytics']=dict(state['analytics'],failed=True,attempt=time.time())
            note('Refresh failed • check connection and retry')
    finally:
        state['refreshing']=False

def worker():
    global active,session,busy
    while not quit_event.wait(.4):
        try:
            if revoking or not accepted():continue
            if state['refreshing']:
                active=True
                refresh_stats()
                continue
            with locker:
                if pending and not revoking:busy=True
            if busy:
                try:dispatch()
                finally:busy=False
            if actions.empty():continue
            if not state["connecting"] and gaming():
                report('Waiting for game to close');quit_event.wait(4);continue
            op,args=actions.get()
            active=True
            if op=='render':render(*args)
            elif op in ('connect','resume'):
                signin(op,args)
                if session is not None:request_stats()
        except Exception as e:
            if invalid_grant(e):authorization_lost()
            else:note(str(e) if type(e)==ValueError else 'Task failed • check queue or connection')
        finally:
            if active:report('Idle');active=False
def monitor():
    next_purge=time.monotonic()+3600
    while not quit_event.wait(5):
        if time.monotonic()>=next_purge and accepted():
            with locker:
                purge_links()
                if state['analytics'].get('refreshed',time.time())<time.time()-29*86400:
                    state['analytics']={}
                    clear_photo()
            next_purge=time.monotonic()+3600
        if state['auto'] and time.time()>=state['autoUntil']:
            with locker:
                stop_auto()
                note('Automatic upload window ended. Monitoring continues locally.')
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
            state['updates']='New release '+tag if ver>(0,1,2) else 'Up to date'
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
def stop_auto():
    global review_ticket
    review_ticket=None
    state.update(auto=False,autoUntil=0)
    for key in list(pending):
        if pending.get(key,('',))[0]:cancel(key)

def purge_links(all_links=False):
    # Only remove YouTube response identifiers. Keep local files and duplicate guards.
    cutoff=time.time()-29*86400
    condition="1" if all_links else "digest NOT IN (SELECT k FROM metadata WHERE stamp>?)"
    db.execute("""UPDATE clips SET target=NULL, detail=CASE
                  WHEN state='Uploaded' AND detail LIKE '%Recycle Bin%' THEN 'Link cleared | Recycle Bin'
                  WHEN state='Uploaded' THEN 'Link cleared'
                  ELSE 'Result unknown. Check YouTube before retrying.' END
                  WHERE (state='Uploaded' OR state='Check YouTube') AND
                  (target IS NOT NULL OR (state='Uploaded' AND detail NOT LIKE 'Link cleared%')) AND """
               +condition,() if all_links else (cutoff,))
    if all_links:
        db.execute("UPDATE metadata SET channel=NULL,whenAt=0")
        state.update(analytics={},channel='',channelReview=None,monitor='',message='Local YouTube data cleared')
        clear_photo()

def disconnect():
    global session,credential,revoking
    with locker:
        if active or busy or revoking or state['connecting'] or not actions.empty():
            raise ValueError('Finish the current task first')
        revoking=True
        stop()
        for key in list(pending):cancel(key)
        session=None
        state.update(refreshing=False)
        token_value=getattr(credential,'refresh_token',None) or getattr(credential,'token',None)
        credential=None
    marker=ROOT/'check-google-access'
    try:
        if not token_value and vault.location(ROOT).exists():
            try:token_value=vault.read(ROOT,publish.SCOPES)['refresh_token']
            except Exception:pass
        confirmed=False
        try:
            if token_value:confirmed=publish.revoke(token_value)
        except Exception:pass
        state['revocationPending']=not confirmed
        try:
            if confirmed:marker.unlink(missing_ok=True)
            else:marker.write_text('Check permissions in Google Account.',encoding='utf8')
        finally:
            try:purge_links(True)
            finally:vault.forget(ROOT)
        note('Google revocation confirmed. Local YouTube data cleared.' if confirmed else
             'Local YouTube data cleared. Check Google permissions to finish revoking access.')
        return dict(revoked=confirmed)
    finally:
        state['saved']=vault.location(ROOT).exists()
        revoking=False

def receive_file(path):
    global pending_file
    if not accepted():pending_file=path;return
    state['open']=register(path)

def initialize():
    global started,pending_file
    with locker:
        if not accepted() or started:return
        purge_links()
        count(0)
        if pending_file:
            try:receive_file(pending_file)
            except Exception:note('Choose an available recording')
            pending_file=None
        if state['saved'] and not state['revocationPending']:queue_login('resume',())
        if cfg.get('updates'):pool.submit(updates)
        started=True

def api(q):
    global review_ticket
    op=q['op']
    if op=='policy':
        return dict(accepted=accepted(),version=POLICY_VERSION,remembered=state['saved'])
    if op=='accept':
        if q.get('version')!=POLICY_VERSION or q.get('agree') is not True:
            raise ValueError('Read and accept the current policy first')
        with locker:
            db.execute("INSERT OR IGNORE INTO policy VALUES(?,?)",(POLICY_VERSION,int(time.time())))
            initialize()
        return True
    if op=='exit' and not accepted():quit_event.set();return
    if op=='disconnect':
        if q.get('confirm') is not True:raise ValueError('Confirm revocation and deletion first')
        return disconnect()
    if not accepted():raise ValueError('Review the terms and privacy policy first')
    if revoking and op!='status':raise ValueError('Wait for Google revocation to finish')
    if op=='watchReview':
        with locker:
            review_ticket=(secrets.token_urlsafe(24),upload_scope(),time.monotonic()+300)
            return dict(scope=review_ticket[0],channel=state['channel'],settings=copy.deepcopy(cfg),
                        template=read(APP/'metadata.json'))
    if op=='clearReminder':
        (ROOT/'check-google-access').unlink(missing_ok=True)
        state['revocationPending']=False
        return
    if op in ('watch','stopAuto','plan','cancel','edit','connect','resume','batch','save'):
        with locker:
            if revoking:raise ValueError('Revocation in progress')
            return operation(q)
    return operation(q)

def operation(q):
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
            elif k=='auto':
                if q.get('confirmed') is not True:raise ValueError('Review automatic uploads first')
                start(True,q.get('scope'))
            elif k=='local':start()
            else:raise ValueError('Unknown watch action')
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
    elif op=='stats':
        if not session:raise ValueError('Connect first')
        request_stats()
    elif op=='plan':
        if not session or q.get('channel')!=state['channel'] or q.get('confirmed') is not True:
            raise ValueError('Review the upload and current channel again')
        schedule(k,q['title'],q['body'],q['privacy'],q['when'],q.get('audience'))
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
    elif op=='stopAuto':stop_auto()
    elif op=='tray':print('HIDE',flush=True)
    elif op=='exit':
        if revoking or active or busy or not actions.empty():raise ValueError('Wait for the current task before exiting')
        quit_event.set()
    else:raise ValueError('Unknown action')
import shutil
