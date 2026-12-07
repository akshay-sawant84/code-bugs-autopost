#!/usr/bin/env python3
"""Checks post JSON before it can be rendered or published.

  python scripts/validate.py                       # all unpublished posts
  python scripts/validate.py 2026-12-14-0830       # specific slots
  python scripts/validate.py --fix                 # also sync calendar fields (label, track, colors, next up)
  python scripts/validate.py --drop-invalid        # delete posts that still fail (they get rewritten next run)

Exit code 1 if anything is wrong (unless --drop-invalid removed it), one line per problem.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import timedelta

from check_code import check_snippet
from common import (as_date, calendar_index, image_path, load_config, load_ledger, load_post,
                    all_post_ids, post_path, save_post, slot_date, today_local)

# Limits tuned to the 1080x1350 template. render.py is the final judge of fit.
LIMITS = {
    "title": 56, "subtitle": 120, "point": 95, "tip": 140,
    "code_lines": 13, "code_cols": 46, "caption": 1900, "alt_min": 60, "alt_max": 1000,
    "item_tag": 14, "item_headline": 80, "item_why": 120, "row_key": 34, "row_value": 70,
}
CAPTION_MAX_TOTAL = 2200        # Instagram's hard limit (caption + hashtags)
MAX_HASHTAGS = 5                # Instagram's limit since Dec 2025
TREND_SOURCE_MAX_AGE_DAYS = 10
SYNC_FIELDS = ["slot", "kind", "series_label", "track", "accent", "next_up", "level"]
REQUIRED = ["slot", "kind", "series_label", "track", "title", "caption", "hashtags", "alt_text"]
WRAP_LANGS = ("text", "prompt", "markdown", "md")


def strip_md(s: str) -> str:
    return re.sub(r"[`*]", "", s or "")


def slot_value(slot, f):
    return slot.slot_id if f == "slot" else getattr(slot, f)


def _label_topic(label: str):
    """'HTML 4/28' → ('HTML', 4); 'AI TIP 1' → ('AI TIP', 1); anything else → None.
    The total is ignored on purpose: it changes when a track grows, the topic doesn't."""
    label = (label or "").strip().upper()
    m = re.fullmatch(r"(.+?) (\d+)/\d+", label) or re.fullmatch(r"(AI TIP|CLAUDE TIP) #?(\d+)", label)
    return (m.group(1), int(m.group(2))) if m else None


def misplaced(post: dict, slot) -> str | None:
    """Why this post doesn't belong in this slot, or None.

    A post's label says which topic it teaches. If it names a different topic than the calendar
    has for its slot, the file is in the wrong place (e.g. left behind by a reschedule, or restored
    from a stale branch). --fix must never relabel such a post: that would publish one lesson
    under another lesson's label. Drop it (it gets rewritten) or run the Reschedule workflow.
    """
    if slot is None:
        return None
    if post.get("kind") and post["kind"] != slot.kind and {post["kind"], slot.kind} & {"trend", "ai_tip", "claude_tip"}:
        return f"it's a '{post['kind']}' post but this slot is for '{slot.kind}'"
    have, want = _label_topic(post.get("series_label", "")), _label_topic(slot.series_label)
    if have and want and have != want:
        return (f"it's labelled {post['series_label']!r} but this slot is {slot.series_label!r} "
                f"({slot.title}): the post is in the wrong slot")
    return None


def check(sid: str, post: dict, slot) -> list[str]:
    e: list[str] = []
    for k in REQUIRED:
        if not post.get(k):
            e.append(f"missing '{k}'")
    if post.get("slot") and post["slot"] != sid:
        e.append(f"slot field '{post.get('slot')}' doesn't match the file name")
    if slot is None:
        e.append("nothing is scheduled in this slot (check config.yaml slots / skip_dates)")
    else:
        for f in SYNC_FIELDS:
            want = slot_value(slot, f)
            if post.get(f) != want:
                e.append(f"'{f}' is {post.get(f)!r} but the calendar says {want!r} (run with --fix)")
    kind = post.get("kind")

    if len(strip_md(post.get("title", ""))) > LIMITS["title"]:
        e.append(f"title longer than {LIMITS['title']} chars")
    if post.get("title", "").count("*") not in (0, 2):
        e.append("title: wrap exactly one word or phrase in *asterisks*")
    if len(strip_md(post.get("subtitle", ""))) > LIMITS["subtitle"]:
        e.append(f"subtitle longer than {LIMITS['subtitle']} chars")

    pts = post.get("points") or []
    items = post.get("items") or []
    code = post.get("code") or {}
    table = post.get("table") or []
    if post.get("table") and len(pts) > 2:
        e.append("with a table, use at most 2 points")
    if kind == "trend":
        if not 3 <= len(items) <= 4:
            e.append(f"trend posts need 3-4 items (has {len(items)})")
        if len(pts) > 2:
            e.append("trend posts: at most 2 points (use items)")
    else:
        if not 2 <= len(pts) <= 4 and not items and not table:
            e.append(f"needs 2-4 points (has {len(pts)})")
    if kind == "cheatsheet" and not table:
        e.append("cheat sheets need a table (rows of [syntax, meaning])")
    if slot is not None and getattr(slot, "code_required", False) and not code.get("snippet"):
        e.append(f"this {kind} must include a code example (only topics marked 'code: optional' may skip it)")
    elif kind in ("lesson", "concept") and not (code.get("snippet") or items or table):
        e.append(f"{kind} posts need a code example (or comparison items / a table)")
    e += check_snippet(code)
    if table:
        if not 3 <= len(table) <= 10:
            e.append(f"table needs 3-10 rows (has {len(table)})")
        for i, row in enumerate(table, 1):
            if not (isinstance(row, list) and len(row) == 2 and all(isinstance(x, str) and x for x in row)):
                e.append(f"table row {i} must be [\"syntax\", \"meaning\"]"); continue
            if len(strip_md(row[0])) > LIMITS["row_key"]:
                e.append(f"table row {i} left cell longer than {LIMITS['row_key']} chars")
            if len(strip_md(row[1])) > LIMITS["row_value"]:
                e.append(f"table row {i} right cell longer than {LIMITS['row_value']} chars")
    for i, p in enumerate(pts, 1):
        if len(strip_md(p)) > LIMITS["point"]:
            e.append(f"point {i} longer than {LIMITS['point']} chars")
    for i, it in enumerate(items, 1):
        for key, lim in (("tag", "item_tag"), ("headline", "item_headline"), ("why", "item_why")):
            v = strip_md(it.get(key, ""))
            if not v:
                e.append(f"item {i} missing '{key}'")
            elif len(v) > LIMITS[lim]:
                e.append(f"item {i} {key} longer than {LIMITS[lim]} chars")

    if code.get("snippet"):
        lines = code["snippet"].rstrip("\n").split("\n")
        if len(lines) > LIMITS["code_lines"]:
            e.append(f"code has {len(lines)} lines (max {LIMITS['code_lines']})")
        if not (code.get("lang", "text") in WRAP_LANGS or code.get("wrap")):
            for n, ln in enumerate(lines, 1):
                if len(ln.expandtabs(2)) > LIMITS["code_cols"]:
                    e.append(f"code line {n} is {len(ln)} chars (max {LIMITS['code_cols']})")
        if not code.get("file"):
            e.append("code needs a 'file' label, e.g. index.html")
    tip = post.get("tip") or {}
    if tip and len(strip_md(tip.get("text", ""))) > LIMITS["tip"]:
        e.append(f"tip longer than {LIMITS['tip']} chars")

    if kind == "trend":
        src = post.get("sources") or []
        if len(src) < 3:
            e.append("trend posts need at least 3 sources")
        oldest = as_date(slot_date(sid)) - timedelta(days=TREND_SOURCE_MAX_AGE_DAYS)
        for i, s in enumerate(src, 1):
            if not (s.get("name") and str(s.get("url", "")).startswith("http") and s.get("date")):
                e.append(f"source {i} needs name, url and date")
                continue
            try:
                sd = as_date(s["date"])
            except ValueError:
                e.append(f"source {i} date isn't YYYY-MM-DD"); continue
            if sd < oldest:
                e.append(f"source {i} is from {sd}, older than {TREND_SOURCE_MAX_AGE_DAYS} days")
            if sd > as_date(slot_date(sid)):
                e.append(f"source {i} is dated after the post")

    tags = post.get("hashtags") or []
    if len(tags) > MAX_HASHTAGS:
        e.append(f"{len(tags)} hashtags (Instagram allows {MAX_HASHTAGS})")
    for t in tags:
        if not re.fullmatch(r"#[A-Za-z0-9_]+", t):
            e.append(f"bad hashtag {t!r}")
    cap = post.get("caption", "")
    if re.search(r"(^|\s)#[A-Za-z0-9_]+", cap):
        e.append("caption contains '#word' (Instagram makes it a hashtag); put hashtags in 'hashtags'")
    if len(cap) > LIMITS["caption"]:
        e.append(f"caption is {len(cap)} chars (max {LIMITS['caption']})")
    full = cap + "\n\n" + " ".join(tags)
    if len(full) > CAPTION_MAX_TOTAL:
        e.append(f"caption + hashtags is {len(full)} chars (Instagram max {CAPTION_MAX_TOTAL})")
    handle = load_config()["brand"]["handle"].lstrip("@").lower()
    others = {m.lower() for m in re.findall(r"@([A-Za-z0-9_.]+)", full)} - {handle}
    if others:
        e.append(f"caption mentions @{', @'.join(sorted(others))} (Instagram would tag that account)")
    alt = post.get("alt_text", "")
    if not LIMITS["alt_min"] <= len(alt) <= LIMITS["alt_max"]:
        e.append(f"alt_text should be {LIMITS['alt_min']}-{LIMITS['alt_max']} chars (is {len(alt)})")
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slots", nargs="*")
    ap.add_argument("--fix", action="store_true", help="sync calendar fields into the posts")
    ap.add_argument("--require-images", action="store_true", help="also fail if a post has no rendered image")
    ap.add_argument("--drop-invalid", action="store_true", help="delete posts that fail (rewritten next run)")
    ap.add_argument("--upcoming", action="store_true", help="only unpublished posts dated today or later")
    a = ap.parse_args()

    cfg = load_config()
    ledger = load_ledger()
    sids = a.slots or [s for s in all_post_ids() if s not in ledger]
    if a.upcoming:
        today = today_local(cfg).isoformat()
        sids = [s for s in sids if slot_date(s) >= today]
    if not sids:
        print("No posts to check.")
        return
    cal = calendar_index(cfg, until=as_date(slot_date(max(sids))) + timedelta(days=3))

    bad, dropped = 0, 0
    for sid in sids:
        if not post_path(sid).exists():
            print(f"✗ {sid}: no file content/posts/{sid}.json"); bad += 1; continue
        try:
            post = load_post(sid)
        except json.JSONDecodeError as ex:
            errs = [f"invalid JSON ({ex})"]
            post = None
        else:
            slot = cal.get(sid)
            wrong = misplaced(post, slot)
            if a.fix and slot and not wrong:
                changed = [f for f in SYNC_FIELDS if post.get(f) != slot_value(slot, f)]
                if changed:
                    for f in SYNC_FIELDS:
                        post[f] = slot_value(slot, f)
                    save_post(sid, post)
                    print(f"  {sid}: synced {', '.join(changed)}")
            errs = ([f"misplaced: {wrong}"] if wrong else []) + check(sid, post, slot)
        if a.require_images and not image_path(sid).exists():
            errs.append("no rendered image (run scripts/render.py)")
        if errs:
            print(f"✗ {sid}:")
            for x in errs:
                print(f"    - {x}")
            if a.drop_invalid:
                post_path(sid).unlink(missing_ok=True)
                image_path(sid).unlink(missing_ok=True)
                print("    → removed; it will be written again on the next run")
                dropped += 1
            else:
                bad += 1
        else:
            print(f"✓ {sid}  {post['series_label']:<22} {strip_md(post['title'])}")
    if dropped:
        print(f"\n{dropped} post(s) removed for rewriting.")
    if bad:
        print(f"\n{bad} post(s) need fixing.")
        sys.exit(1)


if __name__ == "__main__":
    main()
