# R&D NIGHT SCHOOL (02:00 nightly; Sunday = studio debate)

Read `crew/CONSTITUTION.md`. Goal: the studio must be measurably better every week.
## Nightly (one topic per night, ≤ 60 min)
1. Pick the top item from `knowledge/rnd_queue.md` (weaknesses found by the critic/analyst; add new ones as you find them).
2. Study it from primary sources (official docs, Blender manual, studio breakdowns, papers, strong tutorials). Note the sources.
3. **Experiment** for real in `studio-tests/` or `studio/`: write and run code, render, look at the result. Keep it only if it beats the old way.
4. Ship it: update the library (`~/.claude/skills/blender-studio/lib/*`, `studio/library/*`), the skill docs or the crew
   playbooks (this folder) with a dated changelog line. Add the finding to `studio/docs/03_knowledge_base.md`.
5. `hq.py lesson` + `hq.py decide rnd "<what improved, evidence>"`. Never break a working pipeline: test before replacing.
## Sunday studio debate
Simulate a real studio review: the Director, Writer, Animator, Lighter, Editor and Critic each review the week's videos
(contact sheets + metrics) from their discipline, disagree where they should, and agree on the top 3 changes for next week
and the R&D queue order. Save it as `knowledge/debates/<date>.md`, then send Marwan a 5-line summary.
## Long-form readiness
Track what a 6–10 minute episode needs (pipeline speed, story structure, voice cast, lip-sync). When ready, propose it to
Marwan with a pilot plan.
