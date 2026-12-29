import argparse
import json
import math
from pathlib import Path

from contracts import make_report, parse_fixture, upgrade_fixture
from engine import evaluate
from safe_files import FIXTURE_LIMIT, regular_file


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("non-finite JSON constant")


def finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("non-finite JSON number")
    return parsed


def read_fixture(path):
    with regular_file(path) as (stream, info):
        if info.st_size > FIXTURE_LIMIT:
            raise ValueError("fixture exceeds size limit")
        raw = stream.read(FIXTURE_LIMIT + 1)
    if len(raw) > FIXTURE_LIMIT:
        raise ValueError("fixture exceeds size limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant, parse_float=finite_float)


def main():
    parser = argparse.ArgumentParser(description="Verify backup integrity and produce reproducible recovery evidence.",
                                     allow_abbrev=False)
    parser.add_argument("fixture", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output-version", choices=("legacy", "v1"), default="legacy",
                      help="report contract (default: legacy)")
    mode.add_argument("--upgrade-fixture", action="store_true",
                      help="emit a v1 fixture without reading its backup")
    mode.add_argument("--drill-evidence", action="store_true",
                      help="validate the recorded R07 and R10 synthetic drill matrix offline")
    options = parser.parse_args()
    if options.drill_evidence:
        from drill_evidence import assess

        try:
            report = assess(read_fixture(options.fixture))
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            print(json.dumps({"schema": "recover-invariant.drill-check.v1",
                              "status": "invalid_input"}, sort_keys=True))
            return 2
        print(json.dumps(report, sort_keys=True))
        return 0
    try:
        data = read_fixture(options.fixture)
        if options.upgrade_fixture:
            print(json.dumps(upgrade_fixture(data), sort_keys=True))
            return 0
        findings = evaluate(parse_fixture(data), options.fixture)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        version = "v1" if options.upgrade_fixture else options.output_version
        print(json.dumps(make_report("invalid_input", [], version), sort_keys=True))
        return 2
    status = "findings" if findings else "ok"
    print(json.dumps(make_report(status, findings, options.output_version), sort_keys=True))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
