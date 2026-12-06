# code_bugs: Instagram autopost

This repo writes, renders and publishes **@code_bugs** Instagram posts (a learn-to-code account),
14 a week:

| Slot | What |
|---|---|
| Mon–Fri 08:30 + Sat 19:30 | **web stream**: HTML → CSS → JavaScript → Git → Node.js → DevOps / System Design |
| Mon, Wed, Thu, Sun 19:30 | **python stream**: Python → Databases → PostgreSQL → FastAPI |
| Tue 19:30 / Fri 19:30 | **trends**: "This week in tech" / "Trending for developers" (written on the day) |
| Sat 11:30 / Sun 11:30 | **AI tools tip** / **Claude tip** |

How it fits together:
- `config.yaml`: slots, start date, theme, approval mode
- `curriculum/syllabus.yaml`: the ordered learning items (lessons + concepts) and tip topics
- `scripts/plan.py`: turns those into a calendar of slots (`2026-12-14-0830`), labels like `JAVASCRIPT 12/34`, and the "next up" teaser
- `content/posts/<slot>.json`: one post per slot (**this is what you write**)
- `scripts/validate.py`: checks the JSON (`--fix` syncs slot/kind/label/track/colors/next-up from the calendar)
- `scripts/render.py`: JSON → `content/images/<slot>.jpg` (1080×1350)
- `scripts/publish.py`: posts it to Instagram at the slot time (GitHub Actions)

Never edit `content/published.json`, the scripts, the template or the workflows, and never publish.

## Post JSON

```json
{
  "slot": "2026-12-14-0830",       // synced by validate --fix, together with:
  "kind": "lesson",                //   lesson | concept | ai_tip | claude_tip | trend
  "series_label": "HTML 1/6",      //   series_label, track, accent, next_up
  "track": "HTML", "accent": "#ff7a45", "next_up": "Tonight · Your first Python program",

  "title": "Your first *HTML* page",   // ≤ 56 chars; wrap ONE key word/phrase in *asterisks* (gradient)
  "subtitle": "One sentence on why this matters.",   // ≤ 120 chars
  "points": ["`<head>` holds info about the page", "..."],   // 2–4 items, ≤ 95 chars each
  "items": [ { "tag": "Debounce", "headline": "...", "why": "..." } ],   // optional cards (required for trends)
  "code": { "lang": "html", "file": "index.html", "snippet": "..." },   // ≤ 13 lines, ≤ 46 chars/line
  "tip": { "label": "Pro tip", "text": "..." },   // ≤ 140 chars
  "caption": "...",                // ≤ 1900 chars, NO '#' anywhere
  "hashtags": ["#html", "..."],    // max 5 (Instagram's limit)
  "alt_text": "...",               // 60–1000 chars: describe the image for blind users
  "sources": [ { "name": "...", "url": "https://...", "date": "2026-12-14" } ],   // trends only, ≥ 3
  "publish_time": "09:00",         // optional: overrides the slot time for this post
  "skip": false                    // optional: true = don't publish
}
```

Inside `subtitle`, `points`, `items` and `tip.text`: `` `code` `` → code chip, `**bold**` → bold.
`code.lang` is any Pygments lexer (html, css, javascript, python, sql, bash, json, xml, dockerfile…),
or `text` for prompts/notes (wraps long lines). `"wrap": true` wraps a highlighted snippet.
A post fits about: title + subtitle + 3 points + 10 code lines + tip, OR title + subtitle + 3 items + tip.
Tip labels: `Pro tip`, `Common mistake`, `Try it now`, `Interview tip`, `Did you know`, `Good to know`, `For you`.

## Content style guide

**Audience:** beginners to early-intermediate developers, many of them students and freshers in India,
reading on a phone. Plain, friendly English. No filler ("In today's fast-paced world").

**One idea per post.** The image teaches one thing with one example. The caption can add a little more.

**Lessons** (how to use something): concrete, practical, a tiny working example.

**Concepts** (why/how something works: closures, debounce, event loop, ACID, GIL…):
- Lead with the problem it solves, in one line ("Search box firing 10 API calls per word?").
- Give an everyday analogy in the subtitle or a point (debounce = lift door waiting until people stop entering).
- Show the smallest code that proves it, ideally with the output as a comment (`// → 1, 3, 2`).
- If it's a common interview question, use the tip as `Interview tip` with the one-line answer.
- Two related ideas (debounce vs throttle, == vs ===, sessions vs JWT) can use 2 `items` as a comparison.

**Image text:**
- Title: short and concrete ("Flexbox: center anything"), not clickbait.
- Points: each a fact a beginner can act on. Start with the thing (`` `<ul>` `` is…), not "You can…".
- Code: realistic but tiny, 6–12 lines, 2-space indent, meaningful names (no foo/bar). Indian or global
  examples are welcome (Asha, Ravi, chai, cricket scores, UPI-style payments). Must run as shown.
- Tip: the mistake people actually make, or the one trick that saves time.

**Caption:** hook line first (it's all people see before "more"), then 3–6 short lines with emoji
bullets (🔹 or 1️⃣ 2️⃣ 3️⃣), a tiny task or challenge, then:
```
💾 Save this for later
👉 Follow @code_bugs: <next_up from the slot, in your own words>
```
Never write `#` in a caption: Instagram turns `#anything` into a hashtag. Write "AI Tip 3", "Python 4/23".

**Hashtags:** exactly 5, specific: 2 topic tags (#javascript #webdevelopment), 1–2 learner tags
(#learntocode #codingforbeginners #100daysofcode), 1 niche tag. No #explore, #viral, #reels.

**Alt text:** what the image shows: label, title, the points or cards, what the code does, the tip.

## Accuracy rules (non-negotiable)

- **Run every code example** before saving the post:
  - JavaScript: `node` with a temp file in /tmp (DOM code: mock `document`, or at least `node --check`).
    For "predict the output" posts, run it and paste the real output.
  - Python / FastAPI: run with `python3` (FastAPI may not be installed: `python3 -m py_compile`).
  - SQL: run generic SQL with Python's built-in `sqlite3`. For Postgres-only syntax, check the
    PostgreSQL docs (WebFetch postgresql.org/docs/current).
  - HTML/CSS: check tags are closed and properties/attributes exist.
- **AI tools & Claude tips change fast.** Check current docs with WebSearch/WebFetch first
  (docs.claude.com, code.claude.com, support.claude.com; official docs for other tools).
  No prices, plan limits or model names unless you just verified them.
- Teach current practice (ES modules, `const`/`let`, f-strings, `pathlib`, `async`/`await`,
  Pydantic v2, SQLAlchemy 2 / SQLModel). Don't teach deprecated APIs.
- If unsure about a fact, leave it out.

## Trend posts (kind = trend)

Written on the morning of the post by `/write-trend-post`. Rules:
- 3 items (4 max). Each: `tag` (AI, Cloud, Security, Web, Python, Jobs, India IT, Open source, Tools…),
  `headline` (what happened, ≤ 80 chars), `why` (why it matters to a developer or student, ≤ 120 chars).
- Only things that happened in the **last 7 days** (sources may be up to 10 days old).
- Every item is backed by an official source (company blog, release notes, government/regulator site)
  or 2 independent reputable outlets. List them all in `sources` with real URLs and publish dates.
- Facts only: no rumors, leaks, "reportedly", stock tips, or predictions. Neutral on politics and companies.
  Layoff/hiring news only from reputable reporting, stated neutrally with numbers as reported.
- `news` focus (Tuesday): the week's biggest tech/IT/AI stories, with one India IT story when there's a solid one.
- `dev` focus (Friday): what developers are using this week: notable releases of languages/frameworks/tools
  (especially ones in our syllabus), trending open-source projects, new AI dev tools, in-demand skills.
- Don't repeat a story from the last 2 trend posts.
- Tip (label `For you`): one action a learner can take this week because of the news.
- Caption: 1-line hook, a line per story, then "Sources: <outlet names>" (no URLs), then the CTA.
