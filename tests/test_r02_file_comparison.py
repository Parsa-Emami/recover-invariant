"""Only synthetic files and test-owned child processes are used here."""
import os
import runpy
from pathlib import Path
import signal
import sys
import tempfile
import unittest

MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r02_file_comparison.py"))
compare = MODULE["compare"]
interrupt = MODULE["interrupt"]
rows = MODULE["rows"]


class FileTrialTests(unittest.TestCase):
    def test_fixture(self):
        self.assertEqual(rows(101), rows(100) + b"101,6060,event-101\n")
        self.assertEqual(len(rows(100).splitlines()), 100)

    def test_no_implicit_tool_selection(self):
        with tempfile.TemporaryDirectory() as base:
            with self.assertRaises(ValueError):
                compare("other", 1, Path(base))
            self.assertEqual(list(Path(base).iterdir()), [])

    @unittest.skipUnless(sys.platform == "linux", "Linux child process semantics")
    def test_witness_partial_and_reject_no_work_or_complete(self):
        for count in (0, 1, 2):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as base:
                root = Path(base)
                (root / "markers").mkdir()
                if count == 2:
                    for i in range(count):
                        (root / "markers" / f"{i}.dat").write_bytes(b"x")
                body = """from pathlib import Path
import time
if COUNT == 1:
    Path('markers/first.dat').write_bytes(b'x')
    time.sleep(20)
""".replace("COUNT", str(count))
                args = ([sys.executable, "-c", body], root, {"PATH": os.environ["PATH"]}, 2)
                if count == 1:
                    self.assertEqual(interrupt(*args, timeout=5), (-signal.SIGKILL, 1))
                else:
                    with self.assertRaises(RuntimeError):
                        interrupt(*args, timeout=5)
