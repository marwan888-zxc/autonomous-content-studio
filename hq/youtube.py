"""YouTube official APIs (no extra libraries): OAuth installed-app flow, comments, analytics, scheduled upload.
Setup (Marwan, once): Google Cloud project -> enable "YouTube Data API v3" + "YouTube Analytics API" -> OAuth client
(Desktop app) -> download JSON to secrets/youtube_client.json -> run `python -m hq.youtube auth` and sign in yourself.
NOTE: videos.insert from an UNVERIFIED project is locked to private. Until the free API audit passes, uploads go via
YouTube Studio in Chrome (publisher agent); `upload()` is ready for after the audit."""
import os, json, time, urllib.parse, http.server, threading, webbrowser, datetime, requests
from . import core

SCOPES = ['https://www.googleapis.com/auth/youtube.force-ssl', 'https://www.googleapis.com/auth/yt-analytics.readonly',
          'https://www.googleapis.com/auth/youtube.upload']
TOK = core.P('secrets', 'youtube_token.json'); CLI = core.P('secrets', 'youtube_client.json')
API = 'https://www.googleapis.com/youtube/v3/'


def _client():
    j = json.load(open(CLI)); return j.get('installed') or j.get('web')


def auth():
    """loopback OAuth: opens the Google consent page in the browser; Marwan signs in himself; we store the refresh token."""
    c = _client(); port = 8765; got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query); got.update({k: v[0] for k, v in q.items()})
            self.send_response(200); self.end_headers(); self.wfile.write('HQ: تم. ارجع للبرنامج.'.encode('utf-8'))

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(('127.0.0.1', port), H); threading.Thread(target=srv.handle_request, daemon=True).start()
    redirect = f'http://127.0.0.1:{port}'
    url = c['auth_uri'] + '?' + urllib.parse.urlencode(dict(client_id=c['client_id'], redirect_uri=redirect, response_type='code',
                                                         scope=' '.join(SCOPES), access_type='offline', prompt='consent'))
    print('Opening Google sign-in…'); webbrowser.open(url)
    for _ in range(600):
        if 'code' in got or 'error' in got:
            break
        time.sleep(0.5)
    if 'code' not in got:
        raise RuntimeError(f'auth failed: {got}')
    t = requests.post(c['token_uri'], data=dict(code=got['code'], client_id=c['client_id'], client_secret=c['client_secret'],
                                                 redirect_uri=redirect, grant_type='authorization_code'), timeout=30).json()
    t['obtained'] = time.time(); json.dump(t, open(TOK, 'w')); core.log('youtube', 'authorized', 'security')
    return True


def token():
    t = json.load(open(TOK))
    if time.time() - t.get('obtained', 0) > t.get('expires_in', 3600) - 120:
        c = _client()
        n = requests.post(c['token_uri'], data=dict(client_id=c['client_id'], client_secret=c['client_secret'],
                                                     refresh_token=t['refresh_token'], grant_type='refresh_token'), timeout=30).json()
        if 'access_token' not in n:
            # Testing-mode apps get 7-day refresh tokens: ask Marwan (once a day) to re-link with the Desktop shortcut
            if core.kv_get('yt_relink_asked') != str(datetime.date.today()):
                core.kv_set('yt_relink_asked', str(datetime.date.today()))
                from . import telegram as TG
                TG.send('🔑 ربط يوتيوب محتاج تجديد (جوجل بتطلبه كل 7 أيام). افتح الكمبيوتر ودوس مرتين على ملف '
                        '«HQ - Reconnect YouTube» اللي على الـ Desktop واختار حساب Byte Tales. 20 ثانية بس.')
            raise RuntimeError(f"youtube token refresh failed: {n.get('error')}")
        t.update(n); t['obtained'] = time.time(); json.dump(t, open(TOK, 'w'))
    return t['access_token']


def ready():
    return os.path.exists(TOK)


def get(path, **params):
    r = requests.get(API + path, params=params, headers={'Authorization': f'Bearer {token()}'}, timeout=30); r.raise_for_status(); return r.json()


def post(path, body, **params):
    r = requests.post(API + path, params=params, json=body, headers={'Authorization': f'Bearer {token()}'}, timeout=30); r.raise_for_status(); return r.json()


def my_channel():
    ch = core.kv_get('yt_channel')
    if not ch:
        it = get('channels', part='id,snippet,statistics', mine='true')['items'][0]
        ch = {'id': it['id'], 'title': it['snippet']['title']}; core.kv_set('yt_channel', ch)
    return ch


# ------------------------------------------------------------------ comments
def fetch_comments(max_pages=3):
    """new top-level comments on the whole channel -> comments table (status 'new')."""
    ch = my_channel()['id']; n = 0; page = None
    for _ in range(max_pages):
        kw = dict(part='snippet', allThreadsRelatedToChannelId=ch, maxResults=100, order='time', textFormat='plainText')
        if page:
            kw['pageToken'] = page
        j = get('commentThreads', **kw)
        with core.db() as c:
            for t in j.get('items', []):
                s = t['snippet']['topLevelComment']['snippet']
                if s.get('authorChannelId', {}).get('value') == ch:
                    continue
                cur = c.execute("""INSERT OR IGNORE INTO comments(platform, external_id, author, text, ts, status, updated)
                                   VALUES('youtube',?,?,?,?, 'new', ?)""",
                                (t['id'], s['authorDisplayName'], s['textDisplay'], s['publishedAt'], core.now()))
                n += cur.rowcount
                c.execute("UPDATE comments SET post_id=(SELECT id FROM posts WHERE external_id=?) WHERE external_id=? AND post_id IS NULL",
                          (t['snippet'].get('videoId'), t['id']))
        page = j.get('nextPageToken')
        if not page:
            break
    core.log('youtube', f'{n} new comments'); return n


def reply(thread_id, text):
    return post('comments', {'snippet': {'parentId': thread_id, 'textOriginal': text}}, part='snippet')


# ------------------------------------------------------------------ analytics
def video_stats(video_ids):
    out = {}
    for i in range(0, len(video_ids), 50):
        for it in get('videos', part='statistics,contentDetails,snippet', id=','.join(video_ids[i:i + 50]))['items']:
            out[it['id']] = it
    return out


def analytics(video_id, start='2025-01-01'):
    r = requests.get('https://youtubeanalytics.googleapis.com/v2/reports', headers={'Authorization': f'Bearer {token()}'}, timeout=30, params=dict(
        ids='channel==MINE', startDate=start, endDate=str(datetime.date.today()), filters=f'video=={video_id}',
        metrics='views,averageViewPercentage,averageViewDuration,likes,comments,subscribersGained'))
    r.raise_for_status(); j = r.json()
    if not j.get('rows'):
        return {}
    return dict(zip([h['name'] for h in j['columnHeaders']], j['rows'][0]))


def sync_metrics():
    """pull stats for every published YouTube post -> metrics rows (the analyst learns from these)."""
    with core.db() as c:
        posts = [dict(r) for r in c.execute("SELECT * FROM posts WHERE platform='youtube' AND external_id IS NOT NULL")]
    for p in posts:
        try:
            a = analytics(p['external_id'])
        except Exception as ex:
            a = {}; core.log('youtube', f"analytics {p['external_id']}: {ex}")
        st = video_stats([p['external_id']]).get(p['external_id'], {}).get('statistics', {})
        hrs = (datetime.datetime.now() - datetime.datetime.fromisoformat(p['published_at'])).total_seconds() / 3600 if p['published_at'] else None
        with core.db() as c:
            c.execute("""INSERT INTO metrics(post_id, ts, hours_since, views, likes, comments, avg_view_pct, subs, raw) VALUES(?,?,?,?,?,?,?,?,?)""",
                      (p['id'], core.now(), hrs, int(st.get('viewCount', a.get('views', 0)) or 0), int(st.get('likeCount', 0) or 0),
                       int(st.get('commentCount', 0) or 0), a.get('averageViewPercentage'), a.get('subscribersGained'), json.dumps(a)))
    return len(posts)


# ------------------------------------------------------------------ upload (after API audit; otherwise videos stay private)
def upload(path, title, description, tags, publish_at_iso=None, made_for_kids=False, synthetic=False, category='20'):
    meta = {'snippet': {'title': title[:100], 'description': description[:4900], 'tags': tags[:30], 'categoryId': category},
            'status': {'privacyStatus': 'private' if publish_at_iso else 'public', 'selfDeclaredMadeForKids': made_for_kids,
                       'containsSyntheticMedia': synthetic}}
    if publish_at_iso:
        meta['status']['publishAt'] = publish_at_iso
    size = os.path.getsize(path)
    init = requests.post('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', json=meta, timeout=60,
                         headers={'Authorization': f'Bearer {token()}', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)})
    init.raise_for_status(); loc = init.headers['Location']
    with open(path, 'rb') as f:
        r = requests.put(loc, data=f, headers={'Authorization': f'Bearer {token()}', 'Content-Type': 'video/mp4'}, timeout=1800)
    r.raise_for_status(); return r.json()


def upload_job(p):
    if not core.kv_get('yt_api_audited'):
        return False, 'API project not audited yet: publisher agent uploads via YouTube Studio (Chrome)'
    j = upload(**p['args'])
    with core.db() as c:
        c.execute("UPDATE posts SET external_id=?, url=?, status='scheduled', updated=? WHERE id=?",
                  (j['id'], f"https://youtube.com/shorts/{j['id']}", core.now(), p['post_id']))
    return True, j['id']


if __name__ == '__main__':
    import sys
    core.init()
    if 'auth' in sys.argv:
        auth(); print(my_channel())
    elif 'comments' in sys.argv:
        print(fetch_comments())
    elif 'sync' in sys.argv:
        print(sync_metrics())
