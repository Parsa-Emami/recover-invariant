"""Unit tests with a synthetic runner; live CI is separate."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from restic_adapter import drill, environment, fixture, inspect_restore, damage_owned_pack, SCHEMA


class FakeRestic:
    def __init__(self, failure=None):
        self.failure = failure
        self.commands = []
        self.root = None
        self.checks = 0

    def run(self, binary, args, env, cwd):
        self.commands.append(args)
        self.root = Path(env["RESTIC_REPOSITORY"]).parent
        command = args[1]
        if command == self.failure:
            return 1
        if command == "init":
            pack = self.root / "repository" / "data" / "aa"
            pack.mkdir(parents=True)
            (pack / "pack").write_bytes(b"synthetic")
        elif command == "check":
            self.checks += 1
            if self.checks == 2:
                return 1
        elif command == "restore":
            if args[2] == "0" * 64:
                return 1
            target = Path(args[-1])
            (target / "rows.csv").write_bytes(fixture(100))
        return 0


class AdapterTests(unittest.TestCase):
    def execute(self, case, failure=None):
        fake = FakeRestic(failure)
        result = drill(case, "/trusted/restic", fake.run, lambda *args: "0.16.4")
        self.assertEqual(result["schema"], SCHEMA)
        self.assertTrue(result["cleanup_verified"])
        self.assertFalse(fake.root.exists())
        return result, fake

    def test_positive(self):
        result, fake = self.execute("positive")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["rows_restored"], 100)
        self.assertEqual(result["synthetic_gap_s"], 60)
        self.assertTrue(result["rows_match"])
        self.assertEqual([c[1] for c in fake.commands], ["init", "backup", "check", "restore"])

    def test_missing(self):
        result, _ = self.execute("missing")
        self.assertEqual(result["findings"], ["snapshot_unavailable"])
        self.assertIsNone(result["rows_match"])

    def test_corrupt(self):
        result, fake = self.execute("corrupt")
        self.assertEqual(result["findings"], ["integrity_check_failed"])
        self.assertFalse(result["integrity_check"])
        self.assertEqual(fake.checks, 2)

    def test_budget(self):
        result, _ = self.execute("budget")
        self.assertEqual(result["findings"], ["synthetic_gap_budget_exceeded"])
        self.assertTrue(result["rows_match"])

    def test_init_failure(self):
        self.assertEqual(self.execute("positive", "init")[0]["findings"], ["repository_init_failed"])

    def test_backup_failure(self):
        self.assertEqual(self.execute("positive", "backup")[0]["findings"], ["backup_failed"])

    def test_check_failure(self):
        self.assertEqual(self.execute("positive", "check")[0]["findings"], ["integrity_check_failed"])

    def test_restore_failure(self):
        self.assertEqual(self.execute("positive", "restore")[0]["findings"], ["restore_failed"])

    def test_timeout(self):
        def timeout(*args):
            raise subprocess.TimeoutExpired("restic", 1)
        result = drill("positive", "/trusted/restic", timeout, lambda *args: "0.16.4")
        self.assertEqual(result["findings"], ["tool_timeout"])
        self.assertTrue(result["cleanup_verified"])

    def test_missing_binary(self):
        with patch("restic_adapter.shutil.which", return_value=None):
            self.assertEqual(drill("positive")["findings"], ["restic_not_available"])

    def test_invalid_case(self):
        self.assertEqual(drill("remote")["findings"], ["invalid_case"])

    def test_no_ambient_credentials(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "RESTIC_PASSWORD_COMMAND": "bad", "AWS_ACCESS_KEY_ID": "test",
            "RESTIC_REPOSITORY": "s3:remote", "HTTP_PROXY": "test"
        }):
            env = environment(Path(directory))
            self.assertNotIn("RESTIC_PASSWORD_COMMAND", env)
            self.assertNotIn("AWS_ACCESS_KEY_ID", env)
            self.assertNotIn("HTTP_PROXY", env)
            self.assertTrue(env["RESTIC_REPOSITORY"].startswith(directory))
            self.assertEqual(len(env["RESTIC_PASSWORD"]), 64)

    def test_unexpected_restored_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "rows.csv").write_bytes(fixture(100))
            (root / "extra").write_bytes(b"x")
            self.assertFalse(inspect_restore(root, fixture(100)))

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "rows.csv").symlink_to("/etc/passwd")
            self.assertFalse(inspect_restore(root, fixture(100)))

    def test_oversized_restored_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "rows.csv").write_bytes(fixture(100) + b"x")
            self.assertFalse(inspect_restore(root, fixture(100)))

    def test_explicit_budget_is_measured_not_scenario_label(self):
        fake = FakeRestic()
        result = drill("positive", "/trusted/restic", fake.run, lambda *args: "0.16.4", max_gap_s=59)
        self.assertEqual(result["findings"], ["synthetic_gap_budget_exceeded"])
        self.assertEqual(result["max_gap_s"], 59)
        self.assertEqual(result["synthetic_gap_s"], 60)
        self.assertTrue(result["cleanup_verified"])

    def test_budget_boundary_and_invalid_budget(self):
        fake = FakeRestic()
        result = drill("budget", "/trusted/restic", fake.run, lambda *args: "0.16.4", max_gap_s=60)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(drill("positive", max_gap_s=-1)["findings"], ["invalid_gap_budget"])
        self.assertEqual(drill("positive", max_gap_s=True)["findings"], ["invalid_gap_budget"])

    def test_owned_read_only_pack_corruption_preserves_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pack = root / "data" / "aa" / "pack"
            pack.parent.mkdir(parents=True)
            pack.write_bytes(b"abc")
            pack.chmod(0o400)
            self.assertTrue(damage_owned_pack(root))
            self.assertEqual(pack.read_bytes(), b"`bc")
            self.assertEqual(pack.stat().st_mode & 0o777, 0o400)

    def test_interrupt_cleans_private_repository(self):
        def interrupt(*args):
            raise KeyboardInterrupt
        result = drill("positive", "/trusted/restic", interrupt, lambda *args: "0.16.4")
        self.assertEqual(result["findings"], ["interrupted"])
        self.assertTrue(result["cleanup_verified"])

    def test_tool_environment_never_inherits_backend_secrets(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "RESTIC_PASSWORD_FILE": "/not-used", "SSH_AUTH_SOCK": "/not-used",
            "AZURE_ACCOUNT_KEY": "test", "GOOGLE_APPLICATION_CREDENTIALS": "/not-used"
        }):
            env = environment(Path(directory))
            for key in ("RESTIC_PASSWORD_FILE", "SSH_AUTH_SOCK", "AZURE_ACCOUNT_KEY", "GOOGLE_APPLICATION_CREDENTIALS"):
                self.assertNotIn(key, env)
