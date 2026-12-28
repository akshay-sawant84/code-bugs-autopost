"""Offline tests: planner, validator and the Instagram publisher (with a fake API)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import common  # noqa: E402
import publish  # noqa: E402
import validate  # noqa: E402


class FakeResp:
    def __init__(self, body, status=200, ctype="application/json"):
        self._b, self.status_code, self.headers = body, status, {"content-type": ctype}
        self.ok = status < 400
        self.text = json.dumps(body)

    def json(self):
        return self._b

    def close(self):
        pass


class FakeInstagram:
    """Just enough of graph.instagram.com for publish.py."""

    def __init__(self, fail_publish_once=False):
        self.media = []          # published posts, newest first
        self.calls = []
        self.fail_publish_once = fail_publish_once
        self.pending = {}

    def request(self, method, url, params=None, data=None, timeout=None):
        p = params or data or {}
        self.hosts = getattr(self, "hosts", set()) | {url.split("/")[2]}
        path = url.split("/v25.0/")[1]
        self.calls.append((method, path))
        if path == "me":
            return FakeResp({"user_id": "1784", "username": "code_bugs", "account_type": "MEDIA_CREATOR"})
        if path == "me/assigned_instagram_accounts":
            return FakeResp({"data": [{"id": "1784", "username": "code_bugs"}]})
        if path == "1784/media" and method == "GET":
            return FakeResp({"data": self.media})
        if path == "1784/media" and method == "POST":
            assert p["image_url"].endswith(".jpg") and p["caption"] and p["alt_text"]
            cid = f"c{len(self.pending) + 1}"
            self.pending[cid] = p["caption"]
            return FakeResp({"id": cid})
        if path.startswith("c") and method == "GET":
            return FakeResp({"status_code": "FINISHED", "status": "Finished"})
        if path == "1784/media_publish":
            cap = self.pending[p["creation_id"]]
            mid = f"m{len(self.media) + 1}"
            self.media.insert(0, {"id": mid, "caption": cap, "permalink": f"https://instagram.com/p/{mid}"})
            if self.fail_publish_once:          # succeeded on Instagram's side, but we got an error
                self.fail_publish_once = False
                return FakeResp({"error": {"message": "timeout", "code": 2, "is_transient": True}}, 500)
            return FakeResp({"id": mid})
        if path.startswith("m"):
            return FakeResp({"permalink": f"https://instagram.com/p/{path}", "timestamp": "now"})
        return FakeResp({"error": {"message": f"unexpected {path}", "code": 100}}, 400)


from datetime import timedelta

START = common.as_date(common.load_config()["schedule"]["start_date"])


def day(n: int) -> str:
    """Date n days after the start date, YYYY-MM-DD."""
    return (START + timedelta(days=n)).isoformat()


def first_trend():
    """The first trend slot in the calendar (its weekday depends on start_date)."""
    return next(c for c in common.build_calendar(until=START + timedelta(days=7)) if c.kind == "trend")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(common.ROOT / "content" / "posts", self.tmp / "posts")
        shutil.copytree(common.ROOT / "content" / "images", self.tmp / "images")
        self.ledger = self.tmp / "published.json"
        for mod in (common, publish, validate):
            for name, val in (("POSTS_DIR", self.tmp / "posts"), ("IMAGES_DIR", self.tmp / "images"),
                              ("LEDGER_PATH", self.ledger)):
                if hasattr(mod, name):
                    setattr(mod, name, val)
        os.environ.update(IG_ACCESS_TOKEN="test", GITHUB_REPOSITORY="me/repo", IMAGE_SHA="abc")
        publish.time.sleep = lambda s: None

    def tearDown(self):
        shutil.rmtree(self.tmp)


class PlannerTests(unittest.TestCase):
    def test_week_one(self):
        cal = common.build_calendar()
        self.assertEqual((cal[0].slot_id, cal[0].series_label), (f"{day(0)}-0830", "HTML 1/28"))
        learning = [c.series_label for c in cal if c.kind in common.LEARNING_KINDS][:3]
        self.assertEqual(learning, ["HTML 1/28", "HTML 2/28", "HTML 3/28"])   # one sequence
        trend = first_trend()
        self.assertTrue(trend.slot_id.endswith("-1930"))
        self.assertRegex(trend.series_label, r"^(TECH NEWS|DEV TRENDS) · ")
        self.assertEqual(sum(1 for c in cal if c.date < day(7)), 21)   # 21 posts a week

        self.assertEqual(cal[0].next_up, "Later today · How the web works")
        self.assertTrue(all(c.level for c in cal if c.kind in common.LEARNING_KINDS))

    def test_every_learning_item_scheduled_once_in_order(self):
        syl = common.load_syllabus()
        cal = common.build_calendar()
        learning = [c for c in cal if c.kind in common.LEARNING_KINDS]
        self.assertEqual(len(learning), sum(len(v) for v in syl["streams"].values()))
        for name, items in syl["streams"].items():
            self.assertEqual([c.title for c in learning if c.stream == name], [i["title"] for i in items])

    def test_levels_go_up_within_each_track(self):
        order = {l: i for i, l in enumerate(common.LEVELS)}
        last = {}
        for c in common.build_calendar():
            if c.kind in common.LEARNING_KINDS:
                self.assertGreaterEqual(order[c.level], last.get(c.track, 0), f"{c.track}: {c.title}")
                last[c.track] = order[c.level]

    def test_cheatsheet_sample_is_valid(self):
        sample = json.loads((common.ROOT / "samples" / "cheatsheet-example.json").read_text())
        sample["kind"] = "cheatsheet"
        errs = [e for e in validate.check(f"{day(0)}-0830", sample, None) if "calendar" not in e and "slot" not in e]
        self.assertEqual(errs, [])

    def test_one_track_at_a_time(self):
        tracks = [c.track for c in common.build_calendar() if c.kind in common.LEARNING_KINDS]
        runs = [t for i, t in enumerate(tracks) if i == 0 or tracks[i - 1] != t]
        self.assertEqual(len(runs), len(set(runs)), f"a track appears in more than one block: {runs}")

    def test_finishes_in_about_four_months(self):
        cal = common.build_calendar()
        self.assertLessEqual(cal[-1].date, day(7 * 26))

    def test_reschedule_is_a_no_op_on_current_posts(self):
        import io, contextlib, reschedule
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            reschedule.main()
        self.assertIn("0 post(s) moved", out.getvalue())


class ValidatorTests(Base):
    def test_sample_posts_are_valid(self):
        cal = common.calendar_index()
        for f in sorted((self.tmp / "posts").glob("*.json")):
            post = json.loads(f.read_text())
            self.assertEqual(validate.check(f.stem, post, cal.get(f.stem)), [], f.stem)

    def test_catches_hashtag_mention_and_too_many_tags(self):
        sid = f"{day(0)}-0830"
        post = json.loads((self.tmp / "posts" / f"{sid}.json").read_text())
        post["caption"] += "\nAI Tip #1, mail me at asha@example.com"
        post["hashtags"] += ["#a", "#b"]
        errs = " | ".join(validate.check(sid, post, common.slot_for(sid)))
        self.assertIn("contains '#word'", errs)
        self.assertIn("7 hashtags", errs)
        self.assertIn("@example.com", errs)

    def test_trend_needs_recent_sources(self):
        sample = json.loads((common.ROOT / "samples" / "trend-example.json").read_text())
        slot = first_trend()
        sid = slot.slot_id
        for f in validate.SYNC_FIELDS:
            sample[f] = validate.slot_value(slot, f)
        errs = " | ".join(validate.check(sid, sample, slot))
        self.assertIn("at least 3 sources", errs)
        sample["sources"] = [{"name": n, "url": "https://x.example/a", "date": day(0)} for n in "abc"]
        self.assertEqual(validate.check(sid, sample, slot), [])
        sample["sources"][0]["date"] = day(-25)
        self.assertIn("older than", " | ".join(validate.check(sid, sample, slot)))


class MisplacedPostTests(Base):
    """A post whose label names another topic must never be relabelled into the slot it sits in."""

    def _first_learning_post(self):
        cal = common.calendar_index()
        for f in sorted((self.tmp / "posts").glob("*.json")):
            slot = cal.get(f.stem)
            if slot and slot.kind in common.LEARNING_KINDS and slot.total:
                return f.stem, json.loads(f.read_text()), slot
        self.skipTest("no learning post on disk")

    def test_other_topic_is_misplaced(self):
        sid, post, slot = self._first_learning_post()
        self.assertIsNone(validate.misplaced(post, slot))
        post["series_label"] = f"{slot.track.upper()} {slot.number + 5}/{slot.total}"
        self.assertIn("wrong slot", validate.misplaced(post, slot))

    def test_only_total_changed_is_not_misplaced(self):
        sid, post, slot = self._first_learning_post()
        post["series_label"] = f"{slot.track.upper()} {slot.number}/{slot.total + 3}"
        self.assertIsNone(validate.misplaced(post, slot))

    def test_tip_in_a_lesson_slot_is_misplaced(self):
        sid, post, slot = self._first_learning_post()
        post.update(kind="ai_tip", series_label="AI TIP 1")
        self.assertIsNotNone(validate.misplaced(post, slot))

    def test_fix_does_not_relabel_a_misplaced_post(self):
        import io, contextlib
        sid, post, slot = self._first_learning_post()
        wrong = f"{slot.track.upper()} {slot.number + 5}/{slot.total}"
        post["series_label"] = wrong
        (self.tmp / "posts" / f"{sid}.json").write_text(json.dumps(post))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sys, "argv", ["validate.py", "--fix", sid]):
            with self.assertRaises(SystemExit):
                validate.main()
        self.assertIn("misplaced", out.getvalue())
        self.assertEqual(json.loads((self.tmp / "posts" / f"{sid}.json").read_text())["series_label"], wrong)


class ExternalCronTests(unittest.TestCase):
    def test_every_slot_gets_a_publish_call_right_after_it(self):
        import setup_external_cron as sec
        cfg = common.load_config()
        jobs = sec.desired_jobs(cfg, "me/repo", "t")
        fires = {(h, m) for j in jobs if "/publish.yml/" in j["url"]
                 for h in j["schedule"]["hours"] for m in j["schedule"]["minutes"]}
        for s in cfg["schedule"]["slots"]:
            hh, mm = map(int, s["time"].split(":"))
            t = hh * 60 + mm + 1
            self.assertIn((t // 60 % 24, t % 60), fires, s["time"])
        self.assertTrue(all(j["requestMethod"] == 1 and json.loads(j["extendedData"]["body"]) == {"ref": "main"}
                            for j in jobs))
        self.assertEqual(len({j["title"] for j in jobs}), len(jobs))


class CodeRuleTests(Base):
    def test_lessons_must_have_code(self):
        sid = f"{day(0)}-0830"                               # HTML 1/28, a lesson
        post = json.loads((self.tmp / "posts" / f"{sid}.json").read_text())
        post.pop("code")
        errs = " | ".join(validate.check(sid, post, common.slot_for(sid)))
        self.assertIn("must include a code example", errs)

    def test_code_optional_topics_may_skip_code(self):
        sid = f"{day(0)}-1300"                               # HTML 2/28 "How the web works" (cards)
        post = json.loads((self.tmp / "posts" / f"{sid}.json").read_text())
        self.assertFalse(post.get("code"))
        self.assertEqual(validate.check(sid, post, common.slot_for(sid)), [])

    def test_broken_code_is_rejected(self):
        sid = f"{day(0)}-0830"
        post = json.loads((self.tmp / "posts" / f"{sid}.json").read_text())
        post["code"]["snippet"] = post["code"]["snippet"].replace("</body>", "")
        errs = " | ".join(validate.check(sid, post, common.slot_for(sid)))
        self.assertIn("is not closed", errs)

    def test_most_topics_require_code(self):
        cal = [c for c in common.build_calendar() if c.kind in ("lesson", "concept")]
        self.assertGreaterEqual(sum(c.code_required for c in cal) / len(cal), 0.8)
        self.assertTrue(all(c.code_required for c in cal if c.kind == "lesson"))


class ScheduleTests(unittest.TestCase):
    def test_cron_covers_all_slots(self):
        import check_schedule
        cfg = common.load_config()
        self.assertEqual(check_schedule.problems(cfg, check_schedule.workflow_cron()), [])

    def test_detects_uncovered_slot(self):
        import check_schedule
        cfg = common.load_config()
        self.assertTrue(check_schedule.problems(cfg, "3,23,43 14-16 * * *"))


class PublishTests(Base):
    SID = f"{day(0)}-0830"

    def run_publish(self, fake, sid=SID):
        args = mock.Mock(slot=sid, dry_run=False, force=False)
        with mock.patch.object(publish.requests, "request", fake.request), \
             mock.patch.object(publish.requests, "get",
                               lambda *a, **k: FakeResp({}, 200, "image/jpeg")):
            publish.cmd_publish(args)

    def test_happy_path_and_no_double_post(self):
        fake = FakeInstagram()
        self.run_publish(fake)
        self.assertEqual(len(fake.media), 1)
        self.assertIn(self.SID, json.loads(self.ledger.read_text()))
        self.run_publish(fake)                              # second run: ledger stops it
        self.assertEqual(len(fake.media), 1)

    def test_recovers_when_publish_errors_but_succeeded(self):
        fake = FakeInstagram(fail_publish_once=True)
        self.run_publish(fake)
        self.assertEqual(len(fake.media), 1)                # not posted twice
        self.assertEqual(json.loads(self.ledger.read_text())[self.SID]["media_id"], "m1")

    def test_lost_ledger_still_no_double_post(self):
        fake = FakeInstagram()
        self.run_publish(fake)
        self.ledger.unlink()                                # e.g. the ledger commit failed
        self.run_publish(fake)
        self.assertEqual(len(fake.media), 1)
        self.assertEqual(sum(1 for c in fake.calls if c[1] == "1784/media_publish"), 1)

    def test_unified_login_uses_facebook_host_and_finds_account(self):
        fake = FakeInstagram()
        os.environ.pop("IG_USER_ID", None)
        self.run_publish(fake)
        self.assertEqual(fake.hosts, {"graph.facebook.com"})
        self.assertIn(("GET", "me/assigned_instagram_accounts"), fake.calls)

    def test_instagram_login_still_works(self):
        fake = FakeInstagram()
        cfg = common.load_config()
        cfg["instagram"]["login"] = "instagram"
        with mock.patch.object(publish, "load_config", lambda: cfg):
            self.run_publish(fake)
        self.assertEqual(fake.hosts, {"graph.instagram.com"})

    def test_due_picks_the_right_slot(self):
        cfg = common.load_config()
        z = common.tz(cfg)
        at = lambda t: datetime.fromisoformat(t).replace(tzinfo=z)
        self.assertIsNone(publish.due_slot(cfg, at(f"{day(0)} 08:00"))[0])
        self.assertEqual(publish.due_slot(cfg, at(f"{day(0)} 08:33"))[0], f"{day(0)}-0830")
        self.assertEqual(publish.due_slot(cfg, at(f"{day(0)} 13:03"))[0], f"{day(0)}-1300")
        self.assertEqual(publish.due_slot(cfg, at(f"{day(0)} 11:30"))[0], None)              # 08:30 too late now
        # morning post still pending late at night is far too late: skipped
        self.assertEqual(publish.due_slot(cfg, at(f"{day(0)} 23:55"))[0], None)

    def test_alerts_fire_once(self):
        cfg = common.load_config()
        z = common.tz(cfg)
        at = lambda t: datetime.fromisoformat(t).replace(tzinfo=z)
        # a trend slot (19:30) whose post isn't written: alert in the first 20 minutes only.
        # The real post for that slot exists once it has been written, so remove the copy in the
        # temp posts dir to recreate "not written".
        trend = first_trend()
        tday = trend.date
        (self.tmp / "posts" / f"{trend.slot_id}.json").unlink(missing_ok=True)
        self.assertTrue(publish.due_slot(cfg, at(f"{tday} 19:33"))[2])
        self.assertFalse(publish.due_slot(cfg, at(f"{tday} 19:53"))[2])
        # a written post that never went out: alert once, right after max_delay
        self.assertTrue(publish.due_slot(cfg, at(f"{day(0)} 11:03"))[2])
        self.assertFalse(publish.due_slot(cfg, at(f"{day(0)} 11:23"))[2])


class FakeGraphWithInsights(FakeInstagram):
    """FakeInstagram plus the account fields and per-post insights that scripts/insights.py reads."""

    def __init__(self, insights=True):
        super().__init__()
        self.insights = insights
        self.media = [
            {"id": "m1", "caption": "CSS 1/38", "permalink": "https://instagram.com/p/m1", "timestamp": "2026-12-19T14:00:00+0000",
             "media_type": "IMAGE", "like_count": 3, "comments_count": 1},
            {"id": "m2", "caption": "Album", "permalink": "https://instagram.com/p/m2", "timestamp": "2026-12-20T03:00:00+0000",
             "media_type": "CAROUSEL_ALBUM", "like_count": 9, "comments_count": 0},
        ]

    def request(self, method, url, params=None, data=None, timeout=None):
        path = url.split("/v25.0/")[1]
        self.calls.append((method, path))
        if path == "1784" and method == "GET":
            return FakeResp({"username": "code_bugs", "followers_count": 4, "follows_count": 82, "media_count": 63})
        if path.endswith("/insights"):
            if not self.insights:
                return FakeResp({"error": {"message": "(#10) Permission missing", "code": 10}}, 400)
            return FakeResp({"data": [{"name": "reach", "values": [{"value": 120}]},
                                      {"name": "saved", "values": [{"value": 6}]},
                                      {"name": "follows", "values": [{"value": 2}]}]})
        return super().request(method, url, params, data, timeout)


class InsightsTests(Base):
    def setUp(self):
        super().setUp()
        import insights
        self.insights = insights
        self.ledger.write_text(json.dumps({"2026-12-19-1930": {"media_id": "m1", "permalink": "x"}}))
        os.environ["IG_USER_ID"] = "1784"

    def collect(self, fake):
        cfg = common.load_config()
        with mock.patch.object(publish.requests, "request", fake.request):
            return self.insights.collect(publish.IG(cfg), limit=10)

    def test_collect_joins_ledger_and_skips_album_insights(self):
        fake = FakeGraphWithInsights()
        account, rows, note = self.collect(fake)
        self.assertEqual(account["followers_count"], 4)
        self.assertEqual(note, "")
        self.assertEqual(rows[0]["slot"], "2026-12-19-1930")                 # joined through the ledger
        self.assertEqual((rows[0]["reach"], rows[0]["saved"], rows[0]["follows"]), (120, 6, 2))
        self.assertEqual(rows[1]["media_type"], "CAROUSEL_ALBUM")
        self.assertIsNone(rows[1]["reach"])                                  # albums: likes/comments only
        self.assertEqual(sum(1 for c in fake.calls if c[1].endswith("/insights")), 1)

    def test_missing_permission_degrades_to_likes(self):
        fake = FakeGraphWithInsights(insights=False)
        account, rows, note = self.collect(fake)
        self.assertIn("instagram_manage_insights", note)
        self.assertEqual(rows[0]["like_count"], 3)
        self.assertIsNone(rows[0]["reach"])
        self.assertEqual(sum(1 for c in fake.calls if c[1].endswith("/insights")), 1)   # asked once, not per post

    def test_summarize_and_csv(self):
        fake = FakeGraphWithInsights()
        account, rows, note = self.collect(fake)
        stats = self.insights.summarize(rows)
        self.assertEqual(stats["posts"], 2)
        self.assertEqual(stats["avg_likes"], 6.0)
        self.assertEqual(stats["save_rate_pct"], 5.0)                        # 6 saves / 120 reach
        self.assertEqual(stats["top_by_saves"][0]["slot"], "2026-12-19-1930")
        out = self.tmp / "insights.csv"
        self.insights.append_csv(out, rows)
        self.insights.append_csv(out, rows)
        lines = out.read_text().splitlines()
        self.assertEqual(len(lines), 1 + 4)                                 # header + 2 rows × 2 snapshots
        self.assertTrue(lines[0].startswith("snapshot,slot,label,title"))
        self.assertIn("followers", self.insights.table(account, rows, stats, note))


if __name__ == "__main__":
    unittest.main()
