#!/usr/bin/env python3
"""The numbers behind MARKETING.md: followers, and per recent post likes, comments and (when the
token has instagram_manage_insights) views, reach, saves, shares, follows and profile visits.

  python scripts/insights.py                       # last 30 posts, table on stdout
  python scripts/insights.py --limit 60 --json     # raw rows as JSON
  python scripts/insights.py --csv marketing/insights.csv   # also append a dated snapshot

Environment: IG_ACCESS_TOKEN and IG_USER_ID, the same secrets publish.py uses.

Insights need the `instagram_manage_insights` permission on the Meta configuration (README step 3:
add it, run scripts/connect_instagram.py again, update the IG_ACCESS_TOKEN secret). Without it the
script still reports followers, likes and comments, and says what's missing. Carousel albums have
no per-post insights (Meta limitation), so those rows show likes and comments only.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

from common import load_ledger, load_post, post_path
from publish import IG, PublishError, load_config, summary

METRICS = ["views", "reach", "likes", "comments", "saved", "shares", "follows", "profile_visits"]
COLUMNS = ["snapshot", "slot", "label", "title", "published", "permalink", "media_type",
           "like_count", "comments_count"] + METRICS


def clean_title(post: dict | None) -> str:
    return (post or {}).get("title", "").replace("*", "")


def slot_lookup() -> dict[str, str]:
    """media_id → slot id, from the ledger."""
    return {str(v.get("media_id")): sid for sid, v in load_ledger().items() if isinstance(v, dict)}


def collect(ig: IG, limit: int = 30) -> tuple[dict, list[dict], str]:
    """Returns (account, rows, insights_note). Never raises on a per-post insights error."""
    uid = ig.uid()
    account = ig.call("GET", uid, fields="username,followers_count,follows_count,media_count")
    media = ig.call("GET", f"{uid}/media", limit=limit,
                    fields="id,caption,timestamp,permalink,media_type,like_count,comments_count").get("data", [])
    by_media = slot_lookup()
    rows, note, insights_ok = [], "", True
    for m in media:
        sid = by_media.get(str(m["id"]), "")
        post = load_post(sid) if sid and post_path(sid).exists() else None
        row = {"slot": sid, "label": (post or {}).get("series_label", ""), "title": clean_title(post),
               "published": (m.get("timestamp") or "")[:10], "permalink": m.get("permalink", ""),
               "media_type": m.get("media_type", ""), "like_count": m.get("like_count"),
               "comments_count": m.get("comments_count")}
        row.update({k: None for k in METRICS})
        if insights_ok and m.get("media_type") != "CAROUSEL_ALBUM":
            try:
                data = ig.call("GET", f"{m['id']}/insights", metric=",".join(METRICS)).get("data", [])
                for item in data:
                    vals = item.get("values") or [{}]
                    row[item["name"]] = vals[0].get("value")
            except PublishError as ex:
                insights_ok = False          # almost always the permission; don't retry per post
                note = ("Post insights unavailable: " + str(ex).split(". ")[0] + ". Add instagram_manage_insights "
                        "to the Meta configuration, re-run scripts/connect_instagram.py and update IG_ACCESS_TOKEN.")
        rows.append(row)
    return account, rows, note


def summarize(rows: list[dict]) -> dict:
    """Averages and the best posts, for the weekly marketing review."""
    def avg(key):
        vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
        return round(sum(vals) / len(vals), 1) if vals else None

    def rank(key, n=5):
        scored = [r for r in rows if isinstance(r.get(key), (int, float))]
        return [{"slot": r["slot"], "title": r["title"], key: r[key]}
                for r in sorted(scored, key=lambda r: r[key], reverse=True)[:n]]

    reach = sum(r["reach"] for r in rows if isinstance(r.get("reach"), (int, float)))
    saved = sum(r["saved"] for r in rows if isinstance(r.get("saved"), (int, float)))
    follows = sum(r["follows"] for r in rows if isinstance(r.get("follows"), (int, float)))
    return {
        "posts": len(rows),
        "avg_likes": avg("like_count"), "avg_comments": avg("comments_count"),
        "avg_reach": avg("reach"), "avg_saved": avg("saved"), "avg_follows": avg("follows"),
        "save_rate_pct": round(100 * saved / reach, 2) if reach else None,
        "follow_rate_pct": round(100 * follows / reach, 2) if reach else None,
        "top_by_saves": rank("saved"), "top_by_likes": rank("like_count"),
    }


def table(account: dict, rows: list[dict], stats: dict, note: str) -> str:
    cols = ["slot", "label", "like_count", "comments_count", "views", "reach", "saved", "shares", "follows"]
    head = (f"@{account.get('username')}: {account.get('followers_count')} followers · "
            f"{account.get('follows_count')} following · {account.get('media_count')} posts\n")
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        lines.append("| " + " | ".join("" if r.get(c) is None else str(r[c]) for c in cols) + " |")
    tail = (f"\nLast {stats['posts']} posts: avg likes {stats['avg_likes']}, avg comments {stats['avg_comments']}"
            + (f", avg reach {stats['avg_reach']}, avg saves {stats['avg_saved']}, save rate {stats['save_rate_pct']}%"
               f", follow rate {stats['follow_rate_pct']}%" if stats["avg_reach"] is not None else ""))
    top = stats["top_by_saves"] or stats["top_by_likes"]
    key = "saved" if stats["top_by_saves"] else "like_count"
    if top:
        tail += "\nBest posts: " + "; ".join(f"{t['title'] or t['slot']} ({t[key]} {key})" for t in top[:3])
    if note:
        tail += "\n\n⚠ " + note
    return head + "\n".join(lines) + "\n" + tail


def append_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({"snapshot": date.today().isoformat(), **{c: r.get(c, "") for c in COLUMNS if c != "snapshot"}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", type=Path)
    a = ap.parse_args()
    try:
        ig = IG(load_config())
        account, rows, note = collect(ig, a.limit)
    except PublishError as ex:
        sys.exit(f"✗ {ex}")
    stats = summarize(rows)
    if a.csv:
        append_csv(a.csv, rows)
    if a.json:
        print(json.dumps({"account": account, "stats": stats, "rows": rows, "note": note}, indent=2))
    else:
        out = table(account, rows, stats, note)
        print(out)
        summary(out)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"followers={account.get('followers_count')}\n")


if __name__ == "__main__":
    main()
