"""Optional session-only YouTube adapter. No API client is created at import."""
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

def verify(api,expected):
    items=api.channels().list(part='snippet',mine=True,maxResults=2).execute(num_retries=0)['items']
    if len(items)!=1 or items[0]['id']!=expected: raise ValueError('Channel mismatch')
    return items[0]['snippet']['title']

def connect(file,channel):
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    if not re.fullmatch('UC[A-Za-z0-9_-]{22}',channel): raise ValueError('Channel ID')
    cfg=json.loads(Path(file).read_text(encoding='utf-8-sig'))
    client=cfg['installed']
    if ('web' in cfg or client['auth_uri'] not in ('https://accounts.google.com/o/oauth2/auth','https://accounts.google.com/o/oauth2/v2/auth')
        or client['token_uri']!='https://oauth2.googleapis.com/token'):
        raise ValueError('Expected a Google desktop client')
    flow=InstalledAppFlow.from_client_config({'installed':client},SCOPES,autogenerate_code_verifier=True)
    credentials=flow.run_local_server(host='127.0.0.1',port=0,timeout_seconds=180,
        authorization_prompt_message=None,access_type='online',prompt='select_account consent')
    api=build('youtube','v3',credentials=credentials,cache_discovery=False,static_discovery=True)
    return api,channel,verify(api,channel)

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

def upload(root,session,row,title,body,privacy,report=lambda *args:None):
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
                body={'snippet':{'title':title,'description':body},'status':{'privacyStatus':privacy}},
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
