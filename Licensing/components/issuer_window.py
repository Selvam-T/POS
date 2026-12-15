"""Developer-only graphical interface for license key and license issuance."""

import sqlite3
import sys
from html import escape
from pathlib import Path

from PyQt5.QtCore import QDate, QDateTime, QPoint, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPolygon
from PyQt5.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDateEdit, QFileDialog, QFormLayout,
    QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget
)

import issuer
from components import key_profile, prepare_public_key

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
    painter.setBrush(QColor('#80502f') if widget.isEnabled() else QColor('#94a3b8'))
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
        self.prepare_button = QPushButton('Apply trusted key')
        self.issue_button = QPushButton('Issue license')
        self.verify_button = QPushButton('Check license')
        for button in (self.key_button, self.prepare_button):
            button.setProperty('keyProvisioning', True)
        self.navigation_group = QButtonGroup(self)
        for button in (self.key_button, self.prepare_button, self.issue_button, self.verify_button):
            button.setObjectName('navigationButton')
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            self.navigation_group.addButton(button)
            navigation.addWidget(button)
        layout.addWidget(nav_container)

        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.pages.addWidget(self._key_page())
        self.pages.addWidget(self._prepare_page())
        self.pages.addWidget(self._issue_page())
        self.pages.addWidget(self._verify_page())

        self.key_button.clicked.connect(lambda: self.pages.setCurrentIndex(0))
        self.prepare_button.clicked.connect(lambda: self.pages.setCurrentIndex(1))
        self.issue_button.clicked.connect(lambda: self.pages.setCurrentIndex(2))
        self.verify_button.clicked.connect(lambda: self.pages.setCurrentIndex(3))
        self.pages.currentChanged.connect(self._sync_navigation)
        self.pages.setCurrentIndex(0)
        self._sync_navigation(0)
        self._key_status_timer = QTimer(self)
        self._key_status_timer.timeout.connect(self._refresh_key_status)
        self._key_status_timer.start(2000)

    def _sync_navigation(self, index):
        (self.key_button, self.prepare_button, self.issue_button, self.verify_button)[index].setChecked(True)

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
        info = QLabel('Create an encrypted private key and public key in the selected key folder.')
        info.setObjectName('helperText')
        info.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(info)

        form = QFormLayout()
        self._configure_form(form)
        self.key_name = self._prepare_field(ArrowComboBox())
        self.key_name.addItems(['Development', 'Production'])
        form.addRow(self._field_label('Key profile:'), self.key_name)
        layout.addLayout(form)
        self.key_status = QLabel()
        self.key_status.setObjectName('keyProfileStatus')
        self.key_status.setWordWrap(True)
        self.key_status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.key_status)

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
        self._key_generation_running = False
        self.key_name.currentIndexChanged.connect(self._refresh_key_status)
        self._refresh_key_status()

        outer.addWidget(card)
        return page

    def _prepare_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        card, layout = self._create_card()
        title = QLabel('Prepare Trusted Public Key')
        title.setObjectName('pageTitle')
        note = QLabel(
            '<b>Development</b> is for local testing.<b> Production</b> is for customer builds.<br>'
            'Verify the key pair before applying to <code>trusted_keys.py</code>.'
        )
        note.setObjectName('helperText')
        note.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(note)
        form = QFormLayout()
        self._configure_form(form)
        self.profile_selection = self._prepare_field(ArrowComboBox())
        self.profile_selection.addItems(['Development', 'Production'])
        form.addRow(self._field_label('Key profile:'), self.profile_selection)
        self.prepare_public = self._prepare_field(QLineEdit())
        self.prepare_public.setPlaceholderText('Select public key (.bin)')
        self.prepare_private = self._prepare_field(QLineEdit())
        self.prepare_private.setPlaceholderText('Select matching private key (.pem)')
        form.addRow(self._field_label('Public key (.bin):'), self._path_picker(
            self.prepare_public, lambda: self._pick_prepare_key(self.prepare_public, 'Public key (*.bin)')))
        form.addRow(self._field_label('Private key (.pem):'), self._path_picker(
            self.prepare_private, lambda: self._pick_prepare_key(self.prepare_private, 'Private key (*.pem)')))
        layout.addLayout(form)
        self.prepare_result = QLabel('')
        self.prepare_result.setObjectName('statusBanner')
        self.prepare_result.setWordWrap(True)
        self.prepare_result.hide()
        layout.addWidget(self.prepare_result)
        layout.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        self.prepare_action = QPushButton('Verify key pair')
        self.prepare_action.setObjectName('supportAction')
        self.prepare_action.clicked.connect(self.prepare_trusted_key)
        row.addWidget(self.prepare_action)
        self.apply_key_action = QPushButton('Apply trusted key')
        self.apply_key_action.setObjectName('issueAction')
        self.apply_key_action.setEnabled(False)
        self.apply_key_action.clicked.connect(self.apply_trusted_key)
        row.addWidget(self.apply_key_action)
        self._add_close_button(row)
        layout.addLayout(row)
        self._prepared_key = None
        self.prepare_public.textChanged.connect(self._clear_prepared_key)
        self.prepare_private.textChanged.connect(self._clear_prepared_key)
        self.profile_selection.currentIndexChanged.connect(self._profile_selection_changed)
        self.load_key_profile()
        outer.addWidget(card)
        return page

    def load_key_profile(self):
        try:
            paths = key_profile.read_profile()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Cannot load profile', str(exc))
            return
        prefix = self.profile_selection.currentText().upper()
        self.prepare_public.setText(str(paths[f'{prefix}_PUBLIC_KEY']))
        self.prepare_private.setText(str(paths[f'{prefix}_PRIVATE_KEY']))

    def _profile_selection_changed(self):
        self.prepare_public.clear()
        self.prepare_private.clear()
        self._clear_prepared_key()
        self.load_key_profile()

    def _pick_prepare_key(self, field, file_filter):
        path, _ = QFileDialog.getOpenFileName(self, 'Select key', str(issuer.ROOT / 'Licensing'), file_filter)
        if path:
            field.setText(path)

    def _clear_prepared_key(self):
        self._prepared_key = None
        self.prepare_result.clear()
        self.prepare_result.hide()
        self.apply_key_action.setEnabled(False)

    def prepare_trusted_key(self):
        self._clear_prepared_key()
        public, private = self.prepare_public.text().strip(), self.prepare_private.text().strip()
        if not public or not private:
            self._warn_field(self.prepare_public if not public else self.prepare_private,
                             'Missing information', 'Select the public and matching private key files.')
            return
        password = self._password('Enter the private key passphrase:')
        if password is None:
            return
        try:
            key_id, public_hex = prepare_public_key.public_key_entry(public, private, password)
            original, _, current = prepare_public_key.read_trusted_keys(prepare_public_key.TRUSTED_KEYS_PATH)
        except (OSError, ValueError, TypeError, SyntaxError):
            self._set_status_banner(self.prepare_result,
                                    'Key verification failed. Check the key files, passphrase and trusted-key configuration.',
                                    'error')
            QMessageBox.warning(self, 'Key preparation failed',
                                'Check the key files, passphrase and trusted-key configuration.')
            return
        self._prepared_key = (original, key_id, public_hex)
        self._set_status_banner(self.prepare_result,
                                f'Verified key ID: {key_id}\nPublic key: {public_hex}\n'
                                f'Current key IDs: {", ".join(current) if current else "none"}', 'valid')
        self.apply_key_action.setEnabled(True)

    def apply_trusted_key(self):
        if self._prepared_key is None:
            return
        original, key_id, public_hex = self._prepared_key
        profile = self.profile_selection.currentText()
        message = (f'Apply the {profile} key?\n\n'
                   'This will replace the existing trusted key in _PUBLIC_KEYS_HEX in trusted_keys.py.')
        if QMessageBox.question(self, 'Apply trusted key', message,
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            try:
                _, _, current = prepare_public_key.read_trusted_keys(prepare_public_key.TRUSTED_KEYS_PATH)
            except (OSError, ValueError, TypeError, SyntaxError):
                current_message = 'The current trusted key IDs could not be read.'
            else:
                current_message = f'Current trusted key IDs: {", ".join(current) if current else "none"}'
            self._set_status_banner(self.prepare_result,
                                    f'The existing trusted key was not replaced.\n{current_message}', 'info')
            return
        try:
            prepare_public_key.replace_trusted_keys(prepare_public_key.TRUSTED_KEYS_PATH,
                                                    original, key_id, public_hex)
        except (OSError, ValueError, SyntaxError) as exc:
            self._clear_prepared_key()
            QMessageBox.warning(self, 'Could not apply trusted key', str(exc))
            return
        self._clear_prepared_key()
        result_message = (f'{escape(profile)} key applied.<br><br>'
                          f'_PUBLIC_KEYS_HEX in trusted_keys.py now contains the {escape(profile)} public key.<br>'
                          f'Trusted key ID: {escape(key_id)}')
        if profile == 'Development':
            result_message += ('<br>Restart the source app to use this key.<br><br>'
                               '<b>Note: Apply the Production key before building an installer for a customer machine.</b>')
        else:
            result_message += '<br><br>Build the customer installer to bundle this key.'
        self._set_status_banner(self.prepare_result, result_message, 'valid')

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
        self.kind.addItems(['PERPETUAL', 'TRIAL', 'DEMO'])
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

        note = QLabel('The key ID and issue time are generated automatically.\n'
                      'Licenses are saved in Licensing/Issued_licenses.')
        note.setObjectName('helperText')
        note.setWordWrap(True)
        note.setContentsMargins(0, 12, 0, 0)
        layout.addWidget(note)
        self.issue_result = QLabel('')
        self.issue_result.setObjectName('statusBanner')
        self.issue_result.setWordWrap(True)
        self.issue_result.hide()
        layout.addWidget(self.issue_result)
        for field in (self.customer, self.machine, self.registry, self.private):
            field.textChanged.connect(self._clear_issue_result)
        self.kind.currentIndexChanged.connect(self._clear_issue_result)
        self.expiry.dateChanged.connect(self._clear_issue_result)

        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.issue_action = QPushButton('Issue license')
        self.issue_action.setObjectName('issueAction')
        self.issue_action.setCursor(Qt.PointingHandCursor)
        self.issue_action.clicked.connect(self.issue_license)
        action_row.addWidget(self.issue_action)
        self._add_clear_button(action_row, self.clear_issue)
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
        note = QLabel('Verify the signature and dates using the selected public key.\n'
                      'Dates are checked against this computer’s clock.\n'
                      'The recorded machine ID is shown without checking this computer.')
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

        form.addRow(self._field_label('License (.lic):'), self._path_picker(self.verify_license_path, self.pick_verify_license))
        form.addRow(self._field_label('Public key (.bin):'), self._path_picker(self.verify_public_path, self.pick_verify_public))
        layout.addLayout(form)

        self.verify_result = QLabel('')
        self.verify_result.setObjectName('statusBanner')
        self.verify_result.setWordWrap(True)
        self.verify_result.setVisible(False)
        layout.addWidget(self.verify_result)

        for field in (self.verify_license_path, self.verify_public_path):
            field.textChanged.connect(self._clear_verify_result)

        layout.addStretch()

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.verify_action = QPushButton('Verify signature and dates')
        self.verify_action.setObjectName('issueAction')
        self.verify_action.setCursor(Qt.PointingHandCursor)
        self.verify_action.clicked.connect(self.check_license)
        action_row.addWidget(self.verify_action)
        self._add_clear_button(action_row, self.clear_verify)
        self._add_close_button(action_row)
        layout.addLayout(action_row)

        outer.addWidget(card)
        return page

    @staticmethod
    def _set_status_banner(label, text, state):
        label.setProperty('statusState', state)
        label.style().unpolish(label)
        label.style().polish(label)
        label.setText(text)
        label.setVisible(True)

    def _set_verify_result(self, text, state='info'):
        self._set_status_banner(self.verify_result, text, state)

    def _clear_issue_result(self):
        self.issue_result.clear()
        self.issue_result.hide()

    def _clear_verify_result(self):
        self.verify_result.clear()
        self.verify_result.setVisible(False)

    @staticmethod
    def _add_clear_button(row, callback):
        button = QPushButton('Clear')
        button.setObjectName('clearButton')
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(callback)
        row.addWidget(button)

    def clear_issue(self):
        self.customer.clear()
        self.machine.clear()
        self.kind.setCurrentIndex(0)
        self.expiry.setMinimumDate(_utc_today())
        self.expiry.setDate(_utc_today().addDays(30))
        self.registry.setText(str(issuer.ROOT / 'Licensing' / 'registry.db'))
        self.private.clear()
        self._show_expiry(self.kind.currentText())
        self._clear_issue_result()
        self.customer.setFocus()

    def clear_verify(self):
        self.verify_license_path.clear()
        self.verify_public_path.clear()
        self._clear_verify_result()
        self.verify_license_path.setFocus()

    def _set_verify_status(self, status, detail):
        color = '#15803d' if status == 'VALID' else '#b91c1c'
        message = (f'<span style="color: {color}; font-weight: bold;">{escape(status)}</span><br>'
                   f'<span style="color: #1e293b;">{escape(detail).replace(chr(10), "<br>")}</span>')
        self._set_verify_result(message, state='valid' if status == 'VALID' else 'error')

    def _warn_field(self, widget, title, message):
        if hasattr(self, 'issue_result') and widget in (self.customer, self.machine, self.kind,
                                                         self.expiry, self.registry, self.private):
            self._set_status_banner(self.issue_result, message, 'error')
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
        visible = kind in ('TRIAL', 'DEMO')
        self.machine.setEnabled(kind != 'DEMO')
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
        path, _ = QFileDialog.getOpenFileName(self, 'Select license', str(issuer.ISSUED_LICENSES),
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
                self._set_verify_status('MISSING', 'License file was not found.')
                self.verify_license_path.setFocus()
                return
            public_file_path = Path(public_path)
            if not public_file_path.is_file():
                self._set_verify_result('Public key file was not found.', state='error')
                self.verify_public_path.setFocus()
                return
            try:
                with public_file_path.open('rb') as public_file:
                    public = public_file.read(33)
                result, machine = issuer.check_signature_and_dates(license_path, public)
            except (OSError, ValueError) as exc:
                self._set_verify_result(f'Cannot read public key: {exc}', state='error')
                self.verify_public_path.setFocus()
                return
            messages = {
                'VALID': 'Signature and dates are valid.\nMachine matching was not checked.',
                'MISSING': 'License file was not found.',
                'MALFORMED': 'License or public key data is malformed.',
                'INVALID_SIGNATURE': 'Signature does not match the selected public key.',
                'UNKNOWN_KEY': 'The selected public key does not match the license key ID.',
                'EXPIRED': 'This license has expired.',
                'NOT_YET_VALID': 'The current time is before the license issue time.',
                'UNSUPPORTED_SCHEMA': 'The license format is not supported.',
                'IO_ERROR': 'The license file could not be read.',
            }
            status = result.status.value
            detail = messages.get(status, 'Unable to validate the license.')
            if status == 'VALID':
                detail += f'\nRecorded machine ID: {machine or "Not required (demo)"}'
            self._set_verify_status(status, detail)
        finally:
            self.verify_action.setEnabled(True)

    def _password(self, prompt):
        value, ok = QInputDialog.getText(self, 'Private key passphrase', prompt, QLineEdit.Password)
        return value if ok else None

    def _refresh_key_status(self):
        name = self.key_name.currentText().lower()
        paths = key_profile.read_profile(issuer.ROOT)
        private = paths[f'{name.upper()}_PRIVATE_KEY']
        public = paths[f'{name.upper()}_PUBLIC_KEY']
        private_exists = private.exists() or private.is_symlink()
        public_exists = public.exists() or public.is_symlink()
        if not private_exists and not public_exists:
            message = f'No {name} key files exist.\nA new key pair can be generated.'
        else:
            message = (f'{name.title()} key files already exist.\nGeneration is disabled to prevent replacement.\n\n'
                       f'Private key: {"present" if private_exists else "missing"}.\n'
                       f'Public key: {"present" if public_exists else "missing"}.')
            if public_exists:
                try:
                    with public.open('rb') as stream:
                        key_id = issuer.key_id_for_public_key(stream.read(33))
                    message += f'\nPublic key ID: {key_id}\n\nVerify the pair in Apply trusted key.'
                except (OSError, ValueError):
                    message += '\n\nPublic key could not be read as a valid Ed25519 key.'
        self.key_status.setText(message)
        state = 'exists' if private_exists or public_exists else 'missing'
        if self.key_status.property('keyState') != state:
            self.key_status.setProperty('keyState', state)
            self.key_status.style().unpolish(self.key_status)
            self.key_status.style().polish(self.key_status)
        self.generate_key_action.setEnabled(not (private_exists or public_exists or self._key_generation_running))

    def generate_key(self):
        self._key_generation_running = True
        self.generate_key_action.setEnabled(False)
        try:
            name = self.key_name.currentText().lower()
            paths = key_profile.read_profile(issuer.ROOT)
            private = paths[f'{name.upper()}_PRIVATE_KEY']
            public = paths[f'{name.upper()}_PUBLIC_KEY']
            directory = private.parent
            if private.exists() or public.exists():
                self._warn_field(
                    self.key_name,
                    'Key already exists',
                    f'A key already exists for the {name} profile in {directory}. Existing keys are not overwritten.'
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
                directory.mkdir(parents=True, exist_ok=True)
                issuer.provision(private, public, password)
            except (OSError, ValueError, TypeError) as exc:
                QMessageBox.warning(self, 'Key generation failed', str(exc))
                return
            self.private.setText(str(private))
            QMessageBox.information(self, 'Key pair created',
                                    f'Private key: {private}\nPublic key: {public}\n\n'
                                    'Protect the private key and its passphrase separately.')
            self.profile_selection.setCurrentText(name.title())
            self.load_key_profile()
            self.pages.setCurrentIndex(1)
        finally:
            self._key_generation_running = False
            self._refresh_key_status()

    def issue_license(self):
        self.issue_action.setEnabled(False)
        try:
            customer, machine = self.customer.text().strip(), self.machine.text().strip()
            registry, private = self.registry.text().strip(), self.private.text().strip()
            kind = self.kind.currentText()
            missing = [(label, widget) for label, widget, value in (
                ('Customer name', self.customer, customer),
                ('Machine ID', self.machine, machine if kind != 'DEMO' else 'not required'),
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
            if kind != 'DEMO' and not issuer.MACHINE_ID.fullmatch(machine):
                self._warn_field(
                    self.machine,
                    'Invalid machine ID',
                    'Enter a valid machine ID matching the expected format.'
                )
                return
            if kind not in ('PERPETUAL', 'TRIAL', 'DEMO'):
                self._warn_field(self.kind, 'Invalid license type', 'Select PERPETUAL, TRIAL or DEMO.')
                return
            if kind in ('TRIAL', 'DEMO'):
                if not self.expiry.date().isValid():
                    self._warn_field(self.expiry, 'Invalid expiry date', 'Select a valid UTC expiration date.')
                    return
                if self.expiry.date() < _utc_today():
                    self._warn_field(
                        self.expiry,
                        'Invalid expiry date',
                        'Expiration date cannot be before today in UTC.'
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
                self._set_status_banner(self.issue_result, 'Enter the private key passphrase.', 'error')
                QMessageBox.warning(self, 'Passphrase', 'Enter the private key passphrase.')
                return
            # Date picker represents the last valid UTC date; expiry is next midnight.
            expires = self.expiry.date().addDays(1).toString('yyyy-MM-dd') + 'T00:00:00Z' if kind in ('TRIAL', 'DEMO') else None
            try:
                license_id = issuer.issue(registry, private, password, customer=customer,
                                          machine_id=None if kind == 'DEMO' else machine, license_type=kind,
                                          expires_at=expires)
            except (OSError, ValueError, TypeError, sqlite3.Error) as exc:
                self._set_status_banner(self.issue_result, 'License not issued: ' + str(exc), 'error')
                QMessageBox.warning(self, 'License not issued', str(exc))
                return
            try:
                output = issuer.export_default_license(registry, license_id, customer)
            except OSError as exc:
                self._set_status_banner(self.issue_result, f'License {license_id} was recorded but could not be exported.', 'error')
                QMessageBox.warning(self, 'Export failed',
                                    f'License {license_id} was recorded but could not be exported: {exc}\n'
                                    'Use the issuer export command to recover it.')
                return
            self._set_status_banner(self.issue_result, f'License ID: {license_id}\nSaved to: {output}', 'valid')
            QMessageBox.information(self, 'License issued', f'License ID: {license_id}\nSaved to: {output}')
        finally:
            self.issue_action.setEnabled(True)


def launch():
    app = QApplication.instance() or QApplication(sys.argv)
    window = IssuerWindow()
    window.show()
    return app.exec_()
