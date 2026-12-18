"""TREND RADAR (free sources, no keys): Google Trends RSS, Google News RSS, Reddit hot, Wikipedia top pageviews,
X trends (trends24), YouTube search (this week, by views).  Scores topics by momentum + cross-source agreement +
channel relevance, and stores them in hq.db/trends.   python -m hq.radar [--quick]"""
import re, json, math, html, datetime, urllib.parse, xml.etree.ElementTree as ET
import requests
from . import core

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36',
      'Accept-Language': 'en-US,en;q=0.9'}
RELEVANT = {  # channel relevance (Byte Tales: gaming / tech / internet culture, gen-Z comedy)
    3.0: ['gta', 'playstation', 'ps5', 'xbox', 'nintendo', 'switch', 'steam', 'minecraft', 'fortnite', 'roblox', 'valorant',
          'call of duty', 'cod', 'zelda', 'pokemon', 'gamer', 'gaming', 'game', 'esports', 'twitch', 'nvidia', 'gpu', 'pc'],
    2.0: ['ai', 'chatgpt', 'openai', 'iphone', 'apple', 'samsung', 'tiktok', 'youtube', 'meme', 'viral', 'trailer', 'update',
          'leak', 'release', 'console', 'wifi', 'internet', 'elon', 'tesla', 'spacex', 'anime', 'marvel'],
    0.5: ['football', 'soccer', 'nba', 'nfl', 'movie', 'netflix', 'music', 'album', 'celebrity'],
}
NEGATIVE = ['death', 'dies', 'killed', 'shooting', 'war', 'attack', 'murder', 'crash', 'victims', 'funeral', 'terror', 'rape',
            'suicide', 'abuse', 'hostage', 'earthquake', 'flood']           # tragedies: never comedy material


def _get(url, **kw):
    r = requests.get(url, headers=UA, timeout=20, **kw); r.raise_for_status(); return r


def relevance(text):
    t = text.lower(); s = 0.0
    for w, words in RELEVANT.items():
        for k in words:
            if re.search(rf'\b{re.escape(k)}\b', t):
                s = max(s, w)
    if any(re.search(rf'\b{k}\b', t) for k in NEGATIVE):
        s = -5.0
    return s


def kw(text):
    stop = set('the a an of to in on for and or is are was be with at by from this that it its as new how why what your you'.split())
    return [w for w in re.findall(r"[a-z0-9][a-z0-9']+", text.lower()) if w not in stop and len(w) > 2][:8]


# ------------------------------------------------------------------ sources
def google_trends(geo):
    x = ET.fromstring(_get(f'https://trends.google.com/trending/rss?geo={geo}').content)
    ns = {'ht': 'https://trends.google.com/trending/rss'}
    out = []
    for it in x.iter('item'):
        t = it.findtext('title'); traffic = it.findtext('ht:approx_traffic', default='0', namespaces=ns)
        n = int(re.sub(r'\D', '', traffic) or 0)
        news = [n_.findtext('ht:news_item_title', namespaces=ns) for n_ in it.findall('ht:news_item', ns)][:2]
        out.append(dict(source=f'google_trends_{geo}', platform='google', title=t, url=f'https://trends.google.com/trends/explore?q={urllib.parse.quote(t)}&geo={geo}',
                        region=geo, metrics={'traffic': n, 'news': news}, momentum=math.log10(n + 10)))
    return out


def google_news(q):
    x = ET.fromstring(_get(f'https://news.google.com/rss/search?q={urllib.parse.quote(q)}+when:1d&hl=en-US&gl=US&ceid=US:en').content)
    out = []
    for k, it in enumerate(list(x.iter('item'))[:12]):
        t = html.unescape(it.findtext('title') or ''); t = re.sub(r'\s+-\s+[^-]+$', '', t)
        out.append(dict(source=f'gnews_{q}', platform='news', title=t, url=it.findtext('link'), region='US',
                        metrics={'rank': k + 1, 'pub': it.findtext('pubDate')}, momentum=2.5 - k * 0.12))
    return out


def reddit(sub):
    j = _get(f'https://www.reddit.com/r/{sub}/hot.json?limit=20&raw_json=1').json()
    out = []
    for c in j['data']['children']:
        d = c['data']
        if d.get('stickied') or d.get('over_18'):
            continue
        age_h = max(1.0, (datetime.datetime.now().timestamp() - d['created_utc']) / 3600)
        vel = d['score'] / age_h
        out.append(dict(source=f'reddit_{sub}', platform='reddit', title=d['title'], url='https://reddit.com' + d['permalink'], region='global',
                        metrics={'score': d['score'], 'comments': d['num_comments'], 'per_hour': round(vel, 1)}, momentum=math.log10(vel + 10)))
    return out


def wikipedia(lang='en'):
    day = datetime.date.today() - datetime.timedelta(days=1)
    j = _get(f'https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{lang}.wikipedia/all-access/{day:%Y/%m/%d}').json()
    out = []
    for a in j['items'][0]['articles'][:60]:
        t = a['article']
        if t in ('Main_Page',) or ':' in t:
            continue
        out.append(dict(source=f'wikipedia_{lang}', platform='wikipedia', title=t.replace('_', ' '), url=f'https://{lang}.wikipedia.org/wiki/{t}',
                        region='global', metrics={'views': a['views'], 'rank': a['rank']}, momentum=math.log10(a['views'] + 10) - 1.5))
    return out


def x_trends(country='united-states'):
    h = _get(f'https://trends24.in/{country}/').text
    block = h.split('trend-card__list', 1)[1].split('</ol>', 1)[0] if 'trend-card__list' in h else h
    names = re.findall(r'class=trend-link[^>]*>([^<]+)<|class="trend-link"[^>]*>([^<]+)<', block)
    names = [html.unescape(a or b).strip() for a, b in names][:30]
    return [dict(source=f'x_{country}', platform='x', title=n, url=f'https://x.com/search?q={urllib.parse.quote(n)}', region=country,
                 metrics={'rank': k + 1}, momentum=2.2 - k * 0.05) for k, n in enumerate(names)]


def youtube_search(q, region='US'):
    """YouTube results for q uploaded this week sorted by view count (parsed from ytInitialData, no key)."""
    sp = 'CAMSAggD'          # sort=view count + upload date=this week
    h = _get(f'https://www.youtube.com/results?search_query={urllib.parse.quote(q)}&sp={sp}&gl={region}&hl=en').text
    m = re.search(r'var ytInitialData = (\{.*?\});</script>', h)
    if not m:
        return []
    data = json.loads(m.group(1)); out = []

    def walk(o):
        if isinstance(o, dict):
            if 'videoRenderer' in o:
                yield o['videoRenderer']
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    for k, v in enumerate(walk(data)):
        if k >= 15:
            break
        title = ''.join(r.get('text', '') for r in v.get('title', {}).get('runs', []))
        views = int(re.sub(r'\D', '', v.get('viewCountText', {}).get('simpleText', '0') or '0') or 0)
        out.append(dict(source=f'youtube_{q}', platform='youtube', title=title, url=f'https://youtube.com/watch?v={v.get("videoId")}', region=region,
                        metrics={'views': views, 'age': v.get('publishedTimeText', {}).get('simpleText'),
                                 'channel': ''.join(r.get('text', '') for r in v.get('ownerText', {}).get('runs', []))},
                        momentum=math.log10(views + 10) - 2.5))
    return out


# ------------------------------------------------------------------ scoring
def score(items):
    """momentum (rank-normalised per source, 0..3) + agreement across platforms + channel relevance; tragedies negative;
    near-duplicate titles collapsed (the copy keeps the best score)."""
    seen = {}; uniq = []
    for it in items:
        key = re.sub(r'[^a-z0-9]', '', it['title'].lower())[:60]
        if key in seen:
            continue
        seen[key] = 1; uniq.append(it)
    items = uniq
    by_src = {}
    for it in items:
        by_src.setdefault(it['source'], []).append(it)
    for src, lst in by_src.items():
        lst.sort(key=lambda x: -x['momentum'])
        for k, it in enumerate(lst):
            it['momentum'] = 3.0 * (1 - k / max(1, len(lst)))
    bag = {}
    for it in items:
        it['kw'] = kw(it['title'])
        for w in set(it['kw']):
            bag.setdefault(w, set()).add(it['platform'])
    for it in items:
        agree = max([len(bag[w]) for w in it['kw']] or [1])
        it['score'] = round(it['momentum'] + 1.2 * (agree - 1) + 1.5 * relevance(it['title'] + ' ' + json.dumps(it['metrics'])), 2)
    return items


def run(quick=False):
    S = core.settings()['trend_sources']; items = []; errors = []
    jobs = [(google_trends, g) for g in S['google_trends_geos']] + [(reddit, s) for s in S['reddit_subs']] + \
           [(google_news, q) for q in S['news_queries']] + [(wikipedia, l) for l in S['wikipedia_langs']] + [(x_trends, 'united-states')]
    if not quick:
        jobs += [(youtube_search, q) for q in ('gaming', 'gta 6', 'minecraft', 'meme', 'pc gaming', 'ai')]
    for fn, arg in jobs:
        try:
            got = fn(arg); items += got
        except Exception as ex:
            errors.append(f'{fn.__name__}({arg}): {str(ex)[:120]}')
    items = score(items)
    with core.db() as c:
        for it in items:
            c.execute("""INSERT INTO trends(ts, source, platform, title, url, region, metrics, score, keywords) VALUES(?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(source, title) DO UPDATE SET ts=excluded.ts, metrics=excluded.metrics, score=excluded.score""",
                      (core.now(), it['source'], it['platform'], it['title'], it['url'], it['region'],
                       json.dumps(it['metrics'], ensure_ascii=False), it['score'], ' '.join(it['kw'])))
    core.log('radar', f'{len(items)} items from {len(jobs) - len(errors)}/{len(jobs)} sources' + (f'; errors: {errors}' if errors else ''))
    return items, errors


def top(n=25, hours=24, min_score=None):
    with core.db() as c:
        q = "SELECT * FROM trends WHERE ts > datetime('now', ?, 'localtime') ORDER BY score DESC LIMIT ?"
        return [dict(r) for r in c.execute(q, (f'-{hours} hours', n))]


if __name__ == '__main__':
    import sys
    core.init(); items, errs = run('--quick' in sys.argv)
    for r in top(25):
        print(f"{r['score']:6.2f}  {r['platform']:9s} {r['title'][:90]}")
    if errs:
        print('ERRORS:', *errs, sep='\n  ')
