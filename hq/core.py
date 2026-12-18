"""HQ core: paths, settings, shared SQLite memory, logging, kill switch, job queue.  Every agent/daemon imports this."""
import os, json, sqlite3, datetime, time, contextlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
for d in ('state', 'logs', 'secrets', 'knowledge', 'channels', 'work', 'backups'):
    os.makedirs(P(d), exist_ok=True)

DB_PATH = P('state', 'hq.db')
SCHEMA = """
CREATE TABLE IF NOT EXISTS trends(id INTEGER PRIMARY KEY, ts TEXT, source TEXT, platform TEXT, title TEXT, url TEXT,
  region TEXT, metrics TEXT, score REAL, keywords TEXT, status TEXT DEFAULT 'new', UNIQUE(source, title));
CREATE TABLE IF NOT EXISTS ideas(id INTEGER PRIMARY KEY, ts TEXT, channel TEXT, topic TEXT, format TEXT, angle TEXT,
  score REAL, trend_ids TEXT, status TEXT DEFAULT 'new', notes TEXT);
CREATE TABLE IF NOT EXISTS videos(id INTEGER PRIMARY KEY, ts TEXT, channel TEXT, idea_id INTEGER, title TEXT, format TEXT,
  features TEXT, workdir TEXT, video_path TEXT, thumb_path TEXT, status TEXT, qa TEXT, notes TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, video_id INTEGER, platform TEXT, title TEXT, caption TEXT,
  hashtags TEXT, scheduled_at TEXT, published_at TEXT, url TEXT, external_id TEXT, status TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS metrics(id INTEGER PRIMARY KEY, post_id INTEGER, ts TEXT, hours_since REAL, views INTEGER,
  likes INTEGER, comments INTEGER, avg_view_pct REAL, stayed_pct REAL, subs INTEGER, raw TEXT);
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, platform TEXT, post_id INTEGER, external_id TEXT UNIQUE,
  author TEXT, text TEXT, lang TEXT, sentiment TEXT, status TEXT DEFAULT 'new', reply TEXT, ts TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, ts TEXT, actor TEXT, kind TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, payload TEXT, status TEXT DEFAULT 'queued',
  attempts INTEGER DEFAULT 0, not_before TEXT, result TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, ts TEXT, channel TEXT, direction TEXT, text TEXT,
  ref TEXT, status TEXT DEFAULT 'pending', external_id TEXT);
CREATE TABLE IF NOT EXISTS format_scores(channel TEXT, format TEXT, alpha REAL DEFAULT 1, beta REAL DEFAULT 1,
  n INTEGER DEFAULT 0, updated TEXT, PRIMARY KEY(channel, format));
CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT);
"""


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


@contextlib.contextmanager
def db():
    con = sqlite3.connect(DB_PATH, timeout=30); con.row_factory = sqlite3.Row
    try:
        yield con; con.commit()
    finally:
        con.close()


def init():
    with db() as c:
        c.executescript(SCHEMA)
        c.execute("PRAGMA journal_mode=WAL")


def settings():
    return json.load(open(P('config', 'settings.json'), encoding='utf-8'))


def secret(name, default=None):
    """secrets/.env is written by Marwan only (KEY=value lines)."""
    f = P('secrets', '.env')
    if os.path.exists(f):
        for line in open(f, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                if k.strip() == name:
                    return v.strip().strip('"')
    return os.environ.get(name, default)


def log(actor, msg, kind='log'):
    line = f'[{now()}] {actor}: {msg}'
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode('ascii', 'replace').decode())
    with open(P('logs', f'{datetime.date.today()}.log'), 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    if kind != 'log':
        with db() as c:
            c.execute("INSERT INTO decisions(ts, actor, kind, text) VALUES(?,?,?,?)", (now(), actor, kind, msg))


# ------------------------------------------------------------------ kill switch / pause
def stopped():
    if os.path.exists(P('state', 'STOP')):
        return 'stopped by Marwan'
    until = kv_get('paused_until')
    if until and until > now():
        return f'paused until {until}'
    return None


def kv_get(k, default=None):
    with db() as c:
        r = c.execute("SELECT value FROM kv WHERE key=?", (k,)).fetchone()
    return json.loads(r['value']) if r else default


def kv_set(k, v):
    with db() as c:
        c.execute("INSERT INTO kv(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, json.dumps(v, ensure_ascii=False)))


# ------------------------------------------------------------------ jobs (daemon executes; brain enqueues)
def enqueue(kind, payload=None, not_before=None):
    with db() as c:
        cur = c.execute("INSERT INTO jobs(ts, kind, payload, not_before, updated) VALUES(?,?,?,?,?)",
                        (now(), kind, json.dumps(payload or {}, ensure_ascii=False), not_before, now()))
        return cur.lastrowid


def next_job(kinds):
    with db() as c:
        q = f"SELECT * FROM jobs WHERE status='queued' AND kind IN ({','.join('?' * len(kinds))}) AND (not_before IS NULL OR not_before<=?) ORDER BY id LIMIT 1"
        r = c.execute(q, (*kinds, now())).fetchone()
        if r:
            c.execute("UPDATE jobs SET status='running', attempts=attempts+1, updated=? WHERE id=?", (now(), r['id']))
        return dict(r) if r else None


def finish_job(jid, ok, result='', retry_in_min=None):
    with db() as c:
        if not ok and retry_in_min is not None:
            nb = (datetime.datetime.now() + datetime.timedelta(minutes=retry_in_min)).isoformat(timespec='seconds')
            c.execute("UPDATE jobs SET status='queued', not_before=?, result=?, updated=? WHERE id=?", (nb, str(result)[:2000], now(), jid))
        else:
            c.execute("UPDATE jobs SET status=?, result=?, updated=? WHERE id=?", ('done' if ok else 'failed', str(result)[:2000], now(), jid))


def online(host='8.8.8.8', port=53, timeout=3):
    import socket
    try:
        socket.create_connection((host, port), timeout=timeout).close(); return True
    except OSError:
        return False


def status_summary():
    with db() as c:
        out = {}
        for t, col in (('videos', 'status'), ('jobs', 'status'), ('posts', 'status'), ('comments', 'status')):
            out[t] = {r[0]: r[1] for r in c.execute(f"SELECT {col}, COUNT(*) FROM {t} GROUP BY {col}")}
        out['trends_24h'] = c.execute("SELECT COUNT(*) FROM trends WHERE ts > datetime('now','-1 day','localtime')").fetchone()[0]
    out['stopped'] = stopped(); out['online'] = online()
    return out


if __name__ == '__main__':
    init(); print(json.dumps(status_summary(), indent=2, ensure_ascii=False))
