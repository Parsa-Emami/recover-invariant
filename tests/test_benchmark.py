"""R12 metric calculation, correctness and regression gate tests."""
import copy
import math
import tempfile
import unittest
from pathlib import Path

from benchmark_suite import CASES, SCHEMA, compare, generate, percentile, run_case, summarize


def sample_report():
    return {"schema": SCHEMA, "environment": {"machine": "test"},
            "cases": [{"case": name, "bytes": size, "sha256": "synthetic", "iterations": 30,
                       "warmup": 5, "cleanup_verified": True, "median_ns": 1000000,
                       "p95_ns": 2000000, "peak_rss_kib": 16000, "throughput_mib_s": 10, "cpu_ns": 30000000}
                      for name, (size, _) in CASES.items()]}


class BenchmarkTests(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(percentile(list(range(1, 101)), 95), 95)
        self.assertEqual(percentile([5, 2, 3], 95), 5)

    def test_summary(self):
        r = summarize([1000000, 2000000], 1500000, 1048576, 100)
        self.assertEqual(r["median_ns"], 1500000)
        self.assertEqual(r["p95_ns"], 2000000)
        self.assertAlmostEqual(r["throughput_mib_s"], 2000 / 3)
        self.assertEqual(r["cpu_wall_ratio"], 0.5)

    def test_bad_samples(self):
        for values in ([], [0], [-1], [True]):
            with self.assertRaises(ValueError):
                summarize(values, 1, 1, 1)

    def test_corpus_repeatability(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            self.assertEqual(generate(a, 100003), generate(b, 100003))
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_live_tiny_case(self):
        r = run_case("tiny-pass", 20)
        self.assertEqual(len(r["samples_ns"]), 20)
        self.assertTrue(r["cleanup_verified"])
        self.assertGreater(r["throughput_mib_s"], 0)

    def test_same_report(self):
        r = sample_report()
        self.assertEqual(compare(r, r)["status"], "ok")

    def test_median_regression(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["median_ns"] = 3000000
        self.assertIn("median_regression", compare(a, b)["cases"][0]["findings"])

    def test_p95_regression(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["p95_ns"] = 5000000
        self.assertEqual(compare(a, b)["status"], "regression")

    def test_rss_regression(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["peak_rss_kib"] = 40000
        self.assertIn("rss_regression", compare(a, b)["cases"][0]["findings"])

    def test_reject_mismatched_environment(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["environment"]["machine"] = "other"
        with self.assertRaises(ValueError):
            compare(a, b)

    def test_reject_mismatched_workload(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["sha256"] = "different"
        with self.assertRaises(ValueError):
            compare(a, b)

    def test_reject_nonfinite_metric(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["p95_ns"] = math.inf
        with self.assertRaises(ValueError):
            compare(a, b)

    def test_cpu_regression(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["cpu_ns"] = 60000000
        self.assertIn("cpu_regression", compare(a, b)["cases"][0]["findings"])

    def test_throughput_regression(self):
        a = sample_report()
        b = copy.deepcopy(a)
        b["cases"][0]["throughput_mib_s"] = 4
        self.assertIn("throughput_regression", compare(a, b)["cases"][0]["findings"])

    def test_reject_incorrect_corpus_size(self):
        a = sample_report()
        a["cases"][0]["bytes"] = 1
        with self.assertRaises(ValueError):
            compare(a, a)
