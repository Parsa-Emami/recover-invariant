import unittest
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import maintenance_health as health


NOW = datetime(2026, 11, 29, 13, tzinfo=timezone.utc)
COMMIT = "a" * 40
PREVIOUS = "b" * 40


def stamp(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def run(event="push", age=timedelta(minutes=5), **overrides):
    created = stamp(NOW - age)
    return {
        "id": 42, "head_branch": "main", "head_sha": COMMIT, "event": event,
        "created_at": created, "updated_at": created, "status": "completed",
        "conclusion": "success", **overrides,
    }


def scorecard(**overrides):
    return {
        "repo": {"name": f"github.com/{health.REPOSITORY}", "commit": COMMIT},
        "date": stamp(NOW), "score": 6.8, **overrides,
    }


class MaintenanceHealthTests(unittest.TestCase):
    def test_exact_push_and_recurring_results(self):
        def github_read(url):
            query = parse_qs(urlsplit(url).query)
            self.assertEqual(query["branch"], ["main"])
            self.assertEqual(query["per_page"], ["1"])
            if query["event"] == ["push"]:
                self.assertEqual(query["head_sha"], [COMMIT])
                return {"workflow_runs": [run()]}
            self.assertNotIn("head_sha", query)
            return {"workflow_runs": []}

        signals = health.collect(COMMIT, NOW, github_read, lambda _: scorecard())
        self.assertEqual(len(signals), 12)
        self.assertTrue(all(signal.state == "healthy" for signal in signals))
        self.assertIn("6.8/10", health.summary(COMMIT, signals))

    def test_reject_wrong_run_identity(self):
        for overrides in ({"head_sha": PREVIOUS}, {"head_branch": "other"},
                          {"event": "pull_request"}, {"id": True}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                health.latest_run("ci.yml", "push", lambda _: {"workflow_runs": [run(**overrides)]}, COMMIT)

    def test_missing_exact_push_stays_red_despite_green_schedule(self):
        def github_read(url):
            if parse_qs(urlsplit(url).query)["event"] == ["schedule"]:
                return {"workflow_runs": [run("schedule", head_sha=PREVIOUS)]}
            return {"workflow_runs": []}

        signals = health.collect(COMMIT, NOW, github_read, lambda _: scorecard())
        self.assertEqual(signals[0].state, "action required")
        self.assertEqual(signals[1].state, "healthy")

    def test_newer_failed_schedule_is_visible(self):
        def github_read(url):
            if parse_qs(urlsplit(url).query)["event"] == ["schedule"]:
                return {"workflow_runs": [run("schedule", conclusion="failure")]}
            return {"workflow_runs": [run(age=timedelta(days=1))]}

        signals = health.collect(COMMIT, NOW, github_read, lambda _: scorecard())
        self.assertEqual(signals[0].state, "healthy")
        self.assertEqual(signals[1].state, "action required")

    def test_recurring_run_stale_when_main_is_quiet(self):
        old = run(age=timedelta(days=9))
        self.assertEqual(health.workflow_signal("CI", old, NOW).state, "healthy")
        self.assertEqual(health.workflow_signal("CI", old, NOW, recurring=True).state, "action required")

    def test_pending_and_stalled_runs(self):
        fresh = run(status="in_progress", conclusion=None)
        old = run(age=timedelta(hours=2), status="queued", conclusion=None)
        self.assertEqual(health.workflow_signal("CI", fresh, NOW).state, "pending")
        self.assertEqual(health.workflow_signal("CI", old, NOW).state, "action required")

    def test_data_source_failure_is_visible(self):
        def github_read(_):
            raise HTTPError(health.GITHUB_API, 403, "unavailable", None, None)

        signals = health.collect(COMMIT, NOW, github_read, lambda _: scorecard())
        self.assertEqual(signals[0].state, "action required")
        self.assertIn("HTTP 403", signals[0].evidence)
        self.assertEqual(signals[-1].state, "healthy")

    def test_scorecard_checks_age_and_identity(self):
        old = scorecard(date=stamp(NOW - timedelta(days=9)))
        self.assertEqual(health.scorecard_signal(old, NOW).state, "action required")
        for malformed in (scorecard(score=True), scorecard(score=float("nan")),
                          scorecard(repo={"name": "github.com/wrong/repo", "commit": COMMIT})):
            with self.assertRaises(ValueError):
                health.scorecard_signal(malformed, NOW)
