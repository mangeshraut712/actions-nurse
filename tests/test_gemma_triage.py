"""gemma_triage: alias fallback, timeouts, the shared budget, images and the model-state labels."""
from __future__ import annotations

import base64
import json
import sys
import types
import unittest
from unittest.mock import patch

import nurse

DIAGNOSIS = {
    "summary": "Typecheck failed",
    "failing_step": "Typecheck / tsc",
    "root_cause": "TS2305 missing export",
    "suggested_fix": "Export the symbol",
    "confidence": "high",
    "fix_commands": ["npm run typecheck"],
}


class _Resp:
    def __init__(self, status: int, body: dict | None = None) -> None:
        self.status_code = status
        self._body = body or {}

    def json(self) -> dict:
        return self._body


def ok(data: dict) -> _Resp:
    return _Resp(200, {"candidates": [{"content": {"parts": [{"text": json.dumps(data)}]}}]})


class _Timeout(Exception):
    pass


def run(post, model: str = "gemma-4-26b-a4b-it", image=None, env=None):
    calls: list[tuple[str, dict]] = []

    def recording_post(url, **kwargs):
        calls.append((url, kwargs))
        return post(url, **kwargs)

    fake_httpx = types.SimpleNamespace(post=recording_post, TimeoutException=_Timeout)
    with patch.dict(sys.modules, {"httpx": fake_httpx}), patch.dict(
        "os.environ", env if env is not None else {"GEMINI_API_KEY": "test-key"}, clear=True
    ):
        return nurse.gemma_triage("error TS2305", model, image), calls


def model_of(url: str) -> str:
    return url.rsplit("/", 1)[1].split(":", 1)[0]


class GemmaTriageTests(unittest.TestCase):
    def test_no_key_makes_no_request(self) -> None:
        result, calls = run(lambda url, **kw: ok(DIAGNOSIS), env={})
        self.assertIsNone(result)
        self.assertEqual(calls, [])

    def test_google_api_key_is_accepted(self) -> None:
        result, calls = run(lambda url, **kw: ok(DIAGNOSIS), env={"GOOGLE_API_KEY": "g"})
        self.assertEqual(result.engine, "gemma")
        self.assertEqual(calls[0][1]["params"], {"key": "g"})

    def test_http_error_falls_back_to_the_alias(self) -> None:
        responses = iter([_Resp(503), ok(DIAGNOSIS)])
        result, calls = run(lambda url, **kw: next(responses))
        self.assertEqual([model_of(u) for u, _ in calls], ["gemma-4-26b-a4b-it", "gemma-4-31b-it"])
        self.assertEqual(result.model, "gemma-4-31b-it")
        self.assertEqual(result.root_cause, "TS2305 missing export")

    def test_timeout_moves_on_to_the_alias(self) -> None:
        def post(url, **kw):
            if "26b" in url:
                raise _Timeout()
            return ok(DIAGNOSIS)

        result, calls = run(post)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result.model, "gemma-4-31b-it")

    def test_non_gemma4_model_has_no_alias(self) -> None:
        result, calls = run(lambda url, **kw: _Resp(500), model="gemma-3-27b-it")
        self.assertIsNone(result)
        self.assertEqual([model_of(u) for u, _ in calls], ["gemma-3-27b-it"])

    def test_spent_budget_skips_the_alias(self) -> None:
        clock = iter([100.0, 100.0, 100.0 + nurse.GEMMA_BUDGET_SECONDS + 1])
        with patch.object(nurse.time, "monotonic", side_effect=lambda: next(clock)):
            result, calls = run(lambda url, **kw: _Resp(503))
        self.assertIsNone(result)
        self.assertEqual(len(calls), 1)
        self.assertLessEqual(calls[0][1]["timeout"], nurse.GEMMA_BUDGET_SECONDS)

    def test_image_is_sent_inline_as_base64(self) -> None:
        _, calls = run(lambda url, **kw: ok(DIAGNOSIS), image=("image/png", b"\x89PNG"))
        parts = calls[0][1]["json"]["contents"][0]["parts"]
        self.assertEqual(parts[1], {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(b"\x89PNG").decode()}})

    def test_broad_token_advice_is_replaced(self) -> None:
        risky = {**DIAGNOSIS, "suggested_fix": "Create a personal access token with repo scope", "fix_commands": ["gh auth"]}
        result, _ = run(lambda url, **kw: ok(risky))
        self.assertIn("fine-grained token", result.suggested_fix)
        self.assertEqual(result.fix_commands, [])


class ModelCandidateTests(unittest.TestCase):
    def test_states(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(nurse._model_candidate("log", "m", use_rules=True), (None, "skipped_rules_only"))
            self.assertEqual(nurse._model_candidate("log", "m", use_rules=False), (None, "skipped_no_key"))
        with patch.dict("os.environ", {"GEMINI_API_KEY": "k"}, clear=True):
            with patch.object(nurse, "gemma_triage", return_value=None):
                self.assertEqual(nurse._model_candidate("log", "m", use_rules=False), (None, "attempted_no_result"))
            sentinel = object()
            with patch.object(nurse, "gemma_triage", return_value=sentinel):
                self.assertEqual(nurse._model_candidate("log", "m", use_rules=False), (sentinel, "attempted_success"))


if __name__ == "__main__":
    unittest.main()
