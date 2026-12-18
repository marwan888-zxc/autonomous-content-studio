"""HQ command line: the ONE interface every agent (Boss and crew) uses to read/write shared memory.
  python hq.py status | brief | trends [n] | inbox | report "<text>" | notify "<text>"
  python hq.py idea add "<topic>" <format> "<angle>" <score> [trend_ids]     | idea set <id> <status>
  python hq.py video new <idea_id> "<title>" <format> '<features json>'      -> prints video id + workdir
  python hq.py video set <id> <field> <value>       (status, video_path, thumb_path, qa, notes, features)
  python hq.py post add <video_id> <platform> "<title>" "<caption>" "<hashtags>" "<scheduled_at ISO>"
  python hq.py post set <id> <field> <value>        (status, url, external_id, published_at)
  python hq.py queue <kind> '<payload json>'       (render/compose/radar/notify_approval/...: executed by the daemon)
  python hq.py decide <actor> "<decision text>"     | lesson "<text>"
  python hq.py learn                                 (update format scores from metrics: Thompson sampling)
  python hq.py pick-format                           (sample the next format to make: exploit winners, keep exploring)
  python hq.py comments [status] | comment set <id> <status> ["reply text"]
"""
import sys, os, json, random, datetime, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hq import core

core.init()
A = sys.argv[1:]
J = lambda o: print(json.dumps(o, ensure_ascii=False, indent=1, default=str))
CH = 'byte-tales'


def rows(q, *a):
    with core.db() as c:
        return [dict(r) for r in c.execute(q, a)]


def cmd():
    if not A or A[0] in ('-h', 'help'):
        print(__doc__); return
    c0 = A[0]
    if c0 == 'status':
        J(core.status_summary()); return
    if c0 == 'brief':                                  # everything the Boss needs in one read
        J({'status': core.status_summary(), 'health': core.kv_get('health'),
           'inbox': rows("SELECT id, ts, text FROM messages WHERE direction='in' AND status='for_boss' ORDER BY id"),
           'videos_active': rows("SELECT id, title, format, status, updated FROM videos WHERE status NOT IN ('published','rejected','dropped') ORDER BY id DESC LIMIT 15"),
           'posts_upcoming': rows("SELECT id, video_id, platform, scheduled_at, status FROM posts WHERE status IN ('approved','scheduled','queued') ORDER BY scheduled_at"),
           'top_trends': rows("SELECT id, platform, title, score FROM trends WHERE ts > datetime('now','-12 hours','localtime') ORDER BY score DESC LIMIT 12"),
           'ideas': rows("SELECT id, topic, format, score, status FROM ideas WHERE status IN ('new','approved') ORDER BY score DESC LIMIT 10"),
           'format_scores': rows("SELECT format, alpha, beta, n FROM format_scores WHERE channel=?", CH),
           'recent_decisions': rows("SELECT ts, actor, kind, text FROM decisions ORDER BY id DESC LIMIT 12"),
           'failed_jobs': rows("SELECT id, kind, result FROM jobs WHERE status='failed' AND updated > datetime('now','-1 day','localtime')"),
           'comments_waiting': rows("SELECT COUNT(*) n FROM comments WHERE status IN ('new','asked')")[0]['n'],
           'today_count': rows("SELECT COUNT(*) n FROM videos WHERE ts > date('now','localtime')")[0]['n']}); return
    if c0 == 'trends':
        n = int(A[1]) if len(A) > 1 else 25
        for r in rows("SELECT id, score, platform, title, url FROM trends WHERE ts > datetime('now','-24 hours','localtime') ORDER BY score DESC LIMIT ?", n):
            print(f"#{r['id']:<5} {r['score']:5.2f} {r['platform']:9s} {r['title'][:100]}")
        return
    if c0 == 'inbox':
        J(rows("SELECT id, ts, text FROM messages WHERE direction='in' AND status='for_boss' ORDER BY id"))
        with core.db() as c:
            c.execute("UPDATE messages SET status='read' WHERE direction='in' AND status='for_boss'")
        return
    if c0 == 'notify':
        from hq import telegram as TG
        print('sent' if TG.send(A[1]) else 'queued (offline or not paired)'); return
    if c0 == 'report':
        core.kv_set('last_report', A[1]); from hq import telegram as TG; TG.send(A[1]); print('ok'); return
    if c0 == 'idea':
        if A[1] == 'add':
            with core.db() as c:
                i = c.execute("INSERT INTO ideas(ts, channel, topic, format, angle, score, trend_ids) VALUES(?,?,?,?,?,?,?)",
                              (core.now(), CH, A[2], A[3], A[4], float(A[5]), A[6] if len(A) > 6 else '')).lastrowid
            print(i)
        elif A[1] == 'set':
            with core.db() as c:
                c.execute("UPDATE ideas SET status=? WHERE id=?", (A[3], int(A[2])))
        return
    if c0 == 'video':
        if A[1] == 'new':
            with core.db() as c:
                i = c.execute("INSERT INTO videos(ts, channel, idea_id, title, format, features, status, updated) VALUES(?,?,?,?,?,?,?,?)",
                              (core.now(), CH, int(A[2]), A[3], A[4], A[5] if len(A) > 5 else '{}', 'scripting', core.now())).lastrowid
                wd = core.P('work', f'v{i:04d}'); os.makedirs(wd, exist_ok=True)
                c.execute("UPDATE videos SET workdir=? WHERE id=?", (wd, i))
                c.execute("UPDATE ideas SET status='in_production' WHERE id=?", (int(A[2]),))
            print(json.dumps({'video_id': i, 'workdir': wd})); return
        if A[1] == 'set':
            with core.db() as c:
                c.execute(f"UPDATE videos SET {A[3]}=?, updated=? WHERE id=?", (A[4], core.now(), int(A[2]))) if A[3] in (
                    'status', 'video_path', 'thumb_path', 'qa', 'notes', 'features', 'title') else print('bad field')
            return
        if A[1] == 'get':
            J(rows("SELECT * FROM videos WHERE id=?", int(A[2])) + rows("SELECT * FROM posts WHERE video_id=?", int(A[2]))); return
    if c0 == 'post':
        if A[1] == 'add':
            with core.db() as c:
                i = c.execute("INSERT INTO posts(video_id, platform, title, caption, hashtags, scheduled_at, status, updated) VALUES(?,?,?,?,?,?,?,?)",
                              (int(A[2]), A[3], A[4], A[5], A[6], A[7] if len(A) > 7 else None, 'draft', core.now())).lastrowid
            print(i); return
        if A[1] == 'set':
            with core.db() as c:
                if A[3] in ('status', 'url', 'external_id', 'published_at', 'scheduled_at', 'title', 'caption', 'hashtags'):
                    c.execute(f"UPDATE posts SET {A[3]}=?, updated=? WHERE id=?", (A[4], core.now(), int(A[2])))
            return
    if c0 == 'jobs':                                   # jobs [kind] [status]  e.g. jobs publish queued
        kind = A[1] if len(A) > 1 else None; st = A[2] if len(A) > 2 else 'queued'
        J(rows("SELECT id, kind, payload, status, attempts, result FROM jobs WHERE (? IS NULL OR kind=?) AND status=? ORDER BY id", kind, kind, st)); return
    if c0 == 'job':                                    # job done|failed <id> "<result>"   (agents close jobs the daemon doesn't run)
        core.finish_job(int(A[2]), A[1] == 'done', A[3] if len(A) > 3 else ''); return
    if c0 == 'queue':
        print(core.enqueue(A[1], json.loads(A[2]) if len(A) > 2 else {})); return
    if c0 == 'decide':
        core.log(A[1], A[2], 'decision'); return
    if c0 == 'lesson':
        with open(core.P('knowledge', 'lessons.md'), 'a', encoding='utf-8') as f:
            f.write(f'- [{datetime.date.today()}] {A[1]}\n')
        core.log('crew', 'lesson: ' + A[1], 'lesson'); return
    if c0 == 'learn':
        # success = stayed/avg-view% at >=48h beats the channel median (or views beat median when retention missing)
        m = rows("""SELECT v.format, p.id pid, MAX(m.hours_since) h, MAX(m.views) views, MAX(m.avg_view_pct) avp
                    FROM metrics m JOIN posts p ON p.id=m.post_id JOIN videos v ON v.id=p.video_id
                    WHERE p.platform='youtube' GROUP BY p.id HAVING h >= 48""")
        if not m:
            print('no mature metrics yet'); return
        # score = z(log views) + 0.5 * z(avg view %)  -> views matter most (the goal), retention second; win if above 0
        import math
        lv = [math.log10((x['views'] or 0) + 10) for x in m]; av = [x['avp'] for x in m if x['avp']]
        mv, sv = statistics.mean(lv), (statistics.pstdev(lv) or 1); ma, sa = (statistics.mean(av), statistics.pstdev(av) or 1) if av else (0, 1)
        sc = {}
        for x, l in zip(m, lv):
            s = (l - mv) / sv + (0.5 * ((x['avp'] - ma) / sa) if x['avp'] else 0)
            win = s > 0
            a, b = sc.get(x['format'], (1, 1)); sc[x['format']] = (a + win, b + (not win))
        with core.db() as c:
            for f, (a, b) in sc.items():
                c.execute("""INSERT INTO format_scores(channel, format, alpha, beta, n, updated) VALUES(?,?,?,?,?,?)
                             ON CONFLICT(channel, format) DO UPDATE SET alpha=excluded.alpha, beta=excluded.beta, n=excluded.n, updated=excluded.updated""",
                          (CH, f, a, b, a + b - 2, core.now()))
        J(sc); return
    if c0 == 'pick-format':
        fs = rows("SELECT format, alpha, beta FROM format_scores WHERE channel=?", CH)
        if not fs or random.random() < 0.15:
            print(json.dumps({'format': 'EXPLORE', 'why': 'exploration slot (15%) or no data: try a new or under-tested format'})); return
        best = max(fs, key=lambda r: random.betavariate(r['alpha'], r['beta']))
        print(json.dumps({'format': best['format'], 'why': 'Thompson sample'})); return
    if c0 == 'comments':
        st = A[1] if len(A) > 1 else 'new'
        J(rows("SELECT id, platform, author, text, sentiment, status FROM comments WHERE status=? ORDER BY id LIMIT 60", st)); return
    if c0 == 'comment' and A[1] == 'set':
        with core.db() as c:
            c.execute("UPDATE comments SET status=?, reply=COALESCE(?, reply), updated=? WHERE id=?",
                      (A[3], A[4] if len(A) > 4 else None, core.now(), int(A[2])))
        return
    print(__doc__)


if __name__ == '__main__':
    cmd()
