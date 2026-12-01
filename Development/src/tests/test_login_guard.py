import os
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtCore import QEvent, QTimer, Qt
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtWidgets import QApplication, QDialog, QLineEdit, QVBoxLayout

from modules.runtime.login_guard import login_with_scanner_guard
from modules.devices.barcode_manager import BarcodeManager


class LoginGuardTests(unittest.TestCase):
    def test_scanner_guard_is_installed_during_login_and_removed_before_return(self):
        events = []
        app, manager = Mock(), Mock()
        manager._start_scanner_modal_block.side_effect = lambda: events.append('block')
        app.installEventFilter.side_effect = lambda _: events.append('install')
        app.removeEventFilter.side_effect = lambda _: events.append('remove')
        manager.stop.side_effect = lambda: events.append('stop')
        manager.deleteLater.side_effect = lambda: events.append('delete')
        def login(parent, *, return_user):
            events.append('login')
            self.assertIsNone(parent)
            self.assertTrue(return_user)
            return {'user_id': 2}
        user = login_with_scanner_guard(app, manager_factory=lambda parent: manager, login=login)
        self.assertEqual(user, {'user_id': 2})
        self.assertEqual(events, ['block', 'install', 'login', 'remove', 'stop', 'delete'])

    def test_scanner_guard_is_removed_when_login_errors(self):
        app, manager = Mock(), Mock()
        login = Mock(side_effect=RuntimeError('login failed'))
        with self.assertRaises(RuntimeError):
            login_with_scanner_guard(app, manager_factory=lambda _: manager, login=login)
        app.removeEventFilter.assert_called_once_with(manager)
        manager.stop.assert_called_once()
        manager.deleteLater.assert_called_once()

    def test_login_guard_restores_scanner_text_and_suppresses_enter(self):
        app = QApplication.instance() or QApplication([])
        observed = {}
        active = {}
        def factory(parent):
            manager = BarcodeManager(parent)
            active['manager'] = manager
            return manager
        def login(_parent, *, return_user):
            dialog = QDialog()
            layout = QVBoxLayout(dialog)
            password = QLineEdit()
            layout.addWidget(password)
            password.setText('typed-password')
            def simulate_scan():
                manager = active['manager']
                password.setFocus()
                manager._snapshot_scan_start(password, time.time())
                manager._scannerCandidateUntil = time.time() + 1
                password.setText('typed-password123456789')
                manager._on_scanner_activity(time.time(), True)
                event = QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier)
                observed['enter_blocked'] = manager.eventFilter(password, event)
                manager.on_barcode_scanned('123456789')
                def finish():
                    observed['password'] = password.text()
                    dialog.reject()
                QTimer.singleShot(120, finish)
            QTimer.singleShot(0, simulate_scan)
            dialog.exec_()
            return None
        with patch('modules.devices.barcode_manager.BarcodeScanner.start'), \
             patch('modules.devices.barcode_manager.BarcodeScanner.stop'), \
             patch('modules.devices.barcode_manager.trace_scanner_event'):
            login_with_scanner_guard(app, manager_factory=factory, login=login)
        self.assertTrue(observed['enter_blocked'])
        self.assertEqual(observed['password'], 'typed-password')


if __name__ == '__main__':
    unittest.main()
