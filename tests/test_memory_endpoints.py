"""H-MEM endpoint and provenance helpers: bounded output, caller fixtures and trace failures."""
from __future__ import annotations

import unittest
from unittest import mock

import nurse
from nurse import MemoryAskRequest, MemoryRememberRequest


class MemoryIdTests(unittest.TestCase):
    def test_recall_ids_are_cleaned_and_capped(self) -> None:
        ids = ["mem-\x00a", "", None] + [f"mem-{i}" for i in range(10)]
        out = nurse._memory_ids({"memory_ids": ids})
        self.assertEqual(out[0], "mem-a")
        self.assertNotIn("", out)
        self.assertEqual(len(out), 8)

    def test_mining_output_reads_stored_rows(self) -> None:
        payload = {"stored": [{"id": "m1"}, {"content": "no id"}, "junk", {"id": "m2"}]}
        self.assertEqual(nurse._memory_ids(payload), ["m1", "m2"])

    def test_missing_or_malformed_ids(self) -> None:
        self.assertEqual(nurse._memory_ids({}), [])
        self.assertEqual(nurse._memory_ids({"memory_ids": "m1"}), [])


class RecallRowsTests(unittest.TestCase):
    def test_rows_are_bounded_and_skip_non_dicts(self) -> None:
        rows = ["junk"] + [{"id": f"m{i}", "content": "x" * 2000, "relevance": 0.5, "source": "s"} for i in range(5)]
        out = nurse._recall_rows({"memories": rows})
        # Only the first three rows are considered, and the string row is dropped.
        self.assertEqual([r["id"] for r in out], ["m0", "m1"])
        self.assertEqual(len(out[0]["content"]), 800)
        self.assertEqual(out[0]["relevance"], 0.5)

    def test_non_list_memories(self) -> None:
        self.assertEqual(nurse._recall_rows({"memories": {"id": "m"}}), [])


class FixtureNameTests(unittest.TestCase):
    def test_tracked_fixture_is_named_and_arbitrary_log_is_not(self) -> None:
        fixture = min(nurse.FIXTURES.glob("*.txt"))
        text = fixture.read_text(encoding="utf-8")
        self.assertEqual(nurse.fixture_name_for_log("\n" + text + "\n"), fixture.name)
        self.assertEqual(nurse.fixture_name_for_log("Error: something nobody tracked"), "")


class MemoryEndpointTests(unittest.TestCase):
    def test_remember_ignores_caller_fixture(self) -> None:
        req = MemoryRememberRequest(failing_step="Typecheck", root_cause="TS2305", fixture="../../etc/passwd")
        with mock.patch.object(nurse, "hmem_remember", return_value={"ok": True, "stored": [{"id": "m1"}]}) as remember, \
                mock.patch.object(nurse, "append_activity") as log:
            result = nurse.memory_remember_endpoint(req)
        self.assertEqual(remember.call_args.args[0]["fixture"], "manual")
        self.assertEqual(log.call_args.kwargs["fixture"], "manual")
        self.assertEqual(log.call_args.kwargs["hmem"]["remember_ids"], ["m1"])
        self.assertEqual(result["stored"], [{"id": "m1"}])

    def test_trace_write_failure_does_not_lose_results(self) -> None:
        cases = [
            ("hmem_ask", lambda: nurse.memory_ask_endpoint(MemoryAskRequest(query="tsc"))),
            ("hmem_remember", lambda: nurse.memory_remember_endpoint(
                MemoryRememberRequest(failing_step="Typecheck", root_cause="TS2305"))),
            ("hmem_seed", nurse.memory_seed_endpoint),
        ]
        for name, call in cases:
            with self.subTest(name), \
                    mock.patch.object(nurse, name, return_value={"ok": True, "memory_ids": ["m1"]}), \
                    mock.patch.object(nurse, "append_activity", side_effect=OSError("read-only")):
                self.assertEqual(call(), {"ok": True, "memory_ids": ["m1"]})

    def test_ask_logs_fingerprint_not_query(self) -> None:
        with mock.patch.object(nurse, "hmem_ask", return_value={"ok": False, "mode": "unavailable"}), \
                mock.patch.object(nurse, "append_activity") as log:
            nurse.memory_ask_endpoint(MemoryAskRequest(query="secret token abc"))
        logged = log.call_args.kwargs
        self.assertNotIn("secret token abc", repr(logged))
        self.assertEqual(logged["input"], nurse.input_fingerprint("secret token abc"))


if __name__ == "__main__":
    unittest.main()
