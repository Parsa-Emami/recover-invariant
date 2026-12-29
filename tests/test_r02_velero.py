import importlib.util
from pathlib import Path
import re
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/r02_velero.py"
spec = importlib.util.spec_from_file_location("r02_velero", SCRIPT)
drill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drill)


class VeleroTests(unittest.TestCase):
    def test_never_reuses_local_context(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT)], env={"KUBECONFIG": "/live"},
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires an isolated", result.stderr)
        state = drill.Trial(Path("/isolated"), Path("/bin"))
        self.assertEqual(state.env["KUBECONFIG"], "/isolated/config")
        self.assertFalse(drill.isolated({"RUNNER_ENVIRONMENT": "self-hosted"}))

    def test_exact_reference_and_gap(self):
        expected, later = drill.rows(100), drill.rows(101)
        measurement = drill.recovered(expected, later, expected)
        self.assertEqual(measurement["latest_utc"], 6000)
        self.assertEqual(measurement["gap_seconds"], 60)
        for invalid in [later, expected[:-1], expected.replace(b"event-050", b"event-049")]:
            with self.assertRaises(RuntimeError):
                drill.recovered(expected, later, invalid)

    def test_cluster_role_lists_bindings_without_cluster_write_access(self):
        role, binding = drill.metadata_rights()
        self.assertEqual(binding["roleRef"]["name"], role["metadata"]["name"])
        self.assertEqual(role["kind"], "ClusterRole")
        self.assertEqual([r["verbs"] for r in role["rules"] if "clusterrolebindings" in r["resources"]], [["list"]])
        for rule in role["rules"]:
            self.assertLessEqual(set(rule["verbs"]), {"get", "list", "watch"})
            self.assertNotIn("*", rule["resources"])

    def test_pinned_images_and_limited_roles(self):
        for image in [drill.NODE, drill.SERVER, drill.PLUGIN, drill.APP, drill.STORE]:
            self.assertRegex(image, re.compile(r":[^@]+@sha256:[a-f0-9]{64}$"))
        self.assertIn("--no-secret", drill.installer())
        self.assertIn("--service-account-name=r02", drill.installer())
        with self.assertRaises(RuntimeError):
            drill.workloads({"items": [{"kind": "ClusterRoleBinding"}]})
        pod = drill.app("a")
        self.assertFalse(pod["spec"]["automountServiceAccountToken"])
        self.assertEqual(pod["spec"]["containers"][0]["command"], ["sleep", "3600"])
