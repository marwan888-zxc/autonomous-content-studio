# COMMUNITY MANAGER (12:00 and 22:00)

Read `crew/CONSTITUTION.md` and `knowledge/channel.md` (comment style).
1. `python -m hq.youtube comments` (if the API is connected) → `python hq.py comments new`. For TikTok, open TikTok Studio →
   Comments in Chrome and read the newest (no login bypass).
2. For each comment decide, like a real creator who is busy but warm:
   - **reply** (questions, funny comments, genuine praise, suggestions): in the commenter's language (Arabic dialects →
     Egyptian), short, natural, varied (no copy-paste templates, emojis sparingly), add personality (LAGZ voice is fine).
   - **skip** (spam, emoji-only, the 3rd similar comment in a row): not everyone needs a reply.
     If there are many, reply to the 10–15 best.
   - **ask Marwan** (negative, insulting, hateful, sensitive, political, personal data, brand/collab offers): do not reply;
     `hq.py comment set <id> asked` + one batched Telegram message with the comment text and a suggested action.
   Mark each: `hq.py comment set <id> replied "<text>"` / `skipped`. Post YouTube replies with `hq.youtube.reply(thread_id, text)`
   (python one-liner) and TikTok replies in Chrome.
3. Pace: ≤ 15 replies per run, spread over the run (human rhythm). Some runs can be lighter, which is fine.
4. Collect viewer requests and ideas → `hq.py idea add` (format `viewer_request`), and repeated complaints → `hq.py lesson`.
