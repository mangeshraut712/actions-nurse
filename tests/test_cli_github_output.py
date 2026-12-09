"""Exercise writing the Action output keys through the Actions Nurse CLI entry point."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "action" / "nurse_cli.py"


def run_cli(env):
    return subprocess.run(
        [sys.executable, str(CLI)], env=env, capture_output=True, text=True, timeout=5,
    )


class CliGithubOutputTests(unittest.TestCase):
    def test_directory_github_output_gets_a_clear_diagnostic(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "build.log"
            log.write_text("Build failed: No space left on device\n", encoding="utf-8")
            report = root / "report.md"
            runner_output = root / "runner-output"
            runner_output.mkdir()
            result = run_cli({
                "NURSE_LOG_PATH": str(log), "NURSE_OUTPUT": str(report),
                "NURSE_RULES_ONLY": "true", "GITHUB_OUTPUT": str(runner_output),
            })
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertTrue(report.is_file(), "the Markdown report should still be written")
            self.assertIn(f"Could not write outputs to GITHUB_OUTPUT {runner_output}:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_directory_report_path_gets_a_clear_diagnostic(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "build.log"
            log.write_text("Build failed: No space left on device\n", encoding="utf-8")
            report = root / "report"
            report.mkdir()
            runner_output = root / "github_output"
            result = run_cli({
                "NURSE_LOG_PATH": str(log), "NURSE_OUTPUT": str(report),
                "NURSE_RULES_ONLY": "true", "GITHUB_OUTPUT": str(runner_output),
            })
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn(f"Could not write report to NURSE_OUTPUT {report}:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(runner_output.exists(), "must not publish outputs for a missing report")

    def test_writable_github_output_keeps_the_output_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "build.log"
            log.write_text("Build failed: No space left on device\n", encoding="utf-8")
            report = root / "report.md"
            runner_output = root / "github_output"
            result = run_cli({
                "NURSE_LOG_PATH": str(log), "NURSE_OUTPUT": str(report),
                "NURSE_RULES_ONLY": "true", "GITHUB_OUTPUT": str(runner_output),
            })
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["report"], str(report))
            keys = [line.split("=", 1)[0] for line in runner_output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(keys, ["summary", "engine", "report_path"])


if __name__ == "__main__":
    unittest.main()
