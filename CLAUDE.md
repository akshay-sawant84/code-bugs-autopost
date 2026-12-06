# code_bugs: Instagram autopost

This repo writes, renders and publishes **@code_bugs** Instagram posts: a learn-to-code account that
works like a **cheat-sheet course**, 21 posts a week (3 a day). The course is **one sequence**, read
like a book, beginner → intermediate → advanced → expert within every track:
HTML → CSS → JavaScript → TypeScript → React → Next.js → Git → Node.js → Databases → PostgreSQL →
Python → FastAPI → DevOps → System Design (421 posts).

| Slot | What |
|---|---|
| 08:30 daily, 13:00 Mon–Fri, 19:30 Mon/Wed/Thu/Sat/Sun | **the next item of the course** (lesson, concept or cheat sheet) |
| Tue 19:30 / Fri 19:30 | **trends**: "This week in tech" / "Trending for developers" (written on the day) |
| Sat 13:00 / Sun 13:00 | **AI tools tip** / **Claude tip** |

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
  "kind": "lesson",                //   lesson | concept | cheatsheet | ai_tip | claude_tip | trend
  "level": "beginner",             //   beginner | intermediate | advanced | expert (learning posts)
  "series_label": "HTML 1/6",      //   series_label, track, accent, next_up
  "track": "HTML", "accent": "#ff7a45", "next_up": "Tonight · Your first Python program",

  "title": "Your first *HTML* page",   // ≤ 56 chars; wrap ONE key word/phrase in *asterisks* (gradient)
  "subtitle": "One sentence on why this matters.",   // ≤ 120 chars
  "points": ["`<head>` holds info about the page", "..."],   // 2–4 items, ≤ 95 chars each
  "items": [ { "tag": "Debounce", "headline": "...", "why": "..." } ],   // optional cards (required for trends)
  "table": [ ["`<header>`", "Intro of a page or section"], ["...", "..."] ],  // cheat-sheet rows (required for cheatsheet)
  "code": { "lang": "html", "file": "index.html", "snippet": "..." },   // ≤ 13 lines, ≤ 46 chars/line; required for lessons & most concepts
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
A post fits about: title + subtitle + 3 points + 10 code lines + tip, OR title + subtitle + 3 items + tip,
OR title + subtitle + a 6–8 row table + tip (cheat sheets: left cell ≤ 34 chars, right cell ≤ 70).
Tip labels: `Pro tip`, `Common mistake`, `Try it now`, `Interview tip`, `Did you know`, `Good to know`, `For you`.

## Content style guide

**Audience:** beginners to early-intermediate developers, many of them students and freshers in India,
reading on a phone. Plain, friendly English. No filler ("In today's fast-paced world").

**One idea per post.** The image teaches one thing with one example. The caption can add a little more.

**Levels** (shown on every post; match the depth to it):
- **beginner**: assume nothing. Plain words, one idea, the most common usage only.
- **intermediate**: real-world usage, the gotcha people hit, how it connects to what came before.
- **advanced**: trade-offs, performance, edge cases, how it works under the hood.
- **expert**: internals, architecture, the decisions senior engineers make, and when *not* to use it.

**Lessons** (how to use something): concrete, practical, a tiny working example.

**Cheat sheets** (`kind: cheatsheet`): a reference people save. A `table` of 6–8 rows,
`[syntax, what it does]`, ordered from most to least used. Left cell is code in backticks; right cell
is a short plain-English meaning. Cover the subtopics; no code block; a tip with the #1 gotcha.
Accuracy matters even more here: every row must be correct for current versions.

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
👉 Follow @code_bugs: <when>, <next topic>      (from the slot's next_up, e.g. "tonight, Closures")
```
Keep that 👉 line exactly in this shape, as the last line: the reschedule script rewrites it if
the order changes. Don't mention other posts' days or times anywhere else in the caption.
Never write `#` in a caption: Instagram turns `#anything` into a hashtag. Write "AI Tip 3", "Python 4/23".

**Hashtags:** exactly 5, specific: 2 topic tags (#javascript #webdevelopment), 1–2 learner tags
(#learntocode #codingforbeginners #100daysofcode), 1 niche tag. No #explore, #viral, #reels.

**Alt text:** what the image shows: label, title, the points or cards, what the code does, the tip.

## Code snippets (non-negotiable)

- **Every lesson and every concept includes a code snippet**, except topics marked `code: optional`
  in the syllabus (architecture topics like system design or DNS, which use cards or a table instead).
  The validator rejects a post that's missing required code.
- **Cheat sheets** carry their code in the table's left column (real syntax, in backticks).
- Code must be **complete and runnable as shown** (or a clearly self-contained fragment for HTML/CSS/JSX),
  realistic, 6–12 lines, with meaningful names. Show results as comments: `// → [2, 4, 6]`, `# → 'RAVI'`.
- For "common mistake" topics, show the wrong line and the fix in the same snippet with comments:
  `// ❌ mutates the original` / `// ✅ returns a new array`.
- Use the track's language unless the topic is about another one (SQL in Python topics is fine).
- The validator **syntax-checks** Python, JavaScript (as an ES module), HTML, JSON and Bash snippets
  automatically. Pseudo-code or deliberately broken examples must set `"illustrative": true` in `code`
  (use this rarely, and say in a comment that it's broken on purpose).

## Accuracy rules (non-negotiable)

- **Run every code example** before saving the post:
  - JavaScript: `node` with a temp file in /tmp (DOM code: mock `document`, or at least `node --check`).
    For "predict the output" posts, run it and paste the real output.
  - Python / FastAPI: run with `python3` (FastAPI may not be installed: `python3 -m py_compile`).
  - SQL: run generic SQL with Python's built-in `sqlite3`. For Postgres-only syntax, check the
    PostgreSQL docs (WebFetch postgresql.org/docs/current).
  - HTML/CSS: check tags are closed and properties/attributes exist.
  - TypeScript / React / Next.js: there's no browser here. Keep snippets small and self-contained,
    check plain TypeScript logic by running the same code as JavaScript in `node`, and check every
    React/Next.js API you use against react.dev and nextjs.org/docs (WebFetch). Teach current practice:
    function components and hooks (no class components), the Next.js App Router (no `pages/`),
    Server Components by default, `"use client"` only where needed. Use `"lang": "tsx"` for components.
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
