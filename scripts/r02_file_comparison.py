"""R02 local comparison: synthetic file snapshots, no credentials or production resources."""
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
import secrets
import signal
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


def interrupt(command, destination, env, marker_count, timeout=90):
    """Stop only this lab's restore after it begins creating the extra files."""
    with subprocess.Popen(command, cwd=destination, env=env, start_new_session=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        try:
            deadline = time.monotonic() + timeout
            while proc.poll() is None and time.monotonic() < deadline:
                if next(destination.glob("markers/*.dat"), None) is not None:
                    os.killpg(proc.pid, signal.SIGKILL)
                    code = proc.wait(timeout=10)
                    count = len(list(destination.glob("markers/*.dat")))
                    if code == -signal.SIGKILL and 0 < count < marker_count:
                        return code, count
                    raise RuntimeError("no partial restore witnessed")
                time.sleep(0.001)
            raise RuntimeError("restore did not reach interruption barrier")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=10)


def interrupted_snapshot(tool, root, repo, env, before):
    # Keep the timed single-file restore comparable to earlier observations.
    src, out = root / "interruption-input", root / "partial"
    src.mkdir()
    out.mkdir()
    (src / "rows.csv").write_bytes(before)
    markers = src / "markers"
    markers.mkdir()
    count = 1024
    for i in range(count):
        (markers / f"{i:04d}.dat").write_bytes(hashlib.sha256(str(i).encode()).digest() * 128)
    if tool == "restic":
        run(["restic", "backup", "rows.csv", "markers"], cwd=src, env=env)
        run(["restic", "check", "--read-data"], env=env)
        cmd = ["restic", "restore", "latest", "--target", str(out)]
    else:
        run(["borg", "create", f"{repo}::interrupt", "rows.csv", "markers"], cwd=src, env=env)
        run(["borg", "check", "--verify-data", str(repo)], env=env)
        cmd = ["borg", "extract", f"{repo}::interrupt"]
    code, observed = interrupt(cmd, out, env, count)
    return {"interrupt_exit": code, "partial_markers": observed, "expected_markers": count}


def compare(tool, iteration, root):
    if tool not in ("borg", "restic"):
        raise ValueError("unsupported tool")
    src = root / "source"
    src.mkdir()
    before = rows(100)
    (src / "rows.csv").write_bytes(before)
    repo = root / "repo"
    out = root / "restore"
    out.mkdir()
    missing = root / "missing"
    missing.mkdir()
    env = {"HOME": str(root), "PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8",
           "TMPDIR": str(root), "XDG_CACHE_HOME": str(root / "cache")}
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
    interrupted = interrupted_snapshot(tool, root, repo, env, before)
    source = (src / "rows.csv").read_bytes()
    if source != rows(101):
        raise RuntimeError("source changed during restore")
    def watermark(data):
        return int(data.splitlines()[-1].split(b",")[1])
    version = run([tool, "version" if tool == "restic" else "--version"], env=env)
    return {"tool": tool, "iteration": iteration, "version": version.stdout.strip(),
            "restore_exit": 0, "source_unchanged": True, **interrupted,
            "rows_restored": len(restored.splitlines()), "sha256": hashlib.sha256(restored).hexdigest(),
            "source_watermark_s": watermark(source), "restored_watermark_s": watermark(restored),
            "synthetic_gap_s": watermark(source) - watermark(restored), "restore_and_verify_ms": elapsed,
            "missing_archive_exit": negative.returncode, "integrity_check": "passed"}


def main():
    print(json.dumps({"host": platform.platform(), "cpu_count": os.cpu_count(),
                      "scope": "file export recovery only; no database health claim"}), flush=True)
    for tool in ("restic", "borg"):
        for iteration in range(1, 4):
            started = datetime.now(timezone.utc).isoformat()
            with tempfile.TemporaryDirectory(prefix="recover-r02-") as directory:
                root = Path(directory)
                report = compare(tool, iteration, root)
            report.update(started=started, finished=datetime.now(timezone.utc).isoformat())
            report["cleanup_verified"] = not root.exists()
            if not report["cleanup_verified"]:
                raise RuntimeError("temporary directory not removed")
            print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
