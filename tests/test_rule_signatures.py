"""Failure signatures must not mistake tool invocations for failure evidence."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from nurse import _is_action_run_target, _is_error_annotation, _is_step_failure_marker, rule_triage

ROOT = Path(__file__).resolve().parents[1]
CLI_SPEC = importlib.util.spec_from_file_location("nurse_rule_cli", ROOT / "action" / "nurse_cli.py")
assert CLI_SPEC and CLI_SPEC.loader
CLI = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(CLI)


class RuleSignatureTests(unittest.TestCase):
    def diagnoses(self, log: str):
        yield "app", rule_triage(log).model_dump()
        yield "action", CLI.rule_triage(log)

    def test_tool_invocations_without_failure_evidence_are_unknown(self) -> None:
        for log in (
            "Run pytest -q\n================ 12 passed in 0.2s ================",
            "Run tsc --noEmit\nTypecheck completed successfully.",
            "Run python -m pytest",
            "Run pytest -rp\n=== short test summary info ===\nPASSED test_app.py::test_ok",
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["confidence"], "low")
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["fix_commands"], [])

    def test_unknown_failure_reports_the_last_started_step(self) -> None:
        plain = (
            "##[group]Run actions/checkout@v4\n##[endgroup]\n"
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
        )
        gh_failed = (
            "build\tSet up job\t2026-11-10T10:00:00.1Z Current runner version: '2.320.0'\n"
            "build\tRun actions/checkout@v4\t2026-11-10T10:00:01.1Z ##[group]Run actions/checkout@v4\n"
            "build\tRun make lint\t2026-11-10T10:00:03.1Z ##[group]Run make lint\n"
            "build\tRun make lint\t2026-11-10T10:00:04.2Z ##[error]Process completed with exit code 2.\n"
        )
        for log in (plain, gh_failed):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log[:30]):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], "make lint")
                    self.assertIn("last started step", result["summary"])
                    self.assertNotIn("first error block", result["summary"])

    def test_unknown_failure_ignores_later_cleanup_and_always_steps(self) -> None:
        # GitHub still starts `if: always()` and post-job steps after a failed
        # command. Those later groups are not the step that failed.
        logs = (
            "##[group]Run actions/checkout@v4\n##[endgroup]\n"
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run echo cleanup\ncleanup\n",
            "Run actions/checkout@v4\nRun make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "Run echo cleanup\n",
            "2026-12-16T20:27:22Z ##[group]Run make lint\n"
            "2026-12-16T20:27:23Z lint failed\n"
            "2026-12-16T20:27:24Z ##[error]Process completed with exit code 2.\n"
            "2026-12-16T20:27:25Z ##[group]Run actions/upload-artifact@v4\n",
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run docker compose up\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:29.8318109Z failed to solve: unavailable\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:29.9425863Z ##[error]Process completed with exit code 1.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:29.9519622Z Post job cleanup.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:30.0195417Z ##[group]Run actions/checkout@v4\n",
        )
        expected = ("make lint", "make lint", "make lint", "docker compose up")
        for log, step in zip(logs, expected):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, step=step):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], step)
                    self.assertNotEqual(result["failing_step"], "echo cleanup")
                    self.assertNotEqual(result["failing_step"], "actions/checkout@v4")
                    self.assertNotEqual(result["failing_step"], "actions/upload-artifact@v4")

        recognized = (
            "##[group]Run pytest -q\nE       assert 1 == 2\n"
            "##[error]Process completed with exit code 1.\n"
            "##[group]Run echo cleanup\n"
        )
        for surface, result in self.diagnoses(recognized):
            with self.subTest(surface=surface, case="recognized-before-cleanup"):
                self.assertEqual(result["failing_step"], "Unit tests / pytest")
                self.assertTrue(result["patterns"])

        cleanup_failure = (
            "##[group]Run make build\nbuild ok\n##[endgroup]\n"
            "Post job cleanup.\n"
            "##[group]Run ./save-cache.sh\ncache save failed\n"
            "##[error]Process completed with exit code 1.\n"
        )
        prefixed_cleanup_failure = (
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run make build\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:23.0000000Z build ok\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:24.0000000Z Post job cleanup.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z ##[group]Run ./save-cache.sh\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z cache save failed\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:27.0000000Z ##[error]Process completed with exit code 1.\n"
        )
        for log in (cleanup_failure, prefixed_cleanup_failure):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case="post-job-cleanup-failure"):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], "./save-cache.sh")
                    self.assertNotEqual(result["failing_step"], "make build")

        fixture_exit = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "Error: Process completed with exit code 2.\n"
            "##[group]Run echo cleanup\ncleanup\n"
        )
        for surface, result in self.diagnoses(fixture_exit):
            with self.subTest(surface=surface, case="fixture-error-prefix"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "make lint")

        continue_on_error = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run make test\nunit tests exploded\n"
            "##[error]Process completed with exit code 1.\n"
        )
        for surface, result in self.diagnoses(continue_on_error):
            with self.subTest(surface=surface, case="continue-on-error-then-later-failure"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "make test")
                self.assertNotEqual(result["failing_step"], "make lint")

        padded_error = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]" + (" " * 20000) + "\n"
            "##[group]Run echo cleanup\ncleanup\n"
        )
        for surface, result in self.diagnoses(padded_error):
            with self.subTest(surface=surface, case="error-marker-with-many-spaces"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "make lint")
                self.assertNotEqual(result["failing_step"], "echo cleanup")
        later_annotation = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run echo cleanup\n"
            "##[error]cleanup note from ::error\n"
        )
        prefixed_later_annotation = (
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:23.0000000Z lint: 3 problems\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:24.0000000Z ##[error]Process completed with exit code 2.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z ##[group]Run echo cleanup\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z ##[error]cleanup note from ::error\n"
        )
        later_successful_post = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "Post job cleanup.\n"
            "##[group]Run actions/checkout@v4\n"
            "git cleanup succeeded\n"
        )
        matcher_then_exit = (
            "##[group]Run make lint\n"
            "##[error]src/app.c:12: undefined reference\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run echo cleanup\n"
            "##[error]cleanup note from ::error\n"
        )
        for log, case in (
            (later_annotation, "later-always-annotation"),
            (prefixed_later_annotation, "prefixed-later-always-annotation"),
            (later_successful_post, "later-successful-post-checkout"),
            (matcher_then_exit, "problem-matcher-then-later-annotation"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], "make lint")
                    self.assertNotEqual(result["failing_step"], "echo cleanup")
                    self.assertNotEqual(result["failing_step"], "actions/checkout@v4")

        later_action_failure = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run actions/checkout@v4\n"
            "##[error]The process '/usr/bin/git' failed with exit code 128\n"
            "##[group]Run echo cleanup\n"
        )
        prefixed_later_action_failure = (
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:23.0000000Z lint: 3 problems\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:24.0000000Z ##[error]Process completed with exit code 2.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z ##[group]Run actions/checkout@v4\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z ##[error]The process '/usr/bin/git' failed with exit code 128\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:27.0000000Z ##[group]Run echo cleanup\n"
        )
        later_post_action_failure = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "Post job cleanup.\n"
            "##[group]Run actions/checkout@v4\n"
            "##[error]The process '/usr/bin/git' failed with exit code 128\n"
        )
        indented_shell_in_action_env = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run actions/checkout@v4\n"
            "env:\n"
            "  shell: bash\n"
            "##[error]The process '/usr/bin/git' failed with exit code 128\n"
            "##[group]Run echo cleanup\n"
        )
        for log, case in (
            (later_action_failure, "continue-on-error-then-action-failure"),
            (prefixed_later_action_failure, "prefixed-continue-on-error-then-action-failure"),
            (later_post_action_failure, "later-post-action-failure"),
            (indented_shell_in_action_env, "indented-shell-in-action-env"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], "actions/checkout@v4")
                    self.assertNotEqual(result["failing_step"], "make lint")
                    self.assertNotEqual(result["failing_step"], "echo cleanup")

        successful_always_action_annotation = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run actions/upload-artifact@v4\n"
            "##[error]core.error annotation from a successful always action\n"
        )
        prefixed_successful_always_action_annotation = (
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:23.0000000Z lint failed\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:24.0000000Z ##[error]Process completed with exit code 2.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z ##[group]Run actions/upload-artifact@v4\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z ##[error]core.error annotation from a successful always action\n"
        )
        for log, case in (
            (successful_always_action_annotation, "successful-always-action-annotation"),
            (prefixed_successful_always_action_annotation, "prefixed-successful-always-action-annotation"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], "make lint")
                    self.assertNotEqual(result["failing_step"], "actions/upload-artifact@v4")

        later_local_action_failure = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run ./.github/actions/deploy\n"
            "with:\n"
            "  target: prod\n"
            "##[error]The process '/usr/bin/node' failed with exit code 1\n"
        )
        prefixed_later_local_action_failure = (
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:23.0000000Z lint: 3 problems\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:24.0000000Z ##[error]Process completed with exit code 2.\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z ##[group]Run ./.github/actions/deploy\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z with:\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:27.0000000Z   target: prod\n"
            "verify\tUNKNOWN STEP\t2026-12-16T20:27:28.0000000Z ##[error]The process '/usr/bin/node' failed with exit code 1\n"
        )
        later_windows_local_action_failure = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run .\\.github\\actions\\deploy\n"
            "##[error]The process 'C:\\hostedtoolcache\\node.exe' failed with exit code 1\n"
        )
        successful_always_local_action_annotation = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run ./.github/actions/notify\n"
            "##[error]core.error annotation from a successful always action\n"
        )
        later_local_script_with_shell_header = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run ./gradlew\n"
            "shell: /usr/bin/bash -e {0}\n"
            "##[error]compiler note from a successful always script\n"
        )
        later_local_script_failure = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run ./gradlew\n"
            "shell: /usr/bin/bash -e {0}\n"
            "gradle failed\n"
            "##[error]Process completed with exit code 1.\n"
        )
        for log, expected, rejected, case in (
            (later_local_action_failure, "./.github/actions/deploy", "make lint", "continue-on-error-then-local-action-failure"),
            (prefixed_later_local_action_failure, "./.github/actions/deploy", "make lint", "prefixed-continue-on-error-then-local-action-failure"),
            (later_windows_local_action_failure, ".\\.github\\actions\\deploy", "make lint", "continue-on-error-then-windows-local-action-failure"),
            (successful_always_local_action_annotation, "make lint", "./.github/actions/notify", "successful-always-local-action-annotation"),
            (later_local_script_with_shell_header, "make lint", "./gradlew", "local-script-shell-header-keeps-prior-failure"),
            (later_local_script_failure, "./gradlew", "make lint", "later-local-script-process-failure"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], expected)
                    self.assertNotEqual(result["failing_step"], rejected)

        post_action_after_shell = (
            "##[group]Run make build\nbuild ok\n"
            "Post job cleanup.\n"
            "##[error]Failed to save cache\n"
        )
        post_action_after_action = (
            "##[group]Run actions/checkout@v4\ncheckout ok\n"
            "Post job cleanup.\n"
            "##[error]The process '/usr/bin/git' failed with exit code 128\n"
        )
        prefixed_post_action_failure = (
            "verify\tRun make build\t2026-12-16T20:27:22.4013740Z ##[group]Run make build\n"
            "verify\tRun make build\t2026-12-16T20:27:23.0000000Z build ok\n"
            "verify\tPost Run actions/cache@v4\t2026-12-16T20:27:24.0000000Z Post job cleanup.\n"
            "verify\tPost Run actions/cache@v4\t2026-12-16T20:27:25.0000000Z ##[error]Failed to save cache\n"
        )
        for log, expected, rejected, case in (
            (post_action_after_shell, "Post job cleanup", "make build", "post-action-after-shell"),
            (post_action_after_action, "Post job cleanup", "actions/checkout@v4", "post-action-after-action"),
            (prefixed_post_action_failure, "Post Run actions/cache@v4", "make build", "prefixed-post-action-failure"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], expected)
                    self.assertNotEqual(result["failing_step"], rejected)

        multi_job_cleanup_leak = (
            "build\tRun make lint\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "build\tRun make lint\t2026-12-16T20:27:23.0000000Z lint failed\n"
            "build\tRun make lint\t2026-12-16T20:27:24.0000000Z ##[error]Process completed with exit code 2.\n"
            "build\tPost Run actions/checkout@v4\t2026-12-16T20:27:25.0000000Z Post job cleanup.\n"
            "test\tSet up job\t2026-12-16T20:27:26.0000000Z Set up job\n"
            "test\tRun make lint\t2026-12-16T20:27:27.0000000Z ##[group]Run make lint\n"
            "test\tRun make lint\t2026-12-16T20:27:28.0000000Z lint failed\n"
            "test\tRun make lint\t2026-12-16T20:27:29.0000000Z ##[error]Process completed with exit code 1.\n"
            "test\tRun actions/upload-artifact@v4\t2026-12-16T20:27:30.0000000Z ##[group]Run actions/upload-artifact@v4\n"
            "test\tRun actions/upload-artifact@v4\t2026-12-16T20:27:31.0000000Z ##[error]core.error annotation from a successful always action\n"
        )
        for surface, result in self.diagnoses(multi_job_cleanup_leak):
            with self.subTest(surface=surface, case="multi-job-cleanup-state"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "make lint")
                self.assertNotEqual(result["failing_step"], "actions/upload-artifact@v4")

        later_job_setup_failure = (
            "##[group]Run make build\nbuild ok\n"
            "Post job cleanup.\ncleanup ok\n"
            "Set up job\n"
            "##[error]The runner has received a shutdown signal.\n"
        )
        prefixed_later_job_setup_failure = (
            "build\tUNKNOWN STEP\t2026-12-16T20:27:22.4013740Z ##[group]Run make build\n"
            "build\tUNKNOWN STEP\t2026-12-16T20:27:23.0000000Z build ok\n"
            "build\tUNKNOWN STEP\t2026-12-16T20:27:24.0000000Z Post job cleanup.\n"
            "build\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z cleanup ok\n"
            "test\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z Set up job\n"
            "test\tUNKNOWN STEP\t2026-12-16T20:27:27.0000000Z ##[error]The runner has received a shutdown signal.\n"
        )
        post_output_run_line = (
            "##[group]Run make build\nbuild ok\n"
            "Post job cleanup.\n"
            "Run echo leftover from post action output\n"
            "##[error]Failed to save cache\n"
        )
        for log, expected, rejected, case in (
            (later_job_setup_failure, "Set up job", "Post job cleanup", "later-job-setup-failure"),
            (prefixed_later_job_setup_failure, "Set up job", "Post job cleanup", "prefixed-later-job-setup-failure"),
            (post_output_run_line, "Post job cleanup", "make build", "post-output-run-line"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], expected)
                    self.assertNotEqual(result["failing_step"], rejected)

        simplified_later_job = (
            "Run make build\nbuild ok\n"
            "Post job cleanup.\ncleanup ok\n"
            "Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 1.\n"
        )
        tabular_output = (
            "##[group]Run make lint\n"
            "name\tstatus\tdetail\n"
            "lint\tfail\tboom\n"
            "##[error]Process completed with exit code 2.\n"
        )
        for log, expected, rejected, case in (
            (simplified_later_job, "make lint", "Post job cleanup", "simplified-later-bare-run-job"),
            (tabular_output, "make lint", "fail", "tabular-output-keeps-running-step"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], expected)
                    self.assertNotEqual(result["failing_step"], rejected)

        post_group_banner_failure = (
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 2.\n"
            "Post job cleanup.\n"
            "##[group]Run actions/cache@v4\n"
            "Run echo leftover from post action output\n"
            "##[error]Failed to save cache\n"
        )
        for surface, result in self.diagnoses(post_group_banner_failure):
            with self.subTest(surface=surface, case="post-group-banner-keeps-cleanup"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "actions/cache@v4")
                self.assertNotEqual(result["failing_step"], "make lint")
                self.assertNotEqual(result["failing_step"], "echo leftover from post action output")

        complete_job_then_later_failure = (
            "##[group]Run make build\nbuild ok\n"
            "Post job cleanup.\ncleanup ok\n"
            "Cleaning up orphan processes\n"
            "##[group]Run make lint\nlint failed\n"
            "##[error]Process completed with exit code 1.\n"
            "##[group]Run actions/upload-artifact@v4\n"
            "##[error]core.error annotation from a successful always action\n"
        )
        prefixed_complete_job_then_later_failure = (
            "build\tRun make build\t2026-12-16T20:27:22.4013740Z ##[group]Run make build\n"
            "build\tRun make build\t2026-12-16T20:27:23.0000000Z build ok\n"
            "build\tPost Run actions/checkout@v4\t2026-12-16T20:27:24.0000000Z Post job cleanup.\n"
            "build\tComplete job\t2026-12-16T20:27:25.0000000Z Cleaning up orphan processes\n"
            "test\tSet up job\t2026-12-16T20:27:26.0000000Z Set up job\n"
            "test\tRun make lint\t2026-12-16T20:27:27.0000000Z ##[group]Run make lint\n"
            "test\tRun make lint\t2026-12-16T20:27:28.0000000Z lint failed\n"
            "test\tRun make lint\t2026-12-16T20:27:29.0000000Z ##[error]Process completed with exit code 1.\n"
            "test\tRun actions/upload-artifact@v4\t2026-12-16T20:27:30.0000000Z ##[group]Run actions/upload-artifact@v4\n"
            "test\tRun actions/upload-artifact@v4\t2026-12-16T20:27:31.0000000Z ##[error]core.error annotation from a successful always action\n"
        )
        for log, case in (
            (complete_job_then_later_failure, "complete-job-resets-cleanup"),
            (prefixed_complete_job_then_later_failure, "prefixed-complete-job-resets-cleanup"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], "make lint")
                    self.assertNotEqual(result["failing_step"], "actions/upload-artifact@v4")
                    self.assertNotEqual(result["failing_step"], "Post job cleanup")

        builtin_complete_job_failure = (
            "build\tRun make lint\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "build\tRun make lint\t2026-12-16T20:27:23.0000000Z lint failed\n"
            "build\tRun make lint\t2026-12-16T20:27:24.0000000Z ##[error]cleanup note from ::error\n"
            "build\tComplete job\t2026-12-16T20:27:25.0000000Z ##[error]Process completed with exit code 1.\n"
        )
        workflow_step_named_complete_job = (
            "build\tComplete job\t2026-12-16T20:27:22.4013740Z ##[group]Run make release\n"
            "build\tComplete job\t2026-12-16T20:27:23.0000000Z release failed\n"
            "build\tComplete job\t2026-12-16T20:27:24.0000000Z ##[error]Process completed with exit code 1.\n"
        )
        for log, expected, rejected, case in (
            (builtin_complete_job_failure, "Complete job", "make lint", "builtin-complete-job-failure"),
            (workflow_step_named_complete_job, "make release", "Unknown step", "workflow-step-named-complete-job"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, case=case):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["failing_step"], expected)
                    self.assertNotEqual(result["failing_step"], rejected)

        later_job_complete_failure = (
            "build\tRun make lint\t2026-12-16T20:27:22.4013740Z ##[group]Run make lint\n"
            "build\tRun make lint\t2026-12-16T20:27:23.0000000Z lint ok\n"
            "build\tComplete job\t2026-12-16T20:27:24.0000000Z Cleaning up orphan processes\n"
            "test\tUNKNOWN STEP\t2026-12-16T20:27:25.0000000Z ##[group]Run make test\n"
            "test\tUNKNOWN STEP\t2026-12-16T20:27:26.0000000Z tests ran\n"
            "test\tComplete job\t2026-12-16T20:27:27.0000000Z ##[error]Process completed with exit code 1.\n"
        )
        for surface, result in self.diagnoses(later_job_complete_failure):
            with self.subTest(surface=surface, case="later-job-complete-job-failure"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "Complete job")
                self.assertNotEqual(result["failing_step"], "make test")

        continue_then_annotation = (
            "##[group]Run make lint\nlint: 3 problems\n"
            "##[error]Process completed with exit code 2.\n"
            "##[group]Run make test\nunit tests exploded\n"
            "##[error]Process completed with exit code 1.\n"
            "##[group]Run echo cleanup\n"
            "##[error]cleanup note from ::error\n"
        )
        for surface, result in self.diagnoses(continue_then_annotation):
            with self.subTest(surface=surface, case="continue-on-error-then-later-annotation"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["failing_step"], "make test")
                self.assertNotEqual(result["failing_step"], "make lint")
                self.assertNotEqual(result["failing_step"], "echo cleanup")

        padded = "##[error]" + (" " * 20000)
        self.assertFalse(CLI._is_step_failure_marker(padded))
        self.assertFalse(_is_step_failure_marker(padded))
        self.assertTrue(CLI._is_error_annotation(padded))
        self.assertTrue(_is_error_annotation(padded))
        self.assertFalse(_is_step_failure_marker("##[error]cleanup note from ::error"))
        self.assertFalse(_is_step_failure_marker("Process completed with exit code 0."))
        self.assertTrue(_is_step_failure_marker("Error: Process completed with exit code 2."))
        self.assertTrue(_is_step_failure_marker("##[error]Process completed with exit code 2."))
        for command, expected in (
            ("actions/checkout@v4", True),
            ("docker://alpine:3.20", True),
            ("./.github/actions/deploy", True),
            (".\\.github\\actions\\deploy", True),
            ("./gradlew build", False),
            ("make lint", False),
            ("actions/checkout", False),
        ):
            with self.subTest(command=command):
                self.assertEqual(_is_action_run_target(command), expected)
                self.assertEqual(CLI._is_action_run_target(command), expected)

    def test_successful_tests_do_not_mask_later_checkout_failure(self) -> None:
        log = (
            "Run pytest -q\n12 passed in 0.2s\n"
            "Run git fetch origin\nfatal: Authentication failed for repository\n"
        )
        for surface, result in self.diagnoses(log):
            with self.subTest(surface=surface):
                self.assertEqual(result["failing_step"], "Checkout / repository access")

    def test_successful_typecheck_does_not_mask_later_install_failure(self) -> None:
        log = "Run tsc --noEmit\nRun npm ci\nnpm ERR! code ERESOLVE\n"
        for surface, result in self.diagnoses(log):
            with self.subTest(surface=surface):
                self.assertEqual(result["failing_step"], "npm install")

    def test_typecheck_invocation_does_not_mask_assertion_failure(self) -> None:
        log = "Run tsc --noEmit\nRun pytest -q\nE   AssertionError: assert 1 == 2\n"
        for surface, result in self.diagnoses(log):
            with self.subTest(surface=surface):
                self.assertEqual(result["failing_step"], "Unit tests / pytest")

    def test_failed_tests_prose_is_not_pytest_evidence(self) -> None:
        # The pytest summary matcher used to accept "FAILED tests/" anywhere,
        # including ordinary English, so a lint or prose line could hide a later
        # TypeScript or checkout signature.
        prose_only = (
            "##[group]Run make lint\n"
            "The linter failed tests/style checks\n"
            "##[error]Process completed with exit code 2.\n"
        )
        prose_then_typecheck = (
            "The linter failed tests/style checks\n"
            "error TS2322: Type 'string' is not assignable to type 'number'.\n"
        )
        midline_then_checkout = (
            "see FAILED tests/unit in the previous job\n"
            "fatal: Authentication failed for 'https://github.com/acme/private.git/'\n"
        )
        # A matcher that only required a line start still treated a prose
        # `FAILED tests/` prefix as pytest evidence, including with re.I.
        line_start_prose = (
            "##[group]Run make lint\n"
            "FAILED tests/style checks\n"
            "##[error]Process completed with exit code 2.\n"
        )
        line_start_prose_then_typecheck = (
            "FAILED tests/style checks\n"
            "error TS2322: Type 'string' is not assignable to type 'number'.\n"
        )
        lowercase_line_start_then_checkout = (
            "failed tests/unit\n"
            "fatal: Authentication failed for 'https://github.com/acme/private.git/'\n"
        )
        prefixed_line_start_prose_then_typecheck = (
            "build\tRun lint\t2026-11-10T10:00:00Z FAILED tests/style checks\n"
            "build\tRun typecheck\t2026-11-10T10:00:01Z error TS2322: Type 'string' is not assignable to type 'number'.\n"
        )
        timestamp_line_start_prose_then_checkout = (
            "2026-11-10T10:00:00Z FAILED tests/unit\n"
            "2026-11-10T10:00:01Z fatal: Authentication failed for 'https://github.com/acme/private.git/'\n"
        )
        double_colon_prose_then_typecheck = (
            "FAILED to connect to db::primary\n"
            "error TS2322: Type 'string' is not assignable to type 'number'.\n"
        )
        lowercase_double_colon_prose_then_checkout = (
            "failed handshake with peer::1\n"
            "fatal: Authentication failed for 'https://github.com/acme/private.git/'\n"
        )
        prefixed_summary = (
            "build\tRun tests\t2026-11-10T10:00:00Z FAILED tests/test_x.py::test_y - assert 1 == 2\n"
        )
        timestamp_summary = "2026-11-10T10:00:00Z FAILED unit/test_parse.py::test_dates - assert 1 == 2\n"
        for surface, result in self.diagnoses(prose_only):
            with self.subTest(surface=surface, case="prose-only"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["confidence"], "low")
                self.assertEqual(result["failing_step"], "make lint")
                self.assertEqual(result["fix_commands"], [])
        for surface, result in self.diagnoses(prose_then_typecheck):
            with self.subTest(surface=surface, case="prose-then-typecheck"):
                self.assertEqual(result["failing_step"], "Typecheck / tsc")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(midline_then_checkout):
            with self.subTest(surface=surface, case="midline-then-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(line_start_prose):
            with self.subTest(surface=surface, case="line-start-prose"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["confidence"], "low")
                self.assertEqual(result["failing_step"], "make lint")
                self.assertEqual(result["fix_commands"], [])
        for surface, result in self.diagnoses(line_start_prose_then_typecheck):
            with self.subTest(surface=surface, case="line-start-prose-then-typecheck"):
                self.assertEqual(result["failing_step"], "Typecheck / tsc")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(lowercase_line_start_then_checkout):
            with self.subTest(surface=surface, case="lowercase-line-start-then-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(prefixed_line_start_prose_then_typecheck):
            with self.subTest(surface=surface, case="prefixed-line-start-prose-then-typecheck"):
                self.assertEqual(result["failing_step"], "Typecheck / tsc")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(timestamp_line_start_prose_then_checkout):
            with self.subTest(surface=surface, case="timestamp-line-start-prose-then-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(double_colon_prose_then_typecheck):
            with self.subTest(surface=surface, case="double-colon-prose-then-typecheck"):
                self.assertEqual(result["failing_step"], "Typecheck / tsc")
                self.assertTrue(result["patterns"])
        for surface, result in self.diagnoses(lowercase_double_colon_prose_then_checkout):
            with self.subTest(surface=surface, case="lowercase-double-colon-prose-then-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
                self.assertTrue(result["patterns"])
        for log, command in (
            (prefixed_summary, "pytest -q tests/test_x.py::test_y"),
            (timestamp_summary, "pytest -q unit/test_parse.py::test_dates"),
            ("FAILED tests/test_app.py::test_regression - expected 1\n", "pytest -q tests/test_app.py::test_regression"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Unit tests / pytest")
                    self.assertEqual(result["fix_commands"], [command])
        for log, command in (
            ("FAILED tests/example.txt::example.txt\n", "pytest -q tests/example.txt::example.txt"),
            ("FAILED tests/docs.rst::docs.rst\n", "pytest -q tests/docs.rst::docs.rst"),
            ("FAILED example.txt::example.txt\n", "pytest -q example.txt::example.txt"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Unit tests / pytest")
                    self.assertTrue(result["patterns"])
                    self.assertEqual(result["fix_commands"], [command])
        spaced = "FAILED tests/test app.py::test_case - assert 1 == 2\n"
        for surface, result in self.diagnoses(spaced):
            with self.subTest(surface=surface, log=spaced):
                self.assertEqual(result["failing_step"], "Unit tests / pytest")
                self.assertTrue(result["patterns"])
                self.assertEqual(result["fix_commands"], ["pytest -q"])

    def test_generic_permissions_and_other_test_frameworks_stay_unknown(self) -> None:
        for log in (
            "##[group]Run ./gradlew build\n./gradlew: Permission denied\nexit code 126",
            "Run node --test\nAssertionError [ERR_ASSERTION]: expected 1 to equal 2",
            "Run mocha\nAssertionError: expected 1 to equal 2",
            "Run python -m unittest\nAssertionError: 1 != 2",
            "npm WARN authentication failed? retrying without credentials",
            "The TLS handshake Authentication failed for proxy",
            "error: Authentication failed",
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["confidence"], "low")
                    self.assertEqual(result["fix_commands"], [])

    def test_repository_denials_keep_their_checkout_category(self) -> None:
        for log in (
            "git@github.com: Permission denied (publickey).",
            "remote: Permission to owner/repository.git denied to user.",
            "fatal: could not read Username for 'https://github.com'",
            "fatal: Authentication failed for 'https://github.com/acme/private.git/'",
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Checkout / repository access")

    def test_pytest_assertions_with_github_log_prefixes_keep_their_category(self) -> None:
        for log in (
            "2026-11-10T10:00:00Z E   AssertionError: assert 1 == 2",
            "build\tRun tests\t2026-11-10T10:00:00Z E   AssertionError: assert 1 == 2",
            "FAILED unit/test_parse.py::test_dates - assert 1 == 2",
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Unit tests / pytest")

    def test_default_pytest_excerpts_and_error_summaries_are_recognized(self) -> None:
        # Assertion rewriting omits the word AssertionError on the E-line, which
        # is the excerpt the offline paste path asks for.
        recognized = (
            "    assert 1 == 2\nE       assert 1 == 2\n\ntest_sample.py:2: AssertionError\n",
            "    with pytest.raises(ValueError):\nE       Failed: DID NOT RAISE ValueError\n",
            "    raise RuntimeError('boom')\nE   RuntimeError: boom\n",
            "E       fixture 'client' not found\n>       available fixtures: cache\n",
            "ERROR collecting test_syntax.py\nE   SyntaxError: '(' was never closed\n",
            "ERROR at setup of test_fixture_missing\nE       fixture 'client' not found\n",
            "ERROR test_sample.py::test_fixture_missing\n1 error in 0.01s\n",
            "ERROR tests/test_api.py::test_case[a,b]\n",
            "ERROR tests/test_api.py::test_case[1/2]\n",
            "ERROR tests/test_api.py::test_fn(x)\n",
            "ERROR tests/test_api.py::test_value[hello world]\n",
            "ERROR test_sample.py::test_fixture_missing \n",
            "E       ScopeMismatch: You tried to access the function scoped fixture funcfix with a module scoped request object.\n",
            "E   ExceptionGroup: boom (1 sub-exception)\n",
            "E   BaseExceptionGroup: boom\n",
            "    raise ValueError\nE   ValueError\n",
            "E       ValueError\n",
            "ERROR test_syntax.py\n!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!\n",
            "2026-11-10T10:00:00.1234567Z E       assert 1 == 2\n",
            "build\tRun tests\t2026-11-10T10:00:00Z E       assert 10.0 == 12.5\n",
            "\x1b[31mE       assert 1 == 2\x1b[0m\n",
            "E       assert 1 == 2\r\ntest_sample.py:2: AssertionError\r\n",
        )
        for log in recognized:
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Unit tests / pytest")
                    self.assertEqual(result["confidence"], "high")
                    self.assertTrue(result["patterns"])
                    self.assertEqual(result["suggested_fix"], "Inspect the first exception in the failed test traceback.")

        unknown = (
            "Run python -m unittest\nAssertionError: 1 != 2\n",
            "Run mocha\nAssertionError: expected 1 to equal 2\n",
            "AssertionError [ERR_ASSERTION]: Expected values to be strictly equal\n",
            "The log said E assert something happened\n",
            "E   not a pytest failure\n",
            "ERROR app.py failed to compile\n",
            "ERROR: file or directory not found: missing_mod.py\n",
            "ERROR: pip's dependency resolver does not currently take into account\n",
        )
        for log in unknown:
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["patterns"], [])
                    self.assertEqual(result["confidence"], "low")

        later_typecheck = "E   not a pytest failure\nerror TS2322: incompatible types\n"
        for surface, result in self.diagnoses(later_typecheck):
            with self.subTest(surface=surface, case="generic-e-line"):
                self.assertEqual(result["failing_step"], "Typecheck / tsc")

    def test_pytest_xfailure_tracebacks_are_not_failure_evidence(self) -> None:
        xfail_log = (
            "x.                                                                       [100%]\n"
            "================================== XFAILURES ===================================\n"
            "____________________________ test_expected_failure _____________________________\n"
            "\n"
            "    @pytest.mark.xfail\n"
            "    def test_expected_failure():\n"
            ">       assert 1 == 2\n"
            "E       assert 1 == 2\n"
            "\n"
            "test_xfail.py:5: AssertionError\n"
            "=========================== short test summary info ============================\n"
            "XFAIL test_xfail.py::test_expected_failure\n"
            "1 passed, 1 xfailed in 0.01s\n"
        )
        later_checkout = (
            xfail_log
            + "Run git fetch origin\nfatal: Authentication failed for repository\n"
        )
        later_real_failure = (
            xfail_log
            + "=================================== FAILURES ===================================\n"
            "E       assert 3 == 4\n"
            "FAILED tests/test_real.py::test_real - assert 3 == 4\n"
        )
        prefixed = (
            "build\tRun tests\t2026-11-10T10:00:00Z ================================== XFAILURES ===================================\n"
            "build\tRun tests\t2026-11-10T10:00:01Z E       assert 1 == 2\n"
            "build\tRun tests\t2026-11-10T10:00:02Z =========================== short test summary info ============================\n"
            "build\tRun deploy\t2026-11-10T10:00:03Z fatal: Authentication failed for repository\n"
        )
        for surface, result in self.diagnoses(xfail_log):
            with self.subTest(surface=surface, case="xfail-only"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["confidence"], "low")
        for surface, result in self.diagnoses(later_checkout):
            with self.subTest(surface=surface, case="later-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
        for surface, result in self.diagnoses(prefixed):
            with self.subTest(surface=surface, case="prefixed-xfail"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
        for surface, result in self.diagnoses(later_real_failure):
            with self.subTest(surface=surface, case="later-real-pytest"):
                self.assertEqual(result["failing_step"], "Unit tests / pytest")
                self.assertEqual(result["fix_commands"], ["pytest -q tests/test_real.py::test_real"])
        noisy = ("=" * 20000) + "\nE       assert 1 == 2\n"
        for surface, result in self.diagnoses(noisy):
            with self.subTest(surface=surface, case="equals-noise"):
                self.assertEqual(result["failing_step"], "Unit tests / pytest")
        quiet_xfail = (
            "================================== XFAILURES ===================================\n"
            "E       assert 1 == 2\n"
            "1 xfailed in 0.01s\n"
            "fatal: Authentication failed for repository\n"
        )
        inner_banner = (
            "================================== XFAILURES ===================================\n"
            "=== not a pytest section ===\n"
            "E       assert 1 == 2\n"
            "1 xfailed in 0.01s\n"
        )
        for surface, result in self.diagnoses(quiet_xfail):
            with self.subTest(surface=surface, case="quiet-xfail-then-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
        legacy_quiet_xfail = quiet_xfail.replace("1 xfailed in 0.01s", "1 xfailed in 0.08 seconds")
        for surface, result in self.diagnoses(legacy_quiet_xfail):
            with self.subTest(surface=surface, case="legacy-seconds-footer"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
        for surface, result in self.diagnoses(inner_banner):
            with self.subTest(surface=surface, case="inner-banner"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["confidence"], "low")
        captured_stdout = (
            "================================== XFAILURES ===================================\n"
            "____________________________ test_xfail_prints_run _____________________________\n"
            "E       assert 1 == 2\n"
            "----------------------------- Captured stdout call -----------------------------\n"
            "Run example\n"
            "1 passed\n"
            "1 passed the health check in 2 seconds\n"
            "##[group]fake\n"
            "##[error]fake\n"
            "______________________________ test_xfail_second _______________________________\n"
            "E       assert 3 == 4\n"
            "2 xfailed in 0.01s\n"
        )
        for surface, result in self.diagnoses(captured_stdout):
            with self.subTest(surface=surface, case="xfail-captured-stdout"):
                self.assertEqual(result["patterns"], [])
                self.assertEqual(result["confidence"], "low")
        captured_then_checkout = (
            captured_stdout
            + "##[group]Run git fetch origin\nfatal: Authentication failed for repository\n"
        )
        for surface, result in self.diagnoses(captured_then_checkout):
            with self.subTest(surface=surface, case="xfail-captured-then-checkout"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")
        prefixed_step_change = (
            "build\tRun tests\t2026-11-10T10:00:00Z ================================== XFAILURES ===================================\n"
            "build\tRun tests\t2026-11-10T10:00:01Z E       assert 1 == 2\n"
            "build\tRun tests\t2026-11-10T10:00:02Z Run example\n"
            "build\tCheckout\t2026-11-10T10:00:03Z fatal: Authentication failed for repository\n"
        )
        for surface, result in self.diagnoses(prefixed_step_change):
            with self.subTest(surface=surface, case="prefixed-step-change"):
                self.assertEqual(result["failing_step"], "Checkout / repository access")

    def test_colored_pytest_evidence_is_recognized_without_accepting_colored_node_assertions(self) -> None:
        for log in (
            "\x1b[1m\x1b[31mE       AssertionError: assert 1 == 2\x1b[0m",
            "build\tRun tests\t2026-11-10T10:00:00.1234567Z \x1b[31mFAILED\x1b[0m tests/test_x.py::test_y - assert 1 == 2",
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Unit tests / pytest")
                    if "FAILED" in log:
                        self.assertEqual(result["fix_commands"], ["pytest -q tests/test_x.py::test_y"])
        for surface, result in self.diagnoses("\x1b[31mAssertionError [ERR_ASSERTION]: 1 == 2\x1b[39m"):
            with self.subTest(surface=surface):
                self.assertEqual(result["patterns"], [])

    def test_real_failure_fixtures_keep_their_categories(self) -> None:
        categories = {
            "checkout-auth.txt": "Checkout / repository access",
            "disk-full.txt": "Runner filesystem",
            "npm-typecheck.txt": "Typecheck / tsc",
            "oom-killed.txt": "Build / bundler",
            "pytest-assert.txt": "Unit tests / pytest",
        }
        for filename, expected in categories.items():
            log = (ROOT / "fixtures" / filename).read_text(encoding="utf-8")
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, fixture=filename):
                    self.assertEqual(result["failing_step"], expected)
                    self.assertTrue(result["patterns"])

    def test_explicit_failures_do_not_require_the_tool_command(self) -> None:
        for log, expected in (
            ("src/app.ts(1,1): error TS2322: Type 'string' is not assignable", "Typecheck / tsc"),
            ("FAILED tests/test_app.py::test_regression - expected 1", "Unit tests / pytest"),
        ):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], expected)
                    self.assertTrue(result["patterns"])

    def test_typescript_advice_matches_diagnostic(self):
        for engine, report in self.diagnoses("error TS2322: Type 'string' is not assignable"):
            with self.subTest(engine=engine):
                self.assertNotIn("export", str(report).lower())
        for engine, report in self.diagnoses("error TS2305: Module has no exported member"):
            with self.subTest(engine=engine):
                self.assertIn("missing module exports", report["summary"])
                self.assertNotIn("rebase", str(report))

    def test_runner_acquisition_needs_explicit_evidence(self):
        warning = "Due to capacity constraints, jobs may experience longer queue times."
        failure = "The job was not acquired by Runner of type hosted even after multiple attempts"
        for surface, result in self.diagnoses(warning + "\nJob cancelled"):
            with self.subTest(surface=surface):
                self.assertFalse(result["patterns"])
        for surface, result in self.diagnoses(failure + "\n" + warning):
            with self.subTest(surface=surface):
                self.assertEqual(result["failing_step"], "Hosted runner allocation")
                self.assertNotIn("capacity", result["root_cause"])
                self.assertFalse(result["fix_commands"])

    def test_browser_annotations_survive_generic_exit_and_npm_wrappers(self):
        for error, detail in [
            ("Error: expect(locator).toHaveCount(expected) failed\nExpected: 106\nReceived: 105", "count"),
            ("Error: browserType.launch: Target page, context or browser has been closed", "launch"),
        ]:
            log = "Process completed with exit code 1.\n" + error + "\nnpm ERR! command failed"
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, detail=detail):
                    self.assertEqual(result["failing_step"], "Browser tests / Playwright")
                    self.assertIn(detail, result["summary"].lower())
                    self.assertEqual(result["fix_commands"], [])
                    self.assertNotIn("npm", result["root_cause"])

    def test_weak_signals_do_not_imply_a_specific_cause(self):
        for log in ("Killed", "exit code 134", "npm ERR! command failed", "peer dependency warning",
                    "Process completed with exit code 1.", "curl: (7) Failed to connect",
                    "await expect(locator).toHaveCount(106)", "browserType.launch()"):
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["patterns"], [])
                    self.assertNotIn("re-run", result["suggested_fix"])

    def test_first_diagnostic_wins_over_downstream_errors(self):
        for surface, result in self.diagnoses("error TS2322: incompatible types\nerror TS2305: missing export"):
            with self.subTest(surface=surface):
                self.assertNotIn("export", result["summary"])


class FieldDiagnostics(unittest.TestCase):
    def test_specific_diagnostics_in_both_engines(self):
        cases = [
            ("npm error `npm ci` can only install packages when your package.json and package-lock.json or npm-shrinkwrap.json are in sync.", "npm install", "lockfile"),
            ("npm error Missing: next@16.4.6 from lock file", "npm install", "lockfile"),
            ("Run python -m pytest\nModuleNotFoundError: No module named 'plugin'", "Python import", "import path"),
            ("E   ModuleNotFoundError: No module named 'services'", "Python import", "import path"),
            ("    from pkg import missing\nImportError: cannot import name 'missing' from 'pkg'\n", "Python import", "exports"),
            ("ImportError: cannot import name 'missing' from 'pkg' (/usr/lib/python3.12/pkg/__init__.py)", "Python import", "exports"),
            ("E   ImportError: cannot import name 'x' from partially initialized module 'a' (most likely due to a circular import)", "Python import", "exports"),
            ("Cannot find module '@/app/api/investigate/route' or its corresponding type declarations.", "Typecheck / tsc", "module resolution"),
            ("src/main.ts(2,4): error TS2307: Cannot find module './lib'", "Typecheck / tsc", "module resolution"),
            ("src/app.ts:2:4 - error TS2322: Type 'string' is not assignable to type 'number'.", "Typecheck / tsc", "declared type"),
            ('Error: No artifacts named "github-pages" were found for this workflow run.', "Pages deployment", "upload"),
            ("AssertionError: expected '84px' to be '96px' // Object.is equality", "Equality assertion", "expected"),
            ("FAILED tests/test_data.py::test_query - AttributeError: missing field", "Unit tests / pytest", "traceback"),
        ]
        for log, step, check in cases:
            for engine in (CLI.rule_triage, lambda text: rule_triage(text).model_dump()):
                with self.subTest(log=log, engine=engine):
                    result = engine(log + "\nProcess completed with exit code 1.")
                    self.assertEqual(result["failing_step"], step)
                    self.assertIn(check, result["suggested_fix"])
                    if "ImportError: cannot import name" in log:
                        self.assertIn("requested name", result["summary"])
                        self.assertNotIn("unavailable to the interpreter", result["root_cause"])
                    if "AttributeError" in log:
                        self.assertNotIn("assertion", result["summary"])

    def test_importerror_and_modulenotfound_keep_distinct_diagnoses(self) -> None:
        missing_module = "ModuleNotFoundError: No module named 'missingpkg'\n"
        missing_export = "ImportError: cannot import name 'missing' from 'math'\n"
        circular = (
            "ImportError: cannot import name 'x' from partially initialized module 'a' "
            "(most likely due to a circular import)\n"
        )
        engines = (("app", lambda text: rule_triage(text).model_dump()), ("action", CLI.rule_triage))
        for surface, engine in engines:
            result = engine(missing_module)
            with self.subTest(surface=surface, case="missing-module"):
                self.assertEqual(result["failing_step"], "Python import")
                self.assertEqual(result["summary"], "Python could not import a module.")
                self.assertEqual(
                    result["root_cause"],
                    "The module was unavailable to the interpreter. The reason is unknown.",
                )
                self.assertIn("import path", result["suggested_fix"])
        for log in (missing_export, circular):
            for surface, engine in engines:
                result = engine(log)
                with self.subTest(surface=surface, log=log):
                    self.assertEqual(result["failing_step"], "Python import")
                    self.assertEqual(result["summary"], "Python could not import a requested name.")
                    self.assertEqual(
                        result["root_cause"],
                        "The interpreter found the module, but the requested name was unavailable. The reason is unknown.",
                    )
                    self.assertIn("exports", result["suggested_fix"])
                    self.assertNotEqual(result["summary"], "Python could not import a module.")
                    self.assertNotIn("unavailable to the interpreter", result["root_cause"])

    def test_no_inference_from_generic_messages(self):
        for log in ("npm error code EUSAGE", "Run actions/deploy-pages@v4", "ModuleNotFoundError handled",
                    "ImportError handled", "cannot import name missing from pkg",
                    "Process completed with exit code 7.", "TS2322 reference", "AssertionError: expected input"):
            self.assertFalse(CLI.rule_triage(log)["patterns"])
            self.assertFalse(rule_triage(log).patterns)


if __name__ == "__main__":
    unittest.main()
