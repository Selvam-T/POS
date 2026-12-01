"""Developer-only graphical interface for license key and license issuance."""

import re
import sqlite3
import sys
from pathlib import Path

from PyQt5.QtCore import QDate, QDateTime, QPoint, Qt
from PyQt5.QtGui import QColor, QPainter, QPolygon
from PyQt5.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDateEdit, QFileDialog, QFormLayout,
    QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget
)

import issuer

STYLESHEET_PATH = Path(__file__).resolve().with_name('issuer_style.qss')


def _load_stylesheet():
    if STYLESHEET_PATH.is_file():
        return STYLESHEET_PATH.read_text(encoding='utf-8')
    return ''


def _utc_today():
    return QDateTime.currentDateTimeUtc().date()


def _draw_dropdown_arrow(widget):
    """Draw a small arrow inside the right edge without an image asset."""
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor('#1b5e20') if widget.isEnabled() else QColor('#94a3b8'))
    x = widget.width() - 18
    y = widget.height() // 2
    painter.drawPolygon(QPolygon([QPoint(x - 5, y - 2), QPoint(x + 5, y - 2), QPoint(x, y + 3)]))
    painter.end()


class ArrowComboBox(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        _draw_dropdown_arrow(self)


class ArrowDateEdit(QDateEdit):
    def paintEvent(self, event):
        super().paintEvent(event)
        _draw_dropdown_arrow(self)


class IssuerWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('SelvamPOS License Issuer')
        self.setObjectName('issuerWindow')
        self.resize(940, 660)
        self.setMinimumSize(820, 620)
        self.setStyleSheet(_load_stylesheet())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        header_layout = QVBoxLayout()
        header_layout.setSpacing(4)
        heading = QLabel('SelvamPOS License Issuer')
        heading.setObjectName('appTitle')
        subtitle = QLabel('Developer-only offline key provisioning, license issuance, and local verification')
        subtitle.setObjectName('appSubtitle')
        header_layout.addWidget(heading)
        header_layout.addWidget(subtitle)
        layout.addLayout(header_layout)

        nav_container = QWidget()
        nav_container.setObjectName('navBar')
        navigation = QHBoxLayout(nav_container)
        navigation.setContentsMargins(5, 5, 5, 5)
        navigation.setSpacing(6)

        self.key_button = QPushButton('Generate key pair')
        self.issue_button = QPushButton('Issue license')
        self.verify_button = QPushButton('Check license')
        self.navigation_group = QButtonGroup(self)
        for button in (self.key_button, self.issue_button, self.verify_button):
            button.setObjectName('navigationButton')
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            self.navigation_group.addButton(button)
            navigation.addWidget(button)
        layout.addWidget(nav_container)

        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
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

    @staticmethod
    def _create_card():
        card = QFrame()
        card.setObjectName('cardContainer')
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(16)
        return card, card_layout

    @staticmethod
    def _field_label(text):
        label = QLabel(text)
        label.setObjectName('fieldLabel')
        label.setFixedHeight(40)
        return label

    @staticmethod
    def _configure_form(form):
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.DontWrapRows)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setFormAlignment(Qt.AlignTop)
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(16)

    @staticmethod
    def _prepare_field(widget):
        widget.setFixedHeight(40)
        return widget

    def _add_close_button(self, row):
        button = QPushButton('Close')
        button.setObjectName('closeButton')
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(self.close)
        row.addWidget(button)

    def _key_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        card, layout = self._create_card()
        title = QLabel('Generate Ed25519 Key Pair')
        title.setObjectName('pageTitle')
        info = QLabel('Create an encrypted private key and public key in the Licensing folder. ')
        info.setObjectName('helperText')
        info.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(info)

        form = QFormLayout()
        self._configure_form(form)
        self.key_name = self._prepare_field(QLineEdit())
        self.key_name.setPlaceholderText("e.g. test")
        form.addRow(self._field_label('Key name:'), self.key_name)
        layout.addLayout(form)

        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.generate_key_action = QPushButton('Generate key pair')
        self.generate_key_action.setObjectName('issueAction')
        self.generate_key_action.setCursor(Qt.PointingHandCursor)
        self.generate_key_action.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.generate_key_action.clicked.connect(self.generate_key)
        action_row.addWidget(self.generate_key_action)
        self._add_close_button(action_row)
        layout.addLayout(action_row)

        outer.addWidget(card)
        return page

    def _issue_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        card, layout = self._create_card()
        title = QLabel('Issue Customer License')
        title.setObjectName('pageTitle')
        layout.addWidget(title)

        form = QFormLayout()
        self._configure_form(form)
        self.customer = self._prepare_field(QLineEdit())
        self.customer.setPlaceholderText('Customer or business name')
        self.machine = self._prepare_field(QLineEdit())
        self.machine.setPlaceholderText('Target machine identifier')
        self.kind = self._prepare_field(ArrowComboBox())
        self.kind.addItems(['PERPETUAL', 'TRIAL'])
        self.expiry = self._prepare_field(ArrowDateEdit(_utc_today().addDays(30)))
        self.expiry.setMinimumDate(_utc_today())
        self.expiry.setMaximumDate(QDate(9999, 12, 30))
        self.expiry.setCalendarPopup(True)
        self.expiry.setDisplayFormat('yyyy-MM-dd')
        self.expiry.setMinimumWidth(200)
        self.expiry.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.expiry_label = self._field_label('Valid through (UTC):')
        self.registry = self._prepare_field(QLineEdit(str(issuer.ROOT / 'Licensing' / 'registry.db')))
        self.private = self._prepare_field(QLineEdit())
        self.private.setPlaceholderText('Select signing private key (.pem)')

        form.addRow(self._field_label('Customer name:'), self.customer)
        form.addRow(self._field_label('Machine ID:'), self.machine)
        form.addRow(self._field_label('License type:'), self.kind)
        form.addRow(self.expiry_label, self.expiry)
        form.addRow(self._field_label('Registry (.db):'), self._path_picker(self.registry, self.pick_registry))
        form.addRow(self._field_label('Private key (.pem):'), self._path_picker(self.private, self.pick_private))
        layout.addLayout(form)

        note = QLabel('The key ID and issue time are generated automatically. '
                      'Licenses are saved in Licensing/Customer_keys.')
        note.setObjectName('helperText')
        note.setWordWrap(True)
        layout.addWidget(note)

        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.issue_action = QPushButton('Issue license')
        self.issue_action.setObjectName('issueAction')
        self.issue_action.setCursor(Qt.PointingHandCursor)
        self.issue_action.clicked.connect(self.issue_license)
        action_row.addWidget(self.issue_action)
        self._add_close_button(action_row)
        layout.addLayout(action_row)

        self.kind.currentTextChanged.connect(self._show_expiry)
        self._show_expiry(self.kind.currentText())

        outer.addWidget(card)
        return page

    def _verify_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        card, layout = self._create_card()
        title = QLabel('Verify License File')
        title.setObjectName('pageTitle')
        note = QLabel('Checks the selected license against this computer, its current clock, '
                      'and the selected public key. Run on the customer machine to check its machine ID.')
        note.setObjectName('helperText')
        note.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(note)

        form = QFormLayout()
        self._configure_form(form)
        self.verify_license_path = self._prepare_field(QLineEdit())
        self.verify_license_path.setPlaceholderText('Select license file (.lic)')
        self.verify_public_path = self._prepare_field(QLineEdit())
        self.verify_public_path.setPlaceholderText('Select public key file (.bin)')
        self.verify_key_id = self._prepare_field(QLineEdit())
        self.verify_key_id.setPlaceholderText('Automatic for keys generated by this window')

        form.addRow(self._field_label('License (.lic):'), self._path_picker(self.verify_license_path, self.pick_verify_license))
        form.addRow(self._field_label('Public key (.bin):'), self._path_picker(self.verify_public_path, self.pick_verify_public))
        form.addRow(self._field_label('Key ID (optional):'), self.verify_key_id)
        layout.addLayout(form)

        self.verify_result = QLabel('')
        self.verify_result.setObjectName('statusBanner')
        self.verify_result.setWordWrap(True)
        self.verify_result.setVisible(False)
        layout.addWidget(self.verify_result)

        for field in (self.verify_license_path, self.verify_public_path, self.verify_key_id):
            field.textChanged.connect(self._clear_verify_result)

        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.verify_action = QPushButton('Check license on this computer')
        self.verify_action.setObjectName('issueAction')
        self.verify_action.setCursor(Qt.PointingHandCursor)
        self.verify_action.clicked.connect(self.check_license)
        action_row.addWidget(self.verify_action)
        self._add_close_button(action_row)
        layout.addLayout(action_row)

        outer.addWidget(card)
        return page

    def _set_verify_result(self, text, state='info'):
        self.verify_result.setProperty('statusState', state)
        self.verify_result.style().unpolish(self.verify_result)
        self.verify_result.style().polish(self.verify_result)
        self.verify_result.setText(text)
        self.verify_result.setVisible(True)

    def _clear_verify_result(self):
        self.verify_result.clear()
        self.verify_result.setVisible(False)

    def _warn_field(self, widget, title, message):
        QMessageBox.warning(self, title, message)
        if widget is not None:
            widget.setFocus()

    @staticmethod
    def _path_picker(field, callback):
        row = QWidget()
        row.setObjectName('pathPickerRow')
        row.setFixedHeight(40)
        row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(field, 1)
        button = QPushButton('Browse…')
        button.setObjectName('secondaryButton')
        button.setCursor(Qt.PointingHandCursor)
        button.setFixedHeight(40)
        button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return row

    def _show_expiry(self, kind):
        visible = kind == 'TRIAL'
        if visible:
            self.expiry.setMinimumDate(_utc_today())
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
        self.verify_action.setEnabled(False)
        try:
            self._clear_verify_result()
            license_path = self.verify_license_path.text().strip()
            public_path = self.verify_public_path.text().strip()
            if not license_path or not public_path:
                self._set_verify_result('Select a license and a trusted public key.', state='info')
                if not license_path:
                    self.verify_license_path.setFocus()
                else:
                    self.verify_public_path.setFocus()
                return
            license_file = Path(license_path)
            if not license_file.is_file():
                self._set_verify_result('MISSING: License file was not found.', state='error')
                self.verify_license_path.setFocus()
                return
            public_file_path = Path(public_path)
            if not public_file_path.is_file():
                self._set_verify_result('Public key file was not found.', state='error')
                self.verify_public_path.setFocus()
                return
            key_id_text = self.verify_key_id.text().strip()
            if len(key_id_text) > 128:
                self._set_verify_result(
                    'Key ID must be 128 characters or fewer.',
                    state='error'
                )
                self.verify_key_id.setFocus()
                return
            try:
                with public_file_path.open('rb') as public_file:
                    public = public_file.read(33)
                derived_id = issuer.key_id_for_public_key(public)
                key_id = key_id_text or derived_id
                result = issuer.validate_license_file(license_path, {key_id: public})
            except (OSError, ValueError) as exc:
                self._set_verify_result(f'Cannot read public key: {exc}', state='error')
                self.verify_public_path.setFocus()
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
            state = 'valid' if status == 'VALID' else 'error'
            self._set_verify_result(f'{status}: {messages.get(status, "Unable to validate the license.")}', state=state)
        finally:
            self.verify_action.setEnabled(True)

    def _password(self, prompt):
        value, ok = QInputDialog.getText(self, 'Private key passphrase', prompt, QLineEdit.Password)
        return value if ok else None

    def generate_key(self):
        self.generate_key_action.setEnabled(False)
        try:
            name = self.key_name.text().strip()
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', name):
                self._warn_field(self.key_name, 'Invalid name', 'Use 1–48 letters, numbers, hyphens or underscores.')
                return
            directory = issuer.ROOT / 'Licensing'
            private = directory / f'{name}-private.pem'
            public = directory / f'{name}-public.bin'
            if private.exists() or public.exists():
                self._warn_field(
                    self.key_name,
                    'Key already exists',
                    f'A key pair named "{name}" already exists in {directory}. Choose a different key name.'
                )
                return
            password = self._password('Enter a passphrase of at least 12 characters:')
            if password is None:
                return
            if len(password) < 12:
                QMessageBox.warning(self, 'Passphrase', 'Passphrase must be at least 12 characters.')
                return
            confirmation = self._password('Confirm the passphrase:')
            if confirmation is None:
                return
            if password != confirmation:
                QMessageBox.warning(self, 'Passphrase', 'Passphrases do not match.')
                return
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
        finally:
            self.generate_key_action.setEnabled(True)

    def issue_license(self):
        self.issue_action.setEnabled(False)
        try:
            customer, machine = self.customer.text().strip(), self.machine.text().strip()
            registry, private = self.registry.text().strip(), self.private.text().strip()
            missing = [(label, widget) for label, widget, value in (
                ('Customer name', self.customer, customer),
                ('Machine ID', self.machine, machine),
                ('Registry', self.registry, registry),
                ('Private key', self.private, private),
            ) if not value]
            if missing:
                message = '\n'.join(f'{label} is missing.' for label, _ in missing)
                self._warn_field(
                    missing[0][1],
                    'Missing information',
                    message
                )
                return
            if len(customer) > 256:
                self._warn_field(
                    self.customer,
                    'Invalid customer name',
                    'Customer name must be 256 characters or fewer.'
                )
                return
            if not issuer.MACHINE_ID.fullmatch(machine):
                self._warn_field(
                    self.machine,
                    'Invalid machine ID',
                    'Enter a valid machine ID matching the expected format.'
                )
                return
            kind = self.kind.currentText()
            if kind not in ('PERPETUAL', 'TRIAL'):
                self._warn_field(self.kind, 'Invalid license type', 'Select PERPETUAL or TRIAL.')
                return
            if kind == 'TRIAL':
                if not self.expiry.date().isValid():
                    self._warn_field(self.expiry, 'Invalid expiry date', 'Select a valid UTC expiration date.')
                    return
                if self.expiry.date() < _utc_today():
                    self._warn_field(
                        self.expiry,
                        'Invalid expiry date',
                        'Trial expiration date cannot be before today in UTC.'
                    )
                    return
            try:
                resolved_registry = issuer.registry_path(registry)
            except ValueError as exc:
                self._warn_field(self.registry, 'Invalid registry path', str(exc))
                return
            if not resolved_registry.parent.is_dir():
                self._warn_field(
                    self.registry,
                    'Invalid registry path',
                    f'Registry directory does not exist: {resolved_registry.parent}'
                )
                return
            try:
                resolved_private = issuer.private_key_path(private)
            except ValueError as exc:
                self._warn_field(self.private, 'Invalid private key path', str(exc))
                return
            if not resolved_private.is_file():
                self._warn_field(
                    self.private,
                    'Private key not found',
                    f'Private key file does not exist: {resolved_private}'
                )
                return
            password = self._password('Enter the private key passphrase:')
            if password is None:
                return
            if not password:
                QMessageBox.warning(self, 'Passphrase', 'Enter the private key passphrase.')
                return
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
        finally:
            self.issue_action.setEnabled(True)


def launch():
    app = QApplication.instance() or QApplication(sys.argv)
    window = IssuerWindow()
    window.show()
    return app.exec_()
