---
description: Research and write today's trend post (tech news / developer trends)
argument-hint: "[slot id, default: today's trend slot]"
---

Write today's trend post. SLOT comes from the arguments or the message that started you: "$ARGUMENTS".
If no slot is given, use `python3 scripts/plan.py next --days 1 --missing --kinds trend`.
Read `CLAUDE.md` first, especially "Trend posts".

## Steps

1. Get the slot details: `python3 scripts/plan.py show <SLOT>`. Note `focus` (news | dev) and the date.

2. Read the 2 most recent trend posts in `content/posts/` (files whose `"kind"` is `"trend"`)
   so you don't repeat their stories.

3. Research with WebSearch and WebFetch. Run several searches, for example:
   - news: "tech news this week", "AI news <month year>", "India IT sector news", "cybersecurity news this week",
     "<big company> announces" for whatever comes up
   - dev: "<language/framework> release <month year>" for Python, Node.js, PostgreSQL, FastAPI,
     JavaScript/TypeScript, React, Docker; "GitHub trending", "new developer tools this week",
     "Claude Code release notes", "VS Code release notes"
   Open the actual articles/release notes (WebFetch) to confirm the facts and get the publish date.
   Keep only stories from the last 7 days that meet the sourcing rule in CLAUDE.md.

4. Pick the 3 stories that matter most to a student or junior developer. Write
   `content/posts/<SLOT>.json` with `items`, a short `subtitle` (e.g. "3 things worth knowing from this week"),
   a `tip` labelled `For you`, `sources`, caption, hashtags and alt text. No `code` block.
   Title idea: "This week in *tech*" / "Trending for *devs*" (vary it a little).

5. Run `python3 scripts/validate.py --fix <SLOT>` and fix every problem.

6. Run `python3 scripts/render.py <SLOT>` and look at the image (Read `content/images/<SLOT>.jpg`).
   Shorten text if it doesn't fit.

7. Finish with: the 3 stories, each with its source and date.

If you can't find 3 solid, well-sourced stories, write the post with the ones you have only if there
are at least 3; otherwise don't create the file and say why (the slot is then skipped).
Don't commit, push or open a PR. Don't touch anything except `content/posts/<SLOT>.json` and its image.
