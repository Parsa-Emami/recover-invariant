"""R11 deterministic mutation and filesystem boundary regressions."""
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check import read_fixture
from engine import evaluate
from contracts import parse_fixture, FIXTURE_SCHEMA
from safe_files import BACKUP_LIMIT, confined_file, regular_file

ROOT = Path(__file__).resolve().parents[1]


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = self.root / "fixture.json"
        self.backup = self.root / "backup"
        self.backup.write_bytes(b"synthetic")
        self.data = {"backup_file": "backup", "sha256": hashlib.sha256(b"synthetic").hexdigest()}

    def cli(self):
        result = subprocess.run([sys.executable, str(ROOT / "check.py"), "--output-version", "v1",
                                 str(self.fixture)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def write_fixture(self, data=None):
        self.fixture.write_text(json.dumps(self.data if data is None else data), encoding="utf-8")

    def test_fifo_fixture_does_not_block(self):
        os.mkfifo(self.fixture)
        self.assertEqual(self.cli()[0], 2)

    def test_fifo_backup_does_not_block(self):
        self.backup.unlink()
        os.mkfifo(self.backup)
        self.write_fixture()
        self.assertEqual(self.cli()[0], 2)

    def test_fixture_symlink_rejected(self):
        other = self.root / "other.json"
        other.write_text(json.dumps(self.data))
        self.fixture.symlink_to(other)
        self.assertEqual(self.cli()[0], 2)

    def test_internal_symlink_still_supported(self):
        (self.root / "alias").symlink_to("backup")
        self.write_fixture({**self.data, "backup_file": "alias"})
        self.assertEqual(self.cli()[0], 0)

    def test_directory_descriptor_rejects_substituted_symlink(self):
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "backup").write_bytes(b"synthetic")
            (self.root / "sub").symlink_to(other, target_is_directory=True)
            with self.assertRaises(OSError):
                with confined_file(self.root, ("sub", "backup")):
                    self.fail("followed symlink")

    def test_final_descriptor_rejects_substituted_symlink(self):
        (self.root / "alias").symlink_to(self.backup)
        with self.assertRaises(OSError):
            with confined_file(self.root, ("alias",)):
                self.fail("followed symlink")

    def test_mutation_during_read_rejected(self):
        with self.assertRaises(ValueError):
            with regular_file(self.backup) as (stream, _):
                stream.read()
                self.backup.write_bytes(b"changed size")

    def test_sparse_oversized_backup(self):
        with self.backup.open("wb") as stream:
            stream.truncate(BACKUP_LIMIT + 1)
        self.write_fixture()
        self.assertEqual(self.cli()[0], 2)

    def test_backup_read_budget_even_if_metadata_lies(self):
        with patch("engine.BACKUP_LIMIT", 4):
            with self.assertRaises(ValueError):
                evaluate(self.data, self.fixture)

    def test_nested_file(self):
        (self.root / "sub").mkdir()
        self.backup.rename(self.root / "sub" / "backup")
        self.write_fixture({**self.data, "backup_file": "sub/backup"})
        self.assertEqual(self.cli()[0], 0)

    def test_seeded_mutations(self):
        rng = random.Random(11029)
        seed = json.dumps({"schema": FIXTURE_SCHEMA, **self.data}).encode()
        for _ in range(1000):
            raw = bytearray(seed)
            for _ in range(rng.randint(1, 8)):
                index = rng.randrange(len(raw))
                raw[index] = rng.randrange(256)
            self.fixture.write_bytes(raw)
            try:
                data = parse_fixture(read_fixture(self.fixture))
            except (ValueError, TypeError, RecursionError):
                continue
            # Any accepted explicit schema must satisfy the known contract.
            if "schema" in data:
                self.assertEqual(data["schema"], FIXTURE_SCHEMA)
                self.assertEqual(set(data), {"schema", "backup_file", "sha256"})
