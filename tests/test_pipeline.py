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
        first = [(c.slot_id, c.series_label) for c in cal[:14]]
        self.assertEqual(first[0], ("2026-12-14-0830", "HTML 1/6"))
        self.assertEqual(first[1], ("2026-12-14-1930", "PYTHON 1/23"))
        self.assertEqual(first[3], ("2026-12-15-1930", "TECH NEWS · 15 DEC"))
        self.assertEqual(len(first), 14)                      # 14 posts a week
        self.assertEqual(cal[0].next_up, "Tonight · Your first Python program")
        self.assertEqual(cal[1].next_up, "Tomorrow · How the web works")

    def test_every_learning_item_scheduled_once_in_order(self):
        syl = common.load_syllabus()
        cal = common.build_calendar()
        learning = [c for c in cal if c.kind in ("lesson", "concept")]
        self.assertEqual(len(learning), sum(len(v) for v in syl["streams"].values()))
        for name, items in syl["streams"].items():
            self.assertEqual([c.title for c in learning if c.stream == name], [i["title"] for i in items])

    def test_finishes_in_about_three_months(self):
        cal = common.build_calendar()
        self.assertLessEqual(cal[-1].date, "2027-03-31")


class ValidatorTests(Base):
    def test_sample_posts_are_valid(self):
        cal = common.calendar_index()
        for f in sorted((self.tmp / "posts").glob("*.json")):
            post = json.loads(f.read_text())
            self.assertEqual(validate.check(f.stem, post, cal.get(f.stem)), [], f.stem)

    def test_catches_hashtag_mention_and_too_many_tags(self):
        sid = "2026-12-14-0830"
        post = json.loads((self.tmp / "posts" / f"{sid}.json").read_text())
        post["caption"] += "\nAI Tip #1, mail me at asha@example.com"
        post["hashtags"] += ["#a", "#b"]
        errs = " | ".join(validate.check(sid, post, common.slot_for(sid)))
        self.assertIn("contains '#word'", errs)
        self.assertIn("7 hashtags", errs)
        self.assertIn("@example.com", errs)

    def test_trend_needs_recent_sources(self):
        sample = json.loads((common.ROOT / "samples" / "trend-example.json").read_text())
        sid = "2026-12-15-1930"
        slot = common.slot_for(sid)
        for f in validate.SYNC_FIELDS:
            sample[f] = validate.slot_value(slot, f)
        errs = " | ".join(validate.check(sid, sample, slot))
        self.assertIn("at least 3 sources", errs)
        sample["sources"] = [{"name": n, "url": "https://x.example/a", "date": "2026-12-14"} for n in "abc"]
        self.assertEqual(validate.check(sid, sample, slot), [])
        sample["sources"][0]["date"] = "2026-11-20"
        self.assertIn("older than", " | ".join(validate.check(sid, sample, slot)))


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
    SID = "2026-12-14-0830"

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
        self.assertIsNone(publish.due_slot(cfg, at("2026-12-14 08:00"))[0])
        self.assertEqual(publish.due_slot(cfg, at("2026-12-14 08:33"))[0], "2026-12-14-0830")
        self.assertEqual(publish.due_slot(cfg, at("2026-12-14 19:33"))[0], "2026-12-14-1930")
        # morning post still pending at 19:33 is far too late: skipped, evening one goes out
        self.assertEqual(publish.due_slot(cfg, at("2026-12-14 23:55"))[0], None)

    def test_alerts_fire_once(self):
        cfg = common.load_config()
        z = common.tz(cfg)
        at = lambda t: datetime.fromisoformat(t).replace(tzinfo=z)
        # trend slot on 15 Dec 19:30 isn't written: alert in the first 20 minutes only
        self.assertTrue(publish.due_slot(cfg, at("2026-12-15 19:33"))[2])
        self.assertFalse(publish.due_slot(cfg, at("2026-12-15 19:53"))[2])
        # a written post that never went out: alert once, right after max_delay
        self.assertTrue(publish.due_slot(cfg, at("2026-12-14 11:03"))[2])
        self.assertFalse(publish.due_slot(cfg, at("2026-12-14 11:23"))[2])


if __name__ == "__main__":
    unittest.main()
