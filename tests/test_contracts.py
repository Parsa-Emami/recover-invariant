"""R08 unit and process-level compatibility and invalid-input tests."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contracts import FIXTURE_SCHEMA, REPORT_SCHEMA, parse_fixture, upgrade_fixture

ROOT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "fixture.json"
        (self.root / "backup.txt").write_bytes(b"synthetic")
        self.legacy = {"backup_file": "backup.txt", "sha256": hashlib.sha256(b"synthetic").hexdigest()}
        self.v1 = {"schema": FIXTURE_SCHEMA, **self.legacy}

    def invoke(self, *args, data=None, raw=None):
        if raw is not None:
            self.path.write_bytes(raw)
        elif data is not None:
            self.path.write_text(json.dumps(data), encoding="utf-8")
        result = subprocess.run([sys.executable, str(ROOT / "check.py"), *args, str(self.path)],
                                capture_output=True, text=True, timeout=10, check=False)
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def assert_invalid(self, data):
        self.assertEqual(self.invoke("--output-version", "v1", data=data),
                         (2, {"schema": REPORT_SCHEMA, "status": "invalid_input", "findings": []}))

    def test_legacy_output_unchanged(self):
        self.assertEqual(self.invoke(data=self.legacy), (0, {"status": "ok", "findings": []}))

    def test_legacy_extra_fields_remain_compatible(self):
        self.assertEqual(self.invoke(data={**self.legacy, "note": "legacy"}), (0, {"status": "ok", "findings": []}))

    def test_legacy_input_versioned_output(self):
        self.assertEqual(self.invoke("--output-version", "v1", data=self.legacy),
                         (0, {"schema": REPORT_SCHEMA, "status": "ok", "findings": []}))

    def test_v1_input_legacy_output(self):
        self.assertEqual(self.invoke(data=self.v1), (0, {"status": "ok", "findings": []}))

    def test_v1_input_versioned_output(self):
        self.assertEqual(self.invoke("--output-version", "v1", data=self.v1),
                         (0, {"schema": REPORT_SCHEMA, "status": "ok", "findings": []}))

    def test_v1_finding(self):
        self.assertEqual(self.invoke("--output-version", "v1", data={**self.v1, "sha256": "0" * 64}),
                         (1, {"schema": REPORT_SCHEMA, "status": "findings", "findings": [{"code": "checksum_mismatch"}]}))

    def test_v1_missing_backup(self):
        self.assertEqual(self.invoke("--output-version", "v1", data={**self.v1, "backup_file": "missing"}),
                         (1, {"schema": REPORT_SCHEMA, "status": "findings", "findings": [{"code": "backup_missing_or_outside_fixture_directory"}]}))

    def test_unknown_schema(self):
        for value in ("recover-invariant.checksum.fixture.v2", None, 1, [], {}):
            with self.subTest(value=value):
                self.assert_invalid({**self.v1, "schema": value})

    def test_unknown_v1_field(self):
        self.assert_invalid({**self.v1, "extra": "not allowed"})

    def test_missing_fields(self):
        for key in ("backup_file", "sha256"):
            with self.subTest(key=key):
                self.assert_invalid({k: v for k, v in self.v1.items() if k != key})

    def test_invalid_path_values(self):
        for value in ("", "a\x00b", str(self.root / "backup.txt"), 1, [], None):
            with self.subTest(value=value):
                self.assert_invalid({**self.v1, "backup_file": value})

    def test_invalid_digest_values(self):
        for value in ("A" * 64, "0" * 63, "g" * 64, 1, None):
            with self.subTest(value=value):
                self.assert_invalid({**self.v1, "sha256": value})

    def test_malformed_input_versioned_error(self):
        for raw in (b"{", b"[]", b'{"schema":1,"schema":2}', b'{"x":NaN}', b"\xff"):
            with self.subTest(raw=raw):
                self.assertEqual(self.invoke("--output-version", "v1", raw=raw),
                                 (2, {"schema": REPORT_SCHEMA, "status": "invalid_input", "findings": []}))

    def test_upgrade_is_non_mutating(self):
        before = json.dumps(self.legacy)
        self.assertEqual(upgrade_fixture(self.legacy), self.v1)
        self.assertEqual(json.dumps(self.legacy), before)
        self.assertEqual(upgrade_fixture(self.v1), self.v1)

    def test_upgrade_cli_and_roundtrip(self):
        rc, output = self.invoke("--upgrade-fixture", data=self.legacy)
        self.assertEqual((rc, output), (0, self.v1))
        self.assertEqual(json.loads(self.path.read_text()), self.legacy)
        self.assertEqual(self.invoke("--output-version", "v1", data=output),
                         (0, {"schema": REPORT_SCHEMA, "status": "ok", "findings": []}))

    def test_upgrade_does_not_read_backup(self):
        (self.root / "backup.txt").unlink()
        self.assertEqual(self.invoke("--upgrade-fixture", data=self.legacy), (0, self.v1))

    def test_upgrade_rejects_extra_fields(self):
        self.assertEqual(self.invoke("--upgrade-fixture", data={**self.legacy, "extra": "retain me"}),
                         (2, {"schema": REPORT_SCHEMA, "status": "invalid_input", "findings": []}))

    def test_upgrade_rejects_unknown_version(self):
        self.assertEqual(self.invoke("--upgrade-fixture", data={**self.v1, "schema": "future"}),
                         (2, {"schema": REPORT_SCHEMA, "status": "invalid_input", "findings": []}))

    def test_v1_traversal_is_not_accepted_as_pass(self):
        self.assertEqual(self.invoke("--output-version", "v1", data={**self.v1, "backup_file": "../missing"}),
                         (1, {"schema": REPORT_SCHEMA, "status": "findings", "findings": [{"code": "backup_missing_or_outside_fixture_directory"}]}))

    def test_parser_returns_valid_data(self):
        self.assertEqual(parse_fixture(self.v1), self.v1)
        self.assertEqual(parse_fixture(self.legacy), self.legacy)

    def test_symlink_loop_returns_structured_error(self):
        target = self.root / "loop"
        target.symlink_to("loop")
        self.assert_invalid({**self.v1, "backup_file": "loop"})

    def test_conflicting_output_and_upgrade_flags(self):
        result = subprocess.run([sys.executable, str(ROOT / "check.py"), "--upgrade-fixture",
                                 "--output-version", "v1", str(self.path)],
                                capture_output=True, text=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("not allowed", result.stderr)
