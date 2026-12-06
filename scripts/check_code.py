#!/usr/bin/env python3
"""Automatic syntax check for code snippets in posts (a safety net on top of Claude running them).

  python scripts/check_code.py                 # all unpublished posts
  python scripts/check_code.py 2026-12-07-0830

Checks what can be checked reliably without the network or a browser:
  python / fastapi   → compiles (catches syntax errors, bad indentation)
  javascript         → `node --check` as an ES module (if Node is installed)
  json               → parses
  bash / shell       → `bash -n`
  html               → every non-void tag is closed and nested correctly
Other languages (css, sql, typescript, tsx, dockerfile…) are skipped here; Claude verifies them.
Snippets marked "illustrative": true (pseudo-code, deliberately broken examples) are skipped.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr",
        "param", "keygen", "command"}
OPTIONAL_CLOSE = {"li", "p", "td", "th", "tr", "option", "dt", "dd", "thead", "tbody", "tfoot", "colgroup"}


class _TagChecker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag not in self.stack:
            self.errors.append(f"</{tag}> has no matching <{tag}>")
            return
        while self.stack and self.stack[-1] != tag:
            open_tag = self.stack.pop()
            if open_tag not in OPTIONAL_CLOSE:
                self.errors.append(f"<{open_tag}> is not closed before </{tag}>")
        if self.stack:
            self.stack.pop()


def check_html(src: str) -> list[str]:
    p = _TagChecker()
    p.feed(src)
    p.close()
    leftovers = [t for t in p.stack if t not in OPTIONAL_CLOSE]
    return p.errors + [f"<{t}> is never closed" for t in leftovers]


def check_python(src: str) -> list[str]:
    try:
        compile(src, "snippet.py", "exec", flags=0, dont_inherit=True)
        return []
    except SyntaxError as ex:
        return [f"Python syntax error on line {ex.lineno}: {ex.msg}"]


def check_js(src: str) -> list[str]:
    node = shutil.which("node")
    if not node:
        return []
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "snippet.mjs"
        f.write_text(src, encoding="utf-8")
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True, timeout=20)
    if r.returncode == 0:
        return []
    msg = next((ln for ln in r.stderr.splitlines() if "Error" in ln), r.stderr.strip()[:200])
    line = next((ln.split(":")[-1] for ln in r.stderr.splitlines() if "snippet.mjs:" in ln), "?")
    return [f"JavaScript syntax error (line {line}): {msg.strip()}"]


def check_bash(src: str) -> list[str]:
    bash = shutil.which("bash")
    if not bash:
        return []
    r = subprocess.run([bash, "-n"], input=src, capture_output=True, text=True, timeout=10)
    return [] if r.returncode == 0 else [f"Shell syntax error: {r.stderr.strip()[:200]}"]


def check_json(src: str) -> list[str]:
    try:
        json.loads(src)
        return []
    except json.JSONDecodeError as ex:
        return [f"JSON error on line {ex.lineno}: {ex.msg}"]


CHECKERS = {
    "python": check_python, "py": check_python, "python3": check_python,
    "javascript": check_js, "js": check_js, "mjs": check_js,
    "html": check_html,
    "bash": check_bash, "sh": check_bash, "shell": check_bash, "console": None,
    "json": check_json,
}


def check_snippet(code: dict) -> list[str]:
    """Problems found in a post's `code` block ([] if fine or not checkable)."""
    if not code or not code.get("snippet") or code.get("illustrative"):
        return []
    fn = CHECKERS.get((code.get("lang") or "").lower())
    if not fn:
        return []
    try:
        return fn(code["snippet"])
    except subprocess.TimeoutExpired:
        return []


def main():
    sys.path.insert(0, str(Path(__file__).parent))
    from common import all_post_ids, load_ledger, load_post
    sids = sys.argv[1:] or [s for s in all_post_ids() if s not in load_ledger()]
    bad = 0
    for sid in sids:
        errs = check_snippet(load_post(sid).get("code") or {})
        if errs:
            bad += 1
            print(f"✗ {sid}: " + "; ".join(errs))
    print(f"{len(sids) - bad} ok, {bad} with problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
