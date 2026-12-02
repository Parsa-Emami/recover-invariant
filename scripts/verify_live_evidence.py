"""Validate live evidence from the synthetic R07 acceptance workflow."""
import json
import re
import sys
from pathlib import Path


def verify(case, data, image):
    def require(condition, reason):
        if not condition:
            raise ValueError(reason)

    require(data["schema"] == "recover-invariant.restore.v1", "schema")
    require(data["image"] == image, "image")
    require(data["cleanup_verified"] is True, "cleanup")
    require(re.fullmatch(r"[0-9a-f]{64}", data["archive_sha256"]), "archive hash")
    require(data["source_watermark_s"] == 180, "source watermark")
    require(re.fullmatch(r"[0-9]{5,6}", data["postgres_version"]), "version")
    if case == "corrupt":
        require(data["status"] == "findings" and data["findings"] == ["restore_failed"], "corrupt outcome")
        require(data["rto_ms"] is None and data["rows_match"] is None, "corrupt null evidence")
    elif case in ("positive", "budget"):
        require(data["rows_match"] is True and data["health_ok"] is True, "invariants")
        require(data["restored_watermark_s"] == 120 and data["synthetic_data_gap_s"] == 60, "gap")
        require(type(data["rto_ms"]) is int and 0 <= data["rto_ms"] <= 120000, "timing")
        if case == "positive":
            require(data["status"] == "ok" and not data["findings"], "positive outcome")
        else:
            require(data["status"] == "findings" and data["findings"] == ["synthetic_rpo_budget_exceeded"], "budget outcome")
    else:
        raise ValueError("unknown case")


if __name__ == "__main__":
    verify(sys.argv[1], json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), sys.argv[3])
    print("Live evidence validated:", sys.argv[1])
