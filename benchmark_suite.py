"""Repeatable Linux-only synthetic checksum benchmark, no production inputs."""
import argparse
import hashlib
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from check import read_fixture
from contracts import parse_fixture, FIXTURE_SCHEMA
from engine import evaluate

SCHEMA = "recover-invariant.benchmark.v1"
CASES = {"tiny-pass": (4096, True), "medium-pass": (1048576, True),
         "large-pass": (16777216, True), "medium-mismatch": (1048576, False)}
WARMUP = 5
ROOT = Path(__file__).resolve().parent


def percentile(values, percent):
    if not values or not 0 < percent <= 100:
        raise ValueError("invalid percentile")
    return sorted(values)[math.ceil(len(values) * percent / 100) - 1]


def summarize(samples, cpu_ns, size, rss_kib):
    if not samples or any(type(v) is not int or v <= 0 for v in samples):
        raise ValueError("invalid timings")
    total = sum(samples)
    return {"iterations": len(samples), "median_ns": statistics.median(samples),
            "p95_ns": percentile(samples, 95), "min_ns": min(samples), "max_ns": max(samples),
            "throughput_mib_s": size * len(samples) * 1e9 / (total * 1048576),
            "operations_s": len(samples) * 1e9 / total,
            "cpu_ns": cpu_ns, "cpu_wall_ratio": cpu_ns / total,
            "peak_rss_kib": rss_kib, "wall_ns_total": total}


def generate(path, size):
    block = bytes(range(256)) * 256
    digest = hashlib.sha256()
    with path.open("wb") as stream:
        remaining = size
        while remaining:
            chunk = block[:min(len(block), remaining)]
            stream.write(chunk)
            digest.update(chunk)
            remaining -= len(chunk)
    return digest.hexdigest()


def run_case(name, iterations):
    size, valid = CASES[name]
    with tempfile.TemporaryDirectory(prefix="recover-r12-") as directory:
        root = Path(directory)
        digest = generate(root / "backup.bin", size)
        fixture = root / "fixture.json"
        fixture.write_text(json.dumps({"schema": FIXTURE_SCHEMA, "backup_file": "backup.bin",
                                       "sha256": digest if valid else "0" * 64}), encoding="utf-8")
        expected = [] if valid else [{"code": "checksum_mismatch"}]
        def operation():
            result = evaluate(parse_fixture(read_fixture(fixture)), fixture)
            if result != expected:
                raise RuntimeError("benchmark correctness check failed")
        for _ in range(WARMUP):
            operation()
        samples = []
        cpu_start = time.process_time_ns()
        for _ in range(iterations):
            start = time.perf_counter_ns()
            operation()
            samples.append(max(1, time.perf_counter_ns() - start))
        cpu = time.process_time_ns() - cpu_start
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result = {"case": name, "bytes": size, "sha256": digest, "warmup": WARMUP,
                  "samples_ns": samples, **summarize(samples, cpu, size, peak)}
    result["cleanup_verified"] = not root.exists()
    if not result["cleanup_verified"]:
        raise RuntimeError("temporary directory cleanup failed")
    return result


def environment():
    cpu = "unknown"
    for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    return {"python": platform.python_version(), "platform": platform.platform(),
            "machine": platform.machine(), "cpu_model": cpu, "logical_cpu_count": os.cpu_count(),
            "affinity_cpu_count": len(os.sched_getaffinity(0)), "clock": "perf_counter_ns",
            "rss_unit": "KiB", "cache_mode": "warm", "scope": "offline checksum + fixture parsing"}


def suite(iterations):
    cases = []
    for name in CASES:
        process = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", name,
                                  "--iterations", str(iterations)], check=True, capture_output=True,
                                 text=True, timeout=120)
        cases.append(json.loads(process.stdout))
    return {"schema": SCHEMA, "environment": environment(), "cases": cases}


def compare(baseline, candidate):
    """Same-host comparison; broad noise margins, correctness checked by both suites."""
    for report in (baseline, candidate):
        if report["schema"] != SCHEMA or [c["case"] for c in report["cases"]] != list(CASES):
            raise ValueError("incompatible report")
        for c in report["cases"]:
            if not c["cleanup_verified"] or c["iterations"] < 20:
                raise ValueError("insufficient evidence")
            if c["bytes"] != CASES[c["case"]][0] or c["warmup"] != WARMUP or not 20 <= c["iterations"] <= 100:
                raise ValueError("unexpected workload")
            for key in ("median_ns", "p95_ns", "peak_rss_kib", "throughput_mib_s", "cpu_ns"):
                if not math.isfinite(c[key]) or c[key] <= 0:
                    raise ValueError("invalid metric")
    if baseline["environment"] != candidate["environment"]:
        raise ValueError("different benchmark environments")
    results = []
    for before, after in zip(baseline["cases"], candidate["cases"]):
        for field in ("bytes", "sha256", "iterations", "warmup"):
            if before[field] != after[field]:
                raise ValueError("different workloads")
        median = after["median_ns"] / before["median_ns"]
        p95 = after["p95_ns"] / before["p95_ns"]
        rss_delta = after["peak_rss_kib"] - before["peak_rss_kib"]
        cpu_ratio = after["cpu_ns"] / before["cpu_ns"]
        throughput_ratio = after["throughput_mib_s"] / before["throughput_mib_s"]
        # Absolute floors protect tiny timings from ordinary shared-runner noise.
        failures = []
        if after["median_ns"] > max(before["median_ns"] * 1.5, before["median_ns"] + 100000):
            failures.append("median_regression")
        if after["p95_ns"] > max(before["p95_ns"] * 2, before["p95_ns"] + 500000):
            failures.append("p95_regression")
        if after["peak_rss_kib"] > max(before["peak_rss_kib"] * 1.5, before["peak_rss_kib"] + 8192):
            failures.append("rss_regression")
        if after["cpu_ns"] > max(before["cpu_ns"] * 1.5, before["cpu_ns"] + 3000000):
            failures.append("cpu_regression")
        if after["throughput_mib_s"] < before["throughput_mib_s"] * 0.5:
            failures.append("throughput_regression")
        results.append({"case": after["case"], "median_ratio": median, "p95_ratio": p95,
                        "cpu_ratio": cpu_ratio, "throughput_ratio": throughput_ratio,
                        "rss_delta_kib": rss_delta, "findings": failures})
    return {"schema": "recover-invariant.benchmark-comparison.v1", "cases": results,
            "status": "regression" if any(r["findings"] for r in results) else "ok"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--iterations", type=int, default=30)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--worker", choices=tuple(CASES))
    mode.add_argument("--compare", nargs=2, type=Path, metavar=("BASELINE", "CANDIDATE"))
    args = parser.parse_args()
    if platform.system() != "Linux" or not 20 <= args.iterations <= 100:
        parser.error("Linux and 20–100 iterations required")
    if args.compare:
        result = compare(*(json.loads(p.read_text(encoding="utf-8")) for p in args.compare))
    elif args.worker:
        result = run_case(args.worker, args.iterations)
    else:
        result = suite(args.iterations)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(result.get("status") == "regression")


if __name__ == "__main__":
    raise SystemExit(main())
