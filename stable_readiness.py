"""Fail-closed stable readiness report; this tool can never authorize publication."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GATES = {
    "research": "R02-R05 comparisons, real discovery, accepted specification and ADR",
    "core": "R07 accepted engine and exact image security gate",
    "integration": "R08/R10 accepted contracts and adapter provenance",
    "security": "R11 product security review and interruption tests",
    "performance": "R12 representative accepted-engine benchmarks",
    "independent": "R13 verified independent human evidence",
    "documentation": "R14 accepted product documentation",
    "beta": "R15 actual accepted public beta and feedback",
    "release_identity": "Reviewed version, tag protection and exact source identity",
    "artifact_verification": "Exact release artifact, full SBOM and signature verification",
    "support": "Approved compatibility, support and rollback policy",
}
SHA = re.compile(r"[0-9a-f]{40}")


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate key")
        result[k] = v
    return result


def assess(data):
    if not isinstance(data, dict) or set(data) != {"schema", "snapshot_commit", "gates"}:
        raise ValueError("invalid readiness record")
    if data["schema"] != "recover-invariant.readiness.v1" or not isinstance(data["snapshot_commit"], str) or not SHA.fullmatch(data["snapshot_commit"]):
        raise ValueError("invalid identity")
    if not isinstance(data["gates"], dict) or set(data["gates"]) != set(GATES):
        raise ValueError("missing or unknown gates")
    findings = []
    for key, description in GATES.items():
        entry = data["gates"][key]
        if not isinstance(entry, dict) or set(entry) != {"state", "reason"}:
            raise ValueError("invalid gate")
        # This is a blocker register, not an approval database. Even a locally
        # edited record cannot assert acceptance or trigger publishing.
        if entry["state"] not in ("blocked", "partial") or not isinstance(entry["reason"], str) or not entry["reason"].strip() or len(entry["reason"]) > 1000:
            raise ValueError("invalid gate state or reason")
        findings.append({"gate": key, "requirement": description, **entry})
    return {"schema": "recover-invariant.readiness-report.v1",
            "snapshot_commit": data["snapshot_commit"], "status": "blocked",
            "publication_authorized": False, "open_gates": findings}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--expect-blocked", action="store_true",
                        help="CI assertion that current policy remains blocked")
    args = parser.parse_args()
    try:
        with (ROOT / "release-readiness.json").open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("record too large")
        result = assess(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
    except (OSError, ValueError, TypeError, RecursionError):
        print(json.dumps({"status": "invalid_record", "publication_authorized": False}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if args.expect_blocked else 1


if __name__ == "__main__":
    raise SystemExit(main())
