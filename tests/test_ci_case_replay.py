"""Smoke test the dependency-free replay and its evidence labels."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CiCaseReplayTests(unittest.TestCase):
    def test_replay_exercises_action_cli_without_writing_demo_state(self):
        trace = ROOT / "demo/activity/trace.jsonl"
        before = trace.read_bytes()
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/replay_ci_case.py")],
                cwd=cwd,
                env={"GITHUB_OUTPUT": str(Path(cwd) / "must-not-be-written")},
                capture_output=True,
                text=True,
                check=True,
                timeout=20,
            )
            self.assertEqual(list(Path(cwd).iterdir()), [])
        self.assertEqual(trace.read_bytes(), before)
        self.assertIn("Historic run 40328653045 (failure; sanitized annotation only)", result.stdout)
        self.assertIn("no known pattern matched", result.stdout)
        self.assertIn("Later run 40331404876 (success; recorded metadata, not replayed)", result.stdout)
        self.assertIn("Synthetic TypeScript control", result.stdout)
        self.assertIn("CI failed on TypeScript typecheck", result.stdout)
        historic, control = result.stdout.split("Synthetic TypeScript control")
        self.assertIn("Cause: unknown", historic)
        self.assertIn("curl: (7) Failed to connect", historic)
        self.assertIn("TS2305", control)
        self.assertIn("ActiveBurnStreakSummary", control)
        self.assertIn("Next check: Compare", control)
