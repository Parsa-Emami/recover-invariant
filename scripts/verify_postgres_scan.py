"""Reject incomplete or unsafe advisory evidence for the R07 candidate image."""

import json
import re
import sys
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{64}")


def verify(report, image):
    if not SHA.fullmatch(image) or report["ArtifactType"] != "container_image":
        raise ValueError("invalid image scan identity")
    metadata = report["Metadata"]
    if metadata["ImageID"] != f"sha256:{image}" or metadata["OS"]["Family"] != "alpine":
        raise ValueError("scan image ID or operating system does not match")
    results = report["Results"]
    os_targets = [item for item in results if item["Class"] == "os-pkgs" and item["Type"] == "alpine"]
    gosu_targets = [item for item in results if item["Type"] == "gobinary"
                    and item["Target"] == "usr/local/bin/gosu"]
    expected = ((os_targets, "libxml2", "2.13.9-r5"), (gosu_targets, "stdlib", "v1.27.4"))
    for targets, name, version in expected:
        if len(targets) != 1 or not any(p["Name"] == name and p["Version"] == version
                                        for p in targets[0]["Packages"]):
            raise ValueError(f"missing scan coverage for {name} {version}")
    findings = [(finding["VulnerabilityID"], finding["Severity"])
                for item in results for finding in (item.get("Vulnerabilities") or [])]
    for finding, severity in findings:
        print(f"{severity} {finding}")
    if findings:
        raise ValueError(f"advisory policy failed with {len(findings)} findings")
    print(f"Image ID {image} verified. Alpine and gosu packages scanned. HIGH/CRITICAL findings: 0.")


if __name__ == "__main__":
    verify(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])
