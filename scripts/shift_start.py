#!/usr/bin/env python3
"""Moves the whole schedule to a new start date (plain Python, nothing to install).

    python scripts/shift_start.py 2026-12-07

- Changes schedule.start_date in config.yaml
- Renames every written post and image by the same number of days
  (e.g. content/posts/2026-12-14-0830.json → 2026-12-07-0830.json) and updates its "slot" field
- Refuses if anything has been published already, or if the shift isn't a whole number of weeks
  (so every post keeps its weekday and time)

Run `python scripts/validate.py` afterwards if you have the requirements installed (optional).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.yaml"
POSTS = ROOT / "content" / "posts"
IMAGES = ROOT / "content" / "images"
LEDGER = ROOT / "content" / "published.json"
SLOT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(\d{4})$")


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/shift_start.py YYYY-MM-DD")
    new = date.fromisoformat(sys.argv[1])
    text = CONFIG.read_text(encoding="utf-8")
    m = re.search(r"^(\s*start_date:\s*)(\d{4}-\d{2}-\d{2})", text, flags=re.M)
    if not m:
        sys.exit("Couldn't find start_date in config.yaml")
    old = date.fromisoformat(m.group(2))
    delta = new - old
    if delta.days == 0:
        sys.exit(f"start_date is already {new}")
    if delta.days % 7:
        sys.exit(f"{old} → {new} is {delta.days} days. Use a date that's a whole number of weeks away "
                 f"(same weekday as {old:%A}) so every post keeps its weekday and time.")
    if LEDGER.exists() and json.loads(LEDGER.read_text(encoding="utf-8") or "{}"):
        sys.exit("Some posts are already published. Shifting now would mix up the schedule; ask for help instead.")

    moves = []
    for p in sorted(POSTS.glob("*.json")):
        mm = SLOT_RE.match(p.stem)
        if not mm:
            continue
        d = date.fromisoformat(mm.group(1)) + delta
        moves.append((p.stem, f"{d.isoformat()}-{mm.group(2)}"))
    if new < date.today():
        print(f"! Note: {new} is in the past; posts before today will simply never go out.")

    # rename in an order that never overwrites a file that still has to move
    moves.sort(key=lambda m: m[0], reverse=delta.days > 0)
    for old_id, new_id in moves:
        src, dst = POSTS / f"{old_id}.json", POSTS / f"{new_id}.json"
        post = json.loads(src.read_text(encoding="utf-8"))
        post["slot"] = new_id
        dst.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if dst != src:
            src.unlink()
        img_src, img_dst = IMAGES / f"{old_id}.jpg", IMAGES / f"{new_id}.jpg"
        if img_src.exists():
            img_src.replace(img_dst)
        print(f"  {old_id} → {new_id}")

    CONFIG.write_text(text[:m.start(2)] + new.isoformat() + text[m.end(2):], encoding="utf-8")
    print(f"\n✓ start_date {old} → {new}. Moved {len(moves)} posts by {delta.days} days.")
    print("Now commit and push:  git add -A  &&  git commit -m \"Start on " + new.isoformat() + "\"  &&  git push")


if __name__ == "__main__":
    main()
