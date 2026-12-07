#!/usr/bin/env python3
"""Sets up an external cron (cron-job.org, free) that starts the workflows on the minute.

Why: GitHub's `schedule:` trigger is best-effort. Runs are often late, sometimes by hours, and
sometimes dropped (on 2026-12-07 the first scheduled publish run came 9.5 hours after 08:30, so
every post that day was skipped). cron-job.org calls GitHub's workflow_dispatch API at exact
times instead; the GitHub schedule stays in the workflows as a backup.

One-time setup (about 5 minutes):
  1. GitHub → Settings → Developer settings → Fine-grained personal access tokens → Generate:
     Repository access: only this repo. Permissions: Actions → Read and write. Nothing else.
  2. cron-job.org → sign up → Settings → API → create an API key.
  3. Run (from the repo folder):
       export GH_DISPATCH_TOKEN=github_pat_...    # from step 1
       export CRONJOB_API_KEY=...                 # from step 2
       python scripts/setup_external_cron.py --check   # tests both keys, changes nothing
       python scripts/setup_external_cron.py           # creates / updates the jobs

Safe to run again any time (e.g. after changing slot times in config.yaml): it updates its own
jobs (titles start with "code_bugs:") and removes ones that are no longer needed. cron-job.org
emails you if a call fails twice in a row (e.g. the GitHub token expired).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

import requests

from common import ROOT, load_config

API = "https://api.cron-job.org"
PREFIX = "code_bugs: "
WDAY = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
RETRIES_MIN = (1, 21, 41)       # publish: slot time +1, +21, +41 minutes (re-runs are harmless)
CLAUDE_TIME = (10, 11)          # trend + generate runs, 10:11 local (same as the workflow crons)
GENERATE_DAYS = ["mon", "thu"]


def repo_slug(arg: str | None) -> str:
    if arg:
        return arg
    url = subprocess.check_output(["git", "remote", "get-url", "origin"], cwd=ROOT, text=True).strip()
    m = re.search(r"github\.com[:/](.+?/.+?)(?:\.git)?$", url)
    if not m:
        sys.exit(f"Couldn't read owner/repo from the git remote ({url}). Pass --repo owner/repo.")
    return m.group(1)


def desired_jobs(cfg: dict, repo: str, gh_token: str) -> list[dict]:
    """The cron-job.org jobs this repo needs, built from config.yaml."""
    tzname = cfg["schedule"]["timezone"]
    slots = cfg["schedule"]["slots"]

    def job(title, workflow, hours, minutes, wdays):
        return {
            "title": PREFIX + title,
            "enabled": True,
            "saveResponses": True,
            "url": f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
            "requestMethod": 1,                                    # POST
            "requestTimeout": 30,
            "schedule": {"timezone": tzname, "expiresAt": 0, "hours": sorted(hours),
                         "minutes": sorted(minutes), "mdays": [-1], "months": [-1],
                         "wdays": sorted(wdays) if wdays else [-1]},
            "extendedData": {
                "headers": {"Authorization": f"Bearer {gh_token}",
                            "Accept": "application/vnd.github+json",
                            "X-GitHub-Api-Version": "2022-11-28",
                            "Content-Type": "application/json",
                            "User-Agent": "autopost-cron"},
                "body": json.dumps({"ref": "main"}),
            },
            "notification": {"onFailure": True, "onFailureCount": 2, "onSuccess": True, "onDisable": True},
        }

    # publish: every slot time (+1, +21, +41 min), every day. publish.py decides what's due.
    fire: set[tuple[int, int]] = set()
    for s in slots:
        hh, mm = map(int, s["time"].split(":"))
        for d in RETRIES_MIN:
            t = (hh * 60 + mm + d) % 1440
            fire.add((t // 60, t % 60))
    by_minutes: dict[tuple, list[int]] = {}
    for h in sorted({h for h, _ in fire}):
        mins = tuple(sorted(m for hh, m in fire if hh == h))
        by_minutes.setdefault(mins, []).append(h)
    jobs = [job(f"publish {','.join(f'{h:02d}' for h in hours)}h :{','.join(f'{m:02d}' for m in mins)}",
                "publish.yml", hours, mins, None)
            for mins, hours in by_minutes.items()]

    trend_days = sorted({WDAY[d] for s in slots if s["type"] == "trends" for d in s["days"]})
    if trend_days:
        jobs.append(job("trend post", "trends.yml", [CLAUDE_TIME[0]], [CLAUDE_TIME[1]], trend_days))
    jobs.append(job("generate posts", "generate.yml", [CLAUDE_TIME[0]], [CLAUDE_TIME[1]],
                    [WDAY[d] for d in GENERATE_DAYS]))
    return jobs


class CronJobOrg:
    def __init__(self, key: str):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {key}", "Content-Type": "application/json"})

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        for attempt in range(4):
            r = self.s.request(method, API + path, data=json.dumps(body) if body is not None else None,
                               timeout=30)
            if r.status_code == 429 and attempt < 3:
                time.sleep(15 * (attempt + 1)); continue
            if r.status_code == 401:
                sys.exit("✗ cron-job.org rejected the API key (401). Check CRONJOB_API_KEY.")
            if r.status_code == 403:
                sys.exit("✗ cron-job.org refused the call (403). Is the API key limited to other IP addresses?")
            if not r.ok:
                sys.exit(f"✗ cron-job.org {method} {path}: HTTP {r.status_code} {r.text[:300]}")
            return r.json() if r.text.strip() else {}
        sys.exit("✗ cron-job.org rate limit: try again in a few minutes.")


def check_github(repo: str, token: str) -> None:
    r = requests.get(f"https://api.github.com/repos/{repo}/actions/workflows",
                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                              "X-GitHub-Api-Version": "2022-11-28"}, timeout=30)
    if r.status_code in (401, 403, 404):
        sys.exit(f"✗ GitHub rejected GH_DISPATCH_TOKEN for {repo} (HTTP {r.status_code}). It needs access "
                 "to this repo with Actions: Read and write.")
    r.raise_for_status()
    names = {w["path"].rsplit("/", 1)[-1] for w in r.json().get("workflows", [])}
    missing = {"publish.yml", "trends.yml", "generate.yml"} - names
    if missing:
        sys.exit(f"✗ Workflows not found in {repo}: {', '.join(sorted(missing))}")
    print(f"✓ GitHub token can see the workflows of {repo}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="owner/repo (default: from the git remote)")
    ap.add_argument("--check", action="store_true", help="test both keys and show the plan; change nothing")
    a = ap.parse_args()

    gh_token = os.environ.get("GH_DISPATCH_TOKEN", "").strip()
    key = os.environ.get("CRONJOB_API_KEY", "").strip()
    if not gh_token or not key:
        sys.exit("Set GH_DISPATCH_TOKEN and CRONJOB_API_KEY first (see the top of this file).")
    repo = repo_slug(a.repo)
    cfg = load_config()
    want = desired_jobs(cfg, repo, gh_token)

    check_github(repo, gh_token)
    cj = CronJobOrg(key)
    have = {j["title"]: j for j in cj.call("GET", "/jobs").get("jobs", []) if j.get("title", "").startswith(PREFIX)}
    print(f"✓ cron-job.org API key works ({len(have)} existing code_bugs job(s))\n")

    tzname = cfg["schedule"]["timezone"]
    for j in want:
        s = j["schedule"]
        days = "every day" if s["wdays"] == [-1] else "days " + ",".join(
            k for k, v in WDAY.items() if v in s["wdays"])
        times = ", ".join(f"{h:02d}:{m:02d}" for h in s["hours"] for m in s["minutes"])
        state = "update" if j["title"] in have else "create"
        print(f"  {state:6} {j['title']:<32} {times} ({tzname}), {days}")
    stale = [t for t in have if t not in {j["title"] for j in want}]
    for t in stale:
        print(f"  delete {t}")
    if a.check:
        print("\nCheck only: nothing changed. Run without --check to apply.")
        return

    for j in want:
        if j["title"] in have:
            cj.call("PATCH", f"/jobs/{have[j['title']]['jobId']}", {"job": j})
        else:
            cj.call("PUT", "/jobs", {"job": j})
            time.sleep(13)          # PUT /jobs: at most 5 per minute
    for t in stale:
        cj.call("DELETE", f"/jobs/{have[t]['jobId']}")
    print(f"\n✓ {len(want)} job(s) in place. Watch them at https://console.cron-job.org/jobs; "
          "each run shows up in GitHub → Actions as a 'workflow_dispatch' run.")


if __name__ == "__main__":
    main()
