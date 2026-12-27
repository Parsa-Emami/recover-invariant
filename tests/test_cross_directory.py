"""Process-level regression tests for fixture-relative backup resolution."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contracts import FIXTURE_SCHEMA, REPORT_SCHEMA

ROOT = Path(__file__).resolve().parents[1]


class CrossDirectoryCliTests(unittest.TestCase):
    def setUp(self):
        self.fixture_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.fixture_dir.cleanup)
        self.work_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.work_dir.cleanup)
        self.root = Path(self.fixture_dir.name)
        self.cwd = Path(self.work_dir.name)
        self.fixture = self.root / "fixture.json"
        self.backup = self.root / "backup.bin"
        self.backup.write_bytes(b"synthetic")
        self.decoy = self.cwd / "backup.bin"
        self.decoy.write_bytes(b"decoy")

    def invoke(self, *args):
        result = subprocess.run(
            [sys.executable, str(ROOT / "check.py"), *args, str(self.fixture)],
            cwd=self.cwd, capture_output=True, text=True, timeout=10, check=False)
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def write_fixture(self, digest, schema=False):
        data = {"backup_file": "backup.bin", "sha256": digest}
        if schema:
            data = {"schema": FIXTURE_SCHEMA, **data}
        self.fixture.write_text(json.dumps(data), encoding="utf-8")

    def assert_ok(self, version):
        args = () if version == "legacy" else ("--output-version", "v1")
        expected = {"status": "ok", "findings": []}
        if version == "v1":
            expected["schema"] = REPORT_SCHEMA
        self.assertEqual(self.invoke(*args), (0, expected))

    def assert_mismatch(self, version):
        args = () if version == "legacy" else ("--output-version", "v1")
        expected = {"status": "findings", "findings": [{"code": "checksum_mismatch"}]}
        if version == "v1":
            expected["schema"] = REPORT_SCHEMA
        self.assertEqual(self.invoke(*args), (1, expected))

    def test_legacy_pass_uses_fixture_directory(self):
        self.write_fixture(hashlib.sha256(self.backup.read_bytes()).hexdigest())
        self.assert_ok("legacy")

    def test_v1_pass_uses_fixture_directory(self):
        self.write_fixture(hashlib.sha256(self.backup.read_bytes()).hexdigest())
        self.assert_ok("v1")

    def test_legacy_finding_uses_fixture_directory(self):
        self.write_fixture(hashlib.sha256(self.decoy.read_bytes()).hexdigest(), schema=True)
        self.assert_mismatch("legacy")

    def test_v1_finding_uses_fixture_directory(self):
        self.write_fixture(hashlib.sha256(self.decoy.read_bytes()).hexdigest(), schema=True)
        self.assert_mismatch("v1")


if __name__ == "__main__":
    unittest.main()
