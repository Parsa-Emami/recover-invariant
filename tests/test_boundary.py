"""Regression tests for the offline fixture boundary."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = self.root / "fixture.json"
        self.backup = self.root / "backup.txt"
        self.backup.write_bytes(b"synthetic")
        self.data = {"backup_file": "backup.txt",
                     "sha256": hashlib.sha256(b"synthetic").hexdigest()}

    def run_cli(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "check.py"), str(self.fixture)],
            capture_output=True, text=True, timeout=10, check=False)
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def assert_invalid(self):
        self.assertEqual(self.run_cli(), (2, {"status": "invalid_input", "findings": []}))

    def write_fixture(self):
        self.fixture.write_text(json.dumps(self.data), encoding="utf-8")

    def test_valid_fixture(self):
        self.write_fixture()
        self.assertEqual(self.run_cli(), (0, {"status": "ok", "findings": []}))

    def test_oversized_fixture(self):
        self.fixture.write_bytes(b" " * (2 * 1024 * 1024 + 1))
        self.assert_invalid()

    def test_invalid_utf8(self):
        self.fixture.write_bytes(b"\xff")
        self.assert_invalid()

    def test_nonfinite_json(self):
        self.fixture.write_text(json.dumps({**self.data, "extra": float("nan")}))
        self.assert_invalid()

    def test_wrong_field_types(self):
        for key, value in (("backup_file", 123), ("sha256", []), ("sha256", "abc")):
            with self.subTest(key=key, value=value):
                self.fixture.write_text(json.dumps({**self.data, key: value}))
                self.assert_invalid()

    def test_missing_backup(self):
        self.backup.unlink()
        self.write_fixture()
        self.assertEqual(self.run_cli(), (1, {"status": "findings", "findings": [
            {"code": "backup_missing_or_outside_fixture_directory"}]}))

    def test_absolute_backup_path(self):
        self.data["backup_file"] = str(self.backup)
        self.write_fixture()
        self.assert_invalid()

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "external"
            target.write_bytes(b"synthetic")
            self.backup.unlink()
            self.backup.symlink_to(target)
            self.write_fixture()
            self.assertEqual(self.run_cli(), (1, {"status": "findings", "findings": [
                {"code": "backup_missing_or_outside_fixture_directory"}]}))

    def test_directory_fixture(self):
        self.fixture.mkdir()
        self.assert_invalid()

    def test_nonfinite_exponent(self):
        for number in ("1e999", "-1e999"):
            with self.subTest(number=number):
                self.fixture.write_text(json.dumps(self.data)[:-1] + ', "extra": ' + number + "}")
                self.assert_invalid()
