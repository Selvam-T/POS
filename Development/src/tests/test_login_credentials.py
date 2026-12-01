import os
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtWidgets import QApplication, QComboBox, QDialog, QLabel, QLineEdit

from modules.sales.login import launch_login_dialog


class LoginCredentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def run_login(self, password, authenticated):
        messages = []

        def interact(dialog):
            dialog.findChild(QComboBox, 'loginComboBox').setCurrentText('staff')
            dialog.findChild(QLineEdit, 'loginPassLineEdit').setText(password)
            dialog.accept()
            messages.append(dialog.findChild(QLabel, 'loginStatusLabel').text())
            return dialog.result()

        with patch.object(QDialog, 'exec_', interact), \
             patch('modules.db_operation.users_repo.authenticate_user', return_value=authenticated) as auth, \
             patch('modules.db_operation.users_repo.get_user_id_by_username', return_value=2):
            user = launch_login_dialog(return_user=True)
        return user, messages, auth

    def test_valid_credentials_return_authenticated_identity(self):
        user, _, auth = self.run_login('correct', {'user_id': 2, 'username': 'staff'})
        self.assertEqual(user, {'user_id': 2, 'username': 'staff', 'is_admin': False})
        auth.assert_called_once_with('staff', 'correct')

    def test_invalid_credentials_do_not_authenticate(self):
        user, messages, auth = self.run_login('incorrect', None)
        self.assertIsNone(user)
        self.assertIn('Invalid username or password', messages[0])
        auth.assert_called_once_with('staff', 'incorrect')


if __name__ == '__main__':
    unittest.main()
