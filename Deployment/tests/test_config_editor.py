import sys
import tempfile
import unittest
from pathlib import Path

from PyQt5.QtGui import QImage

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Deployment/scripts'))
import config_editor


class ConfigEditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'Development/src/config.py'
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes((ROOT / 'Development/src/config.py').read_bytes())
        self.original, _, self.values = config_editor.read_config(self.path)
        db = self.root / 'Development/db' / self.values['DATABASE_FILENAME']
        db.parent.mkdir(parents=True)
        db.touch()
        images = self.root / 'Development/src/assets/images'
        images.mkdir(parents=True)
        image = QImage(20, 10, QImage.Format_RGB32)
        image.fill(0)
        self.assertTrue(image.save(str(images / self.values['LOGIN_LOGO_FILENAME'])))
        self.assertTrue(image.save(str(images / self.values['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME'])))

    def test_valid_values_and_preservation_of_unrelated_content(self):
        config_editor.validate(self.values, self.root)
        changed = self.values.copy()
        changed['COMPANY_NAME'] = 'Example company'
        updated = config_editor.apply_config(self.path, self.original, changed)
        _, _, new_values = config_editor.read_config(self.path)
        self.assertEqual(new_values, changed)
        old = repr(self.values['COMPANY_NAME']).encode()
        # Verify only the chosen literal changes, including comments and formatting.
        self.assertEqual(updated, self.original.replace(old, repr(changed['COMPANY_NAME']).encode(), 1))

    def test_invalid_values_and_images(self):
        for key, value in [('APP_VERSION', '1.invalid'), ('PRINTER_PORT', 99999),
                           ('LOGIN_LOGO_FILENAME', '../outside.png'), ('COMPANY_NAME', '')]:
            with self.subTest(key=key):
                values = self.values.copy()
                values[key] = value
                with self.assertRaises(ValueError):
                    config_editor.validate(values, self.root)
        (self.root / 'Development/src/assets/images' / self.values['LOGIN_LOGO_FILENAME']).write_bytes(b'not an image')
        with self.assertRaises(ValueError):
            config_editor.validate(self.values, self.root)

    def test_production_rejects_invalid_customer_id(self):
        values = dict(self.values, PRODUCTION_MODE=True, CUSTOMER_ID='bad id')
        with self.assertRaisesRegex(ValueError, 'Customer ID'):
            config_editor.validate(values, self.root)

    def test_stale_file_is_not_overwritten(self):
        self.path.write_bytes(self.original + b'\n# external edit\n')
        with self.assertRaisesRegex(ValueError, 'changed since'):
            config_editor.apply_config(self.path, self.original, self.values)
        self.assertTrue(self.path.read_bytes().endswith(b'# external edit\n'))


if __name__ == '__main__':
    unittest.main()
