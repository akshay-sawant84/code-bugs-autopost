#!/usr/bin/env python3
"""Renders post JSON into a 1080x1350 JPEG (the tallest size Instagram's API accepts).

  python scripts/render.py 2026-12-14-0830          # one post (slot id)
  python scripts/render.py --upcoming               # every unpublished post from today on
  python scripts/render.py --all --theme light --out /tmp/x   # everything, other theme (preview)
  python scripts/render.py --file samples/trend-example.json --out /tmp/x

If text doesn't fit, the layout shrinks slightly (down to 85%). If it still doesn't fit
the render fails with a clear message, so an overflowing post is never published.
"""
from __future__ import annotations

import argparse
import html
import io
import re
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from PIL import Image
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

from common import (IMAGES_DIR, ROOT, all_post_ids, load_config, load_ledger, load_post, slot_date,
                    today_local)

W, H = 1080, 1350
FIT_STEPS = [1.0, 0.96, 0.92, 0.89, 0.86]
PYG_STYLE = "night-owl"
WRAP_LANGS = {"text", "plaintext", "prompt", "markdown", "md"}


class RenderError(Exception):
    pass


def inline(text: str) -> str:
    """Escapes text, then supports `code` and **bold**."""
    t = html.escape(text or "", quote=False)
    t = re.sub(r"`([^`]+)`", r'<code class="inl">\1</code>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t


def title_html(text: str) -> str:
    """*word* in a title gets the brand gradient."""
    t = html.escape(text or "", quote=False)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    return re.sub(r"\*([^*]+)\*", r'<span class="hl">\1</span>', t)


def code_block(code: dict | None):
    if not code or not code.get("snippet", "").strip():
        return None, 0, False
    snippet = code["snippet"].rstrip("\n").expandtabs(2)
    lang = (code.get("lang") or "text").lower()
    wrap = lang in WRAP_LANGS or bool(code.get("wrap"))
    try:
        lexer = TextLexer() if lang in WRAP_LANGS else get_lexer_by_name(lang)
    except ClassNotFound:
        lexer = TextLexer()
    out = highlight(snippet, lexer, HtmlFormatter(nowrap=True, style=PYG_STYLE))
    return out.rstrip("\n"), snippet.count("\n") + 1, wrap


def build_html(post: dict, cfg: dict, theme: str) -> str:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=False)
    tpl = env.get_template("post.html.j2")
    code_html, code_lines, code_wrap = code_block(post.get("code"))
    tip = post.get("tip") or {}
    pyg_css = HtmlFormatter(style=PYG_STYLE).get_style_defs(".hlc")
    pyg_css = re.sub(r"\.hlc \{[^}]*background[^}]*\}", "", pyg_css)  # keep our card background
    pyg_css = re.sub(r"^pre \{.*$", "", pyg_css, flags=re.M)
    return tpl.render(
        fonts=(ROOT / "assets" / "fonts").as_uri(),
        avatar=(ROOT / "brand" / "avatar-post.png").as_uri(),
        theme=theme,
        accent=post.get("accent", "#22d3ee"),
        handle=cfg["brand"]["handle"],
        cta=html.escape(cfg["brand"].get("cta", "Save this for later")),
        series_label=html.escape(post["series_label"]),
        track=html.escape(post["track"]),
        level=post.get("level", "") if post.get("kind") in ("lesson", "concept", "cheatsheet") else "",
        kind_label={"lesson": "Lesson", "concept": "Concept", "cheatsheet": "Cheat sheet"}.get(post.get("kind"), ""),
        table=[[inline(r[0]), inline(r[1])] for r in (post.get("table") or []) if isinstance(r, list) and len(r) == 2],
        items=[{"tag": html.escape(it.get("tag", "")), "headline": inline(it.get("headline", "")),
                "why": inline(it.get("why", ""))} for it in post.get("items") or []],
        title_html=title_html(post["title"]),
        subtitle_html=inline(post.get("subtitle", "")),
        points_html=[inline(p) for p in post.get("points", [])],
        code_html=code_html, code_lines=code_lines, code_wrap=code_wrap,
        code_file=html.escape((post.get("code") or {}).get("file", "")),
        tip_label=html.escape(tip.get("label", "Pro tip")),
        tip_html=inline(tip.get("text", "")),
        next_up=html.escape(post.get("next_up", "")),
        pygments_css=pyg_css,
    )


OVERFLOW_JS = """() => {
  const problems = [];
  const c = document.getElementById('content');
  if (c.scrollHeight > c.clientHeight + 1) problems.push(`content is ${c.scrollHeight - c.clientHeight}px too tall`);
  const code = document.getElementById('code');
  if (code && code.scrollWidth > code.clientWidth + 1) {
    // find the widest line to make the error useful
    problems.push(`a code line is too wide (${code.scrollWidth}px > ${code.clientWidth}px)`);
  }
  const t = document.querySelector('.title');
  const lines = Math.round(t.getBoundingClientRect().height / parseFloat(getComputedStyle(t).lineHeight));
  if (lines > 3) problems.push(`title wraps to ${lines} lines (max 3)`);
  return problems;
}"""


def render_posts(days: list[str], theme: str | None = None, out_dir: Path | None = None,
                 quiet: bool = False, posts: dict[str, dict] | None = None) -> dict[str, list[str]]:
    """Renders posts. Returns {date: [problems]} for any post that could not fit."""
    from playwright.sync_api import sync_playwright

    cfg = load_config()
    theme = theme or cfg["brand"].get("theme", "dark")
    out_dir = out_dir or IMAGES_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    failures: dict[str, list[str]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        tmp = ROOT / "templates" / ".render.html"
        for day in days:
            post = (posts or {}).get(day) or load_post(day)
            tmp.write_text(build_html(post, cfg, theme), encoding="utf-8")
            page.goto(tmp.as_uri())
            page.evaluate("document.fonts.ready")
            problems = []
            for fit in FIT_STEPS:
                page.evaluate(f"document.documentElement.style.setProperty('--fit', '{fit}')")
                problems = page.evaluate(OVERFLOW_JS)
                if not problems:
                    break
            if problems:
                failures[day] = problems
                if not quiet:
                    print(f"✗ {day}: doesn't fit even at {int(FIT_STEPS[-1]*100)}%: " + "; ".join(problems))
                continue
            png = page.screenshot(type="png", clip={"x": 0, "y": 0, "width": W, "height": H})
            img = Image.open(io.BytesIO(png)).convert("RGB")
            dest = out_dir / f"{day}.jpg"
            img.save(dest, "JPEG", quality=92, optimize=True, subsampling=0)
            if not quiet:
                note = "" if fit == 1.0 else f" (scaled to {int(fit*100)}%)"
                shown = dest.relative_to(ROOT) if dest.is_relative_to(ROOT) else dest
                print(f"✓ {day} → {shown}{note}")
        tmp.unlink(missing_ok=True)
        browser.close()
    return failures


def upcoming_days() -> list[str]:
    """Slot ids of unpublished posts dated today or later."""
    cfg = load_config()
    today = today_local(cfg).isoformat()
    ledger = load_ledger()
    return [s for s in all_post_ids() if slot_date(s) >= today and s not in ledger]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dates", nargs="*")
    ap.add_argument("--upcoming", action="store_true", help="all unpublished posts from today on")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--theme", choices=["dark", "light"])
    ap.add_argument("--out", type=Path, help="write somewhere else (for previews)")
    ap.add_argument("--file", type=Path, action="append", help="render a JSON file that isn't in content/posts")
    a = ap.parse_args()
    if a.file:
        import json
        posts = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in a.file}
        failures = render_posts(list(posts), theme=a.theme, out_dir=a.out or Path("."), posts=posts)
        sys.exit(1 if failures else 0)
    days = a.dates
    if a.upcoming:
        days += upcoming_days()
    if a.all:
        days += all_post_ids()
    days = sorted(set(days))
    if not days:
        print("Nothing to render.")
        return
    failures = render_posts(days, theme=a.theme, out_dir=a.out)
    if failures:
        print(f"\n{len(failures)} post(s) need shorter text. Trim points, the tip, or the code, then render again.")
        sys.exit(1)


if __name__ == "__main__":
    main()
