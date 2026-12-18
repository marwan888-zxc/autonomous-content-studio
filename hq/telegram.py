"""Telegram link to Marwan (Bot API over HTTPS, free).  Needs TELEGRAM_BOT_TOKEN in secrets/.env (Marwan writes it).
Security: the bot obeys ONE chat only. Pairing: run `python -m hq.telegram pair` -> it prints a 6-digit code; Marwan sends
/pair <code> to the bot from his phone; that chat id is locked in. Everyone else is ignored.

Commands Marwan can send: /status /report /stop /resume /pause <hours> /approve <video_id> /reject <video_id> <why>
/ideas  /help, and any free text = a note to the Boss (stored, read on the next Boss run)."""
import os, json, random, time, requests
from . import core

API = 'https://api.telegram.org/bot{token}/{method}'


def _token():
    return core.secret('TELEGRAM_BOT_TOKEN')


def owner():
    return core.kv_get('telegram_owner_chat')


def call(method, files=None, timeout=60, **params):
    t = _token()
    if not t:
        raise RuntimeError('TELEGRAM_BOT_TOKEN missing in secrets/.env')
    r = requests.post(API.format(token=t, method=method), data=params, files=files, timeout=timeout)
    j = r.json()
    if not j.get('ok'):
        raise RuntimeError(f"telegram {method}: {j.get('description')}")
    return j['result']


def send(text, buttons=None, chat=None):
    """queue-safe send: if offline/no owner, store in messages table for the daemon to flush later."""
    chat = chat or owner()
    with core.db() as c:
        mid = c.execute("INSERT INTO messages(ts, channel, direction, text, ref, status) VALUES(?,?,?,?,?,?)",
                        (core.now(), 'telegram', 'out', text, json.dumps(buttons or []), 'pending')).lastrowid
    if chat and core.online():
        try:
            flush_one(mid); return True
        except Exception as ex:
            core.log('telegram', f'send failed, queued: {ex}')
    return False


def flush_one(mid):
    with core.db() as c:
        m = c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    btn = json.loads(m['ref'] or '[]'); chat = owner()
    params = dict(chat_id=chat, text=m['text'][:4000], parse_mode='HTML', disable_web_page_preview='true')
    if btn:
        params['reply_markup'] = json.dumps({'inline_keyboard': [[{'text': t, 'callback_data': d} for t, d in row] for row in btn]})
    res = call('sendMessage', **params)
    with core.db() as c:
        c.execute("UPDATE messages SET status='sent', external_id=? WHERE id=?", (str(res['message_id']), mid))


def flush():
    if not owner() or not core.online():
        return 0
    with core.db() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM messages WHERE channel='telegram' AND direction='out' AND status='pending' ORDER BY id")]
    n = 0
    for i in ids:
        try:
            flush_one(i); n += 1
        except Exception as ex:
            core.log('telegram', f'flush {i} failed: {ex}'); break
    return n


def send_video(path, caption, video_id):
    """approval card: the video + ✅ / ❌ / ✏️ buttons. Bot uploads are limited to 50 MB -> send the phone copy."""
    chat = owner()
    kb = {'inline_keyboard': [[{'text': '✅ انشر', 'callback_data': f'approve:{video_id}'},
                               {'text': '❌ ارفض', 'callback_data': f'reject:{video_id}'},
                               {'text': '✏️ تعديل', 'callback_data': f'edit:{video_id}'}]]}
    with open(path, 'rb') as f:
        return call('sendVideo', files={'video': f}, timeout=300, chat_id=chat, caption=caption[:1000], parse_mode='HTML',
                    supports_streaming='true', reply_markup=json.dumps(kb))


def poll(handler):
    """long-poll updates; only the owner's chat is accepted. handler(kind, data, text) -> reply text or None."""
    off = core.kv_get('telegram_offset', 0)
    ups = call('getUpdates', offset=off, timeout=25, allowed_updates=json.dumps(['message', 'callback_query']), **{}) if _token() else []
    for u in ups:
        core.kv_set('telegram_offset', u['update_id'] + 1)
        if 'callback_query' in u:
            cq = u['callback_query']; chat = cq['message']['chat']['id']
            if chat != owner():
                continue
            kind, _, data = cq['data'].partition(':')
            reply = handler(kind, data, None)
            try:
                call('answerCallbackQuery', callback_query_id=cq['id'], text=(reply or 'تم')[:190])
            except Exception:
                pass
            if reply:
                send(reply)
        elif 'message' in u:
            msg = u['message']; chat = msg['chat']['id']; text = (msg.get('text') or '').strip()
            if text.startswith('/pair'):
                code = core.kv_get('telegram_pair_code')
                if code and text.split()[-1] == str(code) and not owner():
                    core.kv_set('telegram_owner_chat', chat); core.kv_set('telegram_pair_code', None)
                    call('sendMessage', chat_id=chat, text='✅ تم الربط. أنا HQ بتاع Byte Tales، وهبعتلك هنا الفيديوهات للموافقة والتقارير. اكتب /help')
                    core.log('telegram', f'paired with chat {chat}', 'security')
                continue
            if chat != owner():
                continue                                   # ignore strangers silently
            if text.startswith('/'):
                cmd, _, arg = text[1:].partition(' ')
                reply = handler(cmd.split('@')[0].lower(), arg.strip(), text)
            else:
                with core.db() as c:
                    c.execute("INSERT INTO messages(ts, channel, direction, text, status) VALUES(?,?,?,?,?)",
                              (core.now(), 'telegram', 'in', text, 'for_boss'))
                reply = '📝 وصلت للـ Boss، هيقراها في الاجتماع الجاي.'
            if reply:
                send(reply)
    return len(ups)


def pair():
    code = random.randint(100000, 999999); core.kv_set('telegram_pair_code', code)
    me = call('getMe')
    print(f'Bot: @{me["username"]}\nSend this to the bot from your phone:  /pair {code}')
    return code


if __name__ == '__main__':
    import sys
    core.init()
    if 'pair' in sys.argv:
        pair()
    elif 'test' in sys.argv:
        print(send('🧪 اختبار من HQ: الربط شغال.'))
