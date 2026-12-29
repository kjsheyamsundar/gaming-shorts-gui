import os,tempfile
from unittest.mock import MagicMock
import sys, atexit, shutil
from pathlib import Path
app=Path(__file__).resolve().parents[1]/'app'
sys.path.insert(0,str(app))
sandbox=tempfile.mkdtemp()
os.environ['LOCALAPPDATA']=sandbox
atexit.register(shutil.rmtree,sandbox,ignore_errors=True)
import engine as e
atexit.register(e.db.close)
def run(n,repeat=False,missing=False,hidden=False,always=False):
    client=MagicMock()
    client.channels.return_value.list.return_value.execute.return_value=dict(items=[dict(id='ch',statistics={'viewCount':'11'},contentDetails={'relatedPlaylists':{'uploads':'pl'}})])
    def call(result):
        c=MagicMock()
        c.execute.return_value=result
        return c
    def page(maxResults,pageToken,**kw):
        start=int(pageToken or 0)
        ids=list(range(start,min(start+maxResults,n)))
        if (repeat and maxResults==50 or always) and start<=50<start+len(ids):ids[50-start]=49
        return call(dict(items=[dict(contentDetails=dict(videoId=str(i))) for i in ids],pageInfo=dict(totalResults=n),nextPageToken=str(start+maxResults) if start+maxResults<n else None))
    def stats(id,**kw):
        return call(dict(items=[dict(id=i,snippet=dict(title='Example'),statistics={} if hidden and i=='7' else dict(likeCount=str(int(i)+1))) for i in id.split(',') if not(missing and i=='5')]))
    client.playlistItems.return_value.list.side_effect=page
    client.videos.return_value.list.side_effect=stats
    result=e.channel_analytics(client,'ch')
    assert result['likeSum']==n*(n+1)//2-6*missing-8*hidden-51*always
    assert result['complete']==(not (missing or hidden or always))
    assert result['uploadCount']==n and result['likeCoverage']==n-missing-hidden-always
    assert len(result['videos'])<=50
    assert not e.state['auto']
    client.videos.return_value.insert.assert_not_called()
for n in [0,1,49,50,51,146,1011]:run(n)
run(146,True)
run(146,missing=True)
run(146,hidden=True)
run(146,always=True)
print('Passed all 11 counts, boundary retries, missing stats, duplicate and partial cases')
