"""import the channel's existing uploads as videos+posts (with format tags) and pull their metrics, so the learner starts
from real history.  Safe to re-run (skips videos already imported)."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hq import core, youtube as Y
RULES = [(r'pick a (pill|door)', 'pick_a_choice_realistic'), (r'marble race', 'marble_race'), (r'wearing vs styling', 'trend_format_parody'),
         (r'earthquake|brick tower|physics|tsunami|tornado|meteor', 'brick_physics_sim'),
         (r'gta|nvidia|game awards|wifi|lag|gpu|console|pc\b', 'lagz_trend_reaction')]
core.init()
ch = Y.get('channels', part='contentDetails', mine='true')['items'][0]
up = ch['contentDetails']['relatedPlaylists']['uploads']
ids = [i['contentDetails']['videoId'] for i in Y.get('playlistItems', part='contentDetails', playlistId=up, maxResults=50)['items']]
st = Y.video_stats(ids)
with core.db() as c:
    have = {r[0] for r in c.execute("SELECT external_id FROM posts WHERE platform='youtube'")}
n = 0
for vid in ids:
    if vid in have:
        continue
    s = st[vid]; title = s['snippet']['title']; t = title.lower()
    fmt = next((f for pat, f in RULES if re.search(pat, t)), 'legacy_other')
    with core.db() as c:
        v = c.execute("INSERT INTO videos(ts, channel, title, format, features, status, updated) VALUES(?,?,?,?,?,?,?)",
                      (s['snippet']['publishedAt'], 'byte-tales', title, fmt, json.dumps({'imported': True}), 'published', core.now())).lastrowid
        c.execute("INSERT INTO posts(video_id, platform, title, published_at, url, external_id, status, updated) VALUES(?,?,?,?,?,?,?,?)",
                  (v, 'youtube', title, s['snippet']['publishedAt'][:19], f'https://youtube.com/shorts/{vid}', vid, 'published', core.now()))
    n += 1
    print(f'{fmt:26s} {title[:70]}')
print('imported', n)
print('metrics rows', Y.sync_metrics())
