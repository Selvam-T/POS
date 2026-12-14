import base64
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtWidgets import QApplication, QDialog
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import config
from modules.licensing.activation_dialog import ActivationDialog
from modules.licensing.machine_id import MachineIdResult, Status as MachineStatus
from modules.licensing.storage import ImportStatus, import_license
from modules.licensing.validator import (MAX_LICENSE_BYTES, ValidationStatus, canonical_payload,
                                          validate_license_bytes, validate_license_file)
from modules.runtime.startup_controller import StartupController, StartupStatus

MACHINE = 'SPOS1-UUID-' + 'A' * 64
NOW = datetime(2026, 11, 28, tzinfo=timezone.utc)


class ActivationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'any-customer-name.lic'
        self.destination = self.root / 'license' / 'license.lic'
        self.key = Ed25519PrivateKey.generate()
        self.keys = {'test': self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)}
        self.payload = {'schema_version': 1, 'license_id': 'id', 'customer_name': 'Test',
                        'machine_id': MACHINE, 'license_type': 'TRIAL',
                        'issued_at': '2026-11-01T00:00:00Z', 'expires_at': '2026-12-01T00:00:00Z',
                        'key_id': 'test'}
        self.machine = lambda **_: MachineIdResult(MachineStatus.OK, MACHINE)

    def sign(self):
        signature = self.key.sign(canonical_payload(self.payload))
        return json.dumps({**self.payload, 'signature': base64.b64encode(signature).decode()}).encode()

    def validator(self, data, keys):
        return validate_license_bytes(data, keys, now=NOW, machine_id_factory=self.machine)

    def importer(self, source, destination, keys):
        return import_license(source, destination, keys, validator=self.validator)

    def dialog(self, machine=None):
        dialog = ActivationDialog(self.keys, license_path=self.destination,
                                  machine_id_factory=machine or self.machine, importer=self.importer)
        self.addCleanup(dialog.close)
        return dialog

    def test_valid_import_writes_exact_bytes(self):
        data = self.sign()
        self.source.write_bytes(data)
        result = self.importer(self.source, self.destination, self.keys)
        self.assertEqual(result.status, ImportStatus.IMPORTED)
        self.assertEqual(self.destination.read_bytes(), data)

    def test_development_and_packaged_license_paths(self):
        development = self.root / 'Development'
        dev = config._resolve_path_layout(module_file=str(development / 'src' / 'config.py'), frozen=False)
        self.assertEqual(dev['license_dir'], str(development / 'license'))
        installed = self.root / 'SelvamPOS'
        prod = config._resolve_path_layout(module_file=str(installed / 'app' / '_internal' / 'config.py'),
                                           executable=str(installed / 'app' / 'SelvamPOS.exe'), frozen=True)
        self.assertEqual(prod['license_dir'], str(installed / 'license'))

    def test_invalid_imports_preserve_original(self):
        self.destination.parent.mkdir()
        original = self.sign()
        self.destination.write_bytes(original)
        for data in (b'bad json', b'x' * (MAX_LICENSE_BYTES + 1)):
            with self.subTest(data=data[:12]):
                self.source.write_bytes(data)
                self.assertEqual(self.importer(self.source, self.destination, self.keys).status, ImportStatus.INVALID)
                self.assertEqual(self.destination.read_bytes(), original)
        self.payload['machine_id'] = 'SPOS1-UUID-' + 'B' * 64
        self.source.write_bytes(self.sign())
        result = self.importer(self.source, self.destination, self.keys)
        self.assertEqual(result.validation_status, ValidationStatus.MACHINE_MISMATCH)
        self.assertEqual(self.destination.read_bytes(), original)

    def test_valid_import_replaces_existing_license(self):
        self.destination.parent.mkdir()
        original = self.sign()
        self.destination.write_bytes(original)
        self.payload.update(license_id='new-id', license_type='PERPETUAL', expires_at=None)
        replacement = self.sign()
        self.source.write_bytes(replacement)
        self.assertEqual(self.importer(self.source, self.destination, self.keys).status, ImportStatus.IMPORTED)
        self.assertEqual(self.destination.read_bytes(), replacement)

    def test_save_failure_preserves_original_and_removes_temporary_file(self):
        self.source.write_bytes(self.sign())
        self.destination.parent.mkdir()
        self.destination.write_bytes(b'existing')
        with patch('modules.licensing.storage.os.replace', side_effect=PermissionError('read only')):
            result = self.importer(self.source, self.destination, self.keys)
        self.assertEqual(result.status, ImportStatus.SAVE_ERROR)
        self.assertEqual(self.destination.read_bytes(), b'existing')
        self.assertEqual(list(self.destination.parent.glob('.license-*.tmp')), [])

    def test_missing_source_reports_read_error(self):
        self.assertEqual(self.importer(self.source, self.destination, self.keys).status, ImportStatus.READ_ERROR)
        self.assertFalse(self.destination.exists())

    def test_dialog_file_picker_accepts_valid_license_without_success_message(self):
        self.source.write_bytes(self.sign())
        dialog = self.dialog()
        with patch('modules.licensing.activation_dialog.QFileDialog.getOpenFileName',
                   return_value=(str(self.source), '')):
            dialog.choose_license()
        self.assertEqual(dialog.result(), QDialog.Accepted)
        self.assertEqual(dialog.error_label.text(), '')
        self.assertEqual(self.destination.read_bytes(), self.source.read_bytes())

    def test_demo_import_when_machine_identifier_unavailable(self):
        self.payload.update(license_type='DEMO', machine_id=None)
        self.source.write_bytes(self.sign())
        unavailable = lambda **_: MachineIdResult(MachineStatus.IDENTIFIER_UNAVAILABLE)
        def no_machine(data, keys):
            return validate_license_bytes(data, keys, now=NOW, machine_id_factory=unavailable)
        dialog = ActivationDialog(self.keys, license_path=self.destination,
                                  machine_id_factory=unavailable,
                                  importer=lambda src, dst, keys: import_license(src, dst, keys, validator=no_machine))
        self.addCleanup(dialog.close)
        self.assertFalse(dialog.copy_button.isEnabled())
        dialog.import_selected(self.source)
        self.assertEqual(dialog.result(), QDialog.Accepted)
        self.assertEqual(self.destination.read_bytes(), self.source.read_bytes())

    def test_dialog_invalid_license_does_not_accept(self):
        self.source.write_bytes(b'bad')
        dialog = self.dialog()
        accepted = []
        dialog.accepted.connect(lambda: accepted.append(True))
        dialog.import_selected(self.source)
        self.assertFalse(accepted)
        self.assertEqual(dialog.result(), QDialog.Rejected)
        self.assertIn('not a valid license', dialog.error_label.text())
        self.assertFalse(self.destination.exists())

    def test_expired_and_failed_save_show_errors(self):
        self.payload['expires_at'] = '2026-11-02T00:00:00Z'
        self.source.write_bytes(self.sign())
        dialog = self.dialog()
        dialog.import_selected(self.source)
        self.assertIn('expired', dialog.error_label.text())
        self.assertEqual(dialog.result(), QDialog.Rejected)
        self.payload['expires_at'] = '2026-12-01T00:00:00Z'
        self.source.write_bytes(self.sign())
        with patch('modules.licensing.storage.os.replace', side_effect=PermissionError('read only')):
            dialog.import_selected(self.source)
        self.assertIn('could not be saved', dialog.error_label.text())
        self.assertEqual(dialog.result(), QDialog.Rejected)

    def test_copy_request_and_unavailable_machine(self):
        dialog = self.dialog()
        dialog.copy_request()
        self.assertEqual(MACHINE, QApplication.clipboard().text())
        unavailable = self.dialog(lambda: MachineIdResult(MachineStatus.IDENTIFIER_UNAVAILABLE))
        self.assertFalse(unavailable.copy_button.isEnabled())
        self.assertIn('unavailable', unavailable.error_label.text())

    def test_initial_expiry_uses_configured_message(self):
        dialog = ActivationDialog(self.keys, license_path=self.destination,
                                  machine_id_factory=self.machine, importer=self.importer,
                                  initial_status=ValidationStatus.EXPIRED)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.error_label.text(), config.LICENSE_EXPIRED_MESSAGE)

    def test_controller_and_dialog_import_before_login(self):
        self.source.write_bytes(self.sign())
        events = []
        def activate(keys, path, status):
            events.append('activation')
            dialog = ActivationDialog(keys, license_path=path, initial_status=status,
                                      machine_id_factory=self.machine, importer=self.importer)
            dialog.import_selected(self.source)
            return dialog.result() == QDialog.Accepted
        def validate(path, keys):
            events.append('validate')
            return validate_license_file(path, keys, now=NOW, machine_id_factory=self.machine)
        def login():
            events.append('login')
            return {'user_id': 1, 'username': 'admin', 'is_admin': True}
        def create(_):
            events.append('window')
            return object()
        controller = StartupController(login, create, license_path=self.destination,
                                       key_provider=lambda: self.keys, validator=validate, activation=activate)
        self.assertEqual(controller.run().status, StartupStatus.READY)
        self.assertEqual(events, ['validate', 'activation', 'validate', 'login', 'window'])

    def test_signed_license_startup_paths(self):
        from unittest.mock import Mock

        def validate(path, keys):
            return validate_license_file(path, keys, now=NOW, machine_id_factory=self.machine)

        valid = self.sign()
        altered = json.loads(valid)
        altered['customer_name'] = 'Changed after signing'
        self.payload['machine_id'] = 'SPOS1-UUID-' + 'B' * 64
        wrong_machine = self.sign()
        self.payload.update(machine_id=MACHINE, expires_at='2026-11-02T00:00:00Z')
        expired = self.sign()
        self.payload.update(license_type='PERPETUAL', expires_at=None)
        perpetual = self.sign()

        for data, expected in ((valid, ValidationStatus.VALID),
                               (perpetual, ValidationStatus.VALID),
                               (json.dumps(altered).encode(), ValidationStatus.INVALID_SIGNATURE),
                               (wrong_machine, ValidationStatus.MACHINE_MISMATCH),
                               (expired, ValidationStatus.EXPIRED),
                               (b'not a license', ValidationStatus.MALFORMED)):
            with self.subTest(expected=expected, data=data[:40]):
                self.destination.parent.mkdir(exist_ok=True)
                self.destination.write_bytes(data)
                login = Mock(return_value={'user_id': 1, 'username': 'staff', 'is_admin': False})
                create = Mock(return_value=object())
                activation = Mock(return_value=False)
                result = StartupController(login, create, license_path=self.destination,
                                           key_provider=lambda: self.keys, validator=validate,
                                           activation=activation).run()
                if expected == ValidationStatus.VALID:
                    self.assertEqual(result.status, StartupStatus.READY)
                    activation.assert_not_called()
                    login.assert_called_once()
                    create.assert_called_once_with(login.return_value)
                else:
                    self.assertEqual(result.status, StartupStatus.ACTIVATION_CANCELLED)
                    self.assertEqual(result.license_status, expected)
                    activation.assert_called_once_with(self.keys, self.destination, expected)
                    login.assert_not_called()
                    create.assert_not_called()

    def test_invalid_activation_preserves_license_and_blocks_login(self):
        from unittest.mock import Mock

        self.payload['expires_at'] = '2026-11-02T00:00:00Z'
        existing = self.sign()
        self.destination.parent.mkdir()
        self.destination.write_bytes(existing)
        self.source.write_bytes(b'invalid license')
        login, create = Mock(), Mock()

        def activate(keys, path, status):
            self.assertEqual(status, ValidationStatus.EXPIRED)
            dialog = ActivationDialog(keys, license_path=path, initial_status=status,
                                      machine_id_factory=self.machine, importer=self.importer)
            self.addCleanup(dialog.close)
            dialog.import_selected(self.source)
            self.assertIn('not a valid license', dialog.error_label.text())
            return dialog.result() == QDialog.Accepted

        controller = StartupController(
            login, create, license_path=self.destination, key_provider=lambda: self.keys,
            validator=lambda path, keys: validate_license_file(path, keys, now=NOW,
                                                               machine_id_factory=self.machine),
            activation=activate)
        self.assertEqual(controller.run().status, StartupStatus.ACTIVATION_CANCELLED)
        self.assertEqual(self.destination.read_bytes(), existing)
        login.assert_not_called()
        create.assert_not_called()


if __name__ == '__main__':
    unittest.main()
