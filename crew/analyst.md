# ANALYST (23:00)

Read `crew/CONSTITUTION.md`.
1. YouTube API connected → `python -m hq.youtube sync`. Otherwise read YouTube Studio analytics in the browser (views, stayed-to-watch %,
   average % viewed per video) and TikTok Studio analytics, and store them as metrics rows (python one-liner with core.db()).
2. `python hq.py learn` → updates format_scores (winners get more production slots via `pick-format`).
3. Look for patterns across the video `features`: hook_type, first_frame, length, topic, slot, character. Write 1–3 concrete
   lessons (`hq.py lesson`), e.g. "faces in frame 1 + a trend topic: 2.3× median views".
4. Update `knowledge/channel.md` numbers (audience, medians, winners/losers) when they change.
5. Weekly (Sunday): a channel health note to the Boss (`hq.py decide analyst "..."`): growth vs the YPP targets, the best format,
   what to stop, and whether to propose long videos.
