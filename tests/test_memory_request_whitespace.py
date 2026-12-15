"""Whitespace-only memory requests must be rejected, not stored as empty diagnoses."""
from __future__ import annotations

import unittest

from pydantic import ValidationError

from nurse import MemoryAskRequest, MemoryRememberRequest


class MemoryRequestWhitespaceTests(unittest.TestCase):
    def test_remember_rejects_blank_fields(self) -> None:
        with self.assertRaises(ValidationError):
            MemoryRememberRequest(failing_step="   ", root_cause="   ")
        with self.assertRaises(ValidationError):
            MemoryRememberRequest(failing_step="Typecheck", root_cause="\t\n")

    def test_ask_rejects_blank_query(self) -> None:
        with self.assertRaises(ValidationError):
            MemoryAskRequest(query="   ")

    def test_values_are_trimmed(self) -> None:
        req = MemoryRememberRequest(failing_step="  Typecheck / tsc ", root_cause=" TS2305 ")
        self.assertEqual((req.failing_step, req.root_cause), ("Typecheck / tsc", "TS2305"))
        self.assertEqual(MemoryAskRequest(query=" tsc ").query, "tsc")


if __name__ == "__main__":
    unittest.main()
