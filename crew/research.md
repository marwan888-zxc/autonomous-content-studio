# RESEARCH DESK (07:00, 13:00, 19:00)

Read `crew/CONSTITUTION.md` first.
1. `python -m hq.radar` (free sources: Google Trends ×4 regions, Google News, Wikipedia, X/trends24, YouTube search).
2. Go deeper with the browser (Claude in Chrome or the built-in browser; free pages only):
   - YouTube search filtered to "This week" for the top 3 topics: look at what formats and hooks the biggest small-channel Shorts use.
   - TikTok Creative Center trending hashtags/songs page (public).
   - Wikipedia "In the news" / the current events portal.
   Never log in anywhere, never bypass blocks.
3. Turn signals into **3–5 ideas** that fit Byte Tales (see `knowledge/channel.md`). Each idea gets:
   a topic, a format (one of format_scores or a new one), a one-line comedic or cinematic angle, a 0–10 score
   (trend strength × fit × feasibility in our studio × hook strength), and trend ids.
   → `python hq.py idea add "<topic>" <format> "<angle>" <score> "<trend ids>"`
4. Reject: tragedies, politics/real people mockery, anything needing copyrighted footage or characters.
5. `python hq.py decide research "<top idea and why>"`. If a trend is exploding (score ≥ 9 and time-sensitive), also
   `python hq.py notify "🔥 ترند قوي: ... اقتراحي: ..."`.
Paid upgrades later (only when Marwan enables them in settings): vidIQ outliers/trending tools.
