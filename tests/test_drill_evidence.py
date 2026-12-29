import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from drill_evidence import assess

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/drill-evidence.json"
DATA = json.loads(EXAMPLE.read_text(encoding="utf-8"))


class DrillEvidenceTests(unittest.TestCase):
    def cli(self, path):
        return subprocess.run([sys.executable, "-B", str(ROOT / "check.py"), str(path),
                               "--drill-evidence"], capture_output=True, text=True, timeout=15)

    def test_recorded_github_runs(self):
        result = self.cli(EXAMPLE)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(json.loads(result.stdout), {
            "schema": "recover-invariant.drill-check.v1", "status": "consistent",
            "scope": "recorded_synthetic_evidence_only", "scenarios": 8,
            "postgres_positive_ms": 1359, "restic_positive_ms": 715,
        })

    def test_tampering(self):
        for provider, index, field, value in [
            ("postgres", 0, "rto_ms", True), ("postgres", 2, "rto_ms", 120001),
            ("postgres", 0, "archive_sha256", "x" * 64), ("postgres", 2, "image", "0" * 64),
            ("postgres", 1, "health_ok", True), ("postgres", 3, "findings", ["interrupted"]),
            ("postgres", 3, "cleanup_verified", False), ("postgres", 2, "synthetic_data_gap_s", 0),
            ("restic", 1, "restore_exit", 0), ("restic", 2, "integrity_check", True),
            ("restic", 3, "sha256", "0" * 64), ("restic", 0, "rows_restored", 100.0),
            ("restic", 0, "rows_match", 1), ("restic", 2, "cleanup_verified", None),
            ("restic", 0, "credentials", "private"), ("restic", 3, "max_gap_s", 60),
        ]:
            with self.subTest(provider=provider, index=index, field=field):
                data = copy.deepcopy(DATA)
                data[provider][index][field] = value
                with self.assertRaises(ValueError):
                    assess(data)

    def test_missing_replayed_or_reordered(self):
        for provider in ("postgres", "restic"):
            rows = DATA[provider]
            for bad in [rows[:3], rows[::-1], rows + rows, rows[:1] * 4]:
                with self.assertRaises(ValueError):
                    assess({**DATA, provider: bad})

    def test_malformed_data_never_echoed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "evidence.json"
            for text in ('{"private":1,"private":2}', '{"private":NaN}', '["private"]',
                         '{"schema":"recover-invariant.drills.v1","postgres":[{},0,0,0],"restic":[]}'):
                path.write_text(text, encoding="utf-8")
                result = self.cli(path)
                self.assertEqual((result.returncode, result.stderr), (2, ""))
                self.assertEqual(json.loads(result.stdout)["status"], "invalid_input")
                self.assertNotIn("private", result.stdout)
            link = Path(temp) / "link"
            link.symlink_to(EXAMPLE)
            self.assertEqual(self.cli(link).returncode, 2)


class CollectionTests(unittest.TestCase):
    def test_bounded_collection_and_interruption_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            pg = Path(temp)
            for index, case in enumerate(("positive", "corrupt", "budget")):
                (pg / f"{case}.json").write_text(json.dumps(DATA["postgres"][index]), encoding="utf-8")
            target = pg / "interruption.log"
            target.write_text(json.dumps(DATA["postgres"][3]) +
                              "\nSIGTERM during backup: exit 1, cleanup verified.\n", encoding="utf-8")
            restic = pg / "restic.jsonl"
            original = "".join(json.dumps(row) + "\n" for row in DATA["restic"])
            command = [sys.executable, "-B", str(ROOT / "scripts/collect_drills.py"), str(pg), str(restic)]
            restic.write_text(original, encoding="utf-8")
            self.assertEqual(json.loads(subprocess.check_output(command, timeout=15)), DATA)
            for text in (original + "unexpected\n", "x" * 65537, original.replace(
                    '"exit": 0', '"exit": 1, "exit": 0', 1)):
                restic.write_text(text, encoding="utf-8")
                result = subprocess.run(command, capture_output=True, timeout=15)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)
            restic.write_text(original, encoding="utf-8")
            target.write_text(json.dumps(DATA["postgres"][3]) + "\n", encoding="utf-8")
            self.assertNotEqual(subprocess.run(command, capture_output=True, timeout=15).returncode, 0)
