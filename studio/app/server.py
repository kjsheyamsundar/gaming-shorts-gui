import engine as e
from engine import APP,ROOT,threading,subprocess,os,Path,json,secrets,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import urllib.parse,shutil,tempfile,re,time
secret=secrets.token_urlsafe(32)
class UI(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def allowed(self):
        return self.headers.get('Host')==host and self.path.startswith('/'+secret+'/')
    def reply(self,data,kind='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if not self.allowed():return self.send_error(404)
        item=self.path.split('/')[-1]
        allowed={'privacy.html':'text/html; charset=utf-8','index.html':'text/html; charset=utf-8','style.css':'text/css','ui.js':'text/javascript','channel-logo.jpg':'image/jpeg','Studio.ico':'image/x-icon'}
        if item in allowed:return self.reply((APP/item).read_bytes(),allowed[item])
        if not e.accepted():return self.send_error(403)
        if item.startswith('photo-'):
            current=e.photo
            if current and item==current[1]:return self.reply(current[3],current[2])
            return self.send_error(404)
        if item in e.files:
            p=e.files[item]
            if not p.is_file():return self.send_error(404)
            with p.open('rb') as f:
                size=p.stat().st_size
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
                a,b=(int(m[1]),min(int(m[2] or size-1),size-1)) if m else (0,size-1)
                if a>b:return self.send_error(416)
                self.send_response(206 if m else 200)
                if m:self.send_header('Content-Range',f'bytes {a}-{b}/{size}')
                self.send_header('Content-Length',str(b-a+1))
                self.send_header('Content-Type','video/mp4')
                self.send_header('Accept-Ranges','bytes')
                self.send_header('Cache-Control','no-store')
                self.end_headers();f.seek(a)
                try:
                    while a<=b:
                        chunk=f.read(min(262144,b-a+1))
                        if not chunk:break
                        self.wfile.write(chunk);a+=len(chunk)
                except OSError:pass
            return
        self.send_error(404)
    def do_POST(self):
        if not self.allowed() or self.headers.get('Origin')!='http://'+host or self.headers.get('X-Studio')!='1':return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if self.path.endswith('/drop'):
                if not e.accepted():return self.send_error(403)
                name=Path(urllib.parse.unquote(self.headers['X-File'])).name
                if not re.fullmatch(r'[^\\/:*?"<>|]+\.mp4',name,re.I) or n>shutil.disk_usage(ROOT).free-2000000000:raise ValueError('Choose an MP4 with enough space for a library copy')
                dest=ROOT/'Imports'/secrets.token_hex(5)/name
                dest.parent.mkdir(parents=True)
                with dest.open('xb') as f:
                    while n:
                        part=self.rfile.read(min(n,262144))
                        if not part:raise ValueError('Incomplete drop')
                        f.write(part);n-=len(part)
                result=e.register(dest)
            else:
                if n>2000000:raise ValueError('Request too large')
                result=e.api(json.loads(self.rfile.read(n)))
            self.reply(json.dumps(result).encode())
        except Exception as exc:
            self.reply(json.dumps(str(exc)[:200] if type(exc)==ValueError else 'Action failed. Check the recording, settings or file access.').encode(),status=400)
def open_ui():
    edge=next(p for name in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA') if (p:=Path(os.environ[name])/'Microsoft/Edge/Application/msedge.exe').exists())
    subprocess.Popen([str(edge),'--app=http://'+host+'/'+secret+'/index.html','--user-data-dir='+str(ROOT.parent/'Window'),'--no-first-run','--disable-background-mode','--no-default-browser-check','--disable-background-networking','--window-size=1450,940'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def commands():
    for line in sys.stdin:
        cmd=line.strip()
        if cmd=='OPEN':
            e.request_stats()
            open_ui()
        elif cmd=='REFRESH':e.request_stats()
        elif cmd=='STOP':e.stop()
        elif cmd=='EXIT':
            if e.revoking or e.busy or e.active or not e.actions.empty():print('NOTICE Wait for the active job to finish.',flush=True)
            else:e.quit_event.set()
        elif cmd.startswith('FILE '):
            try:e.receive_file(cmd[5:]);e.request_stats();open_ui()
            except Exception:pass
    e.stop();e.quit_event.set()
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),UI)
    host='127.0.0.1:'+str(server.server_port)
    if len(sys.argv)>1:
        try:e.receive_file(sys.argv[1])
        except Exception:pass
    e.initialize()
    for fn in (server.serve_forever,e.worker,e.monitor,commands):threading.Thread(target=fn,daemon=True).start()
    open_ui()
    e.quit_event.wait()
    server.shutdown()
