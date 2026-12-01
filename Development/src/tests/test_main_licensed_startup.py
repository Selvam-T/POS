import os
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import main
from modules.licensing.validator import ValidationResult, ValidationStatus
from modules.runtime import startup_controller


class MainLicensedStartupTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.events = []
        self.app = Mock()
        self.app.exec_.return_value = 0
        self.window = Mock()
        self.window.current_user_id = None
        self.user = {'user_id': 2, 'username': 'staff', 'is_admin': False}
        self.stack.enter_context(patch.object(main, 'QApplication', return_value=self.app))
        self.stack.enter_context(patch.object(main, 'load_qss'))
        self.stack.enter_context(patch.object(main, 'qInstallMessageHandler'))
        self.critical = self.stack.enter_context(patch.object(main.QMessageBox, 'critical'))
        self.database = self.stack.enter_context(patch('modules.db_operation.sqlite_runtime.get_db_path',
                                                       side_effect=lambda: self.events.append('database')))
        self.login = self.stack.enter_context(patch('modules.runtime.login_guard.login_with_scanner_guard',
                                                    side_effect=self.login_step))
        self.cache = self.stack.enter_context(patch('modules.db_operation.load_product_cache',
                                                    side_effect=lambda: self.events.append('cache')))
        self.create = self.stack.enter_context(patch.object(main, 'MainLoader', side_effect=self.create_step))
        self.stack.enter_context(patch('modules.db_operation.users_repo.get_must_change_password', return_value=False))
        self.real_controller = startup_controller.StartupController

    def login_step(self, app):
        self.events.append('login')
        self.assertIs(app, self.app)
        return self.user

    def create_step(self):
        self.events.append('window')
        return self.window

    def configure(self, statuses, activation=None):
        statuses = iter(statuses)
        def validate(path, keys):
            self.events.append('license')
            return ValidationResult(next(statuses))
        def controller(login, create):
            return self.real_controller(login, create, key_provider=lambda: {'test': b'public'},
                                        validator=validate, activation=activation or (lambda *_: False))
        self.stack.enter_context(patch.object(startup_controller, 'StartupController', side_effect=controller))

    def test_valid_license_and_login_precede_window(self):
        self.configure([ValidationStatus.VALID])
        self.assertEqual(main.main(), 0)
        self.assertEqual(self.events, ['license', 'database', 'login', 'cache', 'window'])
        self.window.showMaximized.assert_called_once()
        self.assertEqual(self.window.current_user_id, 2)
        self.assertEqual(self.window.current_username, 'staff')
        self.assertFalse(self.window.current_is_admin)

    def test_missing_license_cancel_never_opens_login_or_window(self):
        self.configure([ValidationStatus.MISSING])
        self.assertEqual(main.main(), 0)
        self.assertEqual(self.events, ['license'])
        self.database.assert_not_called()
        self.login.assert_not_called()
        self.create.assert_not_called()

    def test_activation_import_is_revalidated_before_login(self):
        def activate(*_):
            self.events.append('activation')
            return True
        self.configure([ValidationStatus.MISSING, ValidationStatus.VALID], activate)
        self.assertEqual(main.main(), 0)
        self.assertEqual(self.events, ['license', 'activation', 'license', 'database', 'login', 'cache', 'window'])

    def test_cancelled_login_never_opens_window(self):
        self.user = None
        self.configure([ValidationStatus.VALID])
        self.assertEqual(main.main(), 0)
        self.create.assert_not_called()
        self.cache.assert_not_called()

    def test_missing_trusted_key_stops_before_login(self):
        with patch('modules.licensing.trusted_keys._PUBLIC_KEYS_HEX', {}):
            self.assertEqual(main.main(), 1)
        self.login.assert_not_called()
        self.create.assert_not_called()
        self.critical.assert_called_once()


if __name__ == '__main__':
    unittest.main()
