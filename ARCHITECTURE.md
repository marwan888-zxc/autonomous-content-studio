# BYTE TALES AUTOPILOT: an autonomous content studio

Owner: **Marwan** (final authority). Below him: **the Boss** (AI director). Below the Boss: the crew.

```
                         MARWAN  (Telegram + Gmail: approvals, escalations, daily report, /commands)
                            ▲  escalate: publish approval, negative comments, money, policy risk, failures
                            │
                         THE BOSS  (Claude, every 2 h): reads the whole state, decides, assigns, stops, escalates
     ┌──────────┬───────────┼────────────┬─────────────┬─────────────┬──────────────┐
  RESEARCH    WRITERS     STUDIO        QA / CRITIC   PUBLISHER     COMMUNITY      ANALYST + R&D
  trend radar  scripts,   (blender-     tech metrics  YouTube API   comments:      analytics → format
  (free APIs)  titles,    studio skill, + visual      + TikTok      reply / skip / scores (learning),
  scored       hashtags   studio.py,    review vs     Chrome,       ask Marwan     nightly study +
  topics       per        render queue) channel bar   scheduled                    experiments, weekly
               platform                                                            studio debate
```

## How it really runs (honest engineering)
| Layer | What | Needs |
|---|---|---|
| **Local daemon** `daemon.py` (Windows Task Scheduler at logon, restarts itself) | render queue, upload queue with retry, Telegram polling (approvals, /commands), health watchdog (GPU temp, disk, crashes), keeps the PC awake while working | the laptop on. **Works offline**: keeps rendering, queues uploads and messages until the net is back |
| **Brain**: Claude scheduled tasks (this app) | Boss, writers, critic, community, analyst, R&D: anything that needs judgement or creativity | app open, PC awake, **internet** (Claude itself is online). Uses Marwan's Claude plan (Medium intensity) |
| **Shared memory** `state/hq.db` (SQLite) + `knowledge/` | trends, ideas, videos, posts, metrics, decisions, lessons, format scores | local disk; backed up nightly |
| **Studio** | `studio/` (studio.py, libraries), `~/.claude/skills/blender-studio` | Blender 5.3, ffmpeg, Kokoro TTS |

**Not possible (limits stated up front):** thinking with no internet (the brain is a cloud model; offline, the daemon finishes queued work and the brain resumes when the net returns); running while the laptop is off or asleep. A small local model for offline triage is a later option (phase 3).

## Daily rhythm (Medium intensity, Cairo time)
| Time | Job |
|---|---|
| every 2 h | **Boss** standup: read state → decide → assign / stop / escalate |
| 07:00, 13:00, 19:00 | **Research**: trend radar (free sources) → scored topics |
| 09:00, 15:00 | **Production run**: pick a topic → script → build → render (daemon) → QA → send to Marwan |
| on approval | **Publisher**: YouTube `publishAt` slot + TikTok scheduler (14:00 / 20:00 slots from the growth plan) |
| 12:00, 22:00 | **Community**: comments (reply in commenter's language, Egyptian for Arabic; skip floods; negative → ask Marwan) |
| 23:00 | **Analyst**: pull metrics → update format scores → lessons |
| 02:00 | **R&D night school**: one skill per night (research + experiment + update libraries/skill), then a weekly studio debate on Sunday |
| 08:30 | **Daily report** to Telegram + Gmail |

## Learning loop (how it gets better every day)
1. Every video is tagged with features (format, topic, hook type, length, character, first-frame type, music).
2. The analyst records retention / stayed-to-watch / views at 24 h and 72 h.
3. `format_scores` (Thompson sampling): winners get more slots, losers fade out (always keeping ~15% exploration).
4. The critic compares each new video against the best previous ones and writes concrete lessons → `knowledge/lessons.md`; writers and the studio must read it before working.
5. The R&D queue comes from weaknesses found (e.g. "lip-sync weak" → study → test → merge into the library).

## Safety rails
- **Nothing is published without Marwan's approval** (Telegram ✅ or Gmail reply).
- Kill switch: `/stop` on Telegram or `state/STOP` file → every job halts. `/pause 2d` for a vacation.
- Budget guard: max Claude runs/day, max renders/day, vidIQ credits never spent without approval.
- Policy checker before sending: no copyrighted IP/logos/real-person depiction, AI-label settings, no misleading claims.
- Secrets only in `secrets/.env` (written by Marwan, git-ignored); never sent anywhere except the official API they belong to.

## Multi-channel (phase 3)
`channels/<name>/profile.yaml`: platforms, language, style bible, audience, slots. **Onboarding job:** study the channel's videos → write a style bible → create its own studio library and format list → run the same loop.
