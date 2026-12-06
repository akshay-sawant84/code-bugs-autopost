---
description: Write, test and render the upcoming lessons, concepts and tips
argument-hint: "[days, default 10] [limit, default 6]"
---

Write the missing Instagram posts (lessons, concepts, cheat sheets, AI tips, Claude tips) for the coming days.
DAYS and LIMIT come from the arguments or the message that started you: "$ARGUMENTS".
Defaults: DAYS = 10, LIMIT = 6. Read `CLAUDE.md` first: format, style guide, accuracy rules.
Trend posts are NOT written here (they're written on the day by `/write-trend-post`).

## Steps

1. Find what's missing:
   `python3 scripts/plan.py next --days <DAYS> --missing --kinds weekly --limit <LIMIT>`
   It prints the slots still needing a post (slot_id, kind, series_label, track, title, subtopics,
   next_up). If it prints `[]`, say "Nothing to write" and stop.

2. Read the 4 most recent files in `content/posts/` so the series flows (don't repeat examples,
   hooks or tips; build on what was taught).

3. For each slot, write `content/posts/<slot_id>.json`:
   - `lesson`: teach the slot's `title`, covering its `subtopics` where they fit.
   - `concept`: explain the idea: the problem it solves, an analogy, the smallest proof in code.
   - `cheatsheet`: a `table` of 6–8 `[syntax, meaning]` rows covering the subtopics, most-used first.
   - Match the depth to the slot's `level` (beginner → expert), as described in CLAUDE.md.
   - `ai_tip` / `claude_tip`: the `title` is the topic. Verify it against current docs first.
     A prompt example (`"lang": "text"`, `"file": "prompt.txt"`) or a short command works well.
   - Copy `slot_id` into `"slot"`, plus `kind`, `level`, `series_label`, `track`, `accent`, `next_up`.
   The post title can be catchier than the syllabus title.

4. Test every code example (CLAUDE.md → "Accuracy rules"). Fix the post if anything fails.

5. Run `python3 scripts/validate.py --upcoming --fix` and fix every problem it reports.

6. Run `python3 scripts/render.py --upcoming`. If a post doesn't fit, shorten it (fewer code lines,
   shorter points or tip) and render again.

7. Look at each new image (Read `content/images/<slot_id>.jpg`): nothing cut off, code readable,
   one highlighted word in the title, no typos. Fix and re-render if needed.

8. Finish with a short table: slot · label · title · what you verified (e.g. "ran in node 22").

Don't commit, push or open a PR (the workflow does that). Don't touch `content/published.json`,
the scripts, the template or the workflows.
