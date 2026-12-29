"""Frozen offline v1 compatibility corpus, not a stable product guarantee."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
SCHEMA = "recover-invariant.checksum.report.v1"


def invoke(root, *args):
    p = subprocess.run([sys.executable, "-B", str(root / "check.py"), *args],
                       cwd=root, capture_output=True, text=True, timeout=15, check=False)
    if p.stderr:
        raise ValueError("unexpected CLI stderr")
    return p.returncode, json.loads(p.stdout)


def report(status, findings, version):
    result = {"status": status, "findings": [{"code": code} for code in findings]}
    if version:
        result["schema"] = SCHEMA
    return result


def run_corpus(root):
    results = []
    with tempfile.TemporaryDirectory(prefix="recover-r16-") as d:
        scratch = Path(d)
        shutil.copyfile(root / "examples/backup.txt", scratch / "backup.txt")
        legacy = json.loads((root / "examples/pass.json").read_text())
        valid = {"schema": "recover-invariant.checksum.fixture.v1", **legacy}
        cases = [
            ("legacy", legacy, 0, "ok", []),
            ("versioned", valid, 0, "ok", []),
            ("mismatch", {**valid, "sha256": "0" * 64}, 1, "findings", ["checksum_mismatch"]),
            ("missing", {**valid, "backup_file": "missing"}, 1, "findings", ["backup_missing_or_outside_fixture_directory"]),
            ("unknown_schema", {**valid, "schema": "future"}, 2, "invalid_input", []),
            ("unknown_field", {**valid, "extra": 1}, 2, "invalid_input", []),
            ("legacy_extra", {**legacy, "extra": 1}, 0, "ok", []),
        ]
        for name, fixture, exit_code, status, findings in cases:
            path = scratch / "fixture.json"
            path.write_text(json.dumps(fixture), encoding="utf-8")
            for version in (False, True):
                flags = ("--output-version", "v1") if version else ()
                if invoke(root, *flags, str(path)) != (exit_code, report(status, findings, version)):
                    raise ValueError("compatibility mismatch: " + name)
                results.append(name + (":v1" if version else ":legacy"))
        path = scratch / "fixture.json"
        path.write_text(json.dumps(legacy), encoding="utf-8")
        original = path.read_bytes()
        if invoke(root, "--upgrade-fixture", str(path)) != (0, valid) or path.read_bytes() != original:
            raise ValueError("migration compatibility mismatch")
        results.append("upgrade_non_mutating")
        path.write_text(json.dumps(valid), encoding="utf-8")
        if invoke(root, "--upgrade-fixture", str(path)) != (0, valid):
            raise ValueError("migration idempotence mismatch")
        results.append("upgrade_idempotent")
    return results


if __name__ == "__main__":
    cases = run_corpus(ROOT)
    print(json.dumps({"scope": "offline-only", "cases": cases, "count": len(cases), "status": "passed"}))
