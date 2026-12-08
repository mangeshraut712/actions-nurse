"""Verify actionable diagnostics for invalid Action log paths."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CLI = Path(__file__).resolve().parents[1] / "action" / "nurse_cli.py"


class CliLogPathTests(unittest.TestCase):
    def test_invalid_explicit_path_identifies_the_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = root / "report.md"
            env = {}
            if "SystemRoot" in os.environ:
                env["SystemRoot"] = os.environ["SystemRoot"]
            for path in (root, root / "missing.log"):
                with self.subTest(path=path):
                    result = subprocess.run(
                        [sys.executable, str(CLI)],
                        env={**env,
                             "NURSE_LOG_PATH": str(path), "NURSE_OUTPUT": str(report),
                             "NURSE_RULES_ONLY": "1"},
                        capture_output=True, text=True, timeout=5,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(f"NURSE_LOG_PATH is not a readable log file: {str(path)!r}", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(report.exists())


    def test_workflow_log_still_falls_back_from_invalid_path(self):
        spec = importlib.util.spec_from_file_location("actions_nurse_cli_log_path", CLI)
        assert spec and spec.loader
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        with tempfile.TemporaryDirectory() as temp:
            report = Path(temp) / "report.md"
            env = {"NURSE_LOG_PATH": str(Path(temp) / "missing.log"),
                   "NURSE_WORKFLOW_RUN_ID": "42", "NURSE_OUTPUT": str(report),
                   "NURSE_RULES_ONLY": "1"}
            with (
                patch.dict(os.environ, env, clear=True),
                patch.object(cli, "maybe_fetch_failed_job_log", return_value="Error TS2305") as fetch,
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()) as stderr,
            ):
                self.assertEqual(cli.main(), 0)
            fetch.assert_called_once_with("42")
            self.assertIn("TypeScript typecheck", report.read_text(encoding="utf-8"))
            self.assertEqual(stderr.getvalue(), "")
