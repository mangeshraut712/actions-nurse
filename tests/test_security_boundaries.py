import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
from nurse import get_fixture, rule_triage
from integrations.zetaris.client import validate_read_only_sql

class SecurityBoundaries(unittest.TestCase):
    def test_only_enumerated_regular_fixtures_are_served(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixtures = root / 'fixtures'
            fixtures.mkdir()
            (root / 'private.txt').write_text('private fixture')
            (fixtures / 'linked.txt').symlink_to(root / 'private.txt')
            (fixtures / 'ok.txt').write_text('sample')
            with patch('nurse.FIXTURES', fixtures):
                self.assertIn(b'sample', get_fixture('ok.txt').body)
                for name in ['linked.txt', '../private.txt']:
                    with self.assertRaises(HTTPException): get_fixture(name)

    def test_last_started_step_is_preserved(self):
        result = rule_triage('job\tstep\t##[group]Run first\njob\tstep\t##[group]Run last\nunknown')
        self.assertEqual(result.failing_step, 'last')

    def test_sql_comments_preserve_read_only_validation(self):
        self.assertEqual(validate_read_only_sql('/* note */ -- note\nSELECT 1'), '/* note */ -- note\nSELECT 1')
        with self.assertRaises(ValueError): validate_read_only_sql('/* unfinished')
