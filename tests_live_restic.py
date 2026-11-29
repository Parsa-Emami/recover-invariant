"""Live acceptance driver: run each scenario as an actual CLI process."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from restic_adapter import fixture, SCHEMA

ROOT = Path(__file__).resolve().parents[1]


def main():
    cases = {"positive": (0, []), "missing": (1, ["snapshot_unavailable"]),
             "corrupt": (1, ["integrity_check_failed"]),
             "budget": (1, ["synthetic_gap_budget_exceeded"])}
    for case, (code, findings) in cases.items():
        process = subprocess.run([sys.executable, str(ROOT / "restic_adapter.py"), "--case", case],
                                 capture_output=True, text=True, timeout=600, check=False)
        if process.stderr:
            # Only emit traceback source line numbers and exception class, not raw input/tool output.
            locations = re.findall(r\'File "[^"\\n]*restic_adapter\\.py", line (\\d+)\', process.stderr)
            classes = re.findall(r"(?m)^([A-Za-z][A-Za-z0-9_]*(?:Error|Exception|Warning)):", process.stderr)
            print(json.dumps({"case": case, "exit": process.returncode, "adapter_lines": locations,
                              "error_classes": classes}), flush=True)
            raise RuntimeError("unexpected CLI stderr")
        result = json.loads(process.stdout)
        print(json.dumps({"exit": process.returncode, **result}, sort_keys=True), flush=True)
        if (result["schema"] != SCHEMA or result["case"] != case
                or result["status"] != ("ok" if code == 0 else "findings")
                or result["max_gap_s"] != (0 if case == "budget" else 60)
                or not result["restic_version"]
                or process.returncode != code or result["findings"] != findings
                or result["cleanup_verified"] is not True):
            raise RuntimeError(f"{case}: acceptance mismatch")
        if case in ("positive", "budget"):
            if not (result["rows_match"] is True and result["integrity_check"] is True
                    and result["rows_restored"] == 100 and result["synthetic_gap_s"] == 60
                    and result["sha256"] == hashlib.sha256(fixture(100)).hexdigest()
                    and type(result["restore_and_verify_ms"]) is int and result["restore_and_verify_ms"] >= 0):
                raise RuntimeError(f"{case}: incomplete restore evidence")
        elif result["rows_match"] is not None:
            raise RuntimeError(f"{case}: unexpected success evidence")
        if case == "corrupt" and result["integrity_check"] is not False:
            raise RuntimeError("corruption not detected")
        if case == "missing" and not result["restore_exit"]:
            raise RuntimeError("missing snapshot did not fail")


if __name__ == "__main__":
    main()
