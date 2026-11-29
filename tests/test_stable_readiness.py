import copy
import json
import unittest
from pathlib import Path

from stable_readiness import assess, unique, GATES
from compatibility_suite import run_corpus, ROOT


class StableReadinessTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "release-readiness.json").read_text())

    def test_all_gates_blocked(self):
        result = assess(self.data)
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(len(result["open_gates"]), len(GATES))

    def test_missing_gate(self):
        del self.data["gates"]["core"]
        with self.assertRaises(ValueError):
            assess(self.data)

    def test_unknown_gate(self):
        self.data["gates"]["fake"] = {"state": "partial", "reason": "x"}
        with self.assertRaises(ValueError):
            assess(self.data)

    def test_cannot_forge_approval(self):
        for state in ("passed", "accepted", True, None):
            with self.subTest(state=state):
                data = copy.deepcopy(self.data)
                data["gates"]["core"]["state"] = state
                with self.assertRaises(ValueError):
                    assess(data)

    def test_no_reason(self):
        self.data["gates"]["core"]["reason"] = " "
        with self.assertRaises(ValueError):
            assess(self.data)

    def test_invalid_commit(self):
        self.data["snapshot_commit"] = "main"
        with self.assertRaises(ValueError):
            assess(self.data)

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"state":"blocked","state":"partial"}', object_pairs_hook=unique)

    def test_compatibility_corpus(self):
        self.assertEqual(len(run_corpus(ROOT)), 16)
