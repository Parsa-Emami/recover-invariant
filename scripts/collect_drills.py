"""Collect only typed synthetic drill output from the two pinned CI harnesses."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check import read_fixture, unique_object
from drill_evidence import assess
from safe_files import regular_file


def lines(path, count):
    with regular_file(path) as (stream, _):
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("oversize log")
    parts = raw.decode("utf-8").splitlines()
    if len(parts) != count:
        raise ValueError("unexpected record count")
    return parts


def collect(pg, restic):
    reports = [read_fixture(pg / f"{name}.json") for name in ("positive", "corrupt", "budget")]
    interrupted, summary = lines(pg / "interruption.log", 2)
    if summary != "SIGTERM during backup: exit 1, cleanup verified.":
        raise ValueError("missing interruption acknowledgement")
    reports.append(json.loads(interrupted, object_pairs_hook=unique_object))
    rows = [json.loads(line, object_pairs_hook=unique_object) for line in lines(restic, 4)]
    bundle = {"schema": "recover-invariant.drills.v1", "postgres": reports, "restic": rows}
    assess(bundle)
    return bundle


if __name__ == "__main__":
    try:
        print(json.dumps(collect(Path(sys.argv[1]), Path(sys.argv[2])), allow_nan=False))
    except (ValueError, OSError, KeyError, IndexError, TypeError, RecursionError):
        raise SystemExit("Invalid or missing synthetic drill observations")
