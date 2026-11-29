"""Versioned local checksum contracts; no live restore or network API."""
import re
from pathlib import Path

FIXTURE_SCHEMA = "recover-invariant.checksum.fixture.v1"
REPORT_SCHEMA = "recover-invariant.checksum.report.v1"
_FIELDS = {"backup_file", "sha256"}


def validate_v1(data):
    if set(data) != _FIELDS | {"schema"} or data["schema"] != FIXTURE_SCHEMA:
        raise ValueError("unsupported fixture schema or fields")
    path = data["backup_file"]
    digest = data["sha256"]
    if (not isinstance(path, str) or not path or "\x00" in path
            or Path(path).is_absolute()):
        raise ValueError("invalid backup path")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("invalid digest")
    return data


def parse_fixture(data):
    if not isinstance(data, dict):
        raise ValueError("fixture must be an object")
    if "schema" in data:
        return validate_v1(data)
    # Preserve existing pre-versioning behavior for unversioned input.
    return data


def upgrade_fixture(data):
    """Return canonical v1 data without silently dropping legacy fields."""
    if not isinstance(data, dict):
        raise ValueError("fixture must be an object")
    if "schema" in data:
        return dict(validate_v1(data))
    if set(data) != _FIELDS:
        raise ValueError("legacy upgrade requires exactly the known fields")
    return validate_v1({"schema": FIXTURE_SCHEMA, **data})


def make_report(status, findings, version):
    report = {"status": status, "findings": findings}
    if version == "v1":
        report["schema"] = REPORT_SCHEMA
    elif version != "legacy":
        raise ValueError("unsupported output version")
    return report
