# Autonomous Content Studio: a multi-agent AI system that runs a YouTube channel

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-shared%20memory-003B57?logo=sqlite&logoColor=white)
![Claude](https://img.shields.io/badge/LLM-Claude%20agents-D97757)
![Telegram](https://img.shields.io/badge/Telegram-human%20approval-26A5E4?logo=telegram&logoColor=white)
![YouTube API](https://img.shields.io/badge/YouTube-Data%20%2B%20Analytics%20API-FF0000?logo=youtube&logoColor=white)

A team of AI agents (a **Boss** and 7 specialists) that researches trends, writes scripts, renders 3D videos in Blender,
reviews them, schedules uploads, answers comments and **learns from analytics**. A human stays in charge:
**nothing is published without an approval tap on Telegram.**

It runs the YouTube Shorts channel *Byte Tales* every day on one gaming laptop.

---

## Why it's interesting
- **Multi-agent orchestration with a shared memory.** Every agent reads and writes one SQLite database through one CLI (`hq.py`). There is no hidden state, so any decision can be audited.
- **A learning loop, not just a pipeline.** Each video is tagged with features (format, hook type, first frame, length…). After 24 h and 72 h the analyst scores it, and a **Thompson-sampling bandit** gives the winning formats more slots, keeping about 15% for exploration.
- **Human in the loop by design.** Publishing, money, negative comments and policy risks always go to a person (Telegram buttons + email).
- **Offline-safe.** A local daemon keeps rendering and queues uploads and messages while the internet is down, then flushes them.
- **Safety rails.** A kill switch (`/stop` or a `STOP` file), `/pause 2d`, daily budget caps on LLM runs, renders and paid credits, and secrets kept out of code.

## Architecture
```
                    OWNER  (Telegram + email: approvals, escalations, daily report, /commands)
                      ▲  escalate: publish approval, negative comments, money, policy risk, failures
                      │
                   THE BOSS  (LLM agent, every 2 h): reads the whole state, decides, assigns, stops, escalates
  ┌──────────┬───────────┼────────────┬─────────────┬─────────────┬──────────────┐
RESEARCH   WRITERS     STUDIO        QA / CRITIC   PUBLISHER     COMMUNITY      ANALYST + R&D
trend radar scripts,   Blender       tech metrics  YouTube API   comment        analytics → format
(free APIs) titles,    render queue  + visual      scheduled     replies        scores, nightly
scored      hashtags                 review        slots                        experiments
```

| Layer | Tech | Role |
|---|---|---|
| `daemon.py` | Python, Windows Task Scheduler, restarts itself | render / compose / upload queues with retry, Telegram polling, health watchdog (GPU temp, disk, crashes) |
| Agents | Claude scheduled tasks + markdown playbooks in `crew/` | judgement and creative work: boss, research, production, critic, publisher, community, analyst, R&D |
| Shared memory | SQLite (`state/hq.db`) + `knowledge/` | trends, ideas, videos, posts, metrics, decisions, lessons, format scores |
| Trend radar | `hq/radar.py` | Google Trends RSS, Google News, Wikipedia pageviews, X trends, YouTube search; scored by momentum, cross-source agreement and relevance |
| Integrations | `hq/telegram.py`, `hq/youtube.py` | Telegram Bot API (owner-only pairing), YouTube Data + Analytics API (OAuth loopback flow) |
| Studio | [blender-procedural-studio](https://github.com/marwan888-zxc/blender-procedural-studio) | procedural 3D shots, rendered headless |

Full design notes: [ARCHITECTURE.md](ARCHITECTURE.md). Agent rules: [crew/CONSTITUTION.md](crew/CONSTITUTION.md).

## What the data taught it (real results)
- The first-second **"stayed to watch" %** predicts views: 64% → 21.5K views, 50% → 3.3K, 26–33% → about 1.2K.
- The bandit found one format winning 4 of 6 times and stopped spending slots on two formats that kept losing.
- Lessons are written to `knowledge/lessons.md`, and every writer and the studio must read it before working.

## Run it
```powershell
pip install requests
copy config\settings.example.json config\settings.json      # edit paths, slots, limits
copy secrets\.env.example secrets\.env                       # add your Telegram bot token
python hq.py status
powershell -File install.ps1                                 # start the daemon at logon
```
The agents are scheduled LLM tasks that each point at their playbook in `crew/` and use `python hq.py ...` as their only tool.

## Project layout
```
hq.py              CLI: the single interface every agent uses
daemon.py          always-on local worker (queues, Telegram, watchdog)
hq/core.py         SQLite schema, jobs, kill switch, settings
hq/radar.py        free multi-source trend radar + scoring
hq/telegram.py     owner-only Telegram link with inline approval buttons
hq/youtube.py      OAuth, upload, comments, analytics
crew/*.md          agent playbooks (boss, research, production, critic, publisher, community, analyst, rnd)
knowledge/*.md     channel knowledge + lessons the agents keep current
```

## Author
**Marwan Walid Ghanem**, Communications & Computer Engineering. I build AI agents and automation.

Built by directing an AI coding agent (Claude Code): I designed the system, its agents and safety rails, and reviewed and tested every part.
