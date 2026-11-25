#!/usr/bin/env python3
"""Ensure acceptance evidence cannot turn failed or incomplete checks into passes."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

import run_tpx4_acceptance as acceptance


class AcceptanceRunnerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def run_python(self, source, marker=None, timeout=5):
        return acceptance.run_check(
            "example", [sys.executable, "-c", source], self.directory, timeout, marker,
        )

    def test_zero_exit_does_not_override_failed_tap(self):
        result = self.run_python("print('Result: FAIL')", marker="Result: PASS")
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(result["status"], "fail")
        self.assertIn("Result: FAIL", (self.directory / result["log"]).read_text())

    def test_absent_or_contradictory_tap_markers_fail(self):
        for output in ("no tests ran", "Result: PASS\\nResult: FAIL"):
            with self.subTest(output=output):
                result = self.run_python(f"print({output!r})", marker="Result: PASS")
                self.assertEqual(result["status"], "fail")

    def test_passing_tap_is_accepted(self):
        result = self.run_python("print('Result: PASS')", marker="Result: PASS")
        self.assertEqual(result["status"], "pass")

    def test_nonzero_exit_fails_even_with_a_pass_marker(self):
        result = self.run_python("print('Result: PASS'); raise SystemExit(3)",
                                 marker="Result: PASS")
        self.assertEqual(result["returncode"], 3)
        self.assertEqual(result["status"], "fail")

    def test_timeout_keeps_partial_output_and_is_not_a_pass(self):
        result = self.run_python(
            "import time; print('partial evidence', flush=True); time.sleep(10)",
            timeout=0.2,
        )
        self.assertEqual(result["status"], "fail")
        self.assertIn("timed out", result["reason"])
        self.assertIn("partial evidence", (self.directory / result["log"]).read_text())

    def test_missing_tool_is_recorded_as_a_failure(self):
        result = acceptance.run_check(
            "missing", [str(self.directory / "absent-tool")], self.directory, 1,
        )
        self.assertEqual(result["status"], "fail")
        self.assertIsNone(result["returncode"])

    def test_reports_preserve_failure_and_pending_live_gates(self):
        check = self.run_python("raise SystemExit(1)")
        passed = acceptance.write_report(self.directory, [check], {"commit": "example"})
        self.assertFalse(passed)
        report = json.loads((self.directory / "report.json").read_text())
        self.assertEqual(report["baseline_status"], "fail")
        self.assertEqual(report["live_acceptance"], "not_run")
        self.assertEqual(report["fine_timing"], "not_qualified")
        self.assertIn("example.log", (self.directory / "report.md").read_text())

    def test_no_executed_checks_cannot_pass(self):
        self.assertFalse(acceptance.write_report(self.directory, [], {"commit": "example"}))


if __name__ == "__main__":
    unittest.main()
