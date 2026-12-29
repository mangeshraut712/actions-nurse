"""Pin the pytest re-run selector that ``action/nurse_cli.py`` derives from
the short test summary, including shell quoting and safe fallbacks."""
from __future__ import annotations

import unittest

from nurse import with_failed_test_selector as app_selector
from action.nurse_cli import rule_triage, with_failed_test_selector


PAYLOAD = {"fix_commands": ["pytest -q"]}


def selector(log: str) -> list[str]:
    return with_failed_test_selector(dict(PAYLOAD), log)["fix_commands"]


class FailedTestSelectorTests(unittest.TestCase):
    def test_plain_summary_line_becomes_the_pytest_selector(self) -> None:
        log = (
            "==================== short test summary info ====================\n"
            "FAILED tests/test_api.py::test_triage - assert 500 == 200\n"
            "1 failed, 3 passed in 0.12s\n"
        )
        self.assertEqual(selector(log), ["pytest -q tests/test_api.py::test_triage"])

    def test_crlf_failed_summary_without_a_reason_still_selects_the_test(self) -> None:
        log = (
            "==================== short test summary info ====================\r\n"
            "FAILED tests/test_api.py::test_triage\r\n"
            "1 failed, 3 passed in 0.12s\r\n"
        )
        self.assertEqual(selector(log), ["pytest -q tests/test_api.py::test_triage"])
        self.assertEqual(
            rule_triage(log)["fix_commands"],
            ["pytest -q tests/test_api.py::test_triage"],
        )

    def test_gh_run_view_prefix_and_timestamp_are_tolerated(self) -> None:
        log = (
            "short test summary info\n"
            "ci\tunit\t2026-01-02T03:04:05.1234567Z FAILED tests/test_api.py::test_triage"
            " - AssertionError: boom\n"
        )
        self.assertEqual(selector(log), ["pytest -q tests/test_api.py::test_triage"])

    def test_bracketed_node_id_is_shell_quoted(self) -> None:
        log = "short test summary info\nFAILED tests/test_api.py::test_case[case-1] - assert\n"
        self.assertEqual(selector(log), ["pytest -q 'tests/test_api.py::test_case[case-1]'"])

    def test_separator_inside_parameter_does_not_select_a_partial_node(self) -> None:
        for prefix in ("", "ci\tunit\t2026-01-02T03:04:05Z "):
            for case in ("New - York", "outer[inner] - tail"):
                log = (
                    f"{prefix}==== short test summary info ====\n"
                    f"{prefix}FAILED test_cities.py::test_city[{case}] - AssertionError\n"
                    f"{prefix}FAILED test_cities.py::test_city[London] - AssertionError\n"
                )
                for surface in (with_failed_test_selector, app_selector):
                    with self.subTest(prefix=prefix, case=case, surface=surface.__module__):
                        self.assertEqual(surface(dict(PAYLOAD), log), PAYLOAD)

    def test_balanced_parameter_keeps_target_when_reason_contains_separator(self) -> None:
        log = "FAILED test_cities.py::test_city[outer[inner]] - expected A - got B"
        for surface in (with_failed_test_selector, app_selector):
            self.assertEqual(
                surface(dict(PAYLOAD), log)["fix_commands"],
                ["pytest -q 'test_cities.py::test_city[outer[inner]]'"],
            )

    def test_error_summary_lines_are_skipped_in_favour_of_failed_ones(self) -> None:
        log = (
            "short test summary info\n"
            "ERROR tests/test_api.py::test_error\n"
            "FAILED tests/test_api.py::test_failed\n"
        )
        self.assertEqual(selector(log), ["pytest -q tests/test_api.py::test_failed"])

    def test_failed_lines_before_the_summary_header_are_ignored(self) -> None:
        log = (
            "FAILED tests/test_old.py::test_old\n"
            "short test summary info\n"
            "FAILED tests/test_new.py::test_new\n"
        )
        self.assertEqual(selector(log), ["pytest -q tests/test_new.py::test_new"])

    def test_summary_words_in_failure_reason_do_not_skip_first_failure(self) -> None:
        log = (
            "FAILED tests/test_old.py::test_old\n"
            "ci\tunit\t2026-01-02T03:04:05Z ==== short test summary info ====\n"
            "FAILED tests/test_log.py::test_first - expected short test summary info\n"
            "FAILED tests/test_log.py::test_second - assert False\n"
        )
        expected = ["pytest -q tests/test_log.py::test_first"]
        self.assertEqual(selector(log), expected)
        self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_summary_and_failures_share_the_same_optional_log_prefix(self) -> None:
        for prefix in ("ci\tunit\t", "ci\tunit\t2026-01-02T03:04:05Z ", ""):
            for heading in ("short test summary info", "==== short test summary info ===="):
                with self.subTest(prefix=prefix, heading=heading):
                    log = (
                        f"{prefix}FAILED tests/test_old.py::test_old\n"
                        f"{prefix}{heading}\n"
                        f"{prefix}FAILED tests/test_log.py::test_first - short test summary info\n"
                        f"{prefix}FAILED tests/test_log.py::test_second\n"
                    )
                    expected = ["pytest -q tests/test_log.py::test_first"]
                    self.assertEqual(selector(log), expected)
                    self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_tabbed_failure_reason_is_not_a_prefixed_heading(self) -> None:
        log = (
            "FAILED tests/test_log.py::test_first - expected\tmessage\tshort test summary info\n"
            "FAILED tests/test_log.py::test_second\n"
        )
        expected = ["pytest -q tests/test_log.py::test_first"]
        self.assertEqual(selector(log), expected)
        self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_tabbed_messages_cannot_start_a_new_summary(self) -> None:
        for message in (
            "ERROR tests/test_api.py::test_setup - expected",
            "E   AssertionError: expected",
            "FAILED tests/test_log.py::test_case[a b] - expected",
            "captured output",
        ):
            with self.subTest(message=message):
                log = (
                    "==== short test summary info ====\n"
                    "FAILED tests/test_log.py::test_first\n"
                    f"{message}\tdetails\tshort test summary info\n"
                    "FAILED tests/test_log.py::test_second\n"
                )
                expected = ["pytest -q tests/test_log.py::test_first"]
                self.assertEqual(selector(log), expected)
                self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_last_prefixed_summary_can_start_with_an_error(self) -> None:
        log = (
            "ci\tunit\tshort test summary info\n"
            "ci\tunit\tFAILED tests/test_old.py::test_old\n"
            "ci\tintegration\t==== short test summary info ====\n"
            "ci\tintegration\tERROR tests/test_api.py::test_setup\n"
            "ci\tunit\tFAILED tests/test_old.py::test_other\n"
            "ci\tintegration\tFAILED tests/test_api.py::test_new\n"
        )
        expected = ["pytest -q tests/test_api.py::test_new"]
        self.assertEqual(selector(log), expected)
        self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_interleaved_step_between_heading_and_first_row(self) -> None:
        log = (
            "ci\ta\tFAILED old.py::old\n"
            "ci\tb\t==== short test summary info ====\n"
            "ci\ta\trunning\n"
            "ci\tb\tFAILED new.py::new\n"
        )
        expected = ["pytest -q new.py::new"]
        self.assertEqual(selector(log), expected)
        self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_plain_failure_precedes_later_rows_from_the_heading_step(self) -> None:
        for timestamp in ("", "2026-01-02T03:04:06Z "):
            for later in ("FAILED later.py::test_later", "ERROR later.py::test_setup"):
                with self.subTest(timestamp=timestamp, later=later):
                    log = (
                        "ci\tunit\t2026-01-02T03:04:05Z ==== short test summary info ====\n"
                        "ci\tother\tFAILED other.py::test_other\n"
                        f"{timestamp}FAILED first.py::test_first - expected\tvalue\tFAILED fake.py::tail\n"
                        f"ci\tunit\t{later}\n"
                    )
                    expected = ["pytest -q first.py::test_first"]
                    self.assertEqual(selector(log), expected)
                    self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], expected)

    def test_timestamped_heading_does_not_adopt_another_steps_failure(self) -> None:
        log = (
            "ci\tunit\t2026-01-02T03:04:05Z ==== short test summary info ====\n"
            "ci\tother\tFAILED other.py::test_other\n"
        )
        self.assertEqual(selector(log), ["pytest -q"])
        self.assertEqual(app_selector(dict(PAYLOAD), log)["fix_commands"], ["pytest -q"])

    def test_missing_summary_header_falls_back_to_the_whole_log(self) -> None:
        self.assertEqual(
            selector("FAILED tests/test_api.py::test_triage\n"),
            ["pytest -q tests/test_api.py::test_triage"],
        )

    def test_indented_assertion_text_does_not_match(self) -> None:
        self.assertEqual(selector("E   FAILED tests/test_api.py::test_triage\n"), ["pytest -q"])

    def test_unselectable_first_failure_does_not_redirect_to_second(self) -> None:
        for prefix in ("", "ci\tunit\t2026-01-02T03:04:05Z "):
            log = (
                f"{prefix}==== short test summary info ====\n"
                f"{prefix}FAILED tests/test_city.py::test_name[New York] - assertion failed\n"
                f"{prefix}FAILED tests/test_city.py::test_other - assertion failed\n"
            )
            for surface in (with_failed_test_selector, app_selector):
                with self.subTest(prefix=prefix, surface=surface.__module__):
                    self.assertEqual(surface(dict(PAYLOAD), log), PAYLOAD)

    def test_failure_note_before_node_is_not_a_summary_row(self) -> None:
        log = (
            "FAILED build: see tests/test_api.py::test_old\n"
            "FAILED tests/test_city.py::test_other - assertion failed\n"
        )
        for surface in (with_failed_test_selector, app_selector):
            self.assertEqual(
                surface(dict(PAYLOAD), log)["fix_commands"],
                ["pytest -q tests/test_city.py::test_other"],
            )

    def test_unsafe_node_id_falls_back_to_the_whole_suite(self) -> None:
        log = "short test summary info\nFAILED tests/test_api.py::test case name\n"
        self.assertEqual(selector(log), ["pytest -q"])

    def test_non_pytest_payload_is_returned_unchanged(self) -> None:
        payload = {"fix_commands": ["npm ci"]}
        self.assertEqual(
            with_failed_test_selector(payload, "FAILED tests/test_api.py::test_triage\n"),
            payload,
        )

    def test_rule_triage_uses_the_failed_test_selector(self) -> None:
        triage = rule_triage("FAILED tests/test_api.py::test_triage - assert 1 == 2\n")
        self.assertEqual(triage["failing_step"], "Unit tests / pytest")
        self.assertEqual(triage["fix_commands"], ["pytest -q tests/test_api.py::test_triage"])

    def test_doctest_summary_lines_become_the_pytest_selector(self) -> None:
        # pytest --doctest-glob reports `FAILED example.txt::example.txt`, not a `.py` node id.
        log = (
            "=========================== short test summary info ============================\n"
            "FAILED example.txt::example.txt\n"
            "FAILED guide.rst::guide.rst\n"
            "2 failed in 0.01s\n"
        )
        self.assertEqual(selector(log), ["pytest -q example.txt::example.txt"])
        self.assertEqual(
            rule_triage(log)["fix_commands"],
            ["pytest -q example.txt::example.txt"],
        )
        self.assertEqual(
            selector("FAILED tests/docs.rst::docs.rst - Failed: doctest example failed\n"),
            ["pytest -q tests/docs.rst::docs.rst"],
        )

    def test_unsafe_doctest_node_id_falls_back_to_the_whole_suite(self) -> None:
        log = "short test summary info\nFAILED example.txt::example case\n"
        self.assertEqual(selector(log), ["pytest -q"])


if __name__ == "__main__":
    unittest.main()
