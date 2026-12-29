"""Three disposable PostgreSQL logical restore trials. Linux, non-root."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import socket
import subprocess
import tempfile
import time


EXPORT = "COPY (SELECT * FROM public.events ORDER BY id) TO STDOUT WITH CSV"
HEALTH = "SELECT current_database(), NOT pg_is_in_recovery(), inet_server_addr() IS NULL"
# This trigger exists only in the interruption target, never in the backup.
BARRIER = """CREATE FUNCTION r02_pause() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT count(*) FROM public.events) <> 50 THEN
    RAISE EXCEPTION 'unexpected progress';
  END IF;
  PERFORM pg_sleep(90);
  RETURN NEW;
END $$;
CREATE TRIGGER r02_progress BEFORE INSERT ON public.events
FOR EACH ROW WHEN (NEW.id = 51) EXECUTE FUNCTION r02_pause()"""
CANCEL = """SELECT pg_cancel_backend(pid) FROM pg_stat_activity
WHERE datname='interrupted' AND application_name='r02-restore'
AND backend_type='client backend' AND wait_event='PgSleep'
AND state='active' AND query LIKE 'COPY public.events %'"""


def now():
    return datetime.now(timezone.utc).isoformat()


def environment(root):
    return {"PATH": os.environ["PATH"], "HOME": str(root), "LC_ALL": "C", "TZ": "UTC",
            "PGHOST": str(root / "socket"), "PGPORT": "55432", "PGUSER": "postgres",
            "PGDATABASE": "postgres", "PGCONNECT_TIMEOUT": "5", "PGAPPNAME": "r02-restore"}


def verify(data, count):
    expected = "".join(f"{i},{60*i},event-{i:03d}\n" for i in range(1, count+1)).encode()
    if data != expected:
        raise RuntimeError(f"canonical {count}-row export mismatch")
    return {"rows": count, "latest_s": int(data.splitlines()[-1].split(b",")[1]),
            "sha256": hashlib.sha256(data).hexdigest()}


def require_failure(result, message):
    if result.returncode <= 0 or message not in result.stderr:
        raise RuntimeError(f"inconclusive restore failure, expected {message!r}")


def cancel_copy(args, options, sql, timeout=30):
    """Cancel only after a COPY is demonstrably asleep with 50 staged rows."""
    with subprocess.Popen(args, **options) as child:
        deadline = time.monotonic() + timeout
        try:
            while child.poll() is None and time.monotonic() < deadline:
                if sql("postgres", CANCEL) == b"t\n":
                    out, err = child.communicate(timeout=15)
                    return subprocess.CompletedProcess(args, child.returncode, out, err)
                time.sleep(0.05)
            raise RuntimeError("active COPY interruption barrier was not observed")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def configure(root, env, loopback):
    if not loopback:
        (root / "socket").mkdir(mode=0o700)
        return (["--auth-local=trust", "--auth-host=reject"],
                f"-c listen_addresses='' -k {env['PGHOST']} -p 55432 -c unix_socket_permissions=0700")
    # Explicit fallback only for labs in which AF_UNIX bind is denied.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host, port = sock.getsockname()
    init, auth = root / "initial", root / "client"
    secret = secrets.token_hex(32)
    for path, value in ((init, secret), (auth, f"{host}:{port}:*:postgres:{secret}")):
        path.touch(mode=0o600, exist_ok=False)
        path.write_text(value + "\n")
    env.update(PGHOST=host, PGPORT=str(port), PGPASSFILE=str(auth), PGSSLMODE="disable",
               PGGSSENCMODE="disable", PGREQUIREAUTH="scram-sha-256")
    return (["--auth-local=reject", "--auth-host=scram-sha-256", f"--pwfile={init}"],
            f"-h 127.0.0.1 -k '' -p {port}")


def sample(root, record, loopback):
    env = environment(root)
    auth, server = configure(root, env, loopback)
    options = dict(env=env, cwd=root, stdin=subprocess.DEVNULL,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    data = root / "data"
    archive = root / "events.dump"

    def run(*args, failure=None, interrupt=False):
        args = list(map(str, args))
        started = time.monotonic_ns()
        if interrupt:
            result = cancel_copy(args, options, sql)
        else:
            result = subprocess.run(args, timeout=75, **options)
        record["commands"].append({"argv": [s.replace(str(root), "<lab>") for s in args],
                                   "exit": result.returncode,
                                   "ms": (time.monotonic_ns()-started)//1_000_000})
        if failure:
            require_failure(result, failure)
        else:
            result.check_returncode()
        return result

    def sql(db, query):
        return run("psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-d", db, "-c", query).stdout

    def healthy(db):
        if sql(db, HEALTH) != f"{db}|t|{'f' if loopback else 't'}\n".encode():
            raise RuntimeError(f"unexpected database or health result for {db}")

    def restore(db, path, *extra, **kwargs):
        return run("pg_restore", "--single-transaction", "--exit-on-error", "--no-owner",
                   "--no-privileges", "--dbname", db, *extra, path, **kwargs)

    run("initdb", "-D", data, "-U", "postgres", *auth,
        "--no-locale", "--encoding=UTF8")
    try:
        run("pg_ctl", "-D", data, "-w", "-t", "45", "-l", root / "postgres.log",
            "-o", server, "start")
        if sql("postgres", "SHOW data_directory").decode().strip() != str(data):
            raise RuntimeError("wrong database cluster")
        record["server"] = sql("postgres", "SHOW server_version").decode().strip()
        sql("postgres", "CREATE DATABASE source TEMPLATE template0")
        sql("source", "CREATE TABLE events(id int PRIMARY KEY, ts int NOT NULL, payload text NOT NULL);"
            "INSERT INTO events SELECT i, i*60, 'event-'||lpad(i::text,3,'0') FROM generate_series(1,100) i")
        record["before"] = verify(sql("source", EXPORT), 100)
        run("pg_dump", "--format=custom", "--no-owner", "--no-privileges", "--file", archive,
            "--dbname", "source")
        saved = archive.read_bytes()
        record["archive"] = {"bytes": len(saved), "sha256": hashlib.sha256(saved).hexdigest()}
        sql("source", "INSERT INTO events VALUES (101,6060,'event-101')")
        record["after"] = verify(sql("source", EXPORT), 101)
        corrupt = root / "damaged.dump"
        corrupt.write_bytes(b"BAD!!" + saved[5:])  # destroy custom format magic in a copy
        for db in ("missing", "corrupt", "interrupted", "valid"):
            sql("postgres", f"CREATE DATABASE {db} TEMPLATE template0")
            started = time.monotonic_ns()
            case = {"started": now()}
            record["cases"][db] = case
            if db in ("missing", "corrupt"):
                path = root / "absent.dump" if db == "missing" else corrupt
                error = b"No such file" if db == "missing" else b"does not appear to be a valid archive"
                result = restore(db, path, failure=error)
                if sql(db, "SELECT to_regclass('public.events') IS NULL") != b"t\n":
                    raise RuntimeError("failed restore left an events table")
                case.update(no_table=True, error=error.decode())
            elif db == "interrupted":
                restore(db, archive, "--section=pre-data")
                sql(db, BARRIER)
                error = b"canceling statement due to user request"
                result = restore(db, archive, "--data-only", interrupt=True, failure=error)
                if sql(db, "SELECT count(*) FROM public.events") != b"0\n":
                    raise RuntimeError("interrupted transaction left visible rows")
                case.update(staged_rows=50, visible_rows=0, error=error.decode())
            else:
                result = restore(db, archive)
                restored = verify(sql(db, EXPORT), 100)
                case.update(restored=restored, synthetic_gap_s=record["after"]["latest_s"]-restored["latest_s"])
            healthy(db)
            case.update(exit=result.returncode, health_ok=True, finished=now(),
                        restore_and_check_ms=(time.monotonic_ns()-started)//1_000_000)
            healthy("source")
            verify(sql("source", EXPORT), 101)
            if archive.read_bytes() != saved:
                raise RuntimeError("archive changed")
            case.update(source_and_archive_unchanged=True)
    finally:
        if (data / "postmaster.pid").exists():
            run("pg_ctl", "-D", data, "-w", "-t", "45", "-m", "fast", "stop")
        if (data / "postmaster.pid").exists():
            raise RuntimeError("shutdown unverified")
        record["shutdown_verified"] = True


def metadata():
    versions = {}
    for tool in ("initdb", "pg_ctl", "postgres", "psql", "pg_dump", "pg_restore"):
        version = subprocess.check_output([tool, "--version"], env={"PATH": os.environ["PATH"]})
        versions[tool] = {"version": version.decode().strip(),
                          "sha256": hashlib.sha256(Path(shutil.which(tool)).read_bytes()).hexdigest()}
    return {"os": platform.freedesktop_os_release()["PRETTY_NAME"], "kernel": platform.release(),
            "arch": platform.machine(), "cpus": len(os.sched_getaffinity(0)),
            "ram_kib": int(Path("/proc/meminfo").read_text().splitlines()[0].split()[1]),
            "storage": subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "--target", "/tmp"],
                                               text=True).strip(),
            "tools": versions, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def main():
    if os.geteuid() == 0:
        raise SystemExit("A non-root test account is required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loopback", action="store_true", help="private SCRAM loopback if socket bind is denied")
    loopback = parser.parse_args().loopback
    print(json.dumps(dict(metadata(), loopback=loopback), sort_keys=True), flush=True)
    for trial in range(1, 4):
        record = {"trial": trial, "started": now(), "commands": [], "cases": {}, "passed": False}
        root = None
        try:
            with tempfile.TemporaryDirectory(dir="/tmp", prefix="ri-r02-logical-") as directory:
                root = Path(directory)
                sample(root, record, loopback)
            if root.exists():
                raise RuntimeError("cleanup incomplete")
            record["passed"] = True
        finally:
            record.update(finished=now(), cleanup_verified=root is not None and not root.exists())
            print(json.dumps(record, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
