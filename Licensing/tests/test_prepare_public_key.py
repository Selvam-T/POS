import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import issuer
import prepare_public_key


class PublicKeyPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.private = self.root / 'test-private.pem'
        self.public = self.root / 'test-public.bin'
        self.password = 'test-only-passphrase'
        issuer.provision(self.private, self.public, self.password)

    def test_entry_matches_issuer_key_id(self):
        key_id, public_hex = prepare_public_key.public_key_entry(self.public, self.private, self.password)
        self.assertEqual(key_id, issuer.key_id_for_private_key(self.private, self.password))
        self.assertEqual(bytes.fromhex(public_hex), self.public.read_bytes())

    def test_other_public_key_and_wrong_password_are_rejected(self):
        other = self.root / 'other.bin'
        issuer.provision(self.root / 'other.pem', other, self.password)
        with self.assertRaises(ValueError):
            prepare_public_key.public_key_entry(other, self.private, self.password)
        with self.assertRaises((ValueError, TypeError)):
            prepare_public_key.public_key_entry(self.public, self.private, 'wrong-password')

    def test_output_contains_public_entry_only(self):
        stdout = io.StringIO()
        with patch('prepare_public_key.getpass.getpass', return_value=self.password), contextlib.redirect_stdout(stdout):
            result = prepare_public_key.main(['--public', str(self.public), '--private', str(self.private)])
        output = stdout.getvalue()
        self.assertEqual(result, 0)
        self.assertIn(self.public.read_bytes().hex(), output)
        self.assertNotIn(self.password, output)
        self.assertNotIn('PRIVATE KEY-----', output)


if __name__ == '__main__':
    unittest.main()
