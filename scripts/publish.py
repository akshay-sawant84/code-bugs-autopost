#!/usr/bin/env python3
"""Publishes the day's post to Instagram (Instagram API with Instagram Login).

  python scripts/publish.py check                    # test the token and account (run this first)
  python scripts/publish.py due                      # prints the slot that is due right now, if any
  python scripts/publish.py publish 2026-12-14-0830  # publish one post
  python scripts/publish.py publish 2026-12-14-0830 --dry-run

Two login types (config.yaml → instagram.login):
  unified    → new Meta apps (late 2026+): never-expiring system-user token, graph.facebook.com.
               Get the token with scripts/connect_instagram.py.
  instagram  → older apps: 60-day Instagram user token, graph.instagram.com.

Environment:
  IG_ACCESS_TOKEN    the access token (required for check/publish)
  IG_USER_ID         the Instagram account id; looked up from the token when missing
  GITHUB_REPOSITORY  owner/repo, used to build the public image URL (set automatically in Actions)
  IMAGE_SHA          commit that holds the image (defaults to the current git HEAD)

Safety:
  * never posts the same slot twice (ledger in content/published.json AND a check of recent posts)
  * refuses if the image URL isn't publicly reachable as a JPEG
  * skips (instead of posting late at night) when publishing is more than max_delay_minutes late
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

import requests

from common import (ROOT, image_path, load_config, load_ledger, load_post, post_path, save_ledger,
                    slots_on, tz)

TIMEOUT = 30
HINTS = {
    190: "The access token is invalid or expired. Generate a new one (see README, step 3) and update the IG_ACCESS_TOKEN secret.",
    10: "Permission missing. The token needs instagram_business_basic and instagram_business_content_publish.",
    200: "Permission missing. The token needs instagram_business_basic and instagram_business_content_publish.",
    4: "Rate limited by Meta. It will work again later.",
    17: "Rate limited by Meta. It will work again later.",
    32: "Rate limited by Meta. It will work again later.",
    613: "Rate limited by Meta. It will work again later.",
    9004: "Instagram could not download the image. The image URL must be public (is the repo public?).",
    36003: "Instagram rejected the image's aspect ratio. Feed images must be between 4:5 and 1.91:1.",
    9007: "The media wasn't ready yet. Try again in a minute.",
}


class PublishError(Exception):
    pass


# ── helpers ─────────────────────────────────────────────────────────

def log(msg: str) -> None:
    print(msg, flush=True)


def summary(md: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(md + "\n")


def set_output(key: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")


def full_caption(post: dict) -> str:
    tags = " ".join(post.get("hashtags") or [])
    return post["caption"].rstrip() + ("\n\n" + tags if tags else "")


def caption_key(text: str) -> str:
    return " ".join((text or "").split())[:90]


def image_url(sid: str, cfg: dict) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY") or cfg["instagram"].get("repo") or ""
    sha = os.environ.get("IMAGE_SHA")
    if not sha:
        try:
            sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                          stderr=subprocess.DEVNULL).strip()
        except Exception:
            sha = "main"
    url = cfg["instagram"]["image_url_template"].format(repo=repo, sha=sha, slot=sid)
    if "{" in url or ("{repo}" in cfg["instagram"]["image_url_template"] and not repo):
        raise PublishError("Couldn't build the image URL. Set GITHUB_REPOSITORY=owner/repo.")
    return url


class IG:
    def __init__(self, cfg: dict):
        self.token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
        if not self.token:
            raise PublishError("IG_ACCESS_TOKEN is not set.")
        ig = cfg["instagram"]
        self.login = ig.get("login", "unified")
        host = ig.get("api_host") or ("graph.facebook.com" if self.login == "unified" else "graph.instagram.com")
        self.base = f"https://{host}/{ig['api_version']}"
        self.ai_label = bool(ig.get("ai_label"))
        self.user_id = os.environ.get("IG_USER_ID", "").strip() or None

    def call(self, method: str, path: str, retry: bool = True, **params) -> dict:
        """retry=False for calls that must never be sent twice (media_publish)."""
        params["access_token"] = self.token
        url = f"{self.base}/{path.lstrip('/')}"
        tries = 3 if retry else 1
        for attempt in range(tries):
            try:
                r = requests.request(method, url, params=params if method == "GET" else None,
                                     data=params if method != "GET" else None, timeout=TIMEOUT)
            except requests.RequestException as ex:
                if attempt == tries - 1:
                    raise PublishError(f"Network error calling {path}: {ex}")
                time.sleep(5 * (attempt + 1)); continue
            try:
                body = r.json()
            except ValueError:
                body = {"raw": r.text[:300]}
            if r.ok and "error" not in body:
                return body
            err = body.get("error", {}) if isinstance(body, dict) else {}
            code = err.get("code")
            transient = r.status_code >= 500 or err.get("is_transient") or code in (1, 2)
            if transient and attempt < tries - 1:
                time.sleep(5 * (attempt + 1)); continue
            hint = HINTS.get(err.get("error_subcode")) or HINTS.get(code) or ""
            raise PublishError(f"Instagram API error on {path}: {err.get('message') or body} "
                               f"(code {code}, subcode {err.get('error_subcode')}). {hint}".strip())
        raise PublishError(f"Gave up calling {path}")

    def me(self) -> dict:
        """{'id', 'username', 'account_type'?} of the Instagram account this token publishes to."""
        if self.login == "instagram":
            d = self.call("GET", "me", fields="user_id,username,account_type")
            return {"id": str(d["user_id"]), "username": d.get("username"), "account_type": d.get("account_type")}
        if self.user_id:
            d = self.call("GET", self.user_id, fields="id,username")
            return {"id": str(d["id"]), "username": d.get("username")}
        accounts = self.call("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
        if not accounts:
            raise PublishError("This token has no Instagram account assigned. Re-run scripts/connect_instagram.py "
                               "and select @code_bugs on Meta's consent screen.")
        if len(accounts) > 1:
            names = ", ".join(f"@{a.get('username')} ({a['id']})" for a in accounts)
            raise PublishError(f"Several Instagram accounts on this token: {names}. Set the IG_USER_ID secret.")
        return {"id": str(accounts[0]["id"]), "username": accounts[0].get("username")}

    def uid(self) -> str:
        if not self.user_id:
            self.user_id = self.me()["id"]
        return self.user_id

    def recent_media(self, limit: int = 10) -> list[dict]:
        return self.call("GET", f"{self.uid()}/media", fields="id,caption,timestamp,permalink",
                         limit=limit).get("data", [])

    def find_existing(self, caption: str) -> dict | None:
        key = caption_key(caption)
        for m in self.recent_media():
            if caption_key(m.get("caption", "")) == key:
                return m
        return None


def check_image_url(url: str, wait_s: int = 120) -> None:
    deadline = time.time() + wait_s
    last = ""
    while time.time() < deadline:
        try:
            r = requests.get(url, timeout=TIMEOUT, stream=True)
            ctype = r.headers.get("content-type", "")
            r.close()
            if r.status_code == 200 and ctype.startswith("image/jpeg"):
                return
            last = f"HTTP {r.status_code}, content-type {ctype!r}"
        except requests.RequestException as ex:
            last = str(ex)
        time.sleep(10)
    raise PublishError(f"Image isn't publicly reachable as a JPEG: {url} ({last}). "
                       "Is the repo public and the image committed?")


# ── commands ────────────────────────────────────────────────────────

def needs_render(sid: str) -> bool:
    """True when the image is missing or the post JSON was committed after its image."""
    if not image_path(sid).exists():
        return True

    def commit_time(p):
        try:
            out = subprocess.check_output(["git", "log", "-1", "--format=%ct", "--", str(p)], cwd=ROOT,
                                          text=True, stderr=subprocess.DEVNULL).strip()
            return int(out) if out else None
        except Exception:
            return None

    j, i = commit_time(post_path(sid)), commit_time(image_path(sid))
    return bool(j and i and j > i)


ALERT_WINDOW_MIN = 20   # the publish workflow runs every 20 minutes, so each alert fires once


def due_slot(cfg: dict, now: datetime | None = None) -> tuple[str | None, list[str], list[str]]:
    """Returns (slot to publish now or None, log lines, alerts).

    Alerts (each fires in one run only): a scheduled post that doesn't exist on main when its
    time comes, and a post that never went out within max_delay_minutes.
    """
    now = now or datetime.now(tz(cfg))
    ledger = load_ledger()
    max_delay = cfg["schedule"].get("max_delay_minutes", 150)
    due, notes, alerts = None, [], []
    for slot in slots_on(now.date(), cfg):
        sid = slot.slot_id
        hh, mm = slot.time.split(":")
        at = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
        if post_path(sid).exists():
            post = load_post(sid)
            if post.get("publish_time"):
                hh, mm = post["publish_time"].split(":")
                at = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
        late = (now - at).total_seconds() / 60
        label = f"{sid} ({slot.series_label}: {slot.title})"
        if sid in ledger:
            notes.append(f"{label}: already published"); continue
        if not post_path(sid).exists():
            notes.append(f"{label}: not written")
            if 0 <= late < ALERT_WINDOW_MIN:
                hint = ("Merge today's trend PR (if there's none, open today's 'Trend post' run: "
                        "Claude may have found no solid news, and then this slot is simply skipped)"
                        if slot.kind == "trend"
                        else "Merge the open posts PR, or run the 'Generate posts' workflow")
                alerts.append(f"{label} should go out at {at:%H:%M} but doesn't exist on main. {hint}.")
            continue
        if load_post(sid).get("skip"):
            notes.append(f"{label}: marked skip"); continue
        if late < 0:
            notes.append(f"{label}: scheduled {at:%H:%M}"); continue
        if late > max_delay:
            notes.append(f"{label}: {int(late)} min late, skipped")
            if late < max_delay + ALERT_WINDOW_MIN:
                alerts.append(f"{label} was not published: still pending {int(late)} min after {at:%H:%M}. "
                              "Check the earlier failed runs; publish it by hand if you still want it.")
            continue
        if due is None:
            due = sid
            notes.append(f"{label}: DUE (scheduled {at:%H:%M}, now {now:%H:%M})")
        else:
            notes.append(f"{label}: due, next run")
    return due, notes, alerts


def cmd_due(a):
    cfg = load_config()
    sid, notes, alerts = due_slot(cfg)
    for n in notes or ["nothing scheduled today"]:
        log(n)
    set_output("slot", sid or "")
    set_output("render", "true" if sid and needs_render(sid) else "false")
    if alerts:
        raise PublishError(" | ".join(alerts))


def cmd_check(a):
    cfg = load_config()
    ig = IG(cfg)
    me = ig.me()
    ig.user_id = me["id"]
    log(f"✓ Token works for @{me.get('username')} (Instagram account id {me['id']}, {ig.login} login)")
    if me.get("account_type") not in ("BUSINESS", "MEDIA_CREATOR", None):
        log("! Publishing needs a Business or Creator account. Switch it in the Instagram app settings.")
    try:
        lim = ig.call("GET", f"{ig.uid()}/content_publishing_limit", fields="config,quota_usage")
        data = (lim.get("data") or [{}])[0]
        log(f"✓ Publishing quota: used {data.get('quota_usage')} of {data.get('config', {}).get('quota_total')} in 24h")
    except PublishError as ex:
        log(f"! Couldn't read the publishing quota: {ex}")
    recent = ig.recent_media(3)
    log(f"✓ Can read recent posts ({len(recent)} found)")


def cmd_publish(a):
    cfg = load_config()
    day = a.slot
    if not post_path(day).exists():
        raise PublishError(f"No post file for {day}")
    if not image_path(day).exists():
        raise PublishError(f"No image for {day}. Run: python scripts/render.py {day}")
    ledger = load_ledger()
    if day in ledger and not a.force:
        log(f"{day} was already published: {ledger[day].get('permalink')}")
        return
    post = load_post(day)
    caption = full_caption(post)
    url = image_url(day, cfg)
    log(f"Post:  {post['series_label']} · {post['title'].replace('*', '')}")
    log(f"Image: {url}")

    if a.dry_run and not os.environ.get("IG_ACCESS_TOKEN"):
        log("Dry run without a token: nothing sent. Caption below.\n" + "-" * 60 + f"\n{caption}\n" + "-" * 60)
        return

    ig = IG(cfg)
    existing = ig.find_existing(caption)
    if existing and not a.force:
        log(f"Already on Instagram ({existing.get('permalink')}). Recording it and stopping.")
        record(day, existing.get("id"), existing.get("permalink"), None)
        return
    if a.dry_run:
        check_image_url(url, wait_s=15)
        log(f"Dry run: token OK, image reachable, not a duplicate. Would publish now ({len(caption)} chars).")
        return

    check_image_url(url)
    params = {"image_url": url, "caption": caption}
    if post.get("alt_text"):
        params["alt_text"] = post["alt_text"]
    if ig.ai_label:
        params["is_ai_generated"] = "true"
    try:
        container = ig.call("POST", f"{ig.uid()}/media", **params)["id"]
    except PublishError as ex:
        if "alt_text" not in params or "alt_text" not in str(ex):
            raise
        log("! Instagram rejected alt_text for this account; posting without it.")
        params.pop("alt_text")
        container = ig.call("POST", f"{ig.uid()}/media", **params)["id"]
    log(f"Container {container} created, waiting for Instagram to process it…")
    for _ in range(30):
        st = ig.call("GET", container, fields="status_code,status")
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise PublishError(f"Instagram couldn't process the image: {st.get('status')}")
        time.sleep(4)
    else:
        raise PublishError("Instagram took too long to process the image.")

    media_id = None
    for attempt in range(3):
        try:
            media_id = ig.call("POST", f"{ig.uid()}/media_publish", retry=False,
                               creation_id=container)["id"]
            break
        except PublishError:
            time.sleep(10)
            found = ig.find_existing(caption)   # the call may have worked even though it errored
            if found:
                media_id = found["id"]; break
            if attempt == 2:
                raise
    info = ig.call("GET", media_id, fields="permalink,timestamp")
    record(day, media_id, info.get("permalink"), container)
    log(f"✓ Published {day}: {info.get('permalink')}")
    summary(f"### ✅ Published {post['series_label']}: {post['title'].replace('*', '')}\n{info.get('permalink')}\n\n![post]({url})")


def record(day: str, media_id, permalink, container) -> None:
    ledger = load_ledger()
    ledger[day] = {"media_id": media_id, "permalink": permalink, "container_id": container,
                   "published_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
    save_ledger(ledger)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    sub.add_parser("due").set_defaults(fn=cmd_due)
    p = sub.add_parser("publish"); p.add_argument("slot", help="slot id, e.g. 2026-12-14-0830")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_publish)
    a = ap.parse_args()
    try:
        a.fn(a)
    except PublishError as ex:
        log(f"✗ {ex}")
        summary(f"### ❌ Instagram publish failed\n{ex}")
        sys.exit(1)


if __name__ == "__main__":
    main()
