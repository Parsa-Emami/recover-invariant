"""R13 harness tests, separate from actual fresh-clone workflow."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reproduce import check_case, expected, checks, snapshot, ROOT


class ReproductionTests(unittest.TestCase):
    def test_exact_pass(self):
        result = subprocess.CompletedProcess([], 0, json.dumps(expected("ok")), "")
        self.assertTrue(check_case(ROOT, "test", "fixture", 0, expected("ok"), lambda *a: result)["passed"])

    def test_wrong_exit(self):
        result = subprocess.CompletedProcess([], 1, json.dumps(expected("ok")), "")
        self.assertFalse(check_case(ROOT, "test", "fixture", 0, expected("ok"), lambda *a: result)["passed"])

    def test_unexpected_report_redacted(self):
        result = subprocess.CompletedProcess([], 0, '{"secret":"private-value"}', "")
        report = check_case(ROOT, "test", "fixture", 0, expected("ok"), lambda *a: result)
        self.assertFalse(report["passed"])
        self.assertNotIn("private-value", json.dumps(report))

    def test_stderr_rejected(self):
        result = subprocess.CompletedProcess([], 0, json.dumps(expected("ok")), "private-value")
        report = check_case(ROOT, "test", "fixture", 0, expected("ok"), lambda *a: result)
        self.assertFalse(report["passed"])
        self.assertNotIn("private-value", json.dumps(report))

    def test_dirty_checkout_rejected(self):
        with patch("reproduce.git", side_effect=["a" * 40, str(ROOT), "?? new"]):
            with self.assertRaises(ValueError):
                snapshot(ROOT)

    def test_ignored_file_rejected(self):
        with patch("reproduce.git", side_effect=["a" * 40, str(ROOT), "!! __pycache__/"]):
            with self.assertRaises(ValueError):
                snapshot(ROOT)

    def test_clean_checkout_identity(self):
        with patch("reproduce.git", side_effect=["a" * 40, str(ROOT), ""]):
            self.assertEqual(snapshot(ROOT), "a" * 40)

    def test_live_fixture_scenarios(self):
        results = checks(ROOT)
        self.assertEqual(len(results), 5)
        self.assertTrue(all(r["passed"] for r in results))
