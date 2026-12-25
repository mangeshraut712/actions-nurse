"""URL userinfo redaction must hide passwords that contain literal '@'."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

from nurse import redact_secrets

ROOT = Path(__file__).resolve().parents[1]
CLI_SPEC = importlib.util.spec_from_file_location(
    "actions_nurse_cli_url_userinfo", ROOT / "action" / "nurse_cli.py"
)
assert CLI_SPEC and CLI_SPEC.loader
CLI = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(CLI)

# Inert markers. These are not real credentials.
PASSWORD_ONE_AT = "p@ssword"
PASSWORD_MANY_AT = "a@b@c"
PASSWORD_PLAIN = "s3cret"


class UrlUserinfoRedactionTests(unittest.TestCase):
    def surfaces(self):
        yield "app", redact_secrets
        yield "action", CLI.redact_secrets

    def assert_redacted(self, text: str, *secrets: str, kept: tuple[str, ...] = ()) -> None:
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface, text=text):
                redacted = redact(text)
                for secret in secrets:
                    self.assertNotIn(secret, redacted)
                self.assertIn("[redacted]", redacted)
                for fragment in kept:
                    self.assertIn(fragment, redacted)

    def assert_unchanged(self, text: str) -> None:
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface, text=text):
                self.assertEqual(redact(text), text)

    def test_single_at_password_is_redacted(self) -> None:
        text = f"https://user:{PASSWORD_PLAIN}@host.example.com/path"
        self.assert_redacted(
            text,
            PASSWORD_PLAIN,
            "user:" + PASSWORD_PLAIN,
            kept=("https://[redacted]@host.example.com/path",),
        )

    def test_password_with_one_at_is_fully_redacted(self) -> None:
        text = f"https://user:{PASSWORD_ONE_AT}@host.example.com/path"
        self.assert_redacted(
            text,
            PASSWORD_ONE_AT,
            "ssword",
            kept=("https://[redacted]@host.example.com/path",),
        )

    def test_password_with_multiple_at_signs_is_fully_redacted(self) -> None:
        text = f"https://user:{PASSWORD_MANY_AT}@host/path"
        self.assert_redacted(
            text,
            PASSWORD_MANY_AT,
            "b@c",
            kept=("https://[redacted]@host/path",),
        )

    def test_multiple_urls_on_one_line_are_redacted_independently(self) -> None:
        text = (
            f"fetch https://user:{PASSWORD_ONE_AT}@host1.example/a "
            f"then https://other:{PASSWORD_MANY_AT}@host2.example/b"
        )
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface):
                redacted = redact(text)
                self.assertNotIn(PASSWORD_ONE_AT, redacted)
                self.assertNotIn(PASSWORD_MANY_AT, redacted)
                self.assertNotIn("ssword", redacted)
                self.assertEqual(
                    redacted,
                    "fetch https://[redacted]@host1.example/a "
                    "then https://[redacted]@host2.example/b",
                )

    def test_ports_paths_queries_and_fragments_are_preserved(self) -> None:
        cases = (
            (
                f"https://user:{PASSWORD_ONE_AT}@host.example.com:8443/path",
                "https://[redacted]@host.example.com:8443/path",
            ),
            (
                f"https://user:{PASSWORD_ONE_AT}@host.example.com/path?x=1",
                "https://[redacted]@host.example.com/path?x=1",
            ),
            (
                f"https://user:{PASSWORD_ONE_AT}@host.example.com/path?x=1#frag",
                "https://[redacted]@host.example.com/path?x=1#frag",
            ),
            (
                f"https://user:{PASSWORD_ONE_AT}@host.example.com?x=1",
                "https://[redacted]@host.example.com?x=1",
            ),
            (
                f"https://user:{PASSWORD_ONE_AT}@host.example.com#frag",
                "https://[redacted]@host.example.com#frag",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_ONE_AT, redacted)
                    self.assertNotIn("ssword", redacted)
                    self.assertEqual(redacted, expected)

    def test_quoted_urls_stop_at_the_closing_quote(self) -> None:
        text = f'clone "https://user:{PASSWORD_ONE_AT}@host.example.com/repo.git" next'
        self.assert_redacted(
            text,
            PASSWORD_ONE_AT,
            "ssword",
            kept=('https://[redacted]@host.example.com/repo.git"', "next"),
        )

    def test_email_addresses_and_plain_prose_are_not_redacted(self) -> None:
        for text in (
            "contact admin@example.com for help",
            "mailto is unused; ping ops@ci.example.test after the job",
            "user@host is not a URL with a password",
            "https://host.example.com/path and later admin@example.com",
            "compare user:pass without a scheme to admin@example.com",
        ):
            self.assert_unchanged(text)

    def test_url_redaction_does_not_consume_a_later_email_on_the_same_line(self) -> None:
        text = f"https://user:{PASSWORD_PLAIN}@host.example.com/path and notify admin@example.com"
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface):
                redacted = redact(text)
                self.assertNotIn(PASSWORD_PLAIN, redacted)
                self.assertEqual(
                    redacted,
                    "https://[redacted]@host.example.com/path and notify admin@example.com",
                )

    def test_username_only_url_without_password_is_unchanged(self) -> None:
        self.assert_unchanged("https://git@github.com/org/repo.git")

    def test_password_punctuation_before_the_host_at_is_redacted(self) -> None:
        cases = (
            ("https://user:p?ss@host.example.com/path", "p?ss"),
            ("https://user:p#ss@host.example.com/path", "p#ss"),
            ('https://user:p"ss@host.example.com/path', 'p"ss'),
            ("https://user:p'ss@host.example.com/path", "p'ss"),
        )
        for text, secret in cases:
            self.assert_redacted(
                text,
                secret,
                kept=("https://[redacted]@host.example.com/path",),
            )

    def test_query_at_sign_after_the_host_is_not_treated_as_userinfo(self) -> None:
        text = f"https://user:{PASSWORD_ONE_AT}@host.example.com?email=a@b.com"
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface):
                redacted = redact(text)
                self.assertNotIn(PASSWORD_ONE_AT, redacted)
                self.assertEqual(
                    redacted,
                    "https://[redacted]@host.example.com?email=a@b.com",
                )

    def test_pathless_url_does_not_swallow_a_following_email(self) -> None:
        cases = (
            (
                f"https://user:{PASSWORD_PLAIN}@host,see@example.com",
                "https://[redacted]@host,see@example.com",
            ),
            (
                f"https://user:{PASSWORD_ONE_AT}@host,see@example.com",
                "https://[redacted]@host,see@example.com",
            ),
            (
                f"https://user:{PASSWORD_PLAIN}@host;see@example.com",
                "https://[redacted]@host;see@example.com",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertNotIn(PASSWORD_ONE_AT, redacted)
                    self.assertEqual(redacted, expected)

    def test_ported_host_before_sentence_punctuation_is_redacted(self) -> None:
        cases = (
            (
                f"connect https://user:{PASSWORD_PLAIN}@db.example.com:5432.",
                "connect https://[redacted]@db.example.com:5432.",
            ),
            (
                f"connect https://user:{PASSWORD_ONE_AT}@db.example.com:5432!",
                "connect https://[redacted]@db.example.com:5432!",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertNotIn(PASSWORD_ONE_AT, redacted)
                    self.assertEqual(redacted, expected)

    def test_adjacent_credential_urls_are_all_redacted(self) -> None:
        cases = (
            (
                f"https://user:{PASSWORD_PLAIN}@host1,https://other:{PASSWORD_ONE_AT}@host2/path",
                "https://[redacted]@host1,https://[redacted]@host2/path",
            ),
            (
                f"https://user:{PASSWORD_PLAIN}@host1|https://other:{PASSWORD_PLAIN}@host2/path",
                "https://[redacted]@host1|https://[redacted]@host2/path",
            ),
            (
                f'"https://user:{PASSWORD_PLAIN}@host1","https://other:{PASSWORD_PLAIN}@host2/path"',
                '"https://[redacted]@host1","https://[redacted]@host2/path"',
            ),
            (
                f"https://example.com/path?next=https://user:{PASSWORD_PLAIN}@host2/x",
                "https://example.com/path?next=https://[redacted]@host2/x",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertNotIn(PASSWORD_ONE_AT, redacted)
                    self.assertNotIn("ssword", redacted)
                    self.assertEqual(redacted, expected)

    def test_truncated_userinfo_url_still_redacts_the_password(self) -> None:
        cases = (
            (f"https://user:{PASSWORD_PLAIN}@", "https://[redacted]@"),
            (f"clipped https://user:{PASSWORD_ONE_AT}@", "clipped https://[redacted]@"),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertNotIn(PASSWORD_ONE_AT, redacted)
                    self.assertEqual(redacted, expected)

    def test_password_scheme_text_and_punctuation_stay_inside_userinfo(self) -> None:
        cases = (
            (
                "https://user:p://ss@host.example.com/path",
                "https://[redacted]@host.example.com/path",
                "p://ss",
            ),
            (
                "https://user:p@ss://word@host.example.com/path",
                "https://[redacted]@host.example.com/path",
                "ss://word",
            ),
            (
                "https://user:p@ss|word@host.example.com/path",
                "https://[redacted]@host.example.com/path",
                "ss|word",
            ),
            (
                "https://user:p@ss(word@host.example.com/path",
                "https://[redacted]@host.example.com/path",
                "ss(word",
            ),
            (
                "https://user:p@ss!word@host.example.com/path",
                "https://[redacted]@host.example.com/path",
                "ss!word",
            ),
        )
        for text, expected, secret in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(secret, redacted)
                    self.assertEqual(redacted, expected)

    def test_underscore_and_non_ascii_hosts_are_redacted(self) -> None:
        cases = (
            (
                f"https://user:{PASSWORD_PLAIN}@my_service.internal/path",
                "https://[redacted]@my_service.internal/path",
            ),
            (
                f"https://user:{PASSWORD_PLAIN}@münchen.example/path",
                "https://[redacted]@münchen.example/path",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertEqual(redacted, expected)

    def test_joined_urls_do_not_consume_an_earlier_host(self) -> None:
        cases = (
            (
                f"https://db.example.com:5432|https://user:{PASSWORD_PLAIN}@host2/path",
                "https://db.example.com:5432|https://[redacted]@host2/path",
            ),
            (
                f"https://host.example|https://user:{PASSWORD_PLAIN}@host2/path",
                "https://host.example|https://[redacted]@host2/path",
            ),
            (
                f"https://host.example,https://user:{PASSWORD_PLAIN}@host2/path",
                "https://host.example,https://[redacted]@host2/path",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertEqual(redacted, expected)

    def test_scheme_text_after_an_inner_at_does_not_end_userinfo(self) -> None:
        text = "https://user:p@ss|https://word@host.example.com/path"
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface):
                redacted = redact(text)
                self.assertNotIn("ss|https://word", redacted)
                self.assertEqual(redacted, "https://[redacted]@host.example.com/path")

    def test_digit_starting_password_is_redacted(self) -> None:
        text = "https://user:1password@host.example.com/path"
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface):
                redacted = redact(text)
                self.assertNotIn("1password", redacted)
                self.assertEqual(redacted, "https://[redacted]@host.example.com/path")

    def test_joined_username_only_url_keeps_the_first_host(self) -> None:
        cases = (
            (
                (
                    f"https://user:{PASSWORD_PLAIN}@host.example.com|"
                    "https://git@github.com/org/repo.git"
                ),
                "https://[redacted]@host.example.com|https://git@github.com/org/repo.git",
            ),
            (
                (
                    f"https://user:{PASSWORD_PLAIN}@localhost|"
                    "https://git@github.com/org/repo.git"
                ),
                "https://[redacted]@localhost|https://git@github.com/org/repo.git",
            ),
            (
                (
                    f"https://user:{PASSWORD_PLAIN}@[::1]|"
                    "https://git@github.com/org/repo.git"
                ),
                "https://[redacted]@[::1]|https://git@github.com/org/repo.git",
            ),
            (
                (
                    f"https://user:{PASSWORD_PLAIN}@localhost:5432|"
                    "https://git@github.com/org/repo.git"
                ),
                "https://[redacted]@localhost:5432|https://git@github.com/org/repo.git",
            ),
        )
        for text, expected in cases:
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    self.assertNotIn(PASSWORD_PLAIN, redacted)
                    self.assertEqual(redacted, expected)

    def test_ported_host_punctuation_does_not_start_false_userinfo(self) -> None:
        for text in (
            "https://db.example.com:5432),admin@example.com",
            "(https://db.example.com:5432),admin@example.com",
            "https://db.example.com:5432]admin@example.com",
            "https://db.example.com:5432}admin@example.com",
            "https://db.example.com:5432>admin@example.com",
            "https://db.example.com:5432.admin@example.com",
            "https://db.example.com:5432!admin@example.com",
            "https://db:5432),admin@example.com",
            "https://localhost:5432),admin@example.com",
            "https://[::1]:5432),admin@example.com",
            "https://[::1]/path,admin@example.com",
            "https://db.example.com:5432),https://git@github.com/org/repo.git",
            "https://db.example.com:5432)admin@example.com",
            "https://db.example.com:5432)admin@example.com/path",
            "https://db.example.com:5432]see@example.com/x",
            "https://db.xyz:5432)admin@example.com",
            "https://db.xyz:5432.admin@example.com",
            "https://db.xyz:5432!admin@example.com",
            "https://db.xyz:5432,admin@example.com",
            "https://api.ai:5432),admin@example.com",
            "https://db.xyz:5432)admin@example.com/path",
            "https://db.me:5432),admin@example.com",
            "https://db.xyz:5432,456@example.com",
            "https://db.xyz:5432)7up@example.com",
            "https://db.xyz:5432)admin@localhost",
            "https://db.xyz:5432)mail@mail.example.com:25",
            "https://db.xyz:5432)admin@example.com,see@localhost",
        ):
            self.assert_unchanged(text)

    def test_digit_password_punctuation_is_still_redacted(self) -> None:
        cases = (
            ("https://user:1)pass@host.example.com/path", "1)pass"),
            ("https://user.name:1)pass@host.example.com/path", "1)pass"),
            ("https://user:1.pass@host.example.com/path", "1.pass"),
            ("https://user:1!pass@host.example.com/path", "1!pass"),
            ("https://user:5432@host.example.com/path", "5432"),
            ("https://user:123,456@host.example.com/path", "123,456"),
            ("https://user:123;456@host.example.com/path", "123;456"),
            ("https://user.name:1)secret@host", "1)secret"),
            ("https://user.name:1)secret@host:8443", "1)secret"),
            ("https://user.name:1.secret@host.example.com/path", "1.secret"),
            ("https://user:1.?secret@host.example.com/path", "1.?secret"),
            ("https://user:1),secret@host.example.com/path", "1),secret"),
            ("https://user:1).secret@host.example.com/path", "1).secret"),
            ("https://user:1)p@/ss@host.example.com/path", "1)p@/ss"),
            ("https://user:1.p@/ss@host.example.com/path", "1.p@/ss"),
            ("https://user.ai:1)secret@host.example.com/path", "1)secret"),
            ("https://jane.me:1)secret@host", "1)secret"),
            ("https://user.co:1.secret@host.example.com/path", "1.secret"),
        )
        for text, secret in cases:
            kept = "https://[redacted]@" + text.rsplit("@", 1)[1]
            self.assert_redacted(text, secret, kept=(kept,))

    def test_ported_host_comma_does_not_start_false_userinfo(self) -> None:
        for text in (
            "https://db.example.com:5432,admin@example.com",
            "https://db.example.com:5432,https://user:s3cret@host2/path",
        ):
            for surface, redact in self.surfaces():
                with self.subTest(surface=surface, text=text):
                    redacted = redact(text)
                    if "s3cret" in text:
                        self.assertNotIn("s3cret", redacted)
                        self.assertEqual(
                            redacted,
                            "https://db.example.com:5432,https://[redacted]@host2/path",
                        )
                    else:
                        self.assertEqual(redacted, text)

    def test_ported_credential_url_keeps_a_following_email(self) -> None:
        text = f"https://user:{PASSWORD_PLAIN}@db.example.com:5432),admin@example.com"
        for surface, redact in self.surfaces():
            with self.subTest(surface=surface):
                redacted = redact(text)
                self.assertNotIn(PASSWORD_PLAIN, redacted)
                self.assertEqual(
                    redacted,
                    "https://[redacted]@db.example.com:5432),admin@example.com",
                )


if __name__ == "__main__":
    unittest.main()
