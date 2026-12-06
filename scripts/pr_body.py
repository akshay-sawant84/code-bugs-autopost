#!/usr/bin/env python3
"""Markdown body for a posts PR: a preview of each unpublished upcoming post.

  python scripts/pr_body.py <branch> [--kinds weekly|trend]
"""
import argparse
import os

from common import SAME_DAY_KINDS, WEEKLY_KINDS, load_post
from render import upcoming_days

ap = argparse.ArgumentParser()
ap.add_argument("branch")
ap.add_argument("--kinds", default="weekly")
a = ap.parse_args()
kinds = SAME_DAY_KINDS if a.kinds == "trend" else WEEKLY_KINDS
repo = os.environ.get("GITHUB_REPOSITORY", "")
posts = [(s, load_post(s)) for s in upcoming_days()]
posts = [(s, p) for s, p in posts if p.get("kind") in kinds]

if a.kinds == "trend":
    print("Claude researched and wrote today's trend post. **Merge to approve it**: it goes out at its "
          "scheduled time. Please check the facts against the sources below. Close the PR to skip it.\n")
else:
    print("Claude wrote these posts. **Merge this PR to approve them**: each one is published automatically "
          "at its time. To change one, edit its JSON in `content/posts/` on this branch (the image is "
          "re-rendered at publish time), or delete the file and the next run writes it again.\n")
print("| When | Post | Title |\n|---|---|---|")
for s, p in posts:
    print(f"| {s[:10]} {s[11:13]}:{s[13:]} | {p['series_label']} | {p['title'].replace('*', '')} |")
print()
for s, p in posts:
    print(f"<details{' open' if a.kinds == 'trend' else ''}><summary><b>{s} · {p['series_label']}: "
          f"{p['title'].replace('*', '')}</b></summary>\n")
    if repo:
        print(f'<img src="https://raw.githubusercontent.com/{repo}/{a.branch}/content/images/{s}.jpg" width="420">\n')
    cap = p["caption"].replace("\n", "<br>")
    print(f"**Caption**<br>{cap}<br><br>{' '.join(p.get('hashtags', []))}\n")
    if p.get("sources"):
        print("**Sources**")
        for src in p["sources"]:
            print(f"- [{src['name']}]({src['url']}) ({src['date']})")
        print()
    print("</details>\n")
