"""Shared helpers: paths, config, syllabus and the posting calendar.

Every post has a slot id: "<date>-<HHMM>", e.g. 2026-12-14-0830.
Files: content/posts/<slot>.json → content/images/<slot>.jpg. Ledger: content/published.json.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"
SYLLABUS_PATH = ROOT / "curriculum" / "syllabus.yaml"
POSTS_DIR = ROOT / "content" / "posts"
IMAGES_DIR = ROOT / "content" / "images"
LEDGER_PATH = ROOT / "content" / "published.json"

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
TIP_KIND = {"ai_tools": "ai_tip", "claude": "claude_tip"}
TIP_TRACK = {"ai_tip": "AI Tools", "claude_tip": "Claude"}
TREND = {
    "news": {"track": "Tech News", "label": "TECH NEWS", "title": "This week in tech"},
    "dev": {"track": "Dev Trends", "label": "DEV TRENDS", "title": "Trending for developers this week"},
}
# Kinds Claude writes in the weekly batch vs. on the day itself (trends need fresh news)
LEARNING_KINDS = {"lesson", "concept", "cheatsheet"}
WEEKLY_KINDS = LEARNING_KINDS | {"ai_tip", "claude_tip"}
LEVELS = ["beginner", "intermediate", "advanced", "expert"]
SAME_DAY_KINDS = {"trend"}


def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def load_syllabus() -> dict:
    return yaml.safe_load(SYLLABUS_PATH.read_text(encoding="utf-8"))


def tz(cfg: dict) -> ZoneInfo:
    return ZoneInfo(cfg["schedule"]["timezone"])


def now_local(cfg: dict) -> datetime:
    return datetime.now(tz(cfg))


def today_local(cfg: dict) -> date:
    return now_local(cfg).date()


def as_date(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def slot_id(d: date | str, hhmm: str) -> str:
    return f"{as_date(d).isoformat()}-{hhmm.replace(':', '')}"


def slot_date(sid: str) -> str:
    return sid[:10]


@dataclass
class Slot:
    slot_id: str
    date: str
    time: str                # "08:30", local time
    kind: str                # lesson | concept | cheatsheet | ai_tip | claude_tip | trend
    number: int              # position within its track (or tip/trend count)
    total: int               # size of the track (0 for tips/trends)
    series_label: str        # "JAVASCRIPT 12/34" / "AI TIP 3" / "TECH NEWS · 15 DEC"
    track: str
    title: str
    subtopics: list = field(default_factory=list)
    accent: str = "#22d3ee"
    code_lang: str = "text"
    code_file: str = "snippet"
    stream: str = ""
    focus: str = ""          # trends: news | dev
    level: str = ""          # learning posts: beginner | intermediate | advanced | expert
    code_required: bool = False   # lessons and most concepts must include a code snippet
    next_up: str = ""        # footer teaser for the following post

    def to_dict(self) -> dict:
        return asdict(self)


def weekly_slots(cfg: dict) -> dict[str, list[dict]]:
    """{'mon': [slot, ...sorted by time], ...}"""
    out: dict[str, list[dict]] = {d: [] for d in WEEKDAYS}
    for s in cfg["schedule"]["slots"]:
        for d in s["days"]:
            out[d].append(s)
    for d in out:
        out[d].sort(key=lambda s: s["time"])
    return out


def _when(a: Slot, b: Slot) -> str:
    da, db = as_date(a.date), as_date(b.date)
    if da == db:
        return "Tonight" if b.time >= "17:00" else "Later today"
    if db - da == timedelta(days=1):
        return "Tomorrow"
    return db.strftime("%A")


def build_calendar(cfg: dict | None = None, syl: dict | None = None, until: date | None = None) -> list[Slot]:
    """Maps every posting slot (from start_date) to what gets posted.

    Deterministic: same config + syllabus → same calendar. Learning items are used once,
    in order; if one stream runs out, its slots continue with the other stream. Tip pools
    start over when they run out. Without `until`, the calendar ends on the day the last
    learning item goes out.
    """
    cfg = cfg or load_config()
    syl = syl or load_syllabus()
    sch = cfg["schedule"]
    start = as_date(sch["start_date"])
    skip = {as_date(d) for d in (sch.get("skip_dates") or [])}
    by_day = weekly_slots(cfg)
    tracks = syl["tracks"]
    streams: dict[str, list] = syl["streams"]
    totals: dict[str, int] = {}
    for items in streams.values():
        for it in items:
            totals[it["track"]] = totals.get(it["track"], 0) + 1
    pools = {"ai_tip": syl.get("ai_tools") or [], "claude_tip": syl.get("claude") or []}

    pos = {name: 0 for name in streams}
    track_n: dict[str, int] = {}
    counts = {"ai_tip": 0, "claude_tip": 0, "trend_news": 0, "trend_dev": 0}
    remaining = lambda: sum(len(v) - pos[k] for k, v in streams.items())
    hard_stop = until or start + timedelta(days=3 * 365)

    slots: list[Slot] = []
    d = start
    while d <= hard_stop:
        if until is None and remaining() == 0:
            break
        if d not in skip:
            for s in by_day[WEEKDAYS[d.weekday()]]:
                sid = slot_id(d, s["time"])
                typ = s["type"]
                if typ == "path":
                    name = s.get("stream") or next(iter(streams))
                    if name not in streams or pos[name] >= len(streams[name]):
                        left = [k for k in streams if pos[k] < len(streams[k])]
                        if not left:
                            continue
                        name = max(left, key=lambda k: len(streams[k]) - pos[k])
                    it = streams[name][pos[name]]
                    pos[name] += 1
                    tr = it["track"]
                    track_n[tr] = track_n.get(tr, 0) + 1
                    t = tracks[tr]
                    kind = it.get("type", "lesson")
                    slots.append(Slot(
                        slot_id=sid, date=d.isoformat(), time=s["time"], kind=kind,
                        number=track_n[tr], total=totals[tr],
                        series_label=f"{tr.upper()} {track_n[tr]}/{totals[tr]}", track=tr,
                        title=it["title"], subtopics=list(it.get("subtopics", [])),
                        accent=t["color"], code_lang=t["lang"], code_file=t["file"], stream=name,
                        level=it.get("level", ""),
                        code_required=kind in ("lesson", "concept") and it.get("code") != "optional"))
                elif typ in TIP_KIND:
                    kind = TIP_KIND[typ]
                    pool = pools[kind]
                    if not pool:
                        continue
                    topic = pool[counts[kind] % len(pool)]
                    counts[kind] += 1
                    tr = TIP_TRACK[kind]
                    label = ("AI TIP" if kind == "ai_tip" else "CLAUDE TIP") + f" {counts[kind]}"
                    t = tracks[tr]
                    slots.append(Slot(
                        slot_id=sid, date=d.isoformat(), time=s["time"], kind=kind, number=counts[kind],
                        total=0, series_label=label, track=tr, title=topic, accent=t["color"],
                        code_lang=t["lang"], code_file=t["file"]))
                elif typ == "trends":
                    focus = s.get("focus", "news")
                    meta = TREND[focus]
                    counts[f"trend_{focus}"] += 1
                    t = tracks[meta["track"]]
                    slots.append(Slot(
                        slot_id=sid, date=d.isoformat(), time=s["time"], kind="trend",
                        number=counts[f"trend_{focus}"], total=0,
                        series_label=f"{meta['label']} · {d.strftime('%d %b').upper()}",
                        track=meta["track"], title=meta["title"], accent=t["color"],
                        code_lang="text", code_file="notes.txt", focus=focus))
        d += timedelta(days=1)

    for a, b in zip(slots, slots[1:]):
        a.next_up = f"{_when(a, b)} · {b.title}"
    return slots


def calendar_index(cfg=None, syl=None, until: date | None = None) -> dict[str, Slot]:
    return {s.slot_id: s for s in build_calendar(cfg, syl, until)}


def slot_for(sid: str, cfg=None, syl=None) -> Slot | None:
    return calendar_index(cfg, syl, until=as_date(slot_date(sid)) + timedelta(days=3)).get(sid)


def slots_on(day: date | str, cfg=None, syl=None) -> list[Slot]:
    day = as_date(day)
    return [s for s in build_calendar(cfg, syl, until=day + timedelta(days=3)) if s.date == day.isoformat()]


def post_path(sid: str) -> Path:
    return POSTS_DIR / f"{sid}.json"


def image_path(sid: str) -> Path:
    return IMAGES_DIR / f"{sid}.jpg"


def load_post(sid: str) -> dict:
    return json.loads(post_path(sid).read_text(encoding="utf-8"))


def save_post(sid: str, post: dict) -> None:
    post_path(sid).write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def all_post_ids() -> list[str]:
    return sorted(p.stem for p in POSTS_DIR.glob("*.json"))


def load_ledger() -> dict:
    if LEDGER_PATH.exists():
        return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    return {}


def save_ledger(ledger: dict) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")
