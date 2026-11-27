"""Developer-only graphical interface for license key and license issuance."""

import re
import sqlite3
import sys
from pathlib import Path

from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDateEdit, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget, QSizePolicy
)

import issuer


class IssuerWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('SelvamPOS License Issuer')
        self.resize(900, 540)
        self.setStyleSheet('''
            QWidget { font-size: 16px; }
            QPushButton { padding: 9px 16px; min-height: 28px; }
            QLineEdit, QComboBox, QDateEdit { padding: 6px; min-height: 28px; }
            QPushButton#navigationButton { background-color: #e6e6e6; }
            QPushButton#navigationButton:checked { background-color: #b8e6bd; }
            QPushButton#issueAction {
                background-color: #d0e8ff;
                color: #0b3954;
                border: 1px solid #8ec5fc;
                border-radius: 4px;
                padding: 6px 14px;
            }
            QPushButton#issueAction:hover {
                background-color: #b8dcff;
            }
            QPushButton#issueAction:pressed {
                background-color: #9ecbff;
            }
        ''')
        layout = QVBoxLayout(self)
        heading = QLabel('SelvamPOS License Issuer')
        heading.setStyleSheet('font-size: 20px; font-weight: bold;')
        layout.addWidget(heading)
        navigation = QHBoxLayout()
        self.key_button = QPushButton('Generate key pair')
        self.issue_button = QPushButton('Issue license')
        self.verify_button = QPushButton('Check license')
        self.navigation_group = QButtonGroup(self)
        for button in (self.key_button, self.issue_button, self.verify_button):
            button.setObjectName('navigationButton')
            button.setCheckable(True)
            self.navigation_group.addButton(button)
            navigation.addWidget(button)
        layout.addLayout(navigation)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        self.pages.addWidget(self._key_page())
        self.pages.addWidget(self._issue_page())
        self.pages.addWidget(self._verify_page())
        self.key_button.clicked.connect(lambda: self.pages.setCurrentIndex(0))
        self.issue_button.clicked.connect(lambda: self.pages.setCurrentIndex(1))
        self.verify_button.clicked.connect(lambda: self.pages.setCurrentIndex(2))
        self.pages.currentChanged.connect(self._sync_navigation)
        self.pages.setCurrentIndex(0)
        self._sync_navigation(0)

    def _sync_navigation(self, index):
        (self.key_button, self.issue_button, self.verify_button)[index].setChecked(True)

    def _key_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        info = QLabel('Create an encrypted private key and public key in the Licensing folder. ')
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addSpacing(12)
        form = QFormLayout()
        self.key_name = QLineEdit()
        self.key_name.setPlaceholderText("e.g. test")
        self.key_name.setStyleSheet("""
            QLineEdit {
                color: #111827;
            }
            QLineEdit::placeholder {
                color: #9ca3af;
            }
        """)
        form.addRow('Key name:', self.key_name)
        layout.addLayout(form)
        layout.addSpacing(16)
        button = QPushButton('Generate key pair')
        button.setObjectName('issueAction')
        button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        button.clicked.connect(self.generate_key)
        layout.addWidget(button)
        layout.addStretch()
        return page

    def _issue_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.customer = QLineEdit()
        self.machine = QLineEdit()
        self.kind = QComboBox()
        self.kind.addItems(['PERPETUAL', 'TRIAL'])
        self.expiry = QDateEdit(QDate.currentDate().addDays(30))
        self.expiry.setCalendarPopup(True)
        self.expiry.setDisplayFormat('yyyy-MM-dd')
        self.expiry_label = QLabel('Valid through (UTC):')
        self.registry = QLineEdit(str(issuer.ROOT / 'Licensing' / 'registry.db'))
        self.private = QLineEdit()
        form.addRow('Customer name:', self.customer)
        form.addRow('Machine ID:', self.machine)
        form.addRow('License type:', self.kind)
        form.addRow(self.expiry_label, self.expiry)
        form.addRow('Registry (.db):', self._path_picker(self.registry, self.pick_registry))
        form.addRow('Private key (.pem):', self._path_picker(self.private, self.pick_private))
        layout.addLayout(form)
        note = QLabel('The key ID and issue time are generated automatically. '
                      'Licenses are saved in Licensing/Customer_keys.')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.issue_action = QPushButton('Issue license')
        self.issue_action.setObjectName('issueAction')
        self.issue_action.clicked.connect(self.issue_license)
        layout.addWidget(self.issue_action)
        self.kind.currentTextChanged.connect(self._show_expiry)
        self._show_expiry(self.kind.currentText())
        return page

    def _verify_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        note = QLabel('Checks the selected license against this computer, its current clock, '
                      'and the selected public key. Run on the customer machine to check its machine ID.')
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addSpacing(12)
        form = QFormLayout()
        self.verify_license_path = QLineEdit()
        self.verify_public_path = QLineEdit()
        self.verify_key_id = QLineEdit()
        self.verify_key_id.setPlaceholderText('Automatic for keys generated by this window')
        form.addRow('License (.lic):', self._path_picker(self.verify_license_path, self.pick_verify_license))
        form.addRow('Public key (.bin):', self._path_picker(self.verify_public_path, self.pick_verify_public))
        form.addRow('Key ID (optional):', self.verify_key_id)
        layout.addLayout(form)
        self.verify_result = QLabel('')
        self.verify_result.setWordWrap(True)
        layout.addWidget(self.verify_result)
        for field in (self.verify_license_path, self.verify_public_path, self.verify_key_id):
            field.textChanged.connect(self.verify_result.clear)
        button = QPushButton('Check license on this computer')
        button.setObjectName('issueAction')
        button.clicked.connect(self.check_license)
        layout.addWidget(button)
        layout.addStretch()
        return page

    @staticmethod
    def _path_picker(field, callback):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(field)
        button = QPushButton('Browse…')
        button.clicked.connect(callback)
        layout.addWidget(button)
        return row

    def _show_expiry(self, kind):
        visible = kind == 'TRIAL'
        self.expiry.setVisible(visible)
        self.expiry_label.setVisible(visible)

    def pick_registry(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Select or create registry',
                                              self.registry.text(), 'SQLite database (*.db);;All files (*)',
                                              options=QFileDialog.DontConfirmOverwrite)
        if path:
            self.registry.setText(path)

    def pick_private(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Select private key', str(issuer.ROOT / 'Licensing'),
                                              'Private key (*.pem);;All files (*)')
        if path:
            self.private.setText(path)

    def pick_verify_license(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Select license', str(issuer.CUSTOMER_KEYS),
                                              'License (*.lic);;All files (*)')
        if path:
            self.verify_license_path.setText(path)

    def pick_verify_public(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Select trusted public key', str(issuer.ROOT / 'Licensing'),
                                              'Public key (*.bin);;All files (*)')
        if path:
            self.verify_public_path.setText(path)

    def check_license(self):
        self.verify_result.clear()
        license_path = self.verify_license_path.text().strip()
        public_path = self.verify_public_path.text().strip()
        if not license_path or not public_path:
            self.verify_result.setText('Select a license and a trusted public key.')
            return
        try:
            with Path(public_path).open('rb') as public_file:
                public = public_file.read(33)
            derived_id = issuer.key_id_for_public_key(public)
            key_id = self.verify_key_id.text().strip() or derived_id
            result = issuer.validate_license_file(license_path, {key_id: public})
        except (OSError, ValueError) as exc:
            self.verify_result.setText(f'Cannot read public key: {exc}')
            return
        messages = {
            'VALID': 'Valid on this computer at the current time.',
            'MISSING': 'License file was not found.',
            'MALFORMED': 'License or public key data is malformed.',
            'INVALID_SIGNATURE': 'Signature does not match the selected public key.',
            'UNKNOWN_KEY': 'The key ID does not match. For older licenses, enter the original key ID.',
            'MACHINE_MISMATCH': 'The license belongs to a different machine.',
            'MACHINE_ID_UNAVAILABLE': 'This computer’s required machine identifier is unavailable.',
            'EXPIRED': 'This license has expired.',
            'NOT_YET_VALID': 'The current time is before the license issue time.',
            'UNSUPPORTED_SCHEMA': 'The license format is not supported.',
            'IO_ERROR': 'The license file could not be read.',
        }
        status = result.status.value
        self.verify_result.setText(f'{status}: {messages.get(status, "Unable to validate the license.")}')

    def _password(self, prompt):
        value, ok = QInputDialog.getText(self, 'Private key passphrase', prompt, QLineEdit.Password)
        return value if ok else None

    def generate_key(self):
        name = self.key_name.text().strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', name):
            QMessageBox.warning(self, 'Invalid name', 'Use 1–48 letters, numbers, hyphens or underscores.')
            return
        password = self._password('Enter a passphrase of at least 12 characters:')
        if password is None:
            return
        confirmation = self._password('Confirm the passphrase:')
        if confirmation is None:
            return
        if password != confirmation:
            QMessageBox.warning(self, 'Passphrase', 'Passphrases do not match.')
            return
        directory = issuer.ROOT / 'Licensing'
        private = directory / f'{name}-private.pem'
        public = directory / f'{name}-public.bin'
        try:
            issuer.provision(private, public, password)
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, 'Key generation failed', str(exc))
            return
        self.private.setText(str(private))
        QMessageBox.information(self, 'Key pair created',
                                f'Private key: {private}\nPublic key: {public}\n\n'
                                'Protect the private key and its passphrase separately.')
        self.pages.setCurrentIndex(1)

    def issue_license(self):
        customer, machine = self.customer.text().strip(), self.machine.text().strip()
        registry, private = self.registry.text().strip(), self.private.text().strip()
        if not all((customer, machine, registry, private)):
            QMessageBox.warning(self, 'Missing information', 'Enter a customer, machine ID, registry and private key.')
            return
        password = self._password('Enter the private key passphrase:')
        if password is None:
            return
        kind = self.kind.currentText()
        # Date picker represents the last valid UTC date; expiry is next midnight.
        expires = self.expiry.date().addDays(1).toString('yyyy-MM-dd') + 'T00:00:00Z' if kind == 'TRIAL' else None
        try:
            key_id = issuer.key_id_for_private_key(private, password)
            license_id = issuer.issue(registry, private, password, customer=customer,
                                      machine_id=machine, license_type=kind,
                                      expires_at=expires, key_id=key_id)
        except (OSError, ValueError, TypeError, sqlite3.Error) as exc:
            QMessageBox.warning(self, 'License not issued', str(exc))
            return
        try:
            output = issuer.export_default_license(registry, license_id, customer)
        except OSError as exc:
            QMessageBox.warning(self, 'Export failed',
                                f'License {license_id} was recorded but could not be exported: {exc}\n'
                                'Use the issuer export command to recover it.')
            return
        QMessageBox.information(self, 'License issued', f'License ID: {license_id}\nSaved to: {output}')


def launch():
    app = QApplication.instance() or QApplication(sys.argv)
    window = IssuerWindow()
    window.show()
    return app.exec_()
