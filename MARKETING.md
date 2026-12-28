# code_bugs marketing plan

Written 28 Dec 2026. Owner of the plan: whoever runs the account that week (Akshay or Jerry).
Review it every Monday with the numbers from **Actions → Weekly insights** (`marketing/insights.csv`).

## 1. Where we are

| | 28 Dec 2026 |
|---|---|
| Posts live | 63 (since 8 Dec), 3 a day, fully automated, no missed days since the cron fix |
| Followers / following | 4 / 82 |
| Likes per post | about 1 |
| Comments | none |
| Formats | single 4:5 images only. No Reels, carousels, stories |
| Profile | name field "Code Bugs", bio A from `brand/BRAND.md`, **no link in bio**, no pinned posts |
| Off-platform | nothing: no Threads, LinkedIn, X, Telegram, no launch of the repo |

The content machine is solved: quality is high (tested code, consistent brand, one idea per post), the
cadence is higher than most human-run accounts, and it needs 10 minutes a week of attention.
Distribution is at zero. Instagram shows a single image almost only to followers, so with 4 followers
nothing compounds, no matter how good post 64 is. Every action below is about distribution.

## 2. Goals

| Date | Followers | Saves per post | Follows per 1,000 reached |
|---|---|---|---|
| 31 Jan 2027 | 1,000 | 10 | 15 |
| 31 Mar 2027 | 5,000 | 25 | 20 |
| 30 May 2027 (course ends) | 15,000 | 40 | 20 |

These are targets for a niche education account doing the work in sections 3 to 6, not a forecast.
If by 31 Jan we are under 300 followers, the format is wrong for the platform and section 4 (Reels,
carousels) becomes the only priority.

## 3. Week 0: fix the profile (30 minutes, in the Instagram app)

Paste-ready text is in [`marketing/launch-copy.md`](marketing/launch-copy.md).

1. **Name field** → `code_bugs | Coding Lessons & Concepts`. The name is searchable, "Code Bugs" is not
   what anyone types.
2. **Bio** → option A, with the last line pointing at the link.
3. **Link in bio** → the course calendar (`CALENDAR.md` on GitHub). Later: a one-page GitHub Pages
   site built from the same file (section 7).
4. **Category** → Education. **Contact** → an email, so collab requests have somewhere to land.
5. **Pin 3 posts**: the "Start here" roadmap post (section 5, step 1), the best cheat sheet so far
   (Flexbox or Grid), and the "how this account is built" post once it exists.
6. **Threads**: open Threads with the same login; it creates @code_bugs there. Nothing to post yet.
7. **Following**: stop following accounts the account does not interact with. 82 following with 4
   followers reads as a bot to a visitor. Unfollow down to the 20 to 30 accounts we comment on.

## 4. Formats Instagram shows to non-followers (engineering, in priority order)

Everything below reuses the post JSON and the template. Nothing changes for Claude's writing.

| # | What | Why | Effort | Status |
|---|---|---|---|---|
| F1 | **Stories**: after every publish, post the same image as a story (`media_type=STORIES`) | Free second surface for followers, keeps the account at the front of the story bar 3× a day | 20 lines in `publish.py` | not started |
| F2 | **Carousels**: cover slide (hook question) + the lesson image + outro slide ("Save · Follow · Next up") | Carousels get re-served to people who swiped, and have the highest save rate of any feed format. Saves are the signal Instagram ranks on for education content | template: 2 extra pages; publish: carousel container; insights: album has no per-slide numbers | not started |
| F3 | **Reels from the same JSON**: 8 to 12 s MP4 rendered with Playwright (title types in, points appear, code lines reveal one by one, tip at the end), published as `REELS` at the 19:30 slot | Reels are the only format with real non-follower reach. Same words, same brand, no voice needed. | render: CSS keyframes + Playwright video capture; publish: video container with status polling | not started |
| F4 | **Cross-post** the image + caption to Threads (same Meta app, needs `threads_basic`, `threads_content_publish` and a Threads token) and a Telegram channel (bot token, 10 lines) | Developers in India are on Threads and Telegram; both are free, API-first and low effort | one script, two secrets | not started |
| F5 | **Sunday recap**: one post with the week's 7 titles, "catch up here" | Turns a 7-day gap into a reason to scroll back | planner: 1 new kind | later |

Order of work: F1 (one evening), F4 Telegram (one evening), F2, F3. F3 is the biggest lever and the
biggest job; do F2 first because its cover/outro pages are also the first and last frames of the reel.

## 5. Launch: the repo is the marketing (one week, manual)

Nobody shares "a coding tips account". People do share "an open-source Instagram course that
Claude writes, tests and posts by itself, and you can read every line of it". That is this repo.
Launch the repo, and point every mention at @code_bugs.

1. **Publish the "Start here" post** (`marketing/start-here-post.json`, already rendered and checked).
   Give it a slot id of the current date and time (it is not a calendar slot, and that is fine:
   `publish.py` only needs the JSON and the image), push, and publish it right away:
   ```bash
   SID=$(TZ=Asia/Kolkata date +%Y-%m-%d-%H%M)
   cp marketing/start-here-post.json content/posts/$SID.json
   python scripts/render.py $SID && git add content && git commit -m "Start here post" && git push
   gh workflow run publish.yml -f slot=$SID      # or Actions → Publish to Instagram → Run workflow → slot
   ```
   Publish it immediately rather than leaving it for later: the validator reports an off-calendar
   slot as invalid, and the Monday/Thursday generate run drops invalid *unpublished* posts. Once it
   is in the ledger nothing touches it. Then pin it on the profile.
2. **Hacker News, Show HN** (Tue to Thu, 7:30 to 9:00 PT = 21:00 to 22:30 IST). Title and text in
   `launch-copy.md`. Answer every comment for the first 3 hours.
3. **dev.to / Hashnode article**: "I built an Instagram coding course that writes, tests and posts
   itself". Walk through CLAUDE.md, the validator, the render step, the double-post guard. Link the
   account in the first paragraph and the last.
4. **LinkedIn**: one post each from Akshay and Jerry, same day as the article, with the grid image
   (`brand/grid-dark-vs-light.jpg`) or 3 post images. LinkedIn is where Indian freshers and the
   people who teach them actually are.
5. **X / Twitter**: a 6-tweet thread (copy provided), first tweet = the image, last tweet = the repo.
6. **Reddit**: r/SideProject and r/developersIndia (their showcase thread), r/ClaudeAI,
   r/learnprogramming only in the "what are you building" style threads. Never a bare link.
7. **WhatsApp / Telegram**: the college and bootcamp groups you are already in. Message in
   `launch-copy.md`, no link spam: the roadmap image + one line.

## 6. Daily and weekly loop (30 minutes a day, the part no script can do)

Daily, from the phone:
- Reply to every comment and DM within the hour. For the first 1,000 followers each reply is a
  retention event, and replies count as engagement on the post.
- Comment on 10 posts from larger accounts in the niche (search `#learntocode`, `#codingforbeginners`,
  `#webdevelopment`; Indian creators doing DSA, placement prep, web dev). A real answer to a real
  question, never "check my page". Profile visits come from being useful in someone else's comments.
- Follow 5 to 10 accounts that commented on those posts (students, not creators). Many follow back.
- Repost the day's posts to the story until F1 does it.

Weekly, Monday:
- Run **Weekly insights**, read `marketing/insights.csv`: followers, saves per post, follows per post.
- Note the top 3 posts by saves. What do they share (cheat sheet? beginner? a question title?).
  Tell Claude in `CLAUDE.md` ("Captions: start with a question" / "Cheat sheets: 8 rows, not 6").
- 2 collab requests to accounts of 2k to 20k followers in the niche: offer a co-authored post
  (Instagram Collab shows the post on both profiles). Script in `launch-copy.md`.
- Check the 📡 trend posts' performance separately: if they stay below the lessons for 4 weeks,
  replace one trend slot with a lesson.

## 7. Small paid test (optional, ₹2,000 total)

After F2 exists: boost the two best cheat sheets, ₹500 each for 2 days, India, 18 to 24, interests
"programming", "web development", "computer science". Objective: profile visits. Read the result as
rupees per new follower. Continue only below ₹5 per follower. Do not boost single images.

## 8. Measurement

- `python scripts/insights.py` (or the Weekly insights workflow) prints followers, and per post
  likes, comments, views, reach, saves, shares, follows and profile visits.
- Reach and saves need the `instagram_manage_insights` permission on the Meta configuration: add it
  (README step 3, item 5), run `scripts/connect_instagram.py` again, update the `IG_ACCESS_TOKEN` secret.
  Until then the script reports likes and comments only and says so.
- KPIs, in order of importance: **saves per post**, **follows per 1,000 reached**, followers,
  profile visits, likes. Likes last.

## 9. What stays the same

Brand, voice and audience from `brand/BRAND.md` and `CLAUDE.md`: beginners and freshers in India on
a phone, plain English, one idea per post, tested code, no clickbait, 5 specific hashtags. Growth
tactics that break those (engagement pods, bought followers, "#explore", giveaway bait) are out.

## 10. Open points

- Who answers comments and DMs on weekdays vs weekends (section 6 needs a name on it).
- Should the bio link ever point at anything beyond the course (a newsletter, a product)? Not before
  5,000 followers; until then every click should land on "Start here".
- Threads and Telegram tokens: one of us has to create them in the Meta dashboard / BotFather.
