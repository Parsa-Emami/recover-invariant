import argparse
import json
from pathlib import Path

from engine import evaluate


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("non-finite JSON constant")


def main():
    parser = argparse.ArgumentParser(description="Verify backup integrity and produce reproducible recovery evidence.")
    parser.add_argument("fixture", type=Path)
    options = parser.parse_args()
    try:
        if not options.fixture.is_file():
            raise ValueError("fixture must be a regular file")
        limit = 2 * 1024 * 1024
        with options.fixture.open("rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("fixture exceeds size limit")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
        if not isinstance(data, dict):
            raise ValueError("fixture must be a JSON object")
        findings = evaluate(data, options.fixture)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print(json.dumps({"status": "invalid_input", "findings": []}))
        return 2
    status = "findings" if findings else "ok"
    print(json.dumps({"status": status, "findings": findings}, sort_keys=True))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
