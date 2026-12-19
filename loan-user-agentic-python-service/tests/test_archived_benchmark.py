"""The historical sources must remain inert in a checkout."""

from pathlib import Path
import subprocess
import sys
import unittest


ARCHIVE = Path(__file__).resolve().parents[1] / "archive" / "policy-benchmark-20261215"


class ArchivedBenchmarkTests(unittest.TestCase):
    def test_scripts_stop_before_loading_inputs_or_changing_settings(self):
        for name in ("runner.py", "fixed-v6.py", "report.py", "preview_reports.py"):
            path = str(ARCHIVE / name)
            for args, message in (
                ([path], "Archived benchmark. See the archive README"),
                (["-c", "import runpy, sys; runpy.run_path(sys.argv[1])", path],
                 "Archived benchmark scripts cannot be imported"),
            ):
                with self.subTest(script=name, mode=args[0]):
                    result = subprocess.run([sys.executable, "-I", "-S", "-B", *args],
                                            capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
