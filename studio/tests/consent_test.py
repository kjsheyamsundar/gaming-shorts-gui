"""Behavior tests with a temporary profile and fake YouTube account."""
import os, sys, tempfile, time, hashlib, atexit
from pathlib import Path
from unittest.mock import MagicMock, patch
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
tmp=tempfile.TemporaryDirectory()
os.environ['LOCALAPPDATA']=tmp.name
import engine as e
atexit.register(e.db.close)

def denied(**kwargs):
    try:e.api(kwargs)
    except ValueError:return
    raise AssertionError('Expected refusal for '+kwargs['op'])

e.state['saved']=True
with patch.object(e,'queue_login') as login,patch.object(e,'updates') as updates:
    e.initialize()
    for op in ('resume','connect','cfg','status','batch','watch','stats','plan','updates'):
        denied(op=op)
    denied(op='accept',agree=True,version='old')
    denied(op='accept',agree=False,version=e.POLICY_VERSION)
    assert not e.accepted()
    login.assert_not_called()
    updates.assert_not_called()
    for _ in range(2):e.api(dict(op='accept',version=e.POLICY_VERSION,agree=True))
    login.assert_called_once_with('resume',())
e.state['saved']=False
assert e.accepted() and not e.state['auto']
e.db.execute("UPDATE policy SET version='earlier'")
denied(op='cfg')
e.api(dict(op='accept',version=e.POLICY_VERSION,agree=True))

with patch('requests.post') as post:
    post.return_value.__enter__.return_value.status_code=200
    assert e.publish.revoke('example')
    post.assert_called_once_with('https://oauth2.googleapis.com/revoke',data={'token':'example'},timeout=(5,10),allow_redirects=False)
    post.return_value.__enter__.return_value.status_code=400
    assert not e.publish.revoke('example')
    import requests
    post.side_effect=requests.Timeout()
    assert not e.publish.revoke('example')

client=MagicMock()
e.session=(client,'ch','Example')
e.state['channel']='Example • ch'
e.credential=SimpleNamespace(refresh_token='mock',token=None)
folder=Path(tmp.name)/'Games'
folder.mkdir()
f=dict(path=str(folder),enabled=True,privacy='private',auto=True)
e.cfg.update(folders=[f],approval=False,interval=0)
denied(op='watch',key='auto')
denied(op='watchReview')
f['audience']='Not made for kids'
scope=e.api(dict(op='watchReview'))['scope']
start=dict(op='watch',key='auto',confirmed=True,scope=scope)
f['privacy']='public'
denied(**start)
f['privacy']='private'
e.session=(client,'changed','Another')
denied(**start)
e.session=(client,'ch','Example')
e.api(start)
e.stop()
denied(**start)
start['scope']=e.api(dict(op='watchReview'))['scope']
e.api(start)
assert e.state['auto']
clip=e.OUT/'example.mp4'
clip.write_bytes(b'synthetic bytes')
checksum=hashlib.sha256(clip.read_bytes()).hexdigest()
e.db.execute("INSERT INTO clips(digest,output,rendered,state) VALUES ('k',?,?,'Ready')",(str(clip),checksum))
e.db.execute("INSERT INTO metadata(k,title,body,privacy) VALUES ('k','T','B','private')")
q=dict(op='plan',key='k',title='T',body='B',privacy='private',when=time.time(),channel=e.state['channel'])
denied(**q)
q['confirmed']=True
denied(**q)
q['audience']='Made for kids'
denied(**dict(q,channel='changed'))
e.schedule('k','T','B','private',time.time(),f['audience'],e.state['run'])
e.state['autoUntil']=time.time()-1
with patch.object(e.publish,'upload') as upload:
    e.dispatch()
    assert not e.pending
    upload.assert_not_called()
e.api(dict(op='stopAuto'))
e.api(q)
with patch.object(e.publish,'verify',side_effect=lambda *args:e.cancel('k')),patch.object(e.publish,'upload') as upload:
    e.dispatch()
    upload.assert_not_called()
e.api(q)
client.videos.return_value.insert.return_value.next_chunk.return_value=(None,dict(id='example1234',status={'privacyStatus':'private'}))
with patch.object(e.publish,'verify'):
    e.dispatch()
status=client.videos.return_value.insert.call_args.kwargs['body']['status']
assert status==dict(privacyStatus='private',selfDeclaredMadeForKids=True)
assert e.row('k')['state']=='Uploaded'
e.db.execute("UPDATE metadata SET stamp=?",(time.time()-31*86400,))
e.purge_links()
assert not e.row('k')['target'] and e.row('k')['detail']=='Link cleared'
assert clip.exists() and e.db.execute('SELECT count(*) FROM sends').fetchone()[0]==1
denied(op='disconnect')
with patch.object(e.publish,'revoke',return_value=False) as revoke:
    assert not e.api(dict(op='disconnect',confirm=True))['revoked']
    revoke.assert_called_once_with('mock')
assert not e.session and not e.credential and e.state['revocationPending']
assert not e.state['watching'] and not e.state['auto']
assert not e.state['analytics'] and not e.state['channel']
e.credential=SimpleNamespace(token='mock-access')
with patch.object(e.publish,'revoke',return_value=True) as revoke:
    assert e.api(dict(op='disconnect',confirm=True))['revoked']
    revoke.assert_called_once_with('mock-access')
assert not e.state['revocationPending']
assert clip.exists() and e.row('k')['state']=='Uploaded'
from google.auth.exceptions import RefreshError
e.session=(client,'ch','Example')
e.state.update(channel='Example',analytics={'refreshed':time.time()})
with patch.object(e,'channel_analytics',side_effect=RefreshError('invalid_grant: expired')):
    e.refresh_stats()
assert not e.state['analytics'] and not e.session and not e.state['saved']
assert e.row('k')['state']=='Uploaded' and clip.exists()
print('PASS consent, migration, scope, audience, stale approvals, upload fields, revocation, link expiry, local history')
