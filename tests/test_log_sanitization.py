"""Unknown-step reports and model prompts must not echo secrets from CI logs."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from nurse import TriageRequest, enriched_triage, gemma_triage, redact_secrets, rule_triage


ROOT = Path(__file__).resolve().parents[1]
CLI_SPEC = importlib.util.spec_from_file_location(
    "actions_nurse_cli_sanitize", ROOT / "action" / "nurse_cli.py"
)
assert CLI_SPEC and CLI_SPEC.loader
CLI = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(CLI)

# Inert markers. These are not real credentials.
GITHUB_TOKEN = "ghp_SYNTHETIC_GITHUB_CANARY"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJsb2NhbCJ9.signaturepart"
NAMED_SECRET = "SYNTHETIC_NAMED_SECRET_CANARY"


def unknown_step_log(command: str) -> str:
    return (
        f"##[group]Run {command}\n"
        "##[error]Process completed with exit code 1.\n"
    )


class UnknownStepSecretRedactionTests(unittest.TestCase):
    def diagnoses(self, log: str):
        yield "app", rule_triage(log).model_dump()
        yield "action", CLI.rule_triage(log)

    def test_unknown_step_keeps_the_command_but_redacts_token_shaped_values(self) -> None:
        cases = (
            (f"echo {GITHUB_TOKEN}", GITHUB_TOKEN, "echo"),
            (f'curl -H "Authorization: Bearer {JWT}" https://example.test', JWT, "curl"),
            (f"deploy token={NAMED_SECRET}", NAMED_SECRET, "deploy"),
            (
                "git clone https://x-access-token:ghs_SYNTHETICINSTALLTOKEN@github.com/org/repo.git",
                "ghs_SYNTHETICINSTALLTOKEN",
                "git clone",
            ),
        )
        for command, secret, kept in cases:
            log = unknown_step_log(command)
            for surface, result in self.diagnoses(log):
                with self.subTest(surface=surface, command=command):
                    self.assertEqual(result["patterns"], [])
                    self.assertNotIn(secret, result["failing_step"])
                    self.assertIn("[redacted]", result["failing_step"])
                    self.assertIn(kept, result["failing_step"])

    def test_prefixed_secret_names_and_token_authorization_scheme_are_redacted(self) -> None:
        cases = (
            ("NPM_TOKEN=SYNTHETIC_NPM_TOKEN_VALUE", "SYNTHETIC_NPM_TOKEN_VALUE"),
            ("DB_PASSWORD=SYNTHETIC_DB_PASSWORD", "SYNTHETIC_DB_PASSWORD"),
            ("MY_API_KEY=SYNTHETIC_API_KEY_VALUE", "SYNTHETIC_API_KEY_VALUE"),
            ("GITHUB_TOKEN=SYNTHETIC_GITHUB_TOKEN", "SYNTHETIC_GITHUB_TOKEN"),
            ("Authorization: token SYNTHETIC_AUTH_TOKEN_VALUE", "SYNTHETIC_AUTH_TOKEN_VALUE"),
            ("apiToken=SYNTHETIC_CAMEL_TOKEN", "SYNTHETIC_CAMEL_TOKEN"),
            ("authToken=SYNTHETIC_AUTH_TOKEN", "SYNTHETIC_AUTH_TOKEN"),
            ("githubToken=SYNTHETIC_GITHUB_TOKEN", "SYNTHETIC_GITHUB_TOKEN"),
            ("dbPassword=SYNTHETIC_DB_PASSWORD", "SYNTHETIC_DB_PASSWORD"),
            ("ApiToken=SYNTHETIC_PASCAL_TOKEN", "SYNTHETIC_PASCAL_TOKEN"),
            ("GitHubToken=SYNTHETIC_PASCAL_GITHUB", "SYNTHETIC_PASCAL_GITHUB"),
            ("DbPassword=SYNTHETIC_PASCAL_PASSWORD", "SYNTHETIC_PASCAL_PASSWORD"),
            ("accessKey=SYNTHETIC_ACCESS_KEY", "SYNTHETIC_ACCESS_KEY"),
            ("SECRET_KEY=SYNTHETIC_SECRET_KEY", "SYNTHETIC_SECRET_KEY"),
            ("ACCESS_KEY=SYNTHETIC_UPPER_ACCESS_KEY", "SYNTHETIC_UPPER_ACCESS_KEY"),
            ("PRIVATE_KEY=SYNTHETIC_PRIVATE_KEY", "SYNTHETIC_PRIVATE_KEY"),
            ("private_key=SYNTHETIC_PRIVATE_KEY_SNAKE", "SYNTHETIC_PRIVATE_KEY_SNAKE"),
            ("apiToken: Basic SYNTHETIC_BASIC_VALUE", "SYNTHETIC_BASIC_VALUE"),
            ("apiToken: token SYNTHETIC_TOKEN_VALUE", "SYNTHETIC_TOKEN_VALUE"),
        )
        for text, secret in cases:
            for surface, redact in (("app", redact_secrets), ("action", CLI.redact_secrets)):
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(secret, redacted)
                    self.assertIn("[redacted]", redacted)
        for text in (
            "token counts differ",
            "password validation failed",
            "notoken=visible",
            "mytoken=visible",
            "primaryKey=1",
        ):
            for surface, redact in (("app", redact_secrets), ("action", CLI.redact_secrets)):
                with self.subTest(surface=surface, text=text):
                    self.assertEqual(redact(text), text)

    def test_quoted_authorization_header_does_not_swallow_later_diagnostics(self) -> None:
        log = (
            '##[group]Run curl -H "Authorization: Bearer SYNTHETIC_VALUE" https://example.test\n'
            "custom-build: unsupported target architecture\n"
            "##[error]Process completed with exit code 1.\n"
        )
        for surface, redact in (("app", redact_secrets), ("action", CLI.redact_secrets)):
            with self.subTest(surface=surface):
                redacted = redact(log)
                self.assertNotIn("SYNTHETIC_VALUE", redacted)
                self.assertIn("custom-build: unsupported target architecture", redacted)
                self.assertIn("[redacted]", redacted)

    def test_plain_unknown_step_names_are_unchanged(self) -> None:
        for surface, result in self.diagnoses(unknown_step_log("make lint")):
            with self.subTest(surface=surface):
                self.assertEqual(result["failing_step"], "make lint")
                self.assertNotIn("[redacted]", result["failing_step"])

    def test_action_report_does_not_copy_a_token_from_the_last_started_step(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "failed.log"
            report_path = Path(tmp) / "report.md"
            log_path.write_text(unknown_step_log(f"echo {GITHUB_TOKEN}"), encoding="utf-8")
            env = {
                "NURSE_LOG_PATH": str(log_path),
                "NURSE_OUTPUT": str(report_path),
                "NURSE_RULES_ONLY": "1",
            }
            with patch.dict(os.environ, env, clear=False):
                self.assertEqual(CLI.main(), 0)
            report = report_path.read_text(encoding="utf-8")
            self.assertNotIn(GITHUB_TOKEN, report)
            self.assertIn("[redacted]", report)
            self.assertIn("echo", report)


class GemmaSecretForwardingTests(unittest.TestCase):
    def test_rules_categories_are_unchanged_when_the_log_also_contains_a_token(self) -> None:
        log = f"token={NAMED_SECRET}\nerror TS2305: missing export\n"
        for surface, result in (
            ("app", rule_triage(log).model_dump()),
            ("action", CLI.rule_triage(log)),
        ):
            with self.subTest(surface=surface):
                self.assertEqual(result["failing_step"], "Typecheck / tsc")
                self.assertTrue(result["patterns"])

    def test_action_model_request_redacts_secrets_before_sending_the_log(self) -> None:
        captured: dict[str, str] = {}

        class _Resp:
            def read(self) -> bytes:
                payload = {
                    "summary": "unknown",
                    "failing_step": "deploy",
                    "root_cause": "stopped",
                    "suggested_fix": "inspect",
                    "confidence": "low",
                }
                return json.dumps(
                    {"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}
                ).encode()

            def __enter__(self):
                return self

            def __exit__(self, *exc) -> bool:
                return False

        def capture(request, timeout=None):
            captured["body"] = request.data.decode()
            return _Resp()

        secret_log = unknown_step_log(f"deploy token={NAMED_SECRET}")
        with patch.object(CLI.urllib.request, "urlopen", capture):
            result = CLI.gemma_triage(secret_log, "gemma-test", "test-key")
        self.assertIsNotNone(result)
        self.assertNotIn(NAMED_SECRET, captured["body"])
        self.assertIn("[redacted]", captured["body"])

        captured.clear()
        quoted_header_log = (
            '##[group]Run curl -H "Authorization: Bearer SYNTHETIC_VALUE" https://example.test\n'
            "custom-build: unsupported target architecture\n"
        )
        with patch.object(CLI.urllib.request, "urlopen", capture):
            result = CLI.gemma_triage(quoted_header_log, "gemma-test", "test-key")
        self.assertIsNotNone(result)
        self.assertNotIn("SYNTHETIC_VALUE", captured["body"])
        self.assertIn("custom-build: unsupported target architecture", captured["body"])

    def test_gemma_echoed_secrets_are_redacted_from_the_action_result(self) -> None:
        class _Resp:
            def read(self) -> bytes:
                payload = {
                    "summary": f"failed with {GITHUB_TOKEN}",
                    "failing_step": f"echo {GITHUB_TOKEN}",
                    "root_cause": f"printed {GITHUB_TOKEN}",
                    "suggested_fix": f"rotate {GITHUB_TOKEN}",
                    "confidence": "low",
                    "fix_commands": [f"echo {GITHUB_TOKEN}"],
                }
                return json.dumps(
                    {"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}
                ).encode()

            def __enter__(self):
                return self

            def __exit__(self, *exc) -> bool:
                return False

        with patch.object(CLI.urllib.request, "urlopen", lambda *a, **k: _Resp()):
            result = CLI.gemma_triage("unknown failure", "gemma-test", "test-key")
        encoded = json.dumps(result)
        self.assertNotIn(GITHUB_TOKEN, encoded)
        self.assertIn("[redacted]", encoded)

    def test_app_model_request_redacts_secrets_before_sending_the_log(self) -> None:
        captured: dict[str, object] = {}

        class _Resp:
            status_code = 200

            def json(self) -> dict:
                return {
                    "candidates": [{
                        "content": {"parts": [{
                            "text": json.dumps({
                                "summary": "unknown",
                                "failing_step": "deploy",
                                "root_cause": "stopped",
                                "suggested_fix": "inspect",
                                "confidence": "low",
                            })
                        }]},
                    }],
                }

        def recording_post(url, **kwargs):
            captured["json"] = kwargs["json"]
            return _Resp()

        fake_httpx = type("Httpx", (), {"post": staticmethod(recording_post), "TimeoutException": Exception})
        secret_log = unknown_step_log(f"deploy token={NAMED_SECRET}")
        with patch.dict("sys.modules", {"httpx": fake_httpx}), patch.dict(
            os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False
        ):
            result = gemma_triage(secret_log, "gemma-test")
        self.assertIsNotNone(result)
        forwarded = json.dumps(captured["json"])
        self.assertNotIn(NAMED_SECRET, forwarded)
        self.assertIn("[redacted]", forwarded)


class BlankLogRejectionTests(unittest.TestCase):
    def test_api_rejects_whitespace_only_logs(self) -> None:
        with self.assertRaises(ValidationError):
            TriageRequest(log="   \n\t")

    def test_action_rejects_empty_or_whitespace_log_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.md"
            for name, contents in (("empty.log", ""), ("blank.log", "  \n\t\n")):
                log_path = Path(tmp) / name
                log_path.write_text(contents, encoding="utf-8")
                with self.subTest(name=name):
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "action" / "nurse_cli.py")],
                        env={
                            "NURSE_LOG_PATH": str(log_path),
                            "NURSE_OUTPUT": str(report),
                            "NURSE_RULES_ONLY": "1",
                        },
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(
                        f"NURSE_LOG_PATH is empty or contains only whitespace: {str(log_path)!r}",
                        result.stderr,
                    )
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(report.exists())


class RulesOnlyActivityStillOmitsUnknownLogText(unittest.TestCase):
    def test_unknown_named_secret_is_absent_from_the_user_facing_step(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            trace = Path(temp_dir) / "trace.jsonl"
            with patch("nurse.hmem_status", return_value={"ready": False, "mode": "setup_required"}), patch(
                "nurse.query_ci_evidence",
                return_value={"mode": "fixture", "source": "recorded-demo-fixture", "result": {}},
            ), patch.dict(os.environ, {"NURSE_ACTIVITY_LOG": str(trace)}, clear=False):
                result = enriched_triage(
                    f"Run deploy token={NAMED_SECRET}",
                    "fixture-model",
                    use_rules=True,
                    route="triage",
                )
        self.assertNotIn(NAMED_SECRET, result.failing_step)
        self.assertIn("deploy", result.failing_step)


if __name__ == "__main__":
    unittest.main()
