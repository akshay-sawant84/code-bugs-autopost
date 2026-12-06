#!/usr/bin/env python3
"""Refreshes the long-lived Instagram token (valid 60 days; refreshing resets it to 60 days).

Reads IG_ACCESS_TOKEN, writes the new token to the file given with --out (never to the log).
The refresh-token workflow then saves it back into the repo secret.
"""
import argparse
import os
import sys

import requests

from common import load_config

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
a = ap.parse_args()

if load_config()["instagram"].get("login", "unified") != "instagram":
    print("✓ Nothing to do: Unified-login tokens never expire.")
    sys.exit(0)

token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
if not token:
    sys.exit("IG_ACCESS_TOKEN is not set")
r = requests.get("https://graph.instagram.com/refresh_access_token",
                 params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=30)
body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
if not r.ok or "access_token" not in body:
    msg = body.get("error", {}).get("message") or r.text[:200]
    sys.exit(f"Refresh failed: {msg}\nIf the token already expired, create a new one (README, step 3).")
new = body["access_token"]
if os.environ.get("GITHUB_ACTIONS"):
    print(f"::add-mask::{new}")
with open(a.out, "w") as f:
    f.write(new)
print(f"✓ Token refreshed, valid for {int(body.get('expires_in', 0)) // 86400} more days")
