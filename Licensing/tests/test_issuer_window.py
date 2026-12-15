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
from modules.licensing.activation_dialog import ActivationDialog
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

    def test_activation_copy_can_be_pasted_and_issued(self):
        dialog = ActivationDialog({}, license_path=self.root / 'installed.lic',
                                  machine_id_factory=lambda: MachineIdResult(Status.OK, MACHINE))
        self.addCleanup(dialog.close)
        dialog.copy_request()
        self.window.machine.paste()
        self.assertEqual(self.window.machine.text(), MACHINE)
        self.window.customer.setText('Example Customer')
        self.window.registry.setText(str(self.root / 'registry.db'))
        self.window.private.setText(str(self.private))
        with patch.object(issuer, 'ISSUED_LICENSES', self.root), \
             patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(gui.QMessageBox, 'information') as information, \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.issue_license()
            warning.assert_not_called()
            information.assert_called_once()
        license_file = next(self.root.glob('*.lic'))
        self.assertEqual(json.loads(license_file.read_text(encoding='utf-8'))['machine_id'], MACHINE)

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
             patch.object(gui.QMessageBox, 'question', return_value=gui.QMessageBox.No) as question, \
             patch.object(gui.QMessageBox, 'information') as information:
            self.window.prepare_trusted_key()
            self.assertTrue(self.window.apply_key_action.isEnabled())
            self.assertEqual(self.window.prepare_result.property('statusState'), 'valid')
            self.assertIn('old', self.window.prepare_result.text())
            self.window.apply_trusted_key()
            self.assertIn('old-key', trusted.read_text(encoding='utf-8'))
            self.assertIn('Apply the Development key?', question.call_args.args[2])
            self.assertIn('_PUBLIC_KEYS_HEX in trusted_keys.py', question.call_args.args[2])
            self.assertEqual(self.window.prepare_result.property('statusState'), 'info')
            self.assertIn('Current trusted key IDs: old', self.window.prepare_result.text())
            question.return_value = gui.QMessageBox.Yes
            self.window.apply_trusted_key()
            _, _, keys = gui.prepare_public_key.read_trusted_keys(trusted)
            self.assertEqual(keys, {issuer.key_id_for_public_key(self.public.read_bytes()): self.public.read_bytes().hex()})
            self.assertFalse(self.window.apply_key_action.isEnabled())
            self.assertEqual(self.window.prepare_result.property('statusState'), 'valid')
            self.assertIn('Development key applied', self.window.prepare_result.text())
            self.assertIn('Apply the Production key', self.window.prepare_result.text())
            information.assert_not_called()

    def test_prepare_key_failure_displays_error_status(self):
        self.window.prepare_public.setText(str(self.public))
        self.window.prepare_private.setText(str(self.private))
        with patch.object(self.window, '_password', return_value='wrong-password'), \
             patch.object(gui.QMessageBox, 'warning'):
            self.window.prepare_trusted_key()
        self.assertEqual(self.window.prepare_result.property('statusState'), 'error')
        self.assertFalse(self.window.apply_key_action.isEnabled())

    def test_selected_profile_automatically_populates_key_paths(self):
        profile = {'PRODUCTION_PUBLIC_KEY': self.public, 'PRODUCTION_PRIVATE_KEY': self.private,
                   'DEVELOPMENT_PUBLIC_KEY': self.root / 'development.bin', 'DEVELOPMENT_PRIVATE_KEY': self.root / 'development.pem'}
        with patch.object(gui.key_profile, 'read_profile', return_value=profile):
            self.window.profile_selection.setCurrentText('Production')
            self.assertEqual(self.window.prepare_public.text(), str(self.public))
            self.assertEqual(self.window.prepare_private.text(), str(self.private))
            self.window.apply_key_action.setEnabled(True)
            self.window.profile_selection.setCurrentText('Development')
            self.assertEqual(self.window.prepare_public.text(), str(profile['DEVELOPMENT_PUBLIC_KEY']))
        self.assertFalse(self.window.apply_key_action.isEnabled())

    def test_check_license_verifies_signature_and_dates_without_local_machine(self):
        registry = self.root / 'registry.db'
        license_id = issuer.issue(registry, self.private, 'test-passphrase-only',
                                  customer='Test', machine_id=MACHINE, license_type='PERPETUAL',
                                  expires_at=None)
        license_file = self.root / 'test.lic'
        issuer.export_license(registry, license_id, license_file)
        self.window.verify_license_path.setText(str(license_file))
        self.window.verify_public_path.setText(str(self.public))
        self.window.check_license()
        self.assertIn('>VALID</span><br>', self.window.verify_result.text())
        self.assertIn(MACHINE, self.window.verify_result.text())
        self.assertIn('Machine matching was not checked', self.window.verify_result.text())
        self.assertFalse(hasattr(self.window, 'verify_key_id'))
        document = json.loads(license_file.read_bytes())
        document['machine_id'] = 'SPOS1-UUID-' + 'B' * 64
        license_file.write_text(json.dumps(document), encoding='utf-8')
        self.window.check_license()
        self.assertIn('>INVALID_SIGNATURE</span><br>', self.window.verify_result.text())

    def test_clear_buttons_restore_tab_defaults(self):
        self.window.customer.setText('Customer')
        self.window.machine.setText(MACHINE)
        self.window.kind.setCurrentText('TRIAL')
        self.window.registry.setText('custom.db')
        self.window.private.setText('custom.pem')
        self.window.clear_issue()
        self.assertEqual(self.window.customer.text(), '')
        self.assertEqual(self.window.machine.text(), '')
        self.assertEqual(self.window.kind.currentText(), 'PERPETUAL')
        self.assertEqual(self.window.expiry.date(), gui._utc_today().addDays(30))
        self.assertEqual(self.window.registry.text(), str(issuer.ROOT / 'Licensing' / 'registry.db'))
        self.assertEqual(self.window.private.text(), '')
        self.window.verify_license_path.setText('license.lic')
        self.window.verify_public_path.setText('public.bin')
        self.window._set_verify_result('Previous result')
        self.window.clear_verify()
        self.assertEqual(self.window.verify_license_path.text(), '')
        self.assertEqual(self.window.verify_public_path.text(), '')
        self.assertEqual(self.window.verify_result.text(), '')
        self.assertTrue(self.window.verify_result.isHidden())

    def test_generate_key_pair_in_licensing_folder(self):
        directory = self.root / 'Licensing' / 'keys' / 'development'
        self.window.key_name.setCurrentText('Development')
        with patch.object(issuer, 'ROOT', self.root), \
             patch.object(self.window, '_password', return_value='test-passphrase-only'), \
             patch.object(gui.QMessageBox, 'information') as info, \
             patch.object(gui.QMessageBox, 'warning') as warning:
            self.window.generate_key()
            warning.assert_not_called()
            info.assert_called_once()
        self.assertTrue((directory / 'development-private.pem').is_file())
        self.assertTrue((directory / 'development-public.bin').is_file())
        self.assertEqual(self.window.private.text(), str(directory / 'development-private.pem'))

    def test_generation_status_prevents_replacing_existing_or_partial_pair(self):
        directory = self.root / 'Licensing' / 'keys' / 'production'
        directory.mkdir(parents=True)
        private = directory / 'production-private.pem'
        public = directory / 'production-public.bin'
        with patch.object(issuer, 'ROOT', self.root):
            self.window.key_name.setCurrentText('Production')
            self.window._refresh_key_status()
            self.assertTrue(self.window.generate_key_action.isEnabled())
            private.write_bytes(b'existing private key')
            self.window._refresh_key_status()
            self.assertFalse(self.window.generate_key_action.isEnabled())
            self.assertIn('Public key: missing', self.window.key_status.text())
            public.write_bytes(self.public.read_bytes())
            self.window._refresh_key_status()
            self.assertFalse(self.window.generate_key_action.isEnabled())
            self.assertIn(issuer.key_id_for_public_key(public.read_bytes()), self.window.key_status.text())
            self.assertEqual(private.read_bytes(), b'existing private key')


if __name__ == '__main__':
    unittest.main()
