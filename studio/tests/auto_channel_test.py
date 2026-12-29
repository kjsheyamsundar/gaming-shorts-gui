import os,tempfile,json,subprocess,sys,threading,time
from pathlib import Path
from unittest.mock import MagicMock,patch
from types import SimpleNamespace
import sys, atexit, shutil
from pathlib import Path
app=Path(__file__).resolve().parents[1]/'app'
sys.path.insert(0,str(app))
sandbox=tempfile.mkdtemp()
os.environ['LOCALAPPDATA']=sandbox
atexit.register(shutil.rmtree,sandbox,ignore_errors=True)
import engine as e, protected_login as v,publish as p
atexit.register(e.db.close)
e.publish.revoke=MagicMock(return_value=True)
assert e.api(dict(op='accept',version=e.POLICY_VERSION,agree=True))
from google.oauth2.credentials import Credentials
ch='UC'+'Z'*22
cred=Credentials('mock-access',refresh_token='mock-refresh-test',client_id='test.apps.googleusercontent.com',client_secret='dummy-secret',token_uri='https://oauth2.googleapis.com/token',scopes=p.SCOPES)
yt=MagicMock()
def channel(i):
 yt.channels.return_value.list.return_value.execute.return_value={'items':[dict(id=i,snippet=dict(title='Test',customUrl='@mock'))]}
channel(ch)
f=e.ROOT/'mock.json'
f.write_text(json.dumps(dict(installed=dict(auth_uri='https://accounts.google.com/o/oauth2/auth',token_uri='https://oauth2.googleapis.com/token'))))
with patch('google_auth_oauthlib.flow.InstalledAppFlow.from_client_config') as factory,patch('googleapiclient.discovery.build',return_value=yt),patch.object(Credentials,'refresh',return_value=None):
 login=factory.return_value.run_local_server
 login.return_value=cred
 def detect(persist,accept):
    t=threading.Thread(target=e.signin,args=('connect',(f,persist)),daemon=True)
    t.start()
    for _ in range(100):
        if e.state['channelReview']: break
        time.sleep(.02)
    review=e.api({'op':'status'})['channelReview']
    assert review and review['title']=='Test' and review['channel']==ch and review['handle']=='@mock'
    assert not e.session and not v.location(e.ROOT).exists()
    assert 'mock-refresh-test' not in json.dumps(review)
    try:e.api(dict(op='confirmChannel',key='stale',accept=True))
    except ValueError:pass
    else:raise AssertionError()
    e.api(dict(op='confirmChannel',key=review['request'],accept=accept))
    t.join(3)
    assert not t.is_alive() and not e.state['channelReview']
 for items in [[],[{'id':ch},{'id':'UC'+'N'*22}],[{'id':'invalid','snippet':{'title':'Test'}}]]:
    yt.channels.return_value.list.return_value.execute.return_value={'items':items}
    e.signin('connect',(f,True))
    assert not e.session and not v.location(e.ROOT).exists() and not e.state['channelReview']
 channel(ch)
 detect(True,False)
 assert e.state['welcome'] and not e.session and not v.location(e.ROOT).exists()
 detect(False,True)
 assert not e.state['welcome'] and e.session[1]==ch
 assert yt.channels.return_value.list.call_args.kwargs['mine'] is True
 assert e.session and login.call_args.kwargs['access_type']=='online' and not v.location(e.ROOT).exists()
 e.api(dict(op='disconnect',confirm=True))
 detect(True,True)
 assert e.session and login.call_args.kwargs['access_type']=='offline'
 assert e.state['saved'] and not e.state['auto']
 b=v.location(e.ROOT).read_bytes()
 assert all(x not in b for x in [b'mock-refresh-test',b'dummy-secret',b'mock-access'])
 assert not any(x in json.dumps(e.api(dict(op='status'))) for x in ['mock-access','mock-refresh-test','dummy-secret'])
 subprocess.run([sys.executable,'-B','-c',"import sys;sys.path.insert(0,sys.argv[1]);import protected_login as v,engine as e;assert v.read(e.ROOT,e.publish.SCOPES)['refresh_token']=='mock-refresh-test' and not e.state['auto']",str(app)],check=True)
 e.session=None
 channel('UC'+'X'*22)
 e.signin('resume',())
 assert not e.session and not e.state['auto'] and e.state['saved']
 channel(ch)
 e.channel_analytics=MagicMock(return_value={'complete':True})
 e.queue_login('resume',())
 t=threading.Thread(target=e.worker,daemon=True);t.start()
 for i in range(60):
    time.sleep(.1)
    if not e.state['connecting']:break
 assert e.session[1]==ch and not e.state['auto'] and not e.state['watching']
 e.quit_event.set();t.join(2)
 v.location(e.ROOT).write_bytes(b[:-1]+bytes([b[-1]^1]))
 e.signin('resume',())
 assert not e.session and not e.state['auto']
 e.api(dict(op='disconnect',confirm=True))
 assert not v.location(e.ROOT).exists()
 yt.videos.assert_not_called()
 print('PASS: discovery, zero, multiple, invalid, canceled, stale, session only, DPAPI, second process, no secret in status, re-verification, mismatch, corrupt data, forget, uploads OFF')
