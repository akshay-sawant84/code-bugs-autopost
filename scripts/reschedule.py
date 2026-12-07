#!/usr/bin/env python3
"""Moves already-written posts to their slots in the CURRENT calendar.

Run after changing the syllabus order or the weekly slots (the "Reschedule posts" workflow does
this for you, then re-renders and commits). Safe to run twice: posts already in the right slot
are left alone. Published posts are never touched.

What it does for each unpublished post:
  1. works out which topic it is (from its label, e.g. "PYTHON 3/23" or "AI TIP 1")
  2. finds that topic's slot in the current calendar and moves the post (and drops its old image)
  3. updates slot, label, track, colour and the "next up" footer
  4. rewrites the caption's "👉 Follow @code_bugs: …" line and the label inside caption/alt text
Then run: validate.py --upcoming --fix, render.py --upcoming, plan.py calendar.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import timedelta

from common import (IMAGES_DIR, LEARNING_KINDS, POSTS_DIR, all_post_ids, as_date, build_calendar,
                    load_config, load_ledger, load_post, post_path, save_post, today_local)

# Topic order per track in earlier versions of the syllabus. Posts written earlier carry labels
# like "WEB 2/3", "HTML 7/9" or "PYTHON 5/23" that refer to these lists: [track, [titles...]].
LEGACY = [
 ["HTML", ["What is HTML + your first page", "Headings & text", "Links & images", "Lists & tables", "Forms & inputs", "Semantic HTML & accessibility"]],
 ["Web", ["How the web works", "HTTP methods & status codes", "What happens when you type a URL"]],
 ["CSS", ["Adding CSS & selectors", "Specificity & the cascade", "The box model", "Units: px, rem, em, %, vw", "Display & position", "z-index & stacking context", "Flexbox", "CSS Grid", "Flexbox vs Grid: when to use which", "Responsive design & media queries", "Transitions & animations", "CSS variables & dark mode"]],
 ["JavaScript", ["What is JavaScript & where it runs", "let, const & var", "Hoisting & the temporal dead zone", "Data types & typeof", "Primitive vs reference types", "== vs === and type coercion", "Conditionals & loops", "Functions & arrow functions", "Scope & closures", "The this keyword", "Array methods: map, filter, reduce", "Objects & JSON", "Destructuring, spread & rest", "Shallow vs deep copy", "Optional chaining & nullish coalescing", "Prototypes & classes", "The DOM: select & update elements", "Events & addEventListener", "Event bubbling & delegation", "XSS: why innerHTML can be dangerous", "Debouncing", "Throttling", "Cookies vs localStorage vs sessionStorage", "Sync vs async & the event loop", "Microtasks vs macrotasks", "Promises", "async / await & error handling", "Promise.all vs allSettled vs race vs any", "fetch & calling APIs", "CORS explained", "ES modules", "Higher-order functions & currying", "Memoization", "Pure functions & immutability"]],
 ["TypeScript", ["Why TypeScript + basic types", "Interfaces & type aliases", "Typing functions & generics", "Type narrowing", "TypeScript in a real project"]],
 ["React", ["What is React + your first component", "JSX explained", "Props", "State with useState", "Events & conditional rendering", "Lists & keys", "Forms in React", "Virtual DOM & reconciliation", "Why components re-render", "useEffect & fetching data", "useRef & Context", "useMemo vs useCallback", "Custom hooks"]],
 ["Next.js", ["What is Next.js + the App Router", "Routing & layouts", "Server vs Client Components", "Dynamic routes", "Fetching data", "SSR vs SSG vs ISR", "Server Actions & forms", "Loading, error & not-found pages", "Route handlers (API routes)", "SEO, images & deploying"]],
 ["Git", ["Terminal basics every dev needs", "Git basics: init, add, commit", "Branches & merging", "GitHub: push, pull & pull requests", "Merge vs rebase"]],
 ["Node.js", ["What is Node.js", "How Node handles thousands of requests", "npm, package.json & semver", "Modules: CommonJS vs ESM", "Files with fs & path", "Express basics: routes", "Middleware explained", "REST API design", "Build a CRUD REST API", "Validation & error handling", "Environment variables & secrets", "Authentication vs authorization", "Sessions vs JWT", "Password hashing & JWT login", "HTTPS & TLS in simple words", "Deploying a Node app"]],
 ["DevOps", ["Docker: containers vs VMs", "A Dockerfile for your app", "docker compose: app + Postgres", "CI/CD explained"]],
 ["System Design", ["Caching", "Rate limiting", "Load balancing & scaling", "WebSockets vs polling vs SSE"]],
 ["Python", ["Your first Python program", "Variables & data types", "Strings & f-strings", "Lists & tuples", "Dictionaries & sets", "Mutable vs immutable", "Conditionals & match", "Loops: for, while, enumerate, zip", "Functions, *args & **kwargs", "Scope & the LEGB rule", "Comprehensions", "Modules, pip & virtual environments", "Files with pathlib, JSON & CSV", "Exceptions", "Classes & OOP", "Dunder (magic) methods", "Dataclasses & type hints", "is vs ==", "Iterators & generators", "Decorators", "Context managers", "The GIL: threads vs processes vs asyncio", "async / await with asyncio"]],
 ["Databases", ["What is a database? SQL vs NoSQL", "Primary keys, foreign keys & relationships", "Normalization in plain words", "Indexes: why queries get fast", "Transactions & ACID", "SQL injection & parameterized queries", "The N+1 query problem"]],
 ["PostgreSQL", ["Getting started: psql & your first database", "CREATE TABLE & data types", "INSERT, UPDATE, DELETE & RETURNING", "SELECT, WHERE, ORDER BY, LIMIT", "GROUP BY & HAVING", "JOINs: inner vs left", "Constraints", "Indexes & EXPLAIN ANALYZE", "Transactions in practice", "Window functions", "Pagination: OFFSET vs keyset", "JSONB"]],
 ["FastAPI", ["Hello FastAPI", "Path & query parameters", "Request bodies with Pydantic", "Response models & HTTPException", "Dependency injection", "Build a CRUD API", "Connect a database with SQLModel", "Sync vs async endpoints", "Auth with OAuth2 & JWT", "Middleware, CORS & background tasks", "Testing with pytest & TestClient", "Project structure & deploying with Docker"]],
 ["HTML", ["What is HTML + your first page", "How the web works", "Headings & text", "Links & images", "Lists & tables", "Forms & inputs", "HTTP methods & status codes", "Semantic HTML & accessibility", "What happens when you type a URL"]],
 ["JavaScript", ["What is JavaScript & where it runs", "let, const & var", "Hoisting & the temporal dead zone", "Data types & typeof", "Primitive vs reference types", "== vs === and type coercion", "Conditionals & loops", "Functions & arrow functions", "The call stack & recursion", "Scope & closures", "The this keyword", "Array methods: map, filter, reduce", "Objects & JSON", "Destructuring, spread & rest", "Shallow vs deep copy", "Optional chaining & nullish coalescing", "Prototypes & classes", "The DOM: select & update elements", "Events & addEventListener", "Event bubbling & delegation", "XSS: why innerHTML can be dangerous", "Debouncing", "Throttling", "Cookies vs localStorage vs sessionStorage", "Sync vs async & the event loop", "Microtasks vs macrotasks", "Promises", "async / await & error handling", "Promise.all vs allSettled vs race vs any", "fetch & calling APIs", "CORS explained", "ES modules", "Higher-order functions & currying", "Memoization", "Memory leaks & garbage collection", "Pure functions & immutability"]],
 ["Node.js", ["What is Node.js", "How Node handles thousands of requests", "npm, package.json & semver", "Modules: CommonJS vs ESM", "Files with fs & path", "Express basics: routes", "Middleware explained", "REST API design", "REST vs GraphQL", "Build a CRUD REST API", "Validation & error handling", "Environment variables & secrets", "Authentication vs authorization", "Sessions vs JWT", "Password hashing & JWT login", "HTTPS & TLS in simple words", "Deploying a Node app"]],
 ["Databases", ["What is a database? SQL vs NoSQL", "Primary keys, foreign keys & relationships", "Normalization in plain words", "Indexes: why queries get fast", "Transactions & ACID", "SQL injection & parameterized queries"]],
 ["FastAPI", ["Hello FastAPI", "Path & query parameters", "Request bodies with Pydantic", "Response models & HTTPException", "Dependency injection", "Build a CRUD API", "Connect a database with SQLModel", "The N+1 query problem", "Sync vs async endpoints", "Auth with OAuth2 & JWT", "Middleware, CORS & background tasks", "Testing with pytest & TestClient", "Project structure & deploying with Docker"]],
 ["System Design", ["Caching", "Rate limiting", "Load balancing & scaling", "Message queues & background jobs", "Database replication & sharding", "Monolith vs microservices", "WebSockets vs polling vs SSE"]]
]

CTA_RE = re.compile(r"^👉 Follow @code_bugs.*$", re.M)
STALE_SENTENCES = [
    "Every evening this week: Python from zero. Mornings stay on web development.\n\n",
    "Every evening this week: Python from zero. Mornings stay on web development.",
]


def parse_label(label: str):
    """'PYTHON 5/23' → ('PYTHON', 5, 23); 'AI TIP 1' → ('AI TIP', 1, 0); trends → None."""
    m = re.fullmatch(r"(.+?) (\d+)/(\d+)", label.strip())
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3))
    m = re.fullmatch(r"(AI TIP|CLAUDE TIP) #?(\d+)", label.strip())
    if m:
        return m.group(1), int(m.group(2)), 0
    return None


def legacy_title(track_upper: str, n: int, total: int):
    """(track, title) of the n-th topic of an earlier version of a track, or None."""
    for name, titles in LEGACY:
        if name.upper() == track_upper and len(titles) == total and 1 <= n <= total:
            return name, titles[n - 1]
    return None


def cta_line(next_up: str) -> str:
    when, _, title = next_up.partition(" · ")
    return f"👉 Follow @code_bugs: {when.lower()}, {title}" if title else "👉 Follow @code_bugs for the next one"


def main():
    cfg = load_config()
    ledger = load_ledger()
    cal = build_calendar(cfg, until=as_date(cfg["schedule"]["start_date"]) + timedelta(days=3 * 365))
    cal = [s for s in cal if True]
    by_slot = {s.slot_id: s for s in cal}
    learning = [s for s in cal if s.kind in LEARNING_KINDS]
    by_key = {(s.track, s.title): s for s in learning}
    titles = [s.title for s in learning]
    by_title = {s.title: s for s in learning if titles.count(s.title) == 1}   # unique titles only
    by_tip = {(s.kind, s.number): s for s in cal if s.kind in ("ai_tip", "claude_tip")}
    by_label = {s.series_label.upper(): s for s in learning}   # labels of the current calendar

    plan, problems = [], []
    for sid in all_post_ids():
        if sid in ledger:
            continue
        post = load_post(sid)
        label = post.get("series_label", "")
        here = by_slot.get(sid)
        if here and here.series_label == label and here.kind == post.get("kind"):
            target = here                                   # already in the right place
        else:
            parsed = parse_label(label)
            target = None
            if post.get("kind") == "trend":
                problems.append(f"{sid}: trend post; trend posts are tied to their date, left as is")
                continue
            if parsed and parsed[0] in ("AI TIP", "CLAUDE TIP"):
                kind = "ai_tip" if parsed[0] == "AI TIP" else "claude_tip"
                target = by_tip.get((kind, parsed[1]))
            elif parsed and label.strip().upper() in by_label:
                target = by_label[label.strip().upper()]   # e.g. after a start_date change
            elif parsed:
                hit = legacy_title(parsed[0], parsed[1], parsed[2])
                if hit:
                    track, title = hit
                    target = by_key.get((track, title)) or by_title.get(title)
            if target is None:
                problems.append(f"{sid}: couldn't place '{label}' in the new calendar, left as is")
                continue
        plan.append((sid, post, target))

    taken = {}
    for sid, post, t in plan:
        if t.slot_id in taken and taken[t.slot_id] != sid:
            sys.exit(f"✗ Two posts want slot {t.slot_id}: {taken[t.slot_id]} and {sid}. Nothing was changed.")
        if t.slot_id in ledger:
            sys.exit(f"✗ {sid} would move onto already-published slot {t.slot_id}. Nothing was changed.")
        taken[t.slot_id] = sid

    # two phases so a move never overwrites a post that still has to move
    for sid, post, t in plan:
        post_path(sid).unlink()
        if sid != t.slot_id:
            (IMAGES_DIR / f"{sid}.jpg").unlink(missing_ok=True)
    moved = 0
    today = today_local(cfg).isoformat()
    for sid, post, t in plan:
        old_label = post.get("series_label", "")
        old = parse_label(old_label)
        new = parse_label(t.series_label)
        cap, alt = post.get("caption", ""), post.get("alt_text", "")
        if old and new and old_label != t.series_label and old[2] and new[2]:
            for name in {n for n, _ in LEGACY} | {t.track}:
                if name.upper() == old[0]:
                    cap = cap.replace(f"{name} {old[1]}/{old[2]}", f"{t.track} {new[1]}/{new[2]}")
                    alt = alt.replace(f"{name} {old[1]} of {old[2]}", f"{t.track} {new[1]} of {new[2]}")
        for s in STALE_SENTENCES:
            cap = cap.replace(s, "")
        cap = CTA_RE.sub(cta_line(t.next_up), cap)
        post.update(slot=t.slot_id, kind=t.kind, series_label=t.series_label, track=t.track,
                    accent=t.accent, next_up=t.next_up, level=t.level, caption=cap, alt_text=alt)
        save_post(t.slot_id, post)
        if sid != t.slot_id or old_label != t.series_label:
            moved += 1
            note = "  (date has passed: it won't go out)" if t.date < today else ""
            print(f"  {sid}  {old_label:<16} →  {t.slot_id}  {t.series_label}{note}")
    print(f"\n✓ {moved} post(s) moved or relabelled, {len(plan) - moved} already in place.")
    for p in problems:
        print("  !", p)
    print("Next: python scripts/validate.py --upcoming --fix && python scripts/render.py --upcoming")


if __name__ == "__main__":
    main()
