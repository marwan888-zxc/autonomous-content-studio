"""quick YouTube API health test: channel stats, uploads, analytics, comments."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hq import core, youtube as Y
core.init()
ch = Y.get('channels', part='statistics,contentDetails', mine='true')['items'][0]
print('channel stats:', ch['statistics'])
up = ch['contentDetails']['relatedPlaylists']['uploads']
items = Y.get('playlistItems', part='contentDetails,snippet', playlistId=up, maxResults=50)['items']
print('uploads found:', len(items))
ids = [i['contentDetails']['videoId'] for i in items]
st = Y.video_stats(ids)
for v in ids[:8]:
    s = st[v]
    print(f"  {s['snippet']['publishedAt'][:10]}  views={s['statistics'].get('viewCount'):>6}  {s['snippet']['title'][:60]}")
print('analytics latest:', Y.analytics(ids[0]))
print('new comments:', Y.fetch_comments(max_pages=1))
