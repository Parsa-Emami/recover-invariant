"""R10 experimental synthetic-only local Restic adapter."""
import argparse
import hashlib
import json
import os
import re
import secrets
import signal
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

SCHEMA = "recover-invariant.restic.report.v1"
CASE_NAMES = ("positive", "missing", "corrupt", "budget")
LIMIT = 120
LABEL = "recover-invariant-synthetic"


def fixture(count):
    return "".join(f"{i},{i * 60},event-{i:03d}\n" for i in range(1, count + 1)).encode("ascii")


def report(case, max_gap_s):
    return {"schema": SCHEMA, "case": case, "status": "invalid_input",
            "findings": [], "max_gap_s": max_gap_s, "restic_version": None, "integrity_check": None,
            "restore_exit": None, "restore_and_verify_ms": None,
            "rows_match": None, "rows_restored": None, "sha256": None,
            "source_watermark_s": None, "restored_watermark_s": None,
            "synthetic_gap_s": None, "cleanup_verified": None}


def fail(result, code):
    result["status"] = "findings"
    result["findings"].append(code)


def environment(root):
    # No inherited backend selectors, credentials, proxy or password command.
    home = root / "home"
    home.mkdir(mode=0o700)
    return {"HOME": str(home), "XDG_CONFIG_HOME": str(home),
            "XDG_CACHE_HOME": str(home), "TMPDIR": str(root),
            "PATH": os.defpath, "LANG": "C", "LC_ALL": "C",
            "RESTIC_REPOSITORY": str(root / "repository"),
            "RESTIC_PASSWORD": secrets.token_hex(32)}


def invoke(binary, args, env, cwd):
    # All arguments and paths are constructed internally. No shell or user repository.
    proc = subprocess.run([binary, *args], cwd=cwd, env=env,
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=LIMIT, check=False)
    return proc.returncode


def tool_version(binary, env, cwd):
    result = subprocess.run([binary, "version"], cwd=cwd, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=10, check=False)
    match = re.match(rb"restic ([0-9]+\.[0-9]+\.[0-9]+)(?:\s|$)", result.stdout)
    if result.returncode or not match:
        raise ValueError("unsupported version response")
    return match.group(1).decode("ascii")


def inspect_restore(target, expected):
    found = []
    def walk_error(error):
        raise error

    for directory, dirs, files in os.walk(target, followlinks=False, onerror=walk_error):
        parent = Path(directory)
        if any((parent / name).is_symlink() for name in dirs):
            return False
        for name in files:
            path = parent / name
            if path.is_symlink() or not path.is_file() or name != "rows.csv":
                return False
            found.append(path)
            if len(found) > 1:
                return False
    if len(found) != 1:
        return False
    with found[0].open("rb") as stream:
        return stream.read(len(expected) + 1) == expected


def damage_owned_pack(repository):
    # Only the internally initialized, private synthetic repository can reach here.
    packs = sorted(p for p in (repository / "data").glob("*/*")
                   if not p.is_symlink() and p.is_file())
    if not packs:
        return False
    pack = packs[0]
    original = pack.stat(follow_symlinks=False)
    if not stat.S_ISREG(original.st_mode) or original.st_uid != os.geteuid():
        return False
    # Restic packs can be owner-read-only. Modify only this generated pack,
    # then restore the exact original mode before testing integrity.
    mode = stat.S_IMODE(original.st_mode)
    pack.chmod(mode | stat.S_IWUSR)
    try:
        with pack.open("r+b") as stream:
            first = stream.read(1)
            if not first:
                return False
            stream.seek(0)
            stream.write(bytes([first[0] ^ 1]))
    finally:
        pack.chmod(mode)
    return True


def exercise(binary, root, case, result, run=invoke, version=tool_version):
    env = environment(root)
    source = root / "source"
    target = root / "restored"
    source.mkdir(mode=0o700)
    target.mkdir(mode=0o700)
    expected = fixture(100)
    (source / "rows.csv").write_bytes(expected)
    result["restic_version"] = version(binary, env, root)

    def command(*args, cwd=root):
        return run(binary, ["--no-cache", *args], env, cwd)

    if command("init") != 0:
        fail(result, "repository_init_failed")
        return
    if command("backup", "--host", LABEL, "rows.csv", cwd=source) != 0:
        fail(result, "backup_failed")
        return
    result["integrity_check"] = command("check", "--read-data") == 0
    if not result["integrity_check"]:
        fail(result, "integrity_check_failed")
        return
    (source / "rows.csv").write_bytes(fixture(101))
    result["source_watermark_s"] = 6060
    if case == "corrupt":
        if not damage_owned_pack(root / "repository"):
            fail(result, "corruption_fixture_failed")
            return
        result["integrity_check"] = command("check", "--read-data") == 0
        fail(result, "corruption_not_detected" if result["integrity_check"] else "integrity_check_failed")
        return

    snapshot = "0" * 64 if case == "missing" else "latest"
    started = time.monotonic_ns()
    result["restore_exit"] = command("restore", snapshot, "--target", str(target))
    if case == "missing":
        if result["restore_exit"] != 0 and not any(target.iterdir()):
            fail(result, "snapshot_unavailable")
        else:
            fail(result, "missing_snapshot_unexpected_outcome")
        return
    if result["restore_exit"] != 0:
        fail(result, "restore_failed")
        return
    result["rows_match"] = inspect_restore(target, expected)
    if not result["rows_match"]:
        fail(result, "row_invariants_failed")
        return
    result.update(rows_restored=100, sha256=hashlib.sha256(expected).hexdigest(),
                  restored_watermark_s=6000, synthetic_gap_s=60,
                  restore_and_verify_ms=(time.monotonic_ns() - started) // 1_000_000)
    if result["synthetic_gap_s"] > result["max_gap_s"]:
        fail(result, "synthetic_gap_budget_exceeded")
        return
    result["status"] = "ok"


def drill(case, binary=None, run=invoke, version=tool_version, max_gap_s=None):
    if max_gap_s is None:
        max_gap_s = 0 if case == "budget" else 60
    result = report(case, max_gap_s)
    if type(max_gap_s) is not int or not 0 <= max_gap_s <= 86400:
        result["max_gap_s"] = None
        result["findings"].append("invalid_gap_budget")
        return result
    if case not in CASE_NAMES:
        result["findings"].append("invalid_case")
        return result
    binary = binary or shutil.which("restic")
    if not binary:
        result["findings"].append("restic_not_available")
        return result
    # Trust the operator-installed executable and local account, not ambient backend config.
    binary = str(Path(binary).absolute())
    temp = None
    try:
        temp = tempfile.TemporaryDirectory(prefix="recover-r10-")
        root = Path(temp.name)
        exercise(binary, root, case, result, run, version)
    except subprocess.TimeoutExpired:
        fail(result, "tool_timeout")
    except KeyboardInterrupt:
        fail(result, "interrupted")
    except (OSError, ValueError):
        fail(result, "local_execution_failed")
    finally:
        if temp is not None:
            try:
                temp.cleanup()
                result["cleanup_verified"] = not root.exists()
            except OSError:
                result["cleanup_verified"] = False
            if not result["cleanup_verified"]:
                fail(result, "cleanup_not_verified")
    return result


def interrupted(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--case", choices=CASE_NAMES, default="positive")
    parser.add_argument("--max-gap-s", type=int, help="synthetic data gap budget; default 60, budget case 0")
    args = parser.parse_args()
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        result = drill(args.case, max_gap_s=args.max_gap_s)
    finally:
        signal.signal(signal.SIGTERM, previous)
    print(json.dumps(result, sort_keys=True))
    return {"ok": 0, "findings": 1, "invalid_input": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
