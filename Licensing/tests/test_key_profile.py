import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from components import key_profile


class KeyProfileTests(unittest.TestCase):
    def test_fixed_test_and_production_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = key_profile.read_profile(folder)
            self.assertEqual(paths['TEST_PUBLIC_KEY'], Path(folder) / 'Licensing/keys/test/test-public.bin')
            self.assertEqual(paths['PRODUCTION_PRIVATE_KEY'], Path(folder) / 'Licensing/keys/production/production-private.pem')


if __name__ == '__main__':
    unittest.main()
