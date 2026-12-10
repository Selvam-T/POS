import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import archive_names


class ArchiveNamesTests(unittest.TestCase):
    def test_customer_ids_are_canonical_and_validated(self):
        self.assertEqual(archive_names.customer_id(' anu-001 '), 'ANU-001')
        for value in ('', '../client', '_client', 'client name', 'A' * 33, 'é'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                archive_names.customer_id(value)

    def test_filename_uses_safe_abbreviated_name_utc_and_sequence(self):
        timestamp = datetime(2026, 12, 10, 22, 30, 25, tzinfo=timezone(timedelta(hours=8)))
        self.assertEqual(archive_names.config_filename('Anumani Trading', timestamp),
                         'Anumani_Tr_20261210_143025_config.py')
        self.assertEqual(archive_names.config_filename('One', timestamp, 2),
                         'One_20261210_143025_2_config.py')
        self.assertNotIn('/', archive_names.config_filename('../Acme/Trading', timestamp))
        with self.assertRaises(ValueError):
            archive_names.config_filename('---', timestamp)
        with self.assertRaises(ValueError):
            archive_names.config_filename('Acme', datetime(2026, 12, 10))


if __name__ == '__main__':
    unittest.main()
