import sqlite3
import hashlib
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import review_inputs


class ReviewInputsTests(unittest.TestCase):
    def test_profile_requires_matching_id_and_key_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            public = b't' * 32
            profile = root / 'Licensing/keys/development/development-public.bin'
            profile.parent.mkdir(parents=True)
            profile.write_bytes(public)
            trusted = root / 'Development/src/modules/licensing/trusted_keys.py'
            trusted.parent.mkdir(parents=True)
            key_id = 'ed25519-' + hashlib.sha256(public).hexdigest()[:32]
            trusted.write_text(f'_PUBLIC_KEYS_HEX = {{{key_id!r}: {public.hex()!r}}}')
            self.assertEqual(review_inputs.trusted_key_profile(root), 'development')
            _, valid, _ = review_inputs.licensing(root, 'development')
            self.assertTrue(valid)
            trusted.write_text(f'_PUBLIC_KEYS_HEX = {{{key_id!r}: "00"}}')
            self.assertIsNone(review_inputs.trusted_key_profile(root))
            _, valid, detail = review_inputs.licensing(root, 'development')
            self.assertFalse(valid)
            self.assertIn('development key', detail)

    def test_database_integrity_and_missing_or_invalid_database(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = root / 'Development/db/seed.db'
            db.parent.mkdir(parents=True)
            with closing(sqlite3.connect(db)) as connection:
                connection.execute('CREATE TABLE example (id INTEGER)')
                connection.commit()
            self.assertEqual(review_inputs.database(root, 'seed.db'), db)
            for name in ('missing.db', '../outside.db'):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    review_inputs.database(root, name)
            db.write_bytes(b'not a sqlite database')
            with self.assertRaises(ValueError):
                review_inputs.database(root, 'seed.db')

    def test_licensing_displays_id_and_reports_match_or_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            key = root / 'Development/src/modules/licensing/trusted_keys.py'
            key.parent.mkdir(parents=True)
            key.write_text("_PUBLIC_KEYS_HEX = {'key-one': 'abcd'}", encoding='utf-8')
            with patch.object(review_inputs.build_exe, 'validate_production_license_key'):
                ids, matched, _ = review_inputs.licensing(root)
                self.assertEqual(ids, ['key-one'])
                self.assertTrue(matched)
            with patch.object(review_inputs.build_exe, 'validate_production_license_key', side_effect=ValueError('wrong key')):
                _, matched, detail = review_inputs.licensing(root)
                self.assertFalse(matched)
                self.assertIn('wrong key', detail)


if __name__ == '__main__':
    unittest.main()
