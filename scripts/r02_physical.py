"""Compare physical PostgreSQL recovery in a new, socket-only lab per trial."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time


def fixture(n):
    return "".join(f"{i},{60*i},event-{i:03d}\n" for i in range(1, n+1))


def sample(iteration, root):
    source, target, missing, partial = (root / d for d in ("source", "target", "missing", "partial"))
    socket = root / "socket"
    socket.mkdir(mode=0o700)
    for path in (target, missing, partial):
        path.mkdir(mode=0o700)
    config = root / "pgbackrest.conf"
    # No credentials, inherited connection options, default repository or remote listener.
    env = {"HOME": str(root), "PATH": os.environ["PATH"], "PGHOST": str(socket),
           "LC_ALL": "C", "PGDATABASE": "postgres", "PGUSER": "postgres"}
    config.write_text(f"""[global]
repo1-path={root}/repository
lock-path={root}/locks
log-path={root}/logs
spool-path={root}/spool
log-level-console=warn
log-level-file=off
archive-timeout=30
process-max=1
repo1-bundle=n
[lab]
pg1-path={source}
pg1-socket-path={socket}
pg1-user=postgres
""", encoding="ascii")
    cmd = ["pgbackrest", f"--config={config}", "--stanza=lab"]
    def run(*args, failure=False):
        p = subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=120)
        if (p.returncode != 0) != failure:
            raise RuntimeError(f"{args[0]} {args[-1][:24]} unexpected exit {p.returncode}: "
                               f"{p.stderr[-600:]} {p.stdout[-350:]}")
        return p
    @contextmanager
    def active(data, archive):
        options = f"-c listen_addresses='' -k {socket} -c archive_mode={archive}"
        try:
            run("pg_ctl", "-D", str(data), "-w", "-t", "45", "-l", str(root/"postgres.log"),
                "-o", options, "start")
            yield
        finally:
            if (data/"postmaster.pid").exists():
                run("pg_ctl", "-D", str(data), "-w", "-t", "30", "-m", "fast", "stop")
    def sql(query):
        return run("psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-c", query).stdout
    def rows():
        return sql("COPY (SELECT * FROM events ORDER BY id) TO STDOUT WITH CSV")
    run("initdb", "-D", str(source), "-U", "postgres", "--auth-local=trust",
        "--auth-host=reject", "--no-locale", "--encoding=UTF8")
    with (source/"postgresql.conf").open("a", encoding="ascii") as file:
        file.write(f"\narchive_command = 'pgbackrest --config={config} --stanza=lab archive-push %p'\n")
    with active(source, "on"):
        sql("CREATE TABLE events(id int PRIMARY KEY, ts int NOT NULL, payload text NOT NULL);"
            "INSERT INTO events SELECT i, i*60, 'event-'||lpad(i::text,3,'0') FROM generate_series(1,100) i")
        if rows() != fixture(100):
            raise RuntimeError("source fixture mismatch")
        run(*cmd, "stanza-create")
        run(*cmd, "check")
        run(*cmd, "--type=full", "backup")
        info = json.loads(run(*cmd, "--output=json", "info").stdout)
        backup, = info[0]["backup"]
        if backup["type"] != "full" or backup.get("error"):
            raise RuntimeError("full backup missing")
        sql("INSERT INTO events VALUES (101,6060,'event-101')")
        if rows() != fixture(101):
            raise RuntimeError("source did not advance")
        version = sql("SHOW server_version").strip()
    absent = run(*cmd, f"--pg1-path={missing}", "--set=20000101-000000F", "restore", failure=True)
    if any(missing.iterdir()) or "20000101-000000F" not in absent.stderr + absent.stdout:
        raise RuntimeError("missing archive check inconclusive")
    def restore(path):
        return [*cmd, f"--pg1-path={path}", "--set="+backup["label"], "--type=immediate",
                "--target-action=promote", "restore"]
    # Wait for actual writes. A timeout or natural completion is not an interruption.
    with subprocess.Popen(restore(partial), env=env, cwd=root, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        deadline = time.monotonic()+30
        try:
            while proc.poll() is None and time.monotonic() < deadline and not (partial/"base").exists():
                time.sleep(0.001)
            if proc.poll() is not None or not (partial/"base").exists():
                raise RuntimeError("interruption barrier was not reached")
            proc.terminate()
            interrupted = proc.wait(timeout=15)
            if not interrupted or (partial/"global/pg_control").exists():
                raise RuntimeError("interrupted restore exposed a control file")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    start = time.monotonic_ns()
    run(*restore(target))
    with active(target, "off"):
        # pg_ctl reports readiness once read-only connections are possible.
        # Promotion through recovery_target_action may still be in progress.
        deadline = time.monotonic() + 30
        while sql("SELECT NOT pg_is_in_recovery()").strip() != "t":
            if time.monotonic() >= deadline:
                raise RuntimeError("target still in recovery")
            time.sleep(0.2)
        result = rows()
        if result != fixture(100):
            raise RuntimeError("physical restore did not recover exactly the saved rows")
        elapsed = (time.monotonic_ns()-start)//1_000_000
    if any((p/"postmaster.pid").exists() for p in (source, target)):
        raise RuntimeError("cluster shutdown not verified")
    return {"trial": iteration, "tool": run("pgbackrest", "version").stdout.strip(), "postgres": version,
            "rows_restored": 100, "sha256": hashlib.sha256(result.encode()).hexdigest(),
            "synthetic_gap_s": 60, "health_ok": True, "missing_exit": absent.returncode,
            "interrupt_exit": interrupted, "restore_start_and_verify_ms": elapsed}


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("A non-root test account is required")
    for number in range(1, 4):
        started = datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="ri-r02-") as directory:
            root = Path(directory)
            record = sample(number, root)
        if root.exists():
            raise RuntimeError("cleanup incomplete")
        print(json.dumps(dict(record, host=platform.platform(), cpus=os.cpu_count(),
                              started=started, finished=datetime.now(timezone.utc).isoformat(),
                              cleanup_verified=True), sort_keys=True), flush=True)
