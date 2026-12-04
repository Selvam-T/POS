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
from PyQt5.QtWidgets import QApplication, QPushButton

from components import issuer_window as gui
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
             patch.object(issuer, 'ISSUED_LICENSES', self.root), \
             patch.object(gui.QMessageBox, 'information') as info, \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_not_called()
            info.assert_called_once()
        license_file = next(self.root.glob('*.lic'))
        data = json.loads(license_file.read_text(encoding='utf-8'))
        self.assertEqual(data['expires_at'], '2099-12-31T00:00:00Z')
        self.assertEqual(data['key_id'], issuer.key_id_for_private_key(self.private, 'test-passphrase-only'))

    def test_demo_issue_needs_date_but_no_machine_id(self):
        self.window.customer.setText('Demo')
        self.window.registry.setText(str(self.root / 'registry.db'))
        self.window.private.setText(str(self.private))
        self.window.kind.setCurrentText('DEMO')
        self.assertFalse(self.window.machine.isEnabled())
        self.assertFalse(self.window.expiry.isHidden())
        self.window.expiry.setDate(QDate(2099, 12, 30))
        with patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(issuer, 'ISSUED_LICENSES', self.root), \
             patch.object(gui.QMessageBox, 'information'), \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_not_called()
        data = json.loads(next(self.root.glob('*.lic')).read_text(encoding='utf-8'))
        self.assertEqual(data['license_type'], 'DEMO')
        self.assertIsNone(data['machine_id'])
        self.assertEqual(data['expires_at'], '2099-12-31T00:00:00Z')
        self.window.kind.setCurrentText('TRIAL')
        self.assertTrue(self.window.machine.isEnabled())

    def test_missing_inputs_do_not_issue(self):
        with patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_called_once_with(self.window, 'Missing information',
                                            'Customer name is missing.\nMachine ID is missing.\nPrivate key is missing.')
        self.assertFalse(list(self.root.glob('*.lic')))

    def test_only_missing_machine_is_named(self):
        self.window.customer.setText('Test')
        self.window.private.setText(str(self.private))
        with patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
        warning.assert_called_once_with(self.window, 'Missing information', 'Machine ID is missing.')

    def test_each_page_close_button_closes_window(self):
        for index in range(self.window.pages.count()):
            with self.subTest(page=index):
                self.window.pages.setCurrentIndex(index)
                self.window.show()
                button = self.window.pages.widget(index).findChild(QPushButton, 'closeButton')
                self.assertIsNotNone(button)
                button.click()
                self.assertFalse(self.window.isVisible())

    def test_trial_picker_blocks_dates_before_today_utc(self):
        with patch.object(gui, '_utc_today', return_value=QDate(2026, 11, 28)):
            self.window.kind.setCurrentText('TRIAL')
            self.window.expiry.setDate(QDate(2026, 11, 27))
            self.assertEqual(self.window.expiry.date(), QDate(2026, 11, 28))

    def test_trial_is_rechecked_if_utc_day_changes(self):
        self.window.customer.setText('Test')
        self.window.machine.setText(MACHINE)
        self.window.registry.setText(str(self.root / 'registry.db'))
        self.window.private.setText(str(self.private))
        self.window.kind.setCurrentText('TRIAL')
        self.window.expiry.setDate(QDate(2099, 12, 30))
        with patch.object(gui, '_utc_today', return_value=QDate(2099, 12, 31)), \
             patch.object(gui.QMessageBox, 'warning') as warning, \
             patch.object(self.window, '_password') as password:
            self.window.issue_license()
            warning.assert_called_once()
            password.assert_not_called()
        self.assertFalse(list(self.root.glob('*.lic')))

    def test_unicode_customer_name_is_accepted(self):
        self.window.customer.setText('தமிழ் கடை')
        self.window.machine.setText(MACHINE)
        self.window.registry.setText(str(self.root / 'registry.db'))
        self.window.private.setText(str(self.private))
        with patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(issuer, 'ISSUED_LICENSES', self.root), \
             patch.object(gui.QMessageBox, 'information'), \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_not_called()
        self.assertEqual(json.loads(next(self.root.glob('*.lic')).read_text(encoding='utf-8'))['customer_name'], 'தமிழ் கடை')

    def test_navigation_starts_on_key_generation_and_tracks_page(self):
        self.assertEqual(self.window.pages.currentIndex(), 0)
        self.assertTrue(self.window.key_button.isChecked())
        self.window.issue_button.click()
        self.assertEqual(self.window.pages.currentIndex(), 2)
        self.assertTrue(self.window.issue_button.isChecked())
        self.window.pages.setCurrentIndex(0)
        self.assertTrue(self.window.key_button.isChecked())
        self.window.verify_button.click()
        self.assertEqual(self.window.pages.currentIndex(), 3)
        self.assertTrue(self.window.verify_button.isChecked())

    def test_prepare_and_apply_key_after_confirmation(self):
        trusted = self.root / 'trusted_keys.py'
        trusted.write_text("_PUBLIC_KEYS_HEX = {'old': 'old-key'}\n", encoding='utf-8')
        self.window.prepare_public.setText(str(self.public))
        self.window.prepare_private.setText(str(self.private))
        with patch.object(gui.prepare_public_key, 'TRUSTED_KEYS_PATH', trusted), \
             patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(gui.QMessageBox, 'question', return_value=gui.QMessageBox.No), \
             patch.object(gui.QMessageBox, 'information'):
            self.window.prepare_trusted_key()
            self.assertTrue(self.window.apply_key_action.isEnabled())
            self.assertIn('old', self.window.prepare_result.text())
            self.window.apply_trusted_key()
            self.assertIn('old-key', trusted.read_text(encoding='utf-8'))
            with patch.object(gui.QMessageBox, 'question', return_value=gui.QMessageBox.Yes):
                self.window.apply_trusted_key()
            _, _, keys = gui.prepare_public_key.read_trusted_keys(trusted)
            self.assertEqual(keys, {issuer.key_id_for_public_key(self.public.read_bytes()): self.public.read_bytes().hex()})
            self.assertFalse(self.window.apply_key_action.isEnabled())

    def test_selected_profile_automatically_populates_key_paths(self):
        profile = {'PRODUCTION_PUBLIC_KEY': self.public, 'PRODUCTION_PRIVATE_KEY': self.private,
                   'TEST_PUBLIC_KEY': self.root / 'test.bin', 'TEST_PRIVATE_KEY': self.root / 'test.pem'}
        with patch.object(gui.key_profile, 'read_profile', return_value=profile):
            self.window.profile_selection.setCurrentText('Production')
            self.assertEqual(self.window.prepare_public.text(), str(self.public))
            self.assertEqual(self.window.prepare_private.text(), str(self.private))
            self.assertIn('PRODUCTION', self.window.profile_label.text())
            self.window.apply_key_action.setEnabled(True)
            self.window.profile_selection.setCurrentText('Test')
            self.assertEqual(self.window.prepare_public.text(), str(profile['TEST_PUBLIC_KEY']))
        self.assertFalse(self.window.apply_key_action.isEnabled())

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

    def test_check_license_accepts_legacy_key_id(self):
        registry = self.root / 'registry.db'
        license_id = issuer.issue(registry, self.private, 'test-passphrase-only',
                                  customer='Test', machine_id=MACHINE, license_type='PERPETUAL',
                                  expires_at=None, key_id='test-key')
        license_file = self.root / 'legacy.lic'
        issuer.export_license(registry, license_id, license_file)
        self.window.verify_license_path.setText(str(license_file))
        self.window.verify_public_path.setText(str(self.public))
        self.window.verify_key_id.setText('test-key')
        actual_validate = issuer.validate_license_file
        with patch.object(issuer, 'validate_license_file',
                          side_effect=lambda path, keys: actual_validate(
                              path, keys, machine_id_factory=lambda **_: MachineIdResult(Status.OK, MACHINE))):
            self.window.check_license()
        self.assertTrue(self.window.verify_result.text().startswith('VALID:'))

    def test_generate_key_pair_in_licensing_folder(self):
        directory = self.root / 'Licensing' / 'keys' / 'test'
        self.window.key_name.setCurrentText('Test')
        with patch.object(issuer, 'ROOT', self.root), \
             patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(gui.QMessageBox, 'information') as info, \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.generate_key()
            warning.assert_not_called()
            info.assert_called_once()
        self.assertTrue((directory / 'test-private.pem').is_file())
        self.assertTrue((directory / 'test-public.bin').is_file())
        self.assertEqual(self.window.private.text(), str(directory / 'test-private.pem'))


if __name__ == '__main__':
    unittest.main()
