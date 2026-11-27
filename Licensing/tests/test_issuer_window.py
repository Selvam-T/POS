import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import QApplication

import issuer_window as gui
import issuer
from modules.licensing.machine_id import MachineIdResult, Status

MACHINE = 'SPOS1-UUID-' + 'A' * 64


class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.private, self.public = self.root / 'key.pem', self.root / 'key.bin'
        issuer.provision(self.private, self.public, 'test-passphrase-only')
        self.window = gui.IssuerWindow()
        self.addCleanup(self.window.close)

    def test_trial_issue_includes_selected_utc_date_and_automatic_key_id(self):
        self.window.customer.setText('Test Shop')
        self.window.machine.setText(MACHINE)
        self.window.registry.setText(str(self.root / 'registry.db'))
        self.window.private.setText(str(self.private))
        self.window.kind.setCurrentText('TRIAL')
        self.window.expiry.setDate(QDate(2099, 12, 30))
        with patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(issuer, 'CUSTOMER_KEYS', self.root), \
             patch.object(gui.QMessageBox, 'information') as info, \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_not_called()
            info.assert_called_once()
        license_file = next(self.root.glob('*.lic'))
        data = json.loads(license_file.read_text(encoding='utf-8'))
        self.assertEqual(data['expires_at'], '2099-12-31T00:00:00Z')
        self.assertEqual(data['key_id'], issuer.key_id_for_private_key(self.private, 'test-passphrase-only'))

    def test_missing_inputs_do_not_issue(self):
        with patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_called_once()
        self.assertFalse(list(self.root.glob('*.lic')))

    def test_navigation_starts_on_key_generation_and_tracks_page(self):
        self.assertEqual(self.window.pages.currentIndex(), 0)
        self.assertTrue(self.window.key_button.isChecked())
        self.window.issue_button.click()
        self.assertEqual(self.window.pages.currentIndex(), 1)
        self.assertTrue(self.window.issue_button.isChecked())
        self.window.pages.setCurrentIndex(0)
        self.assertTrue(self.window.key_button.isChecked())
        self.window.verify_button.click()
        self.assertEqual(self.window.pages.currentIndex(), 2)
        self.assertTrue(self.window.verify_button.isChecked())

    def test_check_license_uses_selected_public_key_and_local_machine(self):
        key_id = issuer.key_id_for_private_key(self.private, 'test-passphrase-only')
        registry = self.root / 'registry.db'
        license_id = issuer.issue(registry, self.private, 'test-passphrase-only',
                                  customer='Test', machine_id=MACHINE, license_type='PERPETUAL',
                                  expires_at=None, key_id=key_id)
        license_file = self.root / 'test.lic'
        issuer.export_license(registry, license_id, license_file)
        self.window.verify_license_path.setText(str(license_file))
        self.window.verify_public_path.setText(str(self.public))
        actual_validate = issuer.validate_license_file
        def simulate_machine(path, keys):
            return actual_validate(path, keys, machine_id_factory=lambda **_: MachineIdResult(Status.OK, MACHINE))
        with patch.object(issuer, 'validate_license_file', side_effect=simulate_machine):
            self.window.check_license()
            self.assertTrue(self.window.verify_result.text().startswith('VALID:'))
            self.window.verify_key_id.setText('incorrect-key')
            self.assertEqual(self.window.verify_result.text(), '')
            self.window.check_license()
            self.assertTrue(self.window.verify_result.text().startswith('UNKNOWN_KEY:'))

    def test_generate_key_pair_in_licensing_folder(self):
        directory = self.root / 'Licensing'
        directory.mkdir()
        self.window.key_name.setText('test2')
        with patch.object(issuer, 'ROOT', self.root), \
             patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(gui.QMessageBox, 'information') as info, \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.generate_key()
            warning.assert_not_called()
            info.assert_called_once()
        self.assertTrue((directory / 'test2-private.pem').is_file())
        self.assertTrue((directory / 'test2-public.bin').is_file())
        self.assertEqual(self.window.private.text(), str(directory / 'test2-private.pem'))


if __name__ == '__main__':
    unittest.main()
