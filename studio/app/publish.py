"""Optional Windows-protected YouTube adapter. No API client is created at import."""
import json, re, sqlite3, time, hashlib
from pathlib import Path
from contextlib import closing

SCOPES=['https://www.googleapis.com/auth/youtube.readonly',
        'https://www.googleapis.com/auth/youtube.upload']
PRIVACY=('private','unlisted','public')

def validate_text(title,body,privacy):
    if not title.strip() or len(title)>100 or len(body.encode())>5000 or any(c in title+body for c in '<>\x00'):
        raise ValueError('Title required (100 characters max). Description max 5000 bytes. No angle brackets.')
    if privacy not in PRIVACY: raise ValueError('Choose visibility.')

def profile_image(thumbnails):
    """Return a bounded raster image from YouTube's public CDN without OAuth headers."""
    from http.client import HTTPSConnection
    from urllib.parse import urlsplit
    from contextlib import closing
    from ssl import create_default_context
    import certifi
    limit=1048576
    try:
        source=next(thumbnails[k]['url'] for k in ('medium','default','high')
                    if (thumbnails.get(k) or {}).get('url'))
        url=urlsplit(source)
        if (url.scheme!='https' or url.hostname not in {
                'yt3.ggpht.com','yt3.googleusercontent.com','lh3.googleusercontent.com'}
                or url.port not in (443,None) or url.username is not None or url.password is not None
                or not url.path.startswith('/') or url.path.startswith('//')):
            return None
        path=url.path+('?' + url.query if url.query else '')
        with closing(HTTPSConnection(url.hostname,timeout=5,context=create_default_context(cafile=certifi.where()))) as conn:
            conn.request('GET',path,headers={'Accept':'image/jpeg,image/png,image/webp'})
            with conn.getresponse() as response:
                if response.status!=200:return None
                body=response.read(limit+1)
                if not body or len(body)>limit:return None
                if body.startswith(b'\xff\xd8\xff'):return 'image/jpeg',body
                if body.startswith(b'\x89PNG\r\n\x1a\n'):return 'image/png',body
                if body.startswith(b'RIFF') and body[8:12]==b'WEBP':return 'image/webp',body
    except Exception:
        # Missing or unavailable pictures must not block sign-in or analytics.
        return None


class ChannelDiscoveryError(ValueError):
    pass

def discover(api):
    response=api.channels().list(part='snippet',mine=True,maxResults=2,
        fields='nextPageToken,items(id,snippet(title,customUrl,thumbnails))').execute(num_retries=0)
    items=response.get('items',[])
    if not items:
        raise ChannelDiscoveryError('No YouTube channel found. Sign in with the Google account that owns your channel.')
    if len(items)!=1 or response.get('nextPageToken'):
        raise ChannelDiscoveryError('Multiple channels found. Sign in again and select one YouTube channel in Google.')
    item=items[0]
    channel=item.get('id','')
    snippet=item.get('snippet',{})
    title=snippet.get('title','').strip()
    if not re.fullmatch(r'UC[A-Za-z0-9_-]{22}',channel) or not title:
        raise ChannelDiscoveryError('YouTube could not verify the channel. Try signing in again.')
    return channel,title,snippet.get('customUrl') or '',snippet.get('thumbnails',{})

def verify(api,expected):
    channel,title,_,_=discover(api)
    if channel!=expected:raise ValueError('Channel mismatch')
    return title

def connect(file,remember=False):
    from google_auth_oauthlib.flow import InstalledAppFlow
    cfg=json.loads(Path(file).read_text(encoding='utf-8-sig'))
    client=cfg['installed']
    if ('web' in cfg or client['auth_uri'] not in ('https://accounts.google.com/o/oauth2/auth','https://accounts.google.com/o/oauth2/v2/auth')
        or client['token_uri']!='https://oauth2.googleapis.com/token'):
        raise ValueError('Expected a Google desktop client')
    flow=InstalledAppFlow.from_client_config({'installed':client},SCOPES,autogenerate_code_verifier=True)
    credentials=flow.run_local_server(host='127.0.0.1',port=0,timeout_seconds=300,
        authorization_prompt_message=None,access_type='offline' if remember else 'online',prompt='select_account consent')
    api=authorized_client(credentials)
    channel,title,handle,thumbs=discover(api)
    return (api,channel,title),credentials,handle,thumbs

def authorized_client(credentials):
    from googleapiclient.discovery import build
    if credentials.granted_scopes and set(credentials.granted_scopes)!=set(SCOPES):
        raise ValueError('Permissions mismatch')
    api=build('youtube','v3',credentials=credentials,cache_discovery=False,static_discovery=True)
    return api

def reconnect(data):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    creds=Credentials(None,refresh_token=data['refresh_token'],
        client_id=data['client_id'],client_secret=data['client_secret'],
        token_uri='https://oauth2.googleapis.com/token',scopes=SCOPES)
    creds.refresh(Request())
    api=authorized_client(creds)
    channel=data['channel']
    return (api,channel,verify(api,channel)),creds

class Limit:
    def __init__(self,folder,existing,config):
        self.folder=folder.resolve()
        self.excluded=set(existing)
        self.config=config
        self.until=time.monotonic()+1800
        self.left=3

    def accepts(self,p):
        return (self.left>0 and time.monotonic()<self.until and p not in self.excluded
                and p.parent==self.folder and p.suffix.lower()=='.mp4'
                and p.resolve()==p and p.is_file() and not p.is_symlink())

def revoke(token):
    """Never put a token in a URL, exception, status message or log."""
    if not isinstance(token,str) or not token:
        return False
    import requests
    try:
        with requests.post('https://oauth2.googleapis.com/revoke', data={'token':token},
                           timeout=(5,10), allow_redirects=False) as response:
            return response.status_code==200
    except requests.RequestException:
        return False


def upload(root,session,row,title,body,privacy,report=lambda *args:None,*,made_for_kids):
    if type(made_for_kids) is not bool:
        raise ValueError('Choose the audience for this video')
    report('Checking upload')
    from googleapiclient.http import MediaIoBaseUpload
    validate_text(title,body,privacy)
    api,channel,_=session
    file=Path(row['output'])
    if file.resolve().parent!=(root/'Shorts').resolve() or file.suffix.lower()!='.mp4':
        raise ValueError('Invalid output')
    with file.open('rb') as stream, closing(sqlite3.connect(root/'queue.sqlite',timeout=10)) as conn:
        checksum=hashlib.file_digest(stream,'sha256').hexdigest()
        stream.seek(0)
        if checksum!=row['rendered']: raise ValueError('Changed file')
        media=MediaIoBaseUpload(stream,mimetype='video/mp4',resumable=True,chunksize=2097152)
        with conn:
            conn.execute('CREATE TABLE IF NOT EXISTS sends(rendered TEXT PRIMARY KEY,clip TEXT UNIQUE)')
            changed=conn.execute("""UPDATE clips SET state='Uploading', target=?,detail='Verify in Studio if interrupted'
                WHERE digest=? AND state='Ready' AND rendered=? AND output=?""",
                (channel+' '+privacy,row['digest'],checksum,str(file))).rowcount
            if not changed: raise ValueError('Already claimed')
            conn.execute('INSERT INTO sends VALUES(?,?)',(checksum,row['digest']))
        try:
            req=api.videos().insert(part='snippet,status',notifySubscribers=False,
                body={'snippet':{'title':title,'description':body},'status':{'privacyStatus':privacy,'selfDeclaredMadeForKids':made_for_kids}},
                media_body=media)
            result=None
            report('Uploading',0)
            while result is None:
                progress,result=req.next_chunk(num_retries=0)
                if progress is not None:
                    report('Uploading',min(99,int(progress.progress()*100)))
            detail=result['id']+' • '+result.get('status',{}).get('privacyStatus','verify privacy in Studio')
            with conn:
                conn.execute("UPDATE clips SET state='Uploaded',detail=? WHERE digest=?",(detail,row['digest']))
            return detail
        except Exception:
            with conn:
                conn.execute("UPDATE clips SET state='Check YouTube',detail='Result unknown. Check Studio. No retry.' WHERE digest=?",(row['digest'],))
            raise
