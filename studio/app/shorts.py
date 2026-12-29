import hashlib, json, os, sqlite3, subprocess, sys, time, uuid
from pathlib import Path
from collections import deque

APP = Path(__file__).resolve().parent
# Retain the original data location across the Squid Studio rename.
ROOT = Path(os.environ['LOCALAPPDATA'])/'GamingShorts Studio'/'Data'
ROOT.mkdir(parents=True,exist_ok=True)
os.environ['PATH']=str(APP.parent/'tools')+';'+os.environ['PATH']
OUT = ROOT/'Shorts'
OUT.mkdir(exist_ok=True)
db = sqlite3.connect(ROOT/'queue.sqlite', check_same_thread=False, timeout=10, isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("""CREATE TABLE IF NOT EXISTS clips(
 id INTEGER PRIMARY KEY, digest TEXT UNIQUE, source TEXT, seconds REAL,
 output TEXT, state TEXT, detail TEXT DEFAULT '', rendered TEXT, target TEXT)""")

def update(key,state,detail=''):
    db.execute('UPDATE clips SET state=?,detail=? WHERE digest=?',(state,detail,key))
    print(state, detail,flush=True)

def stamp(p):
    st=p.stat()
    return st.st_size,st.st_mtime_ns

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def probe(p):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)],creationflags=subprocess.CREATE_NO_WINDOW))

def audio(m):
    return [s for s in m['streams'] if s['codec_type']=='audio']

FILTER=('[0:v:0]split[bg][fg];[bg]scale=270:480:force_original_aspect_ratio=increase,'
        'crop=270:480,setsar=1,gblur=sigma=12,eq=brightness=-0.14,scale=1080:1920[back];'
        '[fg]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,'
        'setsar=1[face];[back][face]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]')

if 'selection' not in {r[1] for r in db.execute('PRAGMA table_info(clips)')}:
    db.execute('ALTER TABLE clips ADD COLUMN selection TEXT')

def millis(value):
    import re
    value=value.strip()
    if not re.fullmatch(r'(?:[0-9]+:){0,2}[0-9]+(?:[.][0-9]{1,3})?',value):
        raise ValueError('Use seconds, MM:SS or HH:MM:SS with up to three decimal places.')
    whole,_,fraction=value.partition('.')
    total=0
    for i,n in enumerate(whole.split(':')):
        if i and int(n)>=60:
            raise ValueError('Seconds and minutes after a colon must be below 60.')
        total=total*60+int(n)
    return total*1000+int(fraction.ljust(3,'0'))

def validate(span,duration):
    start,end=span
    if not 0<=start<end<=int(duration*1000):
        raise ValueError('Start must precede end and both must be within the recording.')
    if end-start>180000:
        raise ValueError('Select at most 3 minutes.')
    return (end-start)/1000

def convert(p,span=None,report=lambda *args:None,opts=None):
    report('Checking source')
    p=p.resolve()
    if p.suffix.lower()!='.mp4' or OUT.resolve() in p.parents:
        raise ValueError('Choose an original MP4 outside Shorts')
    before=stamp(p)
    key=digest(p)
    config=opts or {}
    branded=config.get('brand',True)
    logo=Path(config.get('logo') or APP/'channel-logo.jpg')
    defaults={'brand':True,'volume':100,'size':'1080','fps':'Source','quality':'High','gpu':'Auto','name':'Sneaky Squid','handle':'@Sneaky_squid69','cta':'Subscribe','background':'Blur','box':[0,0,20,20]}
    canon={k:v for k,v in config.items() if v!=defaults.get(k,False)}
    key=hashlib.sha256((key+json.dumps(canon,sort_keys=True)+(digest(logo) if branded else '')).encode()).hexdigest()
    tag=''
    if span:
        start,end=span
        tag=f'-trim-{start}-{end}ms'
        key=hashlib.sha256((key+tag).encode()).hexdigest()
    dest=OUT/(p.stem[:65]+tag+('-branded-' if branded else '-')+key[:16]+'.mp4')
    tmp=OUT/(uuid.uuid4().hex+'.part.mp4')
    layer=tmp.with_suffix(".png")
    if not db.execute("INSERT OR IGNORE INTO clips(digest,source,output,state,selection) VALUES(?,?,?,'Working',?)",
                      (key,str(p),str(dest),json.dumps(span) if span else None)).rowcount:
        print('Already queued:',p.name)
        return
    try:
        print('Checking',p.name,flush=True)
        meta=probe(p)
        seconds=float(meta['format']['duration'])
        seek=[]
        if span:
            seconds=validate(span,seconds)
            seek=['-ss',str(start/1000),'-t',str(seconds)]
        db.execute('UPDATE clips SET seconds=? WHERE digest=?',(seconds,key))
        if not 0<seconds<=180:
            update(key,'Review',f'{seconds:.3f} seconds - check duration')
            return
        extra=[]
        graph=FILTER
        if branded:
            from art import draw
            video=next(s for s in meta['streams'] if s['codec_type']=='video')
            w,h=video['width'],video['height']
            if any(int(i.get('rotation',0))%180 for i in video.get('side_data_list',[])):
                w,h=h,w
            band=int(960-540*h/w)
            if band<540:
                update(key,'Review','Insufficient space for branding. Disable branding for this clip.')
                return
            report('Preparing branding')
            draw(logo,layer,band,config)
            extra=['-i',str(layer)]
            graph=FILTER.replace('[v]','[base];[base][1:v]overlay=0:0:repeatlast=1,format=yuv420p[v]')
        from media import effects
        graph,flags,size=effects(p,config,graph,extra,seek,seconds,meta,tmp,report)
        command=['ffmpeg','-nostdin','-v','error','-xerror','-n',*seek,'-i',str(p),
                 *extra,'-filter_complex',graph,'-map','[v]','-map','0:a?',
                 *flags,*(['-t',str(seconds)] if span else []),'-movflags','+faststart',str(tmp)]
        command[1:1]=['-nostats','-stats_period','0.25','-progress','pipe:1']
        report('Encoding',0)
        errors=deque(maxlen=8)
        with subprocess.Popen(command,cwd=OUT,creationflags=subprocess.CREATE_NO_WINDOW,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,encoding='utf-8',errors='replace') as proc:
            for line in proc.stdout:
                field,sep,value=line.strip().partition('=')
                if field=='out_time_us' and value.isdecimal():
                    report('Encoding',min(99,int(int(value)/10000/seconds)))
                elif not sep or 'error' in line.lower():
                    errors.append(line.strip())
            if proc.wait():
                raise RuntimeError(' '.join(errors)[-600:] or 'FFmpeg failed')
        report('Verifying output')
        check=probe(tmp)
        video=next(s for s in check['streams'] if s['codec_type']=='video')
        if (video['width'],video['height'])!=size or len(audio(check))!=(0 if config.get("mute") else len(audio(meta))) or abs(float(check['format']['duration'])-seconds)>.25 or stamp(p)!=before:
            raise ValueError('Output verification failed or source changed')
        db.execute('UPDATE clips SET rendered=? WHERE digest=?',(digest(tmp),key))
        tmp.rename(dest) # Windows refuses an existing destination
        update(key,'Ready' if float(check['format']['duration'])<=180 else 'Review',dest.name)
        return key
    except BaseException as exc:
        update(key,'Failed',str(exc) or 'Interrupted')
        raise
    finally:
        tmp.with_suffix(".srt").unlink(missing_ok=True)
        layer.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)

if __name__=='__main__' and len(sys.argv)>1:
    convert(Path(sys.argv[1]))
