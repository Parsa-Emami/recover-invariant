"""Read-only validation of the R07 and R10 synthetic drill reports."""
import hashlib
import re


def require(ok):
    if not ok:
        raise ValueError("invalid drill evidence")


def exact(actual, expected):
    # Reject bools as integer fields and numeric flags in place of booleans.
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and actual.keys() == expected.keys())
        for key, value in expected.items():
            exact(actual[key], value)
    else:
        require(type(actual) is type(expected) and actual == expected)


def duration(value):
    require(type(value) is int and 0 <= value <= 120_000)
    return value


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value))
    return value


def postgres_drill(reports):
    require(type(reports) is list and len(reports) == 4)
    image = digest(reports[0]["image"])
    podman = reports[0]["podman_version"]
    version = reports[0]["postgres_version"]
    require(isinstance(podman, str) and re.fullmatch(r"podman version [0-9]{1,3}(\.[0-9]{1,3}){2}", podman))
    require(isinstance(version, str) and re.fullmatch(r"17[0-9]{4}", version))
    outcomes = ([], ["restore_failed"], ["synthetic_rpo_budget_exceeded"],
                ["backup_failed", "interrupted"])
    for i, (record, findings) in enumerate(zip(reports, outcomes, strict=True)):
        restored = i in (0, 2)
        expected = {
            "schema": "recover-invariant.restore.v1", "status": "findings" if findings else "ok",
            "image": image, "podman_version": podman, "postgres_version": version,
            "findings": findings, "cleanup_verified": True,
            "source_watermark_s": 180 if i != 3 else None,
            "restored_watermark_s": 120 if restored else None,
            "synthetic_data_gap_s": 60 if restored else None,
            "rows_match": True if restored else None, "health_ok": True if restored else None,
            "rto_ms": duration(record["rto_ms"]) if restored else None,
        }
        if i != 3:
            expected["archive_sha256"] = digest(record["archive_sha256"])
        exact(record, expected)
    return reports[0]["rto_ms"]


def restic_drill(reports):
    require(type(reports) is list and len(reports) == 4)
    outcomes = {"positive": [], "missing": ["snapshot_unavailable"],
                "corrupt": ["integrity_check_failed"], "budget": ["synthetic_gap_budget_exceeded"]}
    payload = "".join(f"{i},{i * 60},event-{i:03d}\n" for i in range(1, 101))
    rows_hash = hashlib.sha256(payload.encode("ascii")).hexdigest()
    for record, (case, findings) in zip(reports, outcomes.items(), strict=True):
        restored = case in ("positive", "budget")
        exact(record, {
            "schema": "recover-invariant.restic.report.v1", "case": case,
            "restic_version": "0.20.0", "max_gap_s": 0 if case == "budget" else 60,
            "status": "findings" if findings else "ok", "exit": int(bool(findings)),
            "findings": findings, "cleanup_verified": True, "integrity_check": case != "corrupt",
            "source_watermark_s": 6060, "restored_watermark_s": 6000 if restored else None,
            "restore_exit": 0 if restored else (1 if case == "missing" else None),
            "restore_and_verify_ms": duration(record["restore_and_verify_ms"]) if restored else None,
            "rows_match": True if restored else None, "rows_restored": 100 if restored else None,
            "sha256": rows_hash if restored else None, "synthetic_gap_s": 60 if restored else None,
        })
    return reports[0]["restore_and_verify_ms"]


def assess(bundle):
    require(isinstance(bundle, dict) and set(bundle) == {"schema", "postgres", "restic"})
    require(bundle["schema"] == "recover-invariant.drills.v1")
    return {
        "schema": "recover-invariant.drill-check.v1",
        "status": "consistent",
        "scope": "recorded_synthetic_evidence_only",
        "postgres_positive_ms": postgres_drill(bundle["postgres"]),
        "restic_positive_ms": restic_drill(bundle["restic"]),
        "scenarios": 8,
    }
