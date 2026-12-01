import unittest
from unittest.mock import Mock

from modules.licensing.trusted_keys import TrustedKeyConfigurationError
from modules.licensing.validator import ValidationResult, ValidationStatus
from modules.runtime.startup_controller import StartupController, StartupStatus, show_activation


class StartupControllerTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.keys = {'test': b'public'}
        self.user = {'user_id': 5, 'username': 'staff', 'is_admin': False}
        self.window = object()

    def controller(self, status=ValidationStatus.VALID, login=None, create=None, key_provider=None, activation=None):
        def validate(path, keys):
            self.events.append('license')
            self.assertEqual(path, 'license.lic')
            self.assertIs(keys, self.keys)
            return ValidationResult(status)
        def do_login():
            self.events.append('login')
            return self.user
        def create_window(user):
            self.events.append('window')
            self.assertIs(user, self.user)
            return self.window
        return StartupController(login or do_login, create or create_window,
                                 license_path='license.lic', key_provider=key_provider or (lambda: self.keys),
                                 validator=validate, activation=activation or (lambda *_: False))

    def test_valid_license_then_login_then_window(self):
        result = self.controller().run()
        self.assertEqual(result.status, StartupStatus.READY)
        self.assertIs(result.window, self.window)
        self.assertEqual(self.events, ['license', 'login', 'window'])

    def test_invalid_license_never_opens_login_or_window(self):
        for status in (ValidationStatus.MISSING, ValidationStatus.EXPIRED,
                       ValidationStatus.INVALID_SIGNATURE, ValidationStatus.MACHINE_MISMATCH):
            with self.subTest(status=status):
                self.events.clear()
                result = self.controller(status).run()
                self.assertEqual(result.status, StartupStatus.ACTIVATION_CANCELLED)
                self.assertEqual(result.license_status, status)
                self.assertEqual(self.events, ['license'])

    def test_activation_revalidates_before_login_and_window(self):
        def activate(keys, path, status):
            self.events.append('activation')
            self.assertIs(keys, self.keys)
            self.assertEqual(path, 'license.lic')
            self.assertEqual(status, ValidationStatus.MISSING)
            return True
        controller = self.controller(activation=activate)
        results = iter((ValidationStatus.MISSING, ValidationStatus.VALID))
        def validate(path, keys):
            self.events.append('license')
            return ValidationResult(next(results))
        controller.validator = validate
        self.assertEqual(controller.run().status, StartupStatus.READY)
        self.assertEqual(self.events, ['license', 'activation', 'license', 'login', 'window'])

    def test_activation_cannot_bypass_failed_revalidation(self):
        login, create = Mock(), Mock()
        controller = self.controller(login=login, create=create, activation=lambda *_: True)
        controller.validator = Mock(side_effect=[ValidationResult(ValidationStatus.MISSING),
                                                  ValidationResult(ValidationStatus.INVALID_SIGNATURE)])
        result = controller.run()
        self.assertEqual(result.status, StartupStatus.LICENSE_REJECTED)
        self.assertEqual(result.license_status, ValidationStatus.INVALID_SIGNATURE)
        self.assertEqual(controller.validator.call_count, 2)
        login.assert_not_called()
        create.assert_not_called()

    def test_activation_exception_stops_startup(self):
        def fail(*_):
            raise RuntimeError('dialog failure')
        self.assertEqual(self.controller(ValidationStatus.EXPIRED, activation=fail).run().status,
                         StartupStatus.ACTIVATION_ERROR)

    def test_show_activation_uses_configured_license_status_and_key_mapping(self):
        from unittest.mock import patch
        from PyQt5.QtWidgets import QDialog
        dialog = Mock()
        dialog.exec_.return_value = QDialog.Accepted
        with patch('modules.licensing.activation_dialog.ActivationDialog', return_value=dialog) as factory:
            self.assertTrue(show_activation(self.keys, 'license.lic', ValidationStatus.EXPIRED))
        factory.assert_called_once_with(self.keys, license_path='license.lic', initial_status=ValidationStatus.EXPIRED)

    def test_cancelled_login_never_creates_window(self):
        create = Mock()
        result = self.controller(login=lambda: None, create=create).run()
        self.assertEqual(result.status, StartupStatus.LOGIN_CANCELLED)
        create.assert_not_called()

    def test_malformed_login_result_cannot_open_window(self):
        for user in (False, {}, {'username': 'staff'}, {'user_id': True, 'username': 'staff', 'is_admin': False}):
            with self.subTest(user=user):
                create = Mock()
                result = self.controller(login=lambda: user, create=create).run()
                self.assertEqual(result.status, StartupStatus.LOGIN_ERROR)
                create.assert_not_called()

    def test_unconfigured_keys_stop_before_validation(self):
        def no_keys():
            raise TrustedKeyConfigurationError('missing')
        result = self.controller(key_provider=no_keys).run()
        self.assertEqual(result.status, StartupStatus.KEY_CONFIGURATION_ERROR)
        self.assertEqual(self.events, [])

    def test_unexpected_errors_stop_progress(self):
        def fail(*args):
            raise RuntimeError('failure')
        create = Mock()
        result = self.controller(login=fail, create=create).run()
        self.assertEqual(result.status, StartupStatus.LOGIN_ERROR)
        create.assert_not_called()
        result = self.controller(create=fail).run()
        self.assertEqual(result.status, StartupStatus.WINDOW_ERROR)
        controller = self.controller()
        controller.validator = fail
        self.assertEqual(controller.run().status, StartupStatus.LICENSE_CHECK_ERROR)

    def test_empty_key_mapping_and_missing_window_fail_closed(self):
        controller = self.controller()
        controller.key_provider = lambda: {}
        self.assertEqual(controller.run().status, StartupStatus.KEY_CONFIGURATION_ERROR)
        self.assertEqual(self.controller(create=lambda _: None).run().status, StartupStatus.WINDOW_ERROR)


if __name__ == '__main__':
    unittest.main()
