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
client=MagicMock()
info=dict(id='ch',statistics=dict(hiddenSubscriberCount=True,subscriberCount='31',viewCount='42',videoCount='72'),
          contentDetails=dict(relatedPlaylists=dict(uploads='pl')))
client.channels.return_value.list.return_value.execute.return_value={'items':[info]}
client.playlistItems.return_value.list.return_value.execute.return_value=dict(items=[
    dict(contentDetails=dict(videoId=i)) for i in ('a','a','b','c')],nextPageToken='unused')
client.videos.return_value.list.return_value.execute.return_value=dict(items=[
    dict(id='a',snippet=dict(title='A'),statistics=dict(viewCount='11',likeCount='7')),
    dict(id='b',snippet=dict(title='B'),statistics={})])
result=e.channel_analytics(client,'ch')
assert result['subscriberCount'] is None and result['viewCount']=='42' and result['videoCount']=='72'
assert 'likeSum' not in result and result['videos'][0]['likes']=='7'
assert result['videos'][1]['views'] is None and result['videos'][1]['likes'] is None
assert len(result['videos'])==2
client.playlistItems.return_value.list.assert_called_once()
client.videos.return_value.insert.assert_not_called()
print('PASS direct channel and per-video fields, no calculated likes or hidden counts')
