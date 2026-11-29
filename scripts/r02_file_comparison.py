"""R02 local comparison: synthetic file snapshots, no credentials or production resources."""
import hashlib
import json
import os
import platform
import secrets
import subprocess
import tempfile
import time
from pathlib import Path


def run(args, cwd=None, env=None, expected=0):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True,
                            timeout=120, check=False)
    if (expected == 0 and result.returncode != 0) or (expected != 0 and result.returncode == 0):
        raise RuntimeError(f"{args[0]} {args[1]} unexpected exit {result.returncode}")
    return result


def rows(count):
    return "".join(f"{i},{i * 60},event-{i:03d}\n" for i in range(1, count + 1)).encode()


def compare(tool, iteration, root):
    src = root / "source"
    src.mkdir()
    before = rows(100)
    (src / "rows.csv").write_bytes(before)
    repo = root / "repo"
    out = root / "restore"
    out.mkdir()
    missing = root / "missing"
    missing.mkdir()
    env = os.environ.copy()
    if tool == "restic":
        env["RESTIC_REPOSITORY"] = str(repo)
        env["RESTIC_PASSWORD"] = secrets.token_hex(32)
        run(["restic", "init"], env=env)
        run(["restic", "backup", "rows.csv"], cwd=src, env=env)
        run(["restic", "check", "--read-data"], env=env)
    else:
        run(["borg", "init", "--encryption=none", str(repo)], env=env)
        run(["borg", "create", f"{repo}::snapshot", "rows.csv"], cwd=src, env=env)
        run(["borg", "check", "--verify-data", str(repo)], env=env)
    (src / "rows.csv").write_bytes(rows(101))
    started = time.monotonic_ns()
    if tool == "restic":
        run(["restic", "restore", "latest", "--target", str(out)], env=env)
    else:
        run(["borg", "extract", f"{repo}::snapshot"], cwd=out, env=env)
    recovered_files = list(out.rglob("rows.csv"))
    if len(recovered_files) != 1 or recovered_files[0].read_bytes() != before:
        raise RuntimeError(f"{tool}: restored rows differ")
    restored = recovered_files[0].read_bytes()
    elapsed = (time.monotonic_ns() - started) // 1_000_000
    if tool == "restic":
        negative = run(["restic", "restore", "0" * 64, "--target", str(missing)], env=env, expected=1)
    else:
        negative = run(["borg", "extract", f"{repo}::nonexistent"], cwd=missing, env=env, expected=1)
    if list(missing.rglob("rows.csv")):
        raise RuntimeError("missing archive produced recovery data")
    return {"tool": tool, "iteration": iteration, "version": run([tool, "version" if tool == "restic" else "--version"]).stdout.strip(),
            "rows_restored": len(restored.splitlines()), "sha256": hashlib.sha256(restored).hexdigest(),
            "source_watermark_s": 6060, "restored_watermark_s": 6000,
            "synthetic_gap_s": 60, "restore_and_verify_ms": elapsed,
            "missing_archive_exit": negative.returncode, "integrity_check": "passed"}


def main():
    print(json.dumps({"host": platform.platform(), "cpu_count": os.cpu_count(),
                      "scope": "file export recovery only; no database health claim"}), flush=True)
    for tool in ("restic", "borg"):
        for iteration in range(1, 4):
            with tempfile.TemporaryDirectory(prefix="recover-r02-") as directory:
                root = Path(directory)
                report = compare(tool, iteration, root)
            report["cleanup_verified"] = not root.exists()
            if not report["cleanup_verified"]:
                raise RuntimeError("temporary directory not removed")
            print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
