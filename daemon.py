"""BYTE TALES HQ daemon: always-on local worker (starts at logon, single instance, survives offline periods).
- Telegram: Marwan's commands + approval buttons (only his paired chat)
- job queue: render / compose / radar / backup / health / notify (brain enqueues, daemon executes)
- offline-safe: jobs that need the net wait and retry; renders keep going; messages queue and flush later
- keeps Windows awake while a job runs; nightly DB backup; health watchdog (GPU temp, disk)
    pythonw daemon.py         (installed as a logon task by install.ps1)
"""
import os, sys, time, json, shutil, subprocess, traceback, datetime, ctypes, socket
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hq import core, telegram as TG

NET_JOBS = {'radar', 'notify_approval', 'upload_youtube', 'youtube_sync'}
LOCAL_JOBS = {'render', 'compose', 'backup', 'health', 'shell'}
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def keep_awake(on):
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
    except Exception:
        pass


def single_instance():
    s = socket.socket(); s.bind(('127.0.0.1', 47811)); s.listen(1); return s      # raises if another daemon runs


# ------------------------------------------------------------------ Telegram commands from Marwan
def fmt_status():
    s = core.status_summary()
    v = s['videos']; j = s['jobs']
    return (f"<b>HQ status</b>\n{'⛔ ' + s['stopped'] if s['stopped'] else '🟢 running'} | {'🌐 online' if s['online'] else '📴 offline'}\n"
            f"🎬 videos: {v or '-'}\n⚙️ jobs: {j or '-'}\n📈 trends 24h: {s['trends_24h']}\n💬 comments: {s['comments'] or '-'}")


def handle(cmd, arg, raw):
    if cmd in ('start', 'help'):
        return ('أوامر HQ:\n/status الحالة\n/report آخر تقرير\n/ideas أقوى الأفكار\n/stop وقف كل حاجة\n/resume كمل\n'
                '/pause 48 إجازة (ساعات)\n/approve ID\n/reject ID السبب\nأو اكتب أي حاجة للـ Boss.')
    if cmd == 'status':
        return fmt_status()
    if cmd == 'stop':
        open(core.P('state', 'STOP'), 'w').write(core.now()); core.log('marwan', 'STOP', 'command'); return '⛔ وقفت كل الشغل. /resume للرجوع.'
    if cmd == 'resume':
        if os.path.exists(core.P('state', 'STOP')):
            os.remove(core.P('state', 'STOP'))
        core.kv_set('paused_until', None); core.log('marwan', 'RESUME', 'command'); return '🟢 رجعنا للشغل.'
    if cmd == 'pause':
        h = float(arg or 24); until = (datetime.datetime.now() + datetime.timedelta(hours=h)).isoformat(timespec='seconds')
        core.kv_set('paused_until', until); core.log('marwan', f'PAUSE until {until}', 'command'); return f'⏸ إجازة لحد {until}'
    if cmd == 'report':
        return core.kv_get('last_report', 'لسه مفيش تقرير.')
    if cmd == 'ideas':
        with core.db() as c:
            rows = c.execute("SELECT id, topic, format, score FROM ideas WHERE status IN ('new','approved') ORDER BY score DESC LIMIT 8").fetchall()
        return '\n'.join(f"#{r['id']} [{r['format']}] {r['topic']} ({r['score']:.1f})" for r in rows) or 'مفيش أفكار لسه.'
    if cmd in ('approve', 'reject', 'edit'):
        vid, _, why = (arg or '').partition(' ')
        if not vid.isdigit():
            return 'اكتب رقم الفيديو.'
        new = {'approve': 'approved', 'reject': 'rejected', 'edit': 'revise'}[cmd]
        with core.db() as c:
            r = c.execute("SELECT status, title FROM videos WHERE id=?", (int(vid),)).fetchone()
            if not r:
                return f'مفيش فيديو رقم {vid}.'
            if r['status'] != 'awaiting_approval' and cmd == 'approve':
                return f"الفيديو #{vid} حالته {r['status']}، مش مستني موافقة."
            c.execute("UPDATE videos SET status=?, notes=COALESCE(notes,'')||?, updated=? WHERE id=?", (new, f'\n[{cmd}] {why}', core.now(), int(vid)))
        core.log('marwan', f'{cmd} video {vid} {why}', 'approval')
        if cmd == 'approve':
            core.enqueue('publish', {'video_id': int(vid)})
            return f"✅ اتوافق على #{vid} «{r['title']}». هيتجدول على أقرب ميعاد نشر."
        if cmd == 'edit':
            core.kv_set('awaiting_edit_note', int(vid)); return f'✏️ اكتبلي التعديل المطلوب على #{vid} في رسالة.'
        return f'❌ اترفض #{vid}. الـ Boss هيتعلم من السبب.'
    return 'أمر مش معروف. /help'


# ------------------------------------------------------------------ jobs
def run_job(j):
    p = json.loads(j['payload'] or '{}'); k = j['kind']; S = core.settings()['studio']
    if k == 'radar':
        from hq import radar
        items, errs = radar.run(p.get('quick', False)); return True, f'{len(items)} items, {len(errs)} errors'
    if k == 'backup':
        dst = core.P('backups', f'hq_{datetime.date.today()}.db')
        if os.path.exists(dst):
            os.remove(dst)
        with core.db() as c:
            c.execute(f"VACUUM INTO '{dst}'")
        old = sorted(os.listdir(core.P('backups')))[:-14]
        for f in old:
            os.remove(core.P('backups', f))
        return True, dst
    if k == 'health':
        r = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,memory.used,utilization.gpu', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True)
        t, mem, util = [x.strip() for x in r.stdout.split(',')] if r.returncode == 0 else ('?', '?', '?')
        free = shutil.disk_usage('C:\\').free / 1e9
        core.kv_set('health', {'ts': core.now(), 'gpu_temp': t, 'vram_mb': mem, 'gpu_util': util, 'disk_free_gb': round(free, 1)})
        if free < 15:
            TG.send(f'⚠️ مساحة الهارد قليلة: {free:.0f} GB')
        if t != '?' and float(t) > 88:
            TG.send(f'🔥 كارت الشاشة سخن: {t}°C. هوقف الريندر شوية.'); return False, 'gpu hot'
        return True, 'ok'
    if k in ('render', 'compose', 'shell'):
        # payload: {"cmd": [...], "cwd": "...", "log": "..."}  (written by the brain; whitelisted executables only)
        exe = os.path.basename(p['cmd'][0]).lower()
        if exe not in ('python', 'python.exe', 'blender.exe', 'ffmpeg.exe', 'powershell'):
            return False, f'blocked executable {exe}'
        keep_awake(True)
        with open(p.get('log') or core.P('logs', f'job_{j["id"]}.log'), 'w', encoding='utf-8', errors='replace') as f:
            r = subprocess.run(p['cmd'], cwd=p.get('cwd'), stdout=f, stderr=subprocess.STDOUT)
        keep_awake(False)
        if r.returncode == 0 and p.get('then'):
            core.enqueue(p['then']['kind'], p['then'].get('payload'))
        return r.returncode == 0, f'rc={r.returncode}'
    if k == 'notify_approval':
        with core.db() as c:
            v = dict(c.execute("SELECT * FROM videos WHERE id=?", (p['video_id'],)).fetchone())
            posts = [dict(r) for r in c.execute("SELECT * FROM posts WHERE video_id=?", (p['video_id'],))]
        cap = f"🎬 <b>#{v['id']} {v['title']}</b>\n" + '\n'.join(f"• {x['platform']}: {x['title'] or ''} {x['hashtags'] or ''}"[:200] for x in posts)
        cap += f"\n\nQA: {json.loads(v['qa'] or '{}').get('summary', '-')}"
        TG.send_video(p.get('phone_copy') or v['video_path'], cap, v['id'])
        with core.db() as c:
            c.execute("UPDATE videos SET status='awaiting_approval', updated=? WHERE id=?", (core.now(), v['id']))
        return True, 'sent'
    if k == 'upload_youtube':
        from hq import youtube
        return youtube.upload_job(p)
    return False, f'unknown job kind {k}'


def main():
    lock = single_instance()
    core.init(); core.log('daemon', 'started')
    last = {'health': 0, 'backup': core.kv_get('last_backup_day'), 'flush': 0}
    while True:
        try:
            if TG._token():
                try:
                    TG.poll(handle) if core.online() else None
                except Exception as ex:
                    core.log('daemon', f'telegram poll: {ex}'); time.sleep(5)
            if core.stopped():
                time.sleep(5); continue
            if time.time() - last['flush'] > 60:
                TG.flush(); last['flush'] = time.time()
            if time.time() - last['health'] > 600:
                core.enqueue('health'); last['health'] = time.time()
            today = str(datetime.date.today())
            if last['backup'] != today and datetime.datetime.now().hour >= 3:
                core.enqueue('backup'); last['backup'] = today; core.kv_set('last_backup_day', today)
            kinds = list(LOCAL_JOBS | (NET_JOBS if core.online() else set()))
            j = core.next_job(kinds)
            if j:
                core.log('daemon', f"job #{j['id']} {j['kind']} start")
                try:
                    ok, res = run_job(j)
                except Exception as ex:
                    ok, res = False, traceback.format_exc()[-1500:]
                net = j['kind'] in NET_JOBS
                core.finish_job(j['id'], ok, res, retry_in_min=(10 if (not ok and j['attempts'] < 4) else None))
                core.log('daemon', f"job #{j['id']} {j['kind']} {'ok' if ok else 'FAILED'}: {str(res)[:200]}")
                if not ok and j['attempts'] >= 4:
                    TG.send(f"⚠️ مهمة #{j['id']} ({j['kind']}) فشلت 4 مرات: {str(res)[:300]}")
            elif not TG._token():
                time.sleep(3)
        except Exception as ex:
            core.log('daemon', f'loop error: {ex}'); time.sleep(10)


if __name__ == '__main__':
    main()
