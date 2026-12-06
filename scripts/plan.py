#!/usr/bin/env python3
"""Shows what gets posted when.

  python scripts/plan.py next --days 10 --missing --kinds weekly   # what Claude should write (JSON)
  python scripts/plan.py next --days 1 --missing --kinds trend     # today's trend post, if not written
  python scripts/plan.py calendar                                  # writes CALENDAR.md
  python scripts/plan.py show 2026-12-14-0830
  python scripts/plan.py summary                                   # counts + end date
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import timedelta

from common import (LEARNING_KINDS, ROOT, SAME_DAY_KINDS, WEEKLY_KINDS, as_date, build_calendar, load_config,
                    load_ledger, post_path, today_local)


def parse_kinds(v: str | None) -> set[str] | None:
    if not v:
        return None
    if v == "weekly":
        return WEEKLY_KINDS
    if v in ("same_day", "trend", "trends"):
        return SAME_DAY_KINDS
    return set(v.split(","))


def cmd_next(a):
    cfg = load_config()
    start = as_date(a.start) if a.start else today_local(cfg)
    end = start + timedelta(days=a.days - 1)
    slots = [s for s in build_calendar(cfg, until=end + timedelta(days=3))
             if start.isoformat() <= s.date <= end.isoformat()]
    kinds = parse_kinds(a.kinds)
    if kinds:
        slots = [s for s in slots if s.kind in kinds]
    if a.missing:
        ledger = load_ledger()
        slots = [s for s in slots if not post_path(s.slot_id).exists() and s.slot_id not in ledger]
    if a.limit:
        slots = slots[: a.limit]
    json.dump([s.to_dict() for s in slots], sys.stdout, indent=2, ensure_ascii=False)
    print()


def cmd_show(a):
    for s in build_calendar(until=as_date(a.slot[:10]) + timedelta(days=3)):
        if s.slot_id == a.slot:
            print(json.dumps(s.to_dict(), indent=2, ensure_ascii=False))
            return
    print(f"Nothing scheduled in slot {a.slot}")


def kind_name(k: str) -> str:
    return {"lesson": "Lesson", "concept": "Concept", "cheatsheet": "Cheat sheet", "ai_tip": "AI tip",
            "claude_tip": "Claude tip", "trend": "Trends"}[k]


def cmd_calendar(a):
    cfg = load_config()
    ledger = load_ledger()
    slots = build_calendar(cfg)
    learning = [s for s in slots if s.kind in LEARNING_KINDS]
    c = Counter(s.kind for s in slots)
    lines = [
        "# Posting calendar", "",
        f"Generated from `config.yaml` + `curriculum/syllabus.yaml` ({cfg['schedule']['timezone']}). "
        f"**{len(learning)} learning posts** ({c['lesson']} lessons, {c['concept']} concepts, "
        f"{c['cheatsheet']} cheat sheets) from "
        f"{slots[0].date} to {learning[-1].date}, plus {c['trend']} trend posts and "
        f"{c['ai_tip'] + c['claude_tip']} weekend tips in that time. Trend posts and tips keep going after that.",
        "", "✅ published · 📝 written · 📡 written on the day (trends) · blank = not written yet", "",
        "| Date | Time | Post | Level | Type | Topic | Covers | |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in slots:
        d = as_date(s.date)
        if s.slot_id in ledger:
            status = "✅"
        elif post_path(s.slot_id).exists():
            status = "📝"
        else:
            status = "📡" if s.kind == "trend" else ""
        subs = ", ".join(str(x) for x in s.subtopics)
        esc = lambda t: t.replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f"| {d.strftime('%a %d %b')} | {s.time} | {s.series_label.title()} | {s.level.title()} | {kind_name(s.kind)} | "
                     f"{esc(s.title)} | {esc(subs)} | {status} |")
    (ROOT / "CALENDAR.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote CALENDAR.md: {len(slots)} posts, learning path ends {learning[-1].date}")


def cmd_summary(a):
    cfg = load_config()
    slots = build_calendar(cfg)
    learning = [s for s in slots if s.kind in LEARNING_KINDS]
    by_track: dict[str, list] = {}
    for s in learning:
        by_track.setdefault(s.track, []).append(s)
    print(f"Learning path: {len(learning)} posts, {slots[0].date} → {learning[-1].date} "
          f"({(as_date(learning[-1].date) - as_date(slots[0].date)).days // 7 + 1} weeks)")
    for tr, ss in by_track.items():
        conc = sum(1 for s in ss if s.kind == "concept")
        sheets = sum(1 for s in ss if s.kind == "cheatsheet")
        print(f"  {tr:<14} {len(ss):>3} posts ({conc} concepts, {sheets} cheat sheets)  {ss[0].date} → {ss[-1].date}")
    per_week = Counter(s.kind for s in slots if s.date < (as_date(slots[0].date) + timedelta(days=7)).isoformat())
    print("First week:", dict(per_week), "=", sum(per_week.values()), "posts")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("next")
    n.add_argument("--days", type=int, default=7)
    n.add_argument("--start")
    n.add_argument("--missing", action="store_true")
    n.add_argument("--kinds", help="weekly | trend | comma list of kinds")
    n.add_argument("--limit", type=int)
    n.set_defaults(fn=cmd_next)
    s = sub.add_parser("show"); s.add_argument("slot"); s.set_defaults(fn=cmd_show)
    sub.add_parser("calendar").set_defaults(fn=cmd_calendar)
    sub.add_parser("summary").set_defaults(fn=cmd_summary)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
