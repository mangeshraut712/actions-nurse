"""Exercise report writing through the Actions Nurse CLI entry point."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "action" / "nurse_cli.py"


class CliOutputPathTests(unittest.TestCase):
    def test_directory_output_gets_a_clear_diagnostic(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / "build.log"
            log.write_text("Build failed: No space left on device\n", encoding="utf-8")
            output = root / "report.md"
            output.mkdir()
            result = subprocess.run(
                [sys.executable, str(CLI)],
                env={"NURSE_LOG_PATH": str(log), "NURSE_OUTPUT": str(output), "NURSE_RULES_ONLY": "true"},
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn(f"Could not write report to NURSE_OUTPUT {output}:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(list(output.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
