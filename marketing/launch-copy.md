# Paste-ready copy

All of it follows `brand/BRAND.md` and the caption rules in `CLAUDE.md`. Edit the names and links
before posting. Instagram captions keep the emoji bullets the account already uses; everything for
LinkedIn, Hacker News and Reddit is plain text.

## Instagram profile

**Name field** (searchable):
```
code_bugs | Coding Lessons & Concepts
```

**Bio** (150-character limit; this is about 140):
```
🐞 Learn to code, 3 posts a day
💻 HTML → JS → React → Python → SQL
📡 Tech trends Tue & Fri · AI tips weekends
👇 Full course calendar
```

**Link**: `https://github.com/akshay-sawant84/code-bugs-autopost/blob/main/CALENDAR.md`

**Pinned posts**: Start here (roadmap) · best cheat sheet · "how this account is built"

## Hacker News (Show HN)

Title (80 characters max):
```
Show HN: An Instagram coding course that Claude writes, tests and posts by itself
```

Text:
```
I wanted a learn-to-code Instagram account that works like a cheat-sheet book: one course,
HTML to System Design, 421 posts, three a day, in order, each one a single tested example.

Doing that by hand is a full-time job, so the repo does it:

- A syllabus YAML is the source of truth. A planner turns it into dated slots.
- Twice a week a GitHub Action runs Claude Code, which writes the next 10 days of posts as JSON,
  runs every snippet (node, python3, sqlite3) and checks framework APIs against the docs.
- A validator rejects posts that are missing code or do not fit the image.
- A real browser (Playwright) renders the JSON into a 1080x1350 image, so no AI image generator ever
  misspells code.
- publish.py posts at each slot via the Instagram Graph API, with a ledger plus a check of recent
  posts so nothing goes out twice (tested, including timeouts).
- Trend posts are written the same morning they go out, with at least three dated sources.

It has been running since 8 Dec with no missed days after I moved scheduling to an external cron
(GitHub's schedule was up to 9 hours late).

Repo: https://github.com/akshay-sawant84/code-bugs-autopost
The account: https://www.instagram.com/code_bugs/

Happy to answer questions about the prompt rules (CLAUDE.md), the accuracy checks, or the
Instagram API parts.
```

## dev.to / Hashnode article

Title options:
```
I built an Instagram coding course that writes, tests and posts itself (with Claude)
Three coding posts a day, zero hands: how code_bugs runs on GitHub Actions
```

Outline (1,200 to 1,500 words, 6 images from content/images):
1. The idea: a course, not a feed. Why order matters for beginners.
2. Text by AI, image by a template. The misspelled-code problem.
3. CLAUDE.md as the editorial policy: levels, one idea per post, code must run.
4. The validator and the render step. Show one post JSON and its image.
5. Publishing safely: ledger, duplicate check, max_delay, the cron lesson.
6. What it costs (a Claude subscription and nothing else) and what it does not solve: distribution.
   Invite readers to follow and to say which track they are on.
Link the account in paragraph 1 and in the last line.

## LinkedIn (Akshay or Jerry, personal)

```
Since 8 December an Instagram account I built has posted three coding lessons a day without
me touching it.

Not AI-generated images. Claude writes each post as JSON, runs the code, and a real browser renders
it into the image. If the snippet does not run, the post does not go out.

It is one course, in order: HTML, CSS, JavaScript, TypeScript, React, Next.js, Git, Node, SQL,
Python, FastAPI, DevOps, System Design. 421 posts. Each one teaches one thing with one example.

The whole thing is open source, including the editorial rules the model follows:
https://github.com/akshay-sawant84/code-bugs-autopost

If you are learning to code, or you teach people who are, the account is @code_bugs on Instagram.
Start at HTML 1. Tell me which track you are on and I will point you to the right post.
```
Attach `brand/grid-dark-vs-light.jpg` or three recent post images.

## X / Twitter thread

```
1/ I automated an entire learn-to-code Instagram account. 3 posts a day since 8 Dec, zero manual
work. Here is how it works and why the code in every post actually runs. (image)

2/ Problem with AI coding content: image generators misspell code, and text models invent APIs.
So the model only writes JSON. A template and a real browser make the image.

3/ Before any post is saved, every snippet is executed: node, python3, sqlite3. React and Next.js
APIs are checked against the docs. Missing code = the validator rejects the post.

4/ It is a course, not a feed. One syllabus YAML, 421 posts in order: HTML to System Design,
beginner to expert in every track. Each post shows its level and "next up".

5/ Publishing: GitHub Actions + an external cron (GitHub's own schedule ran 9 hours late once).
A ledger plus a check of recent posts means it can never double-post.

6/ All of it is open source, including the editorial rules the model follows:
github.com/akshay-sawant84/code-bugs-autopost
The account: instagram.com/code_bugs. Start at HTML 1.
```

## Reddit (r/SideProject, r/developersIndia showcase thread, r/ClaudeAI)

Title:
```
I made an open-source Instagram "course" that Claude writes, tests and posts by itself (3 posts/day since Dec 8)
```
Body: the Show HN text, with one line added for r/developersIndia: examples use Indian names and
UPI-style payments on purpose, because the audience is students and freshers here.

## WhatsApp / Telegram groups (college, bootcamp)

Send the roadmap image, then:
```
Made a free learn-to-code course on Instagram: 3 short posts a day, in order, HTML to System Design,
every example tested. It is @code_bugs. Start at HTML 1 if you are a beginner, or jump to the
track you are on.
```

## Collab request DM (accounts with 2k to 20k followers in the niche)

```
Hi <name>, I run @code_bugs, a learn-to-code account that posts one tested lesson three times a
day, HTML to System Design in order. Your <topic> posts are exactly what our followers ask about.
Would you do one Collab post with us? I will make the image in our format on a topic you pick,
you approve the text, we publish it as a Collab so it shows on both profiles. No cost, no strings.
```

## Comment templates (only when they are actually true)

- On a question in someone else's comments: answer it fully in 2 to 3 lines. No handle, no link.
- On a creator's post about a topic we covered: "Nice. One gotcha people hit with this: <the gotcha
  from our tip>." Still no link.
- On our own posts, to every comment: answer, then a question back ("Which part tripped you up?").

## Caption CTA variants (rotate in CLAUDE.md if saves stall)

```
💾 Save this, you will need it in the next lesson
🔁 Share it with the one friend who is also learning <track>
💬 Comment the output before you run it
```
