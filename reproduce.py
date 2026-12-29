"""R13 reproducibility harness. Machine evidence is never independent human approval."""
import argparse
import datetime
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "recover-invariant.reproduction.v1"
ROOT = Path(__file__).resolve().parent
REPORT = "recover-invariant.checksum.report.v1"


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                          timeout=120, check=False)


def git(root, *args):
    result = run(["git", *args], root)
    if result.returncode:
        raise ValueError("git inspection failed")
    return result.stdout.strip()


def snapshot(root):
    commit = git(root, "rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("unexpected commit format")
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root.resolve():
        raise ValueError("not repository root")
    if git(root, "status", "--porcelain", "--untracked-files=all", "--ignored"):
        raise ValueError("checkout must be clean, including ignored files")
    return commit


def expected(status, codes=()):
    return {"schema": REPORT, "status": status, "findings": [{"code": c} for c in codes]}


def check_case(root, name, fixture, exit_code, report, run_process=run):
    result = run_process([sys.executable, "-B", str(root / "check.py"),
                          "--output-version", "v1", str(fixture)], root)
    try:
        observed = json.loads(result.stdout)
    except (ValueError, TypeError, RecursionError):
        observed = None
    passed = result.returncode == exit_code and not result.stderr and observed == report
    # Never echo unexpected content, paths or raw stderr.
    return {"case": name, "expected_exit": exit_code, "observed_exit": result.returncode,
            "passed": passed, "expected_status": report["status"],
            "expected_findings": report["findings"]}


def checks(root):
    with tempfile.TemporaryDirectory(prefix="recover-r13-") as directory:
        scratch = Path(directory)
        malformed = scratch / "malformed.json"
        malformed.write_bytes(b'{"schema": 1, "schema": 2}')
        missing = scratch / "missing.json"
        missing.write_text(json.dumps({"backup_file": "absent.bin", "sha256": "0" * 64}))
        overflow = scratch / "overflow.json"
        overflow.write_text('{"backup_file":"absent.bin","sha256":"' + "0" * 64 + '","extra":1e999}')
        cases = [
            ("valid", root / "examples/pass-v1.json", 0, expected("ok")),
            ("checksum_mismatch", root / "examples/finding.json", 1, expected("findings", ("checksum_mismatch",))),
            ("missing_backup", missing, 1, expected("findings", ("backup_missing_or_outside_fixture_directory",))),
            ("duplicate_key", malformed, 2, expected("invalid_input")),
            ("overflow_number", overflow, 2, expected("invalid_input")),
        ]
        results = [check_case(root, *case) for case in cases]
    if scratch.exists():
        raise ValueError("temporary cleanup failed")
    return results


def reproduce(root):
    commit = snapshot(root)
    cases = checks(root)
    # -B and inherited setting prevent the test suite and its children from dirtying checkout.
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                           cwd=root, env=env, capture_output=True, text=True, timeout=120, check=False)
    counts = re.findall(r"(?m)^Ran ([0-9]+) tests? in ", tests.stderr)
    test_count = int(counts[-1]) if counts else None
    deps = run([sys.executable, "-B", "scripts/check_dependencies.py"], root)
    clean_after = snapshot(root) == commit
    passed = all(c["passed"] for c in cases) and tests.returncode == 0 and bool(test_count) and deps.returncode == 0 and clean_after
    return {"schema": SCHEMA, "commit": commit, "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "environment": {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine()},
            "evidence_kind": "automated_reproduction", "independent_human_acceptance": False,
            "scope": "offline_checksum_only", "clean_checkout_verified": clean_after,
            "cases": cases, "unit_tests": {"exit": tests.returncode, "count": test_count},
            "dependency_guard_exit": deps.returncode, "status": "passed" if passed else "failed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.parse_args()
    try:
        result = reproduce(ROOT)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        result = {"schema": SCHEMA, "evidence_kind": "automated_reproduction",
                  "independent_human_acceptance": False, "status": "failed",
                  "reason": "checkout_or_execution_precondition_failed"}
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(result["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
