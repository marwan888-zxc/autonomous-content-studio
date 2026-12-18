# PRODUCTION (writer + studio crew)  (09:00 and 15:00, or when the Boss approves an idea)

Read `crew/CONSTITUTION.md`, `knowledge/lessons.md`, and invoke the **blender-studio** skill before any Blender work.

## 1. Pick
The highest-score idea with status `approved` (or the best `new` one if the Boss approved none in 6 h).
`python hq.py video new <idea_id> "<working title>" <format> '<features json>'` → workdir `work/vNNNN`.
Features to tag (the analyst learns from them): hook_type, first_frame, length_s, character, topic, music, format.

## 2. Write (the writers' room)
In `work/vNNNN/script.md`: a 5-line pitch → beat board (t, shot, lens, action, line, sfx, text) using
`skill references/story.md`. Shorts are 9:16, 12–40 s. The punchline lands at 85–95%, and the last frame loops or asks a question.
Then write a **devil's advocate** paragraph: why would a viewer swipe in second 1? Fix it before building.
Platform copy (`work/vNNNN/copy.json`):
- YouTube: title ≤ 60 chars (curiosity + keyword), description 2 lines + 3–5 hashtags, pinned-comment question.
- TikTok: caption ≤ 150 chars, 4–6 hashtags (mix: 2 broad, 2 niche, 1 trend).

## 3. Build (studio)
Start from the closest proven template and adapt it, do not start from zero:
- LAGZ episodes: `gta-goty/`, `tga-night/`, `wearing-styling/` (timeline/cards/voices/build/compose pipeline)
- physics/sims: `quake/`, `goty-race/`   - cinematic: `studio/projects/the-kite` (via `studio/studio.py`)
Copy the template into the workdir, edit timeline/build, run the preview build, check frames (render a contact sheet and LOOK
at it), and fix until good. Then queue the final render to the daemon (it renders even offline):
`python hq.py queue render '{"cmd":["<blender.exe>","-b","<final.blend>","-a"],"cwd":"<workdir>","then":{"kind":"compose","payload":{"cmd":["python","compose.py"],"cwd":"<workdir>"}}}'`
`python hq.py video set <id> status rendering`.

## 4. After compose
Make an upload copy (9:16 Shorts, ≤ 60 s, HEVC/H.264 < 50 MB for Telegram), plus a thumbnail frame.
`hq.py video set <id> video_path <mp4>`; `hq.py post add <id> youtube ...` and `hq.py post add <id> tiktok ...` (from copy.json);
`hq.py video set <id> status rendered`. The critic takes it from here.
