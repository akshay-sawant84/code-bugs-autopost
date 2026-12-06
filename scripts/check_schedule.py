#!/usr/bin/env python3
"""Makes sure the publish workflow's cron covers every slot time in config.yaml.

For each slot it must run at least once in every 20-minute window from the slot time until
max_delay_minutes (+20) later, so the post goes out promptly and the alerts can fire.
Prints a cron line that works if the current one doesn't.
"""
from __future__ import annotations

import sys
from datetime import datetime

import yaml

from common import ROOT, load_config, tz

WORKFLOW = ROOT / ".github" / "workflows" / "publish.yml"
STEP = 20


def expand(field: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in field.split(","):
        step = 1
        if "/" in part:
            part, st = part.split("/"); step = int(st)
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            a, b = map(int, part.split("-"))
        else:
            a = b = int(part)
        out.update(range(a, b + 1, step))
    return out


def run_minutes(cron: str) -> list[int]:
    """Minutes-of-day (UTC) at which the cron fires (assumes day/month/weekday are *)."""
    m, h, *_ = cron.split()
    return sorted(hh * 60 + mm for hh in expand(h, 0, 23) for mm in expand(m, 0, 59))


def workflow_cron() -> str:
    wf = yaml.safe_load(WORKFLOW.read_text())
    on = wf.get("on") or wf.get(True)
    return on["schedule"][0]["cron"]


def slot_utc_minutes(cfg: dict) -> dict[str, int]:
    ref = datetime(2027, 1, 4, tzinfo=tz(cfg))  # any date; IST has no DST
    out = {}
    for s in cfg["schedule"]["slots"]:
        hh, mm = map(int, s["time"].split(":"))
        t = ref.replace(hour=hh, minute=mm)
        u = (t - t.utcoffset()).replace(tzinfo=None)
        out[s["time"]] = u.hour * 60 + u.minute
    return out


def problems(cfg: dict, cron: str) -> list[str]:
    runs = run_minutes(cron)
    runs_ext = runs + [r + 1440 for r in runs]
    max_delay = cfg["schedule"].get("max_delay_minutes", 150)
    errs = []
    for local, start in slot_utc_minutes(cfg).items():
        for k in range(0, max_delay + STEP, STEP):
            lo, hi = start + k, start + k + STEP
            if not any(lo <= r < hi for r in runs_ext):
                errs.append(f"slot {local}: no run between +{k} and +{k + STEP} min")
                break
    return errs


def suggest(cfg: dict) -> str:
    max_delay = cfg["schedule"].get("max_delay_minutes", 150)
    hours: set[int] = set()
    for start in slot_utc_minutes(cfg).values():
        for t in range(start, start + max_delay + STEP + 1, 10):
            hours.add((t // 60) % 24)
    return f"3,23,43 {','.join(str(h) for h in sorted(hours))} * * *"


def main():
    cfg = load_config()
    cron = workflow_cron()
    errs = problems(cfg, cron)
    if errs:
        print(f"✗ publish.yml cron '{cron}' doesn't cover your post times:")
        for e in errs:
            print("   -", e)
        print(f"\nUse this cron in .github/workflows/publish.yml:\n   - cron: \"{suggest(cfg)}\"")
        sys.exit(1)
    times = ", ".join(sorted(slot_utc_minutes(cfg)))
    print(f"✓ publish.yml cron '{cron}' covers every slot ({times} {cfg['schedule']['timezone']})")


if __name__ == "__main__":
    main()
