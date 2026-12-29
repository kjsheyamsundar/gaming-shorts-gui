from pathlib import Path
import tempfile,threading,os,time,io
from unittest.mock import patch,MagicMock
import sys, atexit, shutil
from pathlib import Path
app=Path(__file__).resolve().parents[1]/'app'
sys.path.insert(0,str(app))
sandbox=tempfile.mkdtemp()
os.environ['LOCALAPPDATA']=sandbox
atexit.register(shutil.rmtree,sandbox,ignore_errors=True)
import engine as e,server
atexit.register(e.db.close)
e.publish.revoke=MagicMock(return_value=True)
assert e.api(dict(op='accept',version=e.POLICY_VERSION,agree=True))
def wait(check):
    for i in range(100):
        if check():return
        time.sleep(.05)
    raise AssertionError('timeout')
def idle():
    wait(lambda:not e.active and not e.state['refreshing'] and e.actions.empty() and not e.state['connecting'])
    assert not e.state['auto'] and not e.state['watching'] and not e.pending
channel='UC'+'z'*22
yt=MagicMock()
with patch.object(e,'channel_analytics') as stats,patch.object(e.publish,'upload') as send,patch.object(e.publish,'reconnect') as restore,patch.object(e.vault,'read',return_value={}),patch.object(e.vault,'save'),patch.object(e,'gaming',return_value=True),patch.object(e,'start') as monitor:
    assert not e.request_stats()
    worker=threading.Thread(target=e.worker,daemon=True);worker.start()
    restore.side_effect=ValueError('channel mismatch')
    e.queue_login('resume',())
    idle()
    assert not e.session and not stats.called
    restore.side_effect=None
    restore.return_value=((yt,channel,'Mock'),None)
    stats.return_value={'complete':True,'refreshed':123,'viewCount':548}
    e.queue_login('resume',())
    idle()
    stats.assert_called_once_with(yt,channel)
    assert e.state['analytics']['viewCount']==548
    class Commands:
        def __iter__(self):
            yield 'REFRESH'
            yield 'OPEN'
            yield 'REFRESH'
            idle()
            assert stats.call_count==2
            stats.side_effect=TimeoutError()
            yield 'REFRESH'
            idle()
            assert stats.call_count==3 and e.state['analytics']['failed'] and e.state['analytics']['viewCount']==548
            stats.side_effect=None
            e.api({'op':'stats'})
            idle()
            assert stats.call_count==4 and not e.state['analytics'].get('failed')
            e.api({'op':'disconnect','confirm':True})
            yield 'OPEN'
            idle()
            assert stats.call_count==4 and not e.session
    with patch.object(server.sys,'stdin',Commands()),patch.object(server,'open_ui') as opened:
        server.commands()
        assert opened.call_count==2
    worker.join(2)
    send.assert_not_called()
    monitor.assert_not_called()
    yt.videos.assert_not_called()
    print('PASS verified login, mismatch, offline retry, coalescing, tray reopen, manual refresh, disconnected, no uploads or monitoring')
