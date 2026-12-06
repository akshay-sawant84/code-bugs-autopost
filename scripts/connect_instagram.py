#!/usr/bin/env python3
"""Connects @code_bugs through Meta's Unified login and prints the two GitHub secrets you need.

Run it on your own computer (plain Python 3, nothing to install):

    python scripts/connect_instagram.py

You'll need, from the Meta app dashboard:
  - App ID            (App settings → Basic, or the top of the dashboard)
  - App secret        (App settings → Basic → App secret → Show)
  - Configuration ID  (Use cases → Instagram API → API setup with Unified login → your configuration)
  - Redirect URL      (the exact URL you added under "Redirect URL", e.g. your GitHub repo URL)

What happens: you open a login link, choose @code_bugs on Meta's screen, and land on your redirect
URL. You paste that page's full address back here. The script swaps the one-time code for a
never-expiring system-user token, checks it, finds your Instagram account ID, and prints:
IG_ACCESS_TOKEN and IG_USER_ID. Nothing is saved to disk.
"""
from __future__ import annotations

import getpass
import json
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

VERSION = "v25.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"


def get(url: str, **params) -> dict:
    full = f"{url}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(full, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as ex:
        try:
            err = json.loads(ex.read().decode()).get("error", {})
            msg = f"{err.get('message')} (code {err.get('code')})"
        except Exception:
            msg = str(ex)
        sys.exit(f"\n✗ Meta said: {msg}")
    except urllib.error.URLError as ex:
        sys.exit(f"\n✗ Couldn't reach Meta: {ex.reason}")


def ask(label: str, hidden: bool = False) -> str:
    while True:
        v = (getpass.getpass if hidden else input)(f"{label}: ").strip()
        if v:
            return v


def main():
    print(__doc__.split("You'll need")[0].strip().splitlines()[0])
    print("\nStep 1 of 3: details from the Meta app dashboard\n")
    app_id = ask("App ID")
    app_secret = ask("App secret (typing is hidden)", hidden=True)
    config_id = ask("Configuration ID")
    redirect = ask("Redirect URL (exactly as entered in the dashboard)")

    state = secrets.token_urlsafe(16)
    login = "https://www.facebook.com/" + VERSION + "/dialog/oauth?" + urllib.parse.urlencode({
        "client_id": app_id, "config_id": config_id, "redirect_uri": redirect,
        "response_type": "code", "override_default_response_type": "true", "state": state,
    })
    print("\nStep 2 of 3: open this link in the browser where you're logged into Facebook:\n")
    print(login)
    print("\n  → Continue, and when it asks which Instagram account, choose @code_bugs and allow.")
    print("  → You'll land on your redirect page. Its address will contain ?code=...")
    print("    (if the page looks broken or 404s, that's fine: only the address matters)\n")
    back = ask("Paste the FULL address of the page you landed on")

    q = urllib.parse.parse_qs(urllib.parse.urlparse(back).query)
    if "error" in q:
        sys.exit(f"\n✗ Login was cancelled or refused: {q.get('error_description', q['error'])[0]}")
    if q.get("state", [None])[0] != state:
        sys.exit("\n✗ That address is from a different login attempt. Run the script again and use the new link.")
    code = (q.get("code") or [None])[0]
    if not code:
        sys.exit("\n✗ No ?code= in that address. Copy the whole address bar after you allowed access.")

    print("\nStep 3 of 3: getting your token…")
    tok = get(f"{GRAPH}/oauth/access_token", client_id=app_id, client_secret=app_secret,
              redirect_uri=redirect, code=code)
    token = tok.get("access_token")
    if not token:
        sys.exit(f"\n✗ No token in Meta's reply: {tok}")

    info = get(f"{GRAPH}/debug_token", input_token=token, access_token=f"{app_id}|{app_secret}").get("data", {})
    exp = info.get("expires_at", 0)
    scopes = set(info.get("scopes") or [])
    print(f"  ✓ Token valid: {info.get('is_valid')}")
    print("  ✓ Expires: never" if not exp else
          f"  ! Expires: {datetime.fromtimestamp(exp, timezone.utc):%d %b %Y} (set the configuration's expiry to Never)")
    missing = {"instagram_basic", "instagram_content_publish"} - scopes
    if missing:
        print(f"  ! Missing permissions: {', '.join(sorted(missing))}. Add them to the configuration, then run this again.")

    accounts = get(f"{GRAPH}/me/assigned_instagram_accounts", fields="id,username",
                   access_token=token).get("data", [])
    if not accounts:
        sys.exit("\n✗ No Instagram account came with this token. Make sure the configuration includes "
                 "Instagram accounts as an asset, and pick @code_bugs on the consent screen.")
    acct = accounts[0]
    if len(accounts) > 1:
        for i, a in enumerate(accounts, 1):
            print(f"  {i}. @{a.get('username')} ({a['id']})")
        acct = accounts[int(ask("Which one is code_bugs? Number")) - 1]
    print(f"  ✓ Instagram account: @{acct.get('username')}")

    print("\n" + "=" * 70)
    print("Add these two repository secrets on GitHub")
    print("(repo → Settings → Secrets and variables → Actions → New repository secret):\n")
    print(f"  Name: IG_USER_ID\n  Value: {acct['id']}\n")
    print(f"  Name: IG_ACCESS_TOKEN\n  Value: {token}")
    print("=" * 70)
    print("\nTreat the token like a password. Close this window once the secrets are saved.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nCancelled.")
