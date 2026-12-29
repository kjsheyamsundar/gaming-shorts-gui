import subprocess as sp,os,re,functools,shutil,math
from pathlib import Path
from shorts import OUT,APP,audio,probe
def run(*args,cwd=OUT):
    return sp.check_output(['ffmpeg','-nostdin','-v','error',*map(str,args)],cwd=cwd,creationflags=sp.CREATE_NO_WINDOW,stderr=sp.PIPE)
@functools.lru_cache
def encoder(choice):
    for name in ['nvenc','qsv','amf']:
        if choice in ('Auto',name):
            try:
                run('-f','lavfi','-i','color=s=1080x1920','-frames:v',1,'-c:v','h264_'+name,'-f','null','-')
                return 'h264_'+name
            except sp.CalledProcessError:pass
    if choice not in ('Auto','CPU'):raise ValueError('Encoder unavailable. Select Auto or CPU.')
    return 'libx264'
def effects(p,c,g,extra,seek,seconds,m,tmp,report):
    n=len(extra)//2+1
    bg=c.get('background','Blur')
    if bg!='Blur':
        if bg=='Image':
            extra+=['-i',c['image']]
            start=f'[{n}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1'
            n+=1
        else:
            color=c.get('color','#112233')
            assert re.fullmatch('#[0-9a-fA-F]{6}',color)
            start='color=c='+color+':s=1080x1920:d=0.04'
            if bg=='Gradient':start+=',format=gbrp,geq=r=r(X\\,Y)*(1-Y/H):g=g(X\\,Y)*(1-Y/H):b=b(X\\,Y)*(1-Y/H)'
        g='[0:v]split[fg][clock];[clock]scale=1080:1920,setsar=1[full];'+start+'[paint];[full][paint]overlay[back];[fg]'+g.split(';[fg]')[1]
    def post(f):
        nonlocal g
        g=g[:-3]+','+f+'[v]'
    if c.get('animate') and c.get('brand',True):
        g=g.replace('[base];[base][1:v]',"[base];[1:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/25/TB,fade=t=in:d=0.5:alpha=1[badge];[base][badge]").replace('repeatlast=1','shortest=1')
    if c.get('face'):
        x,y,w,h=[max(0,min(100,float(k))) for k in c['box']]
        if x+w>100 or y+h>100 or min(w,h)<2:raise ValueError('Facecam outside image')
        g=g[:-3]+f'[stage];[0:v]crop=iw*{w/100}:ih*{h/100}:iw*{x/100}:ih*{y/100},scale=320:200:force_original_aspect_ratio=decrease[cam];[stage][cam]overlay=(W-w)/2:40[v]'
    if c.get('captions'):
        report('Transcribing locally')
        model=Path(c['model'])
        if model.suffix.lower()!='.bin' or not model.is_file():raise ValueError('Select a local Whisper .bin in Settings')
        srt=tmp.with_suffix('.srt').name
        # Use a short generated filename in the filter, never user-supplied filter syntax.
        local=tmp.with_suffix('.bin')
        try:
            shutil.copyfile(model,local)
            run(*seek,'-i',p,'-vn','-af',f'whisper=model={local.name}:destination={srt}:format=srt:use_gpu=false:max_len=28','-f','null','-')
        finally:local.unlink(missing_ok=True)
        if not (OUT/srt).exists() or not (OUT/srt).stat().st_size:raise ValueError('No speech detected')
        post("subtitles="+srt+":force_style='FontSize=12,MarginV=82,Outline=1'")
    size=(720,1280) if c.get('size')=='720' else (1080,1920)
    if size[0]==720:post('scale=720:1280')
    if c.get('fps') in ['30','60']:post('fps='+c['fps'])
    codec=encoder(c.get('gpu','Auto'))
    high=c.get('quality')!='Standard'
    flags=['-c:v',codec,'-threads','6','-pix_fmt','yuv420p']
    flags+=['-preset','veryfast','-crf','18' if high else '23'] if codec=='libx264' else ['-b:v','16M' if high else '8M']
    if c.get('mute'):flags+=['-an']
    elif audio(m):
        af=[]
        if c.get('norm'):af.append('loudnorm=I=-16:TP=-1.5:LRA=11')
        if c.get('volume',100)!=100:af.append('volume='+str(float(c['volume'])/100))
        if af or seek or any(a['codec_name']!='aac' for a in audio(m)):
            flags+=['-c:a','aac','-b:a','192k','-ar','48000']
            if af:flags+=['-af',','.join(af)]
        else:flags+=['-c:a','copy']
    return g,flags,size

def inspect(p):
    m=probe(p)
    v=next(s for s in m['streams'] if s['codec_type']=='video')
    a=audio(m)
    dur=float(m['format']['duration'])
    num,den=map(int,v['avg_frame_rate'].split('/'))
    offset=round(1000*(float(a[0].get('start_time',0))-float(v.get('start_time',0)))) if a else None
    return dict(duration=dur,fps=num/(den or 1) or 30,w=v['width'],h=v['height'],offset=offset,codec=v['codec_name'],name=p.name)
def analyze(p):
    duration=inspect(p)['duration']
    samples=min(600,max(20,round(duration*3)))
    levels=[0]*samples
    if audio(probe(p)):
        with sp.Popen(['ffmpeg','-nostdin','-v','error','-i',str(p),'-vn','-ac','1','-ar','4000','-f','s16le','-'],stdout=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW) as proc:
            for i in range(samples):
                buf=proc.stdout.read(2*max(1,round(duration*4000/samples)))
                levels[i]=max(map(abs,memoryview(buf).cast('h')),default=0)/32768
            proc.stdout.read()
    pixels=run('-i',p,'-vf',f'fps={samples/duration},scale=24:14,format=gray','-frames:v',samples,'-f','rawvideo','-')
    scores=[]
    for i in range(1,len(pixels)//336):
        k=i*336
        change=sum(abs(a-b) for a,b in zip(pixels[k-336:k],pixels[k:k+336]))/336
        scores.append((change+levels[i]*50,i*duration/samples))
    marks=[]
    for score,t in sorted(scores,reverse=True):
        if score>8 and all(abs(x-t)>8 for x in marks):marks.append(round(t,2))
        if len(marks)==6:break
    return dict(wave=levels,marks=sorted(marks))
