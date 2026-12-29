"""The real PostgreSQL trials run separately via scripts/r02_logical.py."""
import os
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

LOGICAL = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r02_logical.py"))
cancel_copy = LOGICAL["cancel_copy"]
configure = LOGICAL["configure"]
environment = LOGICAL["environment"]
main = LOGICAL["main"]
require_failure = LOGICAL["require_failure"]
verify = LOGICAL["verify"]


class LogicalTrialTests(unittest.TestCase):
    def test_exact_bytes_order_and_later_event(self):
        rows = b"1,60,event-001\n2,120,event-002\n"
        self.assertEqual(verify(rows, 2)["latest_s"], 120)
        for wrong in (rows[:-1], rows.replace(b"60", b"61"), rows[15:]+rows[:15],
                      rows+b"3,180,event-003\n"):
            with self.assertRaises(RuntimeError):
                verify(wrong, 2)

    @patch("os.geteuid", return_value=0)
    def test_root_rejected_before_any_process(self, _):
        with patch("subprocess.Popen") as process, self.assertRaises(SystemExit):
            main()
        process.assert_not_called()

    def test_isolated_socket_default(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "PGHOST": "unwanted", "PGSERVICE": "ignored", "PGPASSWORD": "ignored",
            "PGOPTIONS": "ignored", "PGPASSFILE": "ignored", "PGPORT": "1234",
        }):
            root = Path(directory)
            env = environment(root)
            auth, server = configure(root, env, False)
            self.assertEqual(env["PGHOST"], str(root/"socket"))
            self.assertEqual(env["PGPORT"], "55432")
            self.assertFalse({"PGSERVICE", "PGPASSWORD", "PGOPTIONS", "PGPASSFILE"} & env.keys())
            self.assertIn("--auth-host=reject", auth)
            self.assertIn("listen_addresses=''", server)
            self.assertEqual((root/"socket").stat().st_mode & 0o777, 0o700)

    def test_loopback_restricts_both_endpoints(self):
        with tempfile.TemporaryDirectory() as directory, patch("socket.socket") as bind:
            sock = bind.return_value.__enter__.return_value
            sock.getsockname.return_value = ("127.0.0.1", 41000)
            root = Path(directory)
            env = environment(root)
            auth, server = configure(root, env, True)
            sock.bind.assert_called_once_with(("127.0.0.1", 0))
            self.assertEqual(env["PGHOST"], "127.0.0.1")
            self.assertEqual(env["PGPORT"], "41000")
            self.assertEqual(env["PGREQUIREAUTH"], "scram-sha-256")
            self.assertIn("--auth-host=scram-sha-256", auth)
            self.assertIn("-h 127.0.0.1 -k ''", server)
            for path in (root/"initial", Path(env["PGPASSFILE"])):
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn((root/"initial").read_text().strip(), str((env, auth, server)))

    def test_reject_zero_signal_and_unrelated_failure(self):
        for code, message in ((0, b"expected"), (-9, b"expected"), (1, b"other")):
            with self.assertRaises(RuntimeError):
                require_failure(subprocess.CompletedProcess([], code, b"", message), b"expected")
        require_failure(subprocess.CompletedProcess([], 1, b"", b"expected"), b"expected")

    def test_cannot_claim_unwitnessed_interruption(self):
        for body, deadline in (("pass", 3), ("import time; time.sleep(10)", 0.1)):
            with self.assertRaisesRegex(RuntimeError, "barrier"):
                cancel_copy([sys.executable, "-c", body], {}, lambda *args: b"", timeout=deadline)
