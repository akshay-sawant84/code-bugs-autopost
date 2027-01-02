# code_bugs autopost 🐞

Two coding posts a day on Instagram, plus twice-weekly tech trends, written by Claude (Opus 5.5 on your
Claude subscription), rendered as clean branded images, and published automatically.

## What goes out

| | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
|---|---|---|---|---|---|---|---|
| **08:30** | Course | Course | Course | Course | Course | Course | Course |
| **13:00** | Course | Course | Course | Course | Course | 🤖 AI tip | Claude tip |
| **19:30** | Course | 📡 Tech news | Course | Course | 📡 Dev trends | Course | Course |

- **One course, in order**, like a cheat-sheet book. Every "Course" slot is the next post, and each
  track goes **beginner → intermediate → advanced → expert**:
  HTML (28) → CSS (38) → JavaScript (69) → TypeScript (18) → React (36) → Next.js (25) → Git (13) →
  Node.js (32) → Databases (15) → PostgreSQL (34) → Python (48) → FastAPI (25) → DevOps (16) →
  System Design (24).
- **421 posts:** 243 lessons (tested code), 153 concepts (closures, event loop, virtual DOM, ACID,
  the GIL, caching, sharding…) and 25 cheat sheets (semantic tags, input types, array methods, Flexbox,
  Grid, hooks, Git commands, SQL joins, Linux commands…). Every post shows its level.
- The course runs **7 Dec 2026 → 28 May 2027** at 3 posts a day. Trend posts and tips keep going after
  that. Add a Phase 2 to the end of `curriculum/syllabus.yaml` whenever you like.
- See every slot in [`CALENDAR.md`](CALENDAR.md). Changed the order or the slots while posts are
  already written? Run **Actions → Reschedule posts** and they move to their new places.

## How it works

```
                 Thursday (weekly)                           Tue & Fri, 10:15 AM
syllabus.yaml ─► Claude writes 10 days of lessons,      Claude researches the week's news,
                 concepts and tips; runs every code      writes the trend post with ≥ 3 dated
                 snippet; checks tips vs current docs    sources
                          │                                         │
                 validate + render (1080×1350 JPEG)      validate + render
                          │                                         │
                 PR with image previews ──── you merge ──── PR with sources
                          │      (or approval: auto)                │
                          ▼                                         ▼
          publish.py at each slot time (GitHub Actions, every 20 min near slots) ─► Instagram
```

Why it's built this way:
- **Text by AI, image by a template.** AI image generators misspell code. Here Claude writes JSON and a
  real browser renders it, so every character is exact and every post matches your brand.
- **Lessons a week ahead, news on the day.** Lessons don't go stale, so they're batched and reviewed once
  a week. News does, so trend posts are researched the same morning they go out.
- **Code is tested before it's posted.** Claude runs every snippet (`node`, `python3`, `sqlite3`).
- **Nothing silently fails.** Missing post at its time, or a post that couldn't go out: you get one email.
  Changing slot times? `scripts/check_schedule.py` tells you if the cron still covers them.
- **Usage-limit safe.** Weekly writing is split into several Claude runs (6 posts each). If your plan's limit
  stops one, finished posts are kept and the Sunday catch-up run fills the rest.
- **Can't double-post.** Ledger + a check of your recent posts (tested, including Instagram timeouts).

---

## Setup (about 30 minutes, once)

### 1. Put this repo on GitHub
Create a **public** repository (Instagram downloads each image from it), then:
```bash
git init && git add . && git commit -m "code_bugs autopost"
git branch -M main
git remote add origin https://github.com/<you>/<repo>.git
git push -u origin main
```
In the repo: **Settings → Actions → General → Workflow permissions** → *Read and write permissions*,
and tick *Allow GitHub Actions to create and approve pull requests*.

> Private repo? Set `instagram.image_url_template` in `config.yaml` to any public image host.

### 2. Connect Claude (your subscription, no API key)
Install [Claude Code](https://code.claude.com/docs/en/setup)
(Mac/Linux: `curl -fsSL https://claude.ai/install.sh | bash`, Windows PowerShell: `irm https://claude.ai/install.ps1 | iex`), then:
```bash
claude setup-token                       # log in, copy the token it prints
gh secret set CLAUDE_CODE_OAUTH_TOKEN    # paste it (or Settings → Secrets → Actions)
```
14 posts a week on Opus is a fair amount of work. If you hit your plan's limits, the workflow keeps what's
done and finishes later. You can also set `generation.model` in `config.yaml` to a lighter model.

### 3. Connect Instagram (Unified login)
New Meta apps (from late 2026) only offer **API setup with Unified login**. Its token never expires,
so there's nothing to renew.

1. **Facebook account:** create one at facebook.com with your real name and verify your phone.
   It's only used for Meta's developer site and is never linked to @code_bugs.
2. **Creator account:** Instagram app → Settings → Account type and tools → Switch to professional → *Creator*.
3. **Developer + app:** register at developers.facebook.com/async/registration, then **My Apps → Create app**
   → use case **Manage messaging & content on Instagram**.
4. **Business portfolio:** Use cases → Instagram API → **API setup with Unified login** → **+ Business portfolio**
   → create one named `code_bugs` (free, no documents).
5. **Configuration:** on the same page → **Create new configuration**:
   - Login variation **General** · Access token **System-user access token** · Expiry **Never**
   - Assets: **Instagram account** only (skip ad accounts)
   - Permissions: `instagram_basic` and `instagram_content_publish` (remove the rest if it lets you)
   - Save and copy the **Configuration ID**.
6. **Redirect URL:** on the same page, under *Redirect URL*, add your repo's address, e.g.
   `https://github.com/<you>/code-bugs-autopost/` (with the trailing slash). Save.
7. **App ID and secret:** App settings → Basic → copy the **App ID** and the **App secret** (click Show).
8. **Get the token:** on your computer, in the project folder, run
   `python scripts/connect_instagram.py` (Windows: `py scripts\connect_instagram.py`) and follow it.
   It prints two values.
9. Save them as repo secrets **`IG_ACCESS_TOKEN`** and **`IG_USER_ID`**.
10. Test: `IG_ACCESS_TOKEN=... IG_USER_ID=... python scripts/publish.py check`, or the dry run in step 5.

> Older app that still shows "API setup with Instagram login"? Set `instagram.login: instagram` in
> `config.yaml`, generate the token in the dashboard, and add a `GH_PAT_SECRETS` secret (fine-grained
> token, Secrets: read and write) so *Refresh Instagram token* can renew it every 60 days.

### 4. Check the settings in `config.yaml`
`start_date`, slot times, `theme`, and `approval`:
- `weekly_posts: review` → one PR a week to merge (recommended at first; switch to `auto` once you trust it)
- `trend_posts: review` → a PR around 10:15 on Tue and Fri; merge it before 19:30 or that post is skipped.
  News is where mistakes are most likely, so keep `review` here unless you're comfortable.

### 4b. On-time triggers (required, 5 minutes)
GitHub's own `schedule:` is best-effort: runs are often late, sometimes by hours, and sometimes
dropped. On 7 Dec 2026 the first scheduled publish run came 9.5 hours late, so every post that day
was skipped. An external cron (cron-job.org, free) now starts the workflows on the minute through
GitHub's `workflow_dispatch` API. GitHub's schedule stays in the workflows as a backup, and
duplicate runs are harmless (a post never goes out twice).

1. GitHub → Settings → Developer settings → **Fine-grained personal access tokens** → Generate new token.
   Repository access: **only this repo**. Permissions: **Actions → Read and write**. Nothing else.
   Pick the longest expiry you're comfortable with and set a reminder to renew it.
2. Sign up at **cron-job.org** → Settings → **API** → create an API key.
3. In the project folder:
   ```bash
   export GH_DISPATCH_TOKEN=github_pat_...   # step 1
   export CRONJOB_API_KEY=...                # step 2
   python scripts/setup_external_cron.py --check   # tests both keys, shows the plan
   python scripts/setup_external_cron.py           # creates the jobs
   ```
   It creates: publish at every slot time +1, +21 and +41 min; the trend post on trend days at
   10:11; generate posts Mon and Thu at 10:11 (all in `schedule.timezone`). Run it again after
   changing slot times. cron-job.org emails you if GitHub rejects a call (e.g. the token expired).

### 5. Go
- Week 1 (14–20 Dec) is already written, tested and rendered. Look through `content/images/`.
- Actions → **Generate posts (Claude)** → Run workflow, to write the next days now.
- Actions → **Publish to Instagram** → Run workflow with *dry run* ticked, to test the whole path.

---

## Day to day

| You want to… | Do this |
|---|---|
| Approve posts | Merge the "📝 Next posts" PR on Monday and Thursday (fine to do on your phone) |
| Approve a trend post | Merge the "📡 Trend post" PR before 19:30 (check the sources listed) |
| Change one post | Edit `content/posts/<slot>.json`. The image re-renders automatically |
| Have Claude redo a post | Delete its JSON in the PR. The next run writes it again |
| Skip a post | Add `"skip": true` to it, or close the trend PR |
| Different time for one post | Add `"publish_time": "09:00"` to it |
| Post something right now | Actions → Publish to Instagram → Run workflow → enter the slot id |
| Change slot times/days | Edit `schedule.slots`, then run `python scripts/check_schedule.py` and `python scripts/setup_external_cron.py` |
| Fewer posts a week | Delete a line from `schedule.slots` (the path just takes longer) |
| Add topics | Add items to `curriculum/syllabus.yaml` (counters like 12/34 update) |
| Write posts on your machine | Open the repo in Claude Code → `/generate-posts 10 6` or `/write-trend-post` |
| See how posts perform | Actions → **Weekly insights** (or `python scripts/insights.py`); plan in [`MARKETING.md`](MARKETING.md) |

## Local commands

```bash
pip install -r requirements.txt && python -m playwright install chromium
python scripts/plan.py summary                    # tracks, counts, end date
python scripts/plan.py next --days 7              # what's coming up
python scripts/validate.py --fix                  # check posts
python scripts/render.py --upcoming               # render images
python scripts/render.py --file samples/trend-example.json --out /tmp/preview
python scripts/publish.py publish 2026-12-14-0830 --dry-run
python scripts/check_schedule.py                  # does the cron cover the slot times?
python -m unittest discover -s tests              # tests (fake Instagram API, nothing is posted)
```

## Files

```
config.yaml                          slots, approval, theme, Instagram settings
curriculum/syllabus.yaml             138 lessons + concepts in 2 streams, AI + Claude tip topics
CALENDAR.md                          every slot, generated
CLAUDE.md                            post format, style guide, accuracy + sourcing rules (Claude reads this)
.claude/commands/generate-posts.md   weekly writing steps
.claude/commands/write-trend-post.md same-day trend research steps
content/posts/<slot>.json            one post per slot, e.g. 2026-12-14-0830.json
content/images/<slot>.jpg            rendered images
content/published.json               what has been posted (written by the publish workflow)
templates/post.html.j2               the post design (dark + light; code, cards, concept badge)
samples/                             layout samples, never published
brand/                               logo, profile picture, bio options
MARKETING.md                         growth plan: profile, formats, launch, daily loop, KPIs
marketing/                           launch copy, the "Start here" post, weekly insights.csv
scripts/                             plan, validate, render, publish, insights, refresh_token, check_schedule, …
.github/workflows/                   generate (weekly), trends (same day), publish, insights (weekly), refresh-token, check
```
