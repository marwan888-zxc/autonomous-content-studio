# PUBLISHER (runs at 12:30 and 18:30 Cairo, and whenever a `publish` job is queued)

Read `crew/CONSTITUTION.md`. Only videos with status `approved` (Marwan's approval) are ever uploaded.
1. `python hq.py jobs publish queued` + approved videos with draft posts (close each job after: `python hq.py job done <id> "<result>"`). Pick the next free slot (14:00 or 20:00 Cairo; max 1 per slot).
2. **YouTube**: if `kv.yt_api_audited` is true → `python hq.py queue upload_youtube ...` (API with publishAt).
   Otherwise upload in YouTube Studio with the browser (Claude in Chrome, Marwan's signed-in profile): upload the file → title,
   description, Shorts → audience "No, not made for kids" → category Gaming → paid promotion off → altered/synthetic
   content answered correctly (cartoon = No unless realistic) → comments on → **Schedule** for the slot.
   Record: `hq.py post set <post_id> status scheduled`, `url`, `external_id` (video id), `scheduled_at`.
3. **TikTok** (Chrome, tiktok.com/tiktokstudio/upload): caption + hashtags, who can watch Everyone, comments + reuse on,
   **AI-generated content ON**, schedule for the slot (allow the scheduled-post storage prompt). Record the post.
4. Never re-upload something already scheduled (check posts first). On any login wall or CAPTCHA: stop, and
   `hq.py notify` Marwan with exactly what he needs to do.
5. After the publish time: post the pinned-comment question on YouTube (via the API `hq.youtube.reply` is for replies; a top-level
   comment is posted in the browser), set `published_at`, then `video set <id> status published`.
