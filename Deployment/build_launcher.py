"""Developer-facing build preparation window."""

import sys
import shutil
from html import escape
from pathlib import Path

from PyQt5.QtCore import QProcess, Qt, QUrl, QTimer
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMessageBox,
                             QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget,
                             QComboBox, QFileDialog, QFormLayout, QLineEdit, QCheckBox, QSizePolicy,
                             QRadioButton, QButtonGroup)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'Deployment' / 'scripts'))
from scripts import config_editor, environment_check, review_inputs


class BuildLauncher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('SelvamPOS Build Launcher')
        self.resize(900, 760)
        self.setMinimumSize(680, 500)
        self.setStyleSheet((Path(__file__).resolve().parent / 'build_launcher.qss').read_text(encoding='utf-8'))
        self.setObjectName('launcher')
        layout = QVBoxLayout(self)
        title = QLabel('SelvamPOS Build Launcher')
        title.setObjectName('title')
        layout.addWidget(title)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName('scrollContent')
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(18)
        scroll.setWidget(content)
        layout.addWidget(scroll)

        environment = self._section(content_layout, '1. Build environment')
        self.environment_heading = environment.itemAt(0).widget()
        explanation = QLabel('Check this developer computer before creating an installer.')
        explanation.setObjectName('helper')
        explanation.setWordWrap(True)
        environment.addWidget(explanation)
        self.results = QTextEdit()
        self.results.setObjectName('logOutput')
        self.results.setReadOnly(True)
        self.results.setMinimumHeight(200)
        environment.addWidget(self.results)
        actions = QHBoxLayout()
        self.check_button = QPushButton('Check environment')
        self.check_button.setObjectName('action')
        self.check_button.clicked.connect(self.refresh_checks)
        actions.addWidget(self.check_button)
        self.install_button = QPushButton('Install dependencies')
        self.install_button.setObjectName('action')
        self.install_button.clicked.connect(self.install_dependencies)
        actions.addWidget(self.install_button)
        actions.addStretch()
        environment.addLayout(actions)
        self.install_reason = QLabel()
        self.install_reason.setWordWrap(True)
        environment.addWidget(self.install_reason)
        self.install_output = QTextEdit()
        self.install_output.setObjectName('logOutput')
        self.install_output.setReadOnly(True)
        self.install_output.setPlaceholderText('Dependency installation output appears here.')
        self.install_output.setMinimumHeight(90)
        environment.addWidget(self.install_output)

        self._configuration_section(content_layout)
        self._licensing_section(content_layout)
        self._starter_section(content_layout)
        section = self._section(content_layout, '5. Review and build executable')
        self.build_heading = section.itemAt(0).widget()
        self.build_guidance = QLabel('Complete the relevant checks and reviews before building.')
        self.build_guidance.setWordWrap(True)
        section.addWidget(self.build_guidance)
        self.build_output = QTextEdit()
        self.build_output.setObjectName('logOutput')
        self.build_output.setReadOnly(True)
        self.build_output.setMinimumHeight(150)
        section.addWidget(self.build_output)
        build_actions = QHBoxLayout()
        self.exe_button = QPushButton('Build executable only')
        self.exe_button.setObjectName('buildAction')
        self.exe_button.clicked.connect(lambda: self.start_build('exe'))
        build_actions.addWidget(self.exe_button)
        build_actions.addStretch()
        section.addLayout(build_actions)
        self.build_button = QPushButton('Build installer')
        self.build_button.setObjectName('buildPrimary')
        self.build_button.setEnabled(False)
        self.build_button.clicked.connect(lambda: self.start_build('complete'))
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.build_button)
        close_button = QPushButton('Close')
        close_button.setObjectName('closeButton')
        close_button.clicked.connect(self.close)
        bottom.addWidget(close_button)
        content_layout.addLayout(bottom)
        content_layout.addStretch()

        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read_install_output)
        self.process.finished.connect(self._install_finished)
        self.process.errorOccurred.connect(self._install_error)
        self.build_process = QProcess(self)
        self.build_process.setProcessChannelMode(QProcess.MergedChannels)
        self.build_process.readyReadStandardOutput.connect(self._read_build_output)
        self.build_process.finished.connect(self._build_finished)
        self.build_process.errorOccurred.connect(self._build_error)
        self._build_stages = []
        self._building = False
        self._environment_checks = []
        for field in self.form_fields.values():
            if isinstance(field, QComboBox):
                field.currentIndexChanged.connect(self._settings_changed)
            else:
                field.textChanged.connect(self._settings_changed)
        self.refresh_checks()
        self._review_signature = None
        self.refresh_review()
        self.review_timer = QTimer(self)
        self.review_timer.setInterval(2000)
        self.review_timer.timeout.connect(self.refresh_review)
        self.review_timer.start()

    def _licensing_section(self, parent):
        section = self._section(parent, '3. Licensing — Review required')
        self.license_heading = section.itemAt(0).widget()
        self._set_heading_status(self.license_heading, '3. Licensing', 'Review required', False)
        key_title = QLabel('a. Trusted key review')
        key_title.setObjectName('subheading')
        section.addWidget(key_title)
        self.key_result = QLabel()
        self.key_result.setObjectName('keyStatus')
        self.key_result.setWordWrap(True)
        self.key_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        section.addWidget(self.key_result)
        self.key_guidance = QLabel('1. Open Licensing/issuer.py and select Prepare Trusted Key.\n2. Prepare and apply the production key.\n3. Recheck the key before building.')
        self.key_guidance.setObjectName('helper')
        self.key_guidance.setWordWrap(True)
        self.key_guidance.setContentsMargins(0, 12, 0, 0)
        section.addWidget(self.key_guidance)
        recheck = QPushButton('Recheck key')
        recheck.setObjectName('action')
        recheck.clicked.connect(lambda: self.refresh_review(force=True))
        section.addWidget(recheck, alignment=Qt.AlignLeft)
        issuance_title = QLabel('b. License issuance status')
        issuance_title.setObjectName('subheading')
        section.addWidget(issuance_title)
        self.issuance_widgets = [issuance_title]
        self.license_choice = QButtonGroup(self)
        for choice_id, text, detail in (
            (1, 'License already issued', 'The customer has a license signed with this production key and can import it in the POS activation window.'),
            (2, 'License not yet issued', 'After installation, the customer provides the machine ID shown in the POS activation window; issue a license for the customer to import.'),
        ):
            option = QRadioButton(text)
            self.license_choice.addButton(option, choice_id)
            section.addWidget(option)
            self.issuance_widgets.append(option)
            description = QLabel(detail)
            description.setObjectName('helper')
            description.setWordWrap(True)
            description.setIndent(24)
            section.addWidget(description)
            self.issuance_widgets.append(description)
        self.license_confirm = QCheckBox('I have reviewed the trusted key and license status for this customer.')
        self.license_confirm.setEnabled(False)
        section.addWidget(self.license_confirm)
        self.license_choice.buttonClicked.connect(self._license_status_changed)
        self.license_confirm.toggled.connect(self._review_headings)

    def _license_status_changed(self):
        self.license_confirm.setChecked(False)
        production = self.form_fields['PRODUCTION_MODE'].currentData() is True
        self.license_confirm.setEnabled((not production or self.license_choice.checkedId() > 0) and getattr(self, '_key_ok', False))
        self._review_headings()

    def _starter_section(self, parent):
        section = self._section(parent, '4. Starter data — Review required')
        self.starter_heading = section.itemAt(0).widget()
        self._set_heading_status(self.starter_heading, '4. Starter data', 'Review required', False)
        self.database_result = QLabel()
        self.database_result.setObjectName('keyStatus')
        self.database_result.setWordWrap(True)
        section.addWidget(self.database_result)
        db_button = QPushButton('Open database folder')
        db_button.setObjectName('utility')
        db_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT / 'Development/db'))))
        section.addWidget(db_button, alignment=Qt.AlignLeft)
        self.database_confirm = QCheckBox('I have reviewed the selected starter database for this customer.')
        section.addWidget(self.database_confirm)
        runtime_note = QLabel('Review the files in Development/runtime_data for this customer. Automatic checks cannot determine who owns the data.')
        runtime_note.setObjectName('helper')
        runtime_note.setWordWrap(True)
        runtime_note.setContentsMargins(0, 12, 0, 0)
        section.addWidget(runtime_note)
        runtime_button = QPushButton('Open runtime data folder')
        runtime_button.setObjectName('utility')
        runtime_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT / 'Development/runtime_data'))))
        section.addWidget(runtime_button, alignment=Qt.AlignLeft)
        self.runtime_confirm = QCheckBox('I have reviewed the starter runtime data for this customer.')
        section.addWidget(self.runtime_confirm)
        recheck_note = QLabel('Recheck the selected starter database after making changes.')
        recheck_note.setObjectName('helper')
        recheck_note.setWordWrap(True)
        recheck_note.setContentsMargins(0, 12, 0, 0)
        section.addWidget(recheck_note)
        refresh = QPushButton('Recheck database integrity')
        refresh.setObjectName('action')
        refresh.clicked.connect(self.recheck_database)
        section.addWidget(refresh, alignment=Qt.AlignLeft)
        for widget in (self.database_confirm, self.runtime_confirm):
            widget.toggled.connect(self._review_headings)
        for name in ('COMPANY_NAME', 'DATABASE_FILENAME'):
            self.form_fields[name].textChanged.connect(self._review_form_changed)
        self.form_fields['PRODUCTION_MODE'].currentIndexChanged.connect(self._review_form_changed)

    def _review_form_changed(self):
        sender = self.sender()
        if sender in (self.form_fields['COMPANY_NAME'], self.form_fields['PRODUCTION_MODE']):
            self.license_confirm.setChecked(False)
            self.runtime_confirm.setChecked(False)
        if sender in (self.form_fields['COMPANY_NAME'], self.form_fields['PRODUCTION_MODE']):
            self.license_choice.setExclusive(False)
            for button in self.license_choice.buttons():
                button.setChecked(False)
            self.license_choice.setExclusive(True)
            self._license_status_changed()
        self.database_confirm.setChecked(False)
        self.refresh_review(force=True)

    def _review_headings(self):
        config_current = (getattr(self, '_config_current', False)
                          and self.form_fields['COMPANY_NAME'].text().strip() == self.loaded_values.get('COMPANY_NAME')
                          and self.form_fields['DATABASE_FILENAME'].text().strip() == self.loaded_values.get('DATABASE_FILENAME')
                          and self.form_fields['PRODUCTION_MODE'].currentData() == self.loaded_values.get('PRODUCTION_MODE'))
        production = self.form_fields['PRODUCTION_MODE'].currentData() is True
        license_ready = (config_current and getattr(self, '_key_ok', False) and (not production or self.license_choice.checkedId() > 0)
                         and self.license_confirm.isChecked())
        starter_ready = (config_current and getattr(self, '_db_ok', False) and getattr(self, '_runtime_ok', False)
                         and self.database_confirm.isChecked() and self.runtime_confirm.isChecked())
        self._set_heading_status(self.license_heading, '3. Licensing', 'Reviewed' if license_ready else 'Review required', license_ready)
        self._set_heading_status(self.starter_heading, '4. Starter data', 'Reviewed' if starter_ready else 'Review required', starter_ready)
        self._license_ready = license_ready
        self._starter_ready = starter_ready
        if hasattr(self, 'build_button'):
            self._update_build_actions()

    def refresh_review(self, force=False):
        name = self.form_fields['DATABASE_FILENAME'].text().strip()
        db_dir = ROOT / 'Development/db'
        # Never use an untrusted filename to probe outside the database folder.
        safe = bool(name) and Path(name).name == name and '/' not in name and '\\' not in name
        db = db_dir / name if safe else db_dir / '__invalid_database_name__'
        runtime = ROOT / 'Development/runtime_data'
        key_paths = [ROOT / 'Development/src/modules/licensing/trusted_keys.py',
                     ROOT / 'Licensing/keys/test/test-public.bin', ROOT / 'Licensing/keys/production/production-public.bin']
        signatures = (review_inputs.signature(key_paths + [self.config_path]),
                      review_inputs.signature([db, Path(str(db) + '-wal'), self.config_path]),
                      review_inputs.signature([runtime, self.config_path]))
        previous = getattr(self, '_review_signature', None)
        if previous is not None:
            for old, new, checkbox in zip(previous, signatures, (self.license_confirm, self.database_confirm, self.runtime_confirm)):
                if old != new:
                    checkbox.setChecked(False)
        if not force and previous == signatures:
            return
        self._review_signature = signatures
        try:
            self._config_current = self.config_path.read_bytes() == self.config_snapshot
        except OSError:
            self._config_current = False
        if not self._config_current:
            self._config_reviewed = False
        self._update_config_status()
        try:
            production = self.form_fields['PRODUCTION_MODE'].currentData() is True
            expected_profile = 'production' if production else 'test'
            for widget in self.issuance_widgets:
                widget.setVisible(production)
            self.license_confirm.setText('I have reviewed the trusted key and license status for this customer.' if production else
                                         'I have reviewed the test key for this development build.')
            self.key_guidance.setText(f'1. Open Licensing/issuer.py and select Prepare Trusted Key.\n2. Prepare and apply the {expected_profile} key.\n3. Recheck the key before building.')
            ids, self._key_ok, detail = review_inputs.licensing(ROOT, expected_profile)
            expected = review_inputs.expected_key_id(ROOT, expected_profile)
            profile = review_inputs.trusted_key_profile(ROOT)
            detail = '\n'.join(line for line in detail.splitlines()
                               if not line.startswith(('Expected:', 'Found:')))
            found_color = '#15803d' if profile == expected_profile else '#b91c1c'
            expected_color = '#15803d' if expected else '#64748b'
            self.key_result.setText(
                f'{escape(detail)}<br><br>Expected ({expected_profile}): '
                f'<span style="color: {expected_color};">{escape(expected or "Unavailable")}</span>'
                f'<br>Found ({escape(profile or "unidentified")}): '
                f'<span style="color: {found_color};">{escape(", ".join(ids))}</span>')
            if not self._config_current:
                self.key_result.setText(self.key_result.text() + '<br>config.py changed outside the launcher; reopen it before reviewing.')
        except (OSError, ValueError, SyntaxError) as exc:
            self._key_ok = False
            self.key_result.setText('Trusted key could not be checked: ' + escape(str(exc)))
        if not self._key_ok:
            self.license_confirm.setChecked(False)
        self.license_confirm.setEnabled(self._key_ok and (not production or self.license_choice.checkedId() > 0))
        self.key_guidance.setVisible(not self._key_ok)
        self.key_result.setProperty('keyState', 'valid' if self._key_ok else 'error')
        self.key_result.style().unpolish(self.key_result)
        self.key_result.style().polish(self.key_result)
        self._runtime_ok = runtime.is_dir()
        self._update_database_result(name)
        self._review_headings()

    def _update_database_result(self, name):
        try:
            path = review_inputs.database(ROOT, name)
            self._db_ok = True
            self.database_result.setText('Starter database integrity check passed: ' + str(path))
        except (OSError, ValueError) as exc:
            self._db_ok = False
            self.database_result.setText('Starter database needs attention: ' + str(exc))
        if not self._runtime_ok:
            self.database_result.setText(self.database_result.text() + '\nRuntime data folder is missing: ' + str(ROOT / 'Development/runtime_data'))
        self.database_result.setProperty('keyState', 'valid' if self._db_ok and self._runtime_ok else 'error')
        self.database_result.style().unpolish(self.database_result)
        self.database_result.style().polish(self.database_result)
    def recheck_database(self):
        name = self.form_fields['DATABASE_FILENAME'].text().strip()
        safe = bool(name) and Path(name).name == name and '/' not in name and '\\' not in name
        db = ROOT / 'Development/db' / (name if safe else '__invalid_database_name__')
        signature = review_inputs.signature([db, Path(str(db) + '-wal'), self.config_path])
        if self._review_signature is not None and signature != self._review_signature[1]:
            self.database_confirm.setChecked(False)
        self._update_database_result(name)
        self._review_headings()

    def _configuration_section(self, parent):
        section = self._section(parent, '2. Application and client settings — Review required')
        self.config_heading = section.itemAt(0).widget()
        self._config_reviewed = False
        self._set_heading_status(self.config_heading, '2. Application and client settings', 'Review required', False)
        explanation = QLabel('Settings are shared by client builds. Review them before applying to config.py. Images selected outside the images folder are copied into it immediately.')
        explanation.setObjectName('helper')
        explanation.setWordWrap(True)
        section.addWidget(explanation)
        self.config_path = ROOT / 'Development/src/config.py'
        self.images_dir = ROOT / 'Development/src/assets/images'
        self.form_fields = {}
        groups = (
            ('Application', ('APP_VERSION', 'DEVELOPER_NAME', 'COMPANY_NAME', 'ADDRESS_LINE_1', 'ADDRESS_LINE_2', 'DATABASE_FILENAME', 'LOGIN_LOGO_FILENAME', 'PRODUCTION_MODE')),
            ('Printer', ('PRINTER_OVERRIDE', 'PRINTER_IP', 'PC_IP', 'SUBNET_MASK', 'PRINTER_PORT')),
            ('Cash drawer', ('CASH_DRAWER_OVERRIDE', 'CASH_DRAWER_PIN', 'CASH_DRAWER_TIMEOUT')),
            ('Customer display', ('CUSTOMER_DISPLAY_MODE_OVERRIDE', 'CUSTOMER_SCREEN_INDEX', 'CUSTOMER_SCREEN_WIDTH', 'CUSTOMER_SCREEN_HEIGHT')),
            ('Diagnostics and weighing', ('BARCODE_SCANNER_TRACE_ENABLED', 'VEG_KG_MANUAL_GRAMS_FALLBACK')),
            ('Static PAYNOW QR for Customer Display', ('CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE', 'CUSTOMER_DISPLAY_QR_IMAGE_FILENAME')),
            ('Dynamic PAYNOW QR generation', ('merchant_name', 'merchant_city', 'country_code', 'currency', 'paynow_proxy_type', 'paynow_proxy_value', 'paynow_proxy_suffix', 'paynow_editable_amount_indicator', 'transaction_id', 'bill_reference', 'mcc', 'logo')),
        )
        try:
            self.config_snapshot, _, self.loaded_values = config_editor.read_config(self.config_path)
            load_error = None
        except (OSError, ValueError, SyntaxError) as exc:
            self.config_snapshot, self.loaded_values = None, {}
            load_error = str(exc)
        for title, names in groups:
            heading = QLabel(title)
            heading.setObjectName('subheading')
            section.addWidget(heading)
            if title in ('Printer', 'Cash drawer', 'Customer display'):
                text = ('Automatic follows Production Mode: enabled in production and disabled in development.'
                        if title != 'Customer display' else
                        'Automatic follows Production Mode: second screen in production and same screen in development.')
                note = QLabel(text)
                note.setObjectName('helper')
                note.setWordWrap(True)
                section.addWidget(note)
            if title == 'Dynamic PAYNOW QR generation':
                note = QLabel('Use the intended customer’s PayNow details for generated QR codes, including fallback when a static image cannot be loaded. Verify the payment recipient before release.')
                note.setObjectName('helper')
                note.setWordWrap(True)
                section.addWidget(note)
            if title == 'Static PAYNOW QR for Customer Display':
                note = QLabel('Name the image for the customer and verify its payment recipient before release.')
                note.setObjectName('helper')
                note.setWordWrap(True)
                section.addWidget(note)
            form = QFormLayout()
            form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
            form.setVerticalSpacing(12)
            section.addLayout(form)
            for name in names:
                kind = config_editor.FIELDS[name]
                value = self.loaded_values.get(name)
                if kind in ('bool', 'optional_bool', 'display', 'proxy'):
                    widget = QComboBox()
                    widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                    choices = {'bool': (True, False), 'optional_bool': (None, True, False),
                               'display': (None, 'off', 'same_screen', 'second_screen'),
                               'proxy': ('UEN', 'MOBILE')}[kind]
                    for choice in choices:
                        widget.addItem('Automatic' if choice is None else str(choice), choice)
                    index = widget.findData(value)
                    if index < 0:
                        widget.addItem('Invalid existing value: ' + str(value), value)
                        index = widget.count() - 1
                    widget.setCurrentIndex(index)
                else:
                    widget = QLineEdit('' if value is None else str(value))
                self.form_fields[name] = widget
                label = {'logo': 'PAYNOW logo', 'PC_IP': 'PC IP', 'PRINTER_IP': 'Printer IP', 'mcc': 'MCC'}.get(
                    name, name.replace('_', ' ').title().replace('Qr', 'QR'))
                if name in ('LOGIN_LOGO_FILENAME', 'CUSTOMER_DISPLAY_QR_IMAGE_FILENAME', 'logo', 'DATABASE_FILENAME'):
                    row = QHBoxLayout()
                    row.addWidget(widget)
                    browse = QPushButton('Browse')
                    browse.setObjectName('utility')
                    if name == 'DATABASE_FILENAME':
                        browse.clicked.connect(self._browse_database)
                    else:
                        browse.clicked.connect(lambda checked=False, field=name: self._browse_image(field))
                    row.addWidget(browse)
                    form.addRow(label, row)
                    form.labelForField(row).setObjectName('fieldLabel')
                else:
                    form.addRow(label, widget)
                    form.labelForField(widget).setObjectName('fieldLabel')
                if name == 'CUSTOMER_DISPLAY_QR_IMAGE_FILENAME':
                    self.qr_label = form.labelForField(row)
                    self.qr_browse = browse
        self.form_fields['CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE'].currentIndexChanged.connect(self._update_qr_visibility)
        self._update_qr_visibility()
        actions = QHBoxLayout()
        self.apply_button = QPushButton('Review and apply settings')
        self.apply_button.setObjectName('action')
        self.apply_button.setEnabled(load_error is None)
        self.apply_button.clicked.connect(self.apply_settings)
        actions.addWidget(self.apply_button)
        actions.addStretch()
        section.addLayout(actions)
        if load_error:
            section.addWidget(QLabel('Could not load config.py: ' + load_error))

    def _browse_image(self, name):
        filename, _ = QFileDialog.getOpenFileName(self, 'Select image', str(self.images_dir), 'Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp);;All files (*)')
        if not filename:
            return
        source = Path(filename)
        try:
            config_editor.image_info(source)
            target = self.images_dir / source.name
            if source.resolve() != target.resolve():
                self.images_dir.mkdir(parents=True, exist_ok=True)
                with source.open('rb') as src, target.open('xb') as dst:
                    try:
                        shutil.copyfileobj(src, dst)
                    except OSError:
                        dst.close()
                        target.unlink(missing_ok=True)
                        raise
            self.form_fields[name].setText(source.name)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, 'Cannot select image', str(exc))

    def _browse_database(self):
        directory = ROOT / 'Development/db'
        filename, _ = QFileDialog.getOpenFileName(self, 'Select starter database', str(directory), 'SQLite databases (*.db)')
        if not filename:
            return
        selected = Path(filename)
        if selected.parent.resolve() != directory.resolve():
            QMessageBox.warning(self, 'Invalid database', 'Choose a database from Development/db.')
            return
        self.form_fields['DATABASE_FILENAME'].setText(selected.name)

    def _update_qr_visibility(self):
        visible = self.form_fields['CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE'].currentData() is True
        self.qr_label.setVisible(visible)
        self.qr_browse.setVisible(visible)
        self.form_fields['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME'].setVisible(visible)

    def _form_values(self):
        values = {}
        for name, widget in self.form_fields.items():
            kind = config_editor.FIELDS[name]
            if isinstance(widget, QComboBox):
                values[name] = widget.currentData()
            elif kind in ('int', 'float'):
                try:
                    values[name] = (int if kind == 'int' else float)(widget.text().strip())
                except ValueError as exc:
                    raise ValueError(f'{name} must be a valid {"integer" if kind == "int" else "number"}') from exc
            else:
                values[name] = widget.text().strip()
        return values

    def _update_config_status(self):
        try:
            current = self.config_path.read_bytes() == self.config_snapshot
        except OSError:
            current = False
        try:
            changed = self._form_values() != self.loaded_values
        except ValueError:
            changed = True
        status = ('Reload required' if not current else 'Changes not applied' if changed else
                  'Reviewed' if self._config_reviewed else 'Review required')
        self._set_heading_status(self.config_heading, '2. Application and client settings', status,
                                 current and not changed and self._config_reviewed)

    def _settings_changed(self):
        self._config_reviewed = False
        self._update_config_status()
        self._update_build_actions()

    def apply_settings(self):
        try:
            if self.config_path.read_bytes() != self.config_snapshot:
                raise ValueError('config.py changed outside the launcher; reopen it before reviewing.')
            values = config_editor.validate(self._form_values(), ROOT)
            changed = [name for name in values if values[name] != self.loaded_values[name]]
            if not changed:
                if QMessageBox.question(self, 'Confirm settings', 'Confirm that you have reviewed the existing settings?',
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
                if self.config_path.read_bytes() != self.config_snapshot:
                    raise ValueError('config.py changed outside the launcher; reopen it before reviewing.')
                self._config_reviewed = True
                self._update_config_status()
                self._update_build_actions()
                return
            message = 'Apply these settings to config.py?\n\n' + '\n'.join(f'{name}: {values[name]}' for name in changed)
            if 'DATABASE_FILENAME' in changed:
                message += '\n\nChanging the database filename can cause an upgrade to use a different database.'
            if QMessageBox.question(self, 'Confirm settings', message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
            self.config_snapshot = config_editor.apply_config(self.config_path, self.config_snapshot, values)
            self.loaded_values = values.copy()
            self._config_reviewed = True
            self._update_config_status()
            self._update_build_actions()
            QMessageBox.information(self, 'Settings', 'Settings saved to config.py.')
        except (ValueError, OSError, SyntaxError) as exc:
            self._config_reviewed = False
            self._update_config_status()
            self._update_build_actions()
            QMessageBox.warning(self, 'Cannot apply settings', str(exc))

    @staticmethod
    def _section(parent, title):
        frame = QFrame()
        frame.setObjectName('section')
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 16, 20, 16)
        heading = QLabel(title)
        heading.setObjectName('heading')
        layout.addWidget(heading)
        parent.addWidget(frame)
        return layout

    @staticmethod
    def _set_heading_status(label, title, status, ready):
        color = '#15803d' if ready else '#c25a00'
        label.setText(f'{title} — <span style="color: {color};">{status}</span>')

    def refresh_checks(self):
        checks = environment_check.check_environment()
        self._environment_checks = checks
        ready = bool(checks) and all(item.ok for item in checks)
        self._set_heading_status(self.environment_heading, '1. Build environment', 'Ready' if ready else 'Needs attention', ready)
        self.results.setPlainText('\n'.join(f'{"OK" if item.ok else "NEEDS ATTENTION"} — {item.name}: {item.detail}'
                                             for item in checks))
        missing = [str(ROOT / item) for item in environment_check.REQUIREMENTS if not (ROOT / item).is_file()]
        python_missing = not environment_check.project_python().is_file()
        reasons = (['Missing requirements file: ' + path for path in missing]
                   + (['Project Python not found: ' + str(environment_check.project_python())] if python_missing else []))
        self.install_reason.setText('\n'.join(reasons))
        self.install_button.setEnabled(not reasons)
        if hasattr(self, 'build_process'):
            self._update_build_actions()

    def _build_requirements(self, action):
        reasons = []
        checks = self._environment_checks
        relevant = [item for item in checks if not (action == 'exe' and item.name == 'Inno Setup')]
        if not relevant or any(not item.ok for item in relevant):
            reasons.append('Resolve the applicable build environment checks.')
        try:
            values = self._form_values()
            if values != self.loaded_values or self.config_path.read_bytes() != self.config_snapshot:
                reasons.append('Apply all configuration changes or reopen the launcher if config.py changed externally.')
            else:
                config_editor.validate(values, ROOT)
            if not self._config_reviewed:
                reasons.append('Review and apply the application settings.')
            if action == 'complete' and values.get('PRODUCTION_MODE') is not True:
                reasons.append('Installer unavailable in development mode.')
        except (OSError, ValueError) as exc:
            reasons.append('Configuration needs attention: ' + str(exc))
        if not getattr(self, '_license_ready', False):
            profile = 'production trusted key and license status' if self.form_fields['PRODUCTION_MODE'].currentData() is True else 'test trusted key'
            reasons.append(f'Review the {profile}.')
        if action != 'exe' and not getattr(self, '_starter_ready', False):
            reasons.append('Review the starter database and runtime data.')
        if self.process.state() != QProcess.NotRunning:
            reasons.append('Wait for dependency installation to finish.')
        return reasons

    def _update_build_actions(self):
        if not hasattr(self, 'build_process'):
            return
        production = self.form_fields['PRODUCTION_MODE'].currentData() is True
        self.exe_button.setText('Build executable only' if production else 'Build development-only executable')
        self.build_button.setText('Build installer' if production else 'Build installer — unavailable')
        reasons = {action: self._build_requirements(action) for action in ('exe', 'complete')}
        for action, button in (('exe', self.exe_button), ('complete', self.build_button)):
            button.setEnabled(not self._building and not reasons[action])
            button.setToolTip('\n'.join(reasons[action]))
        self.build_guidance.setText('Build in progress.' if self._building else
                                    ('\n'.join(reasons['complete']) if reasons['complete'] else 'Ready to build.'))

    def start_build(self, action):
        if action not in ('exe', 'complete') or self._building:
            return
        self.refresh_checks()
        self.refresh_review(force=True)
        reasons = self._build_requirements(action)
        if reasons:
            self._update_build_actions()
            QMessageBox.warning(self, 'Build not ready', '\n'.join(reasons))
            return
        self._build_stages = (['exe', 'installer'] if action == 'complete' else [action])
        self._build_action = action
        self._development_build = self.loaded_values['PRODUCTION_MODE'] is False
        self._building = True
        self.build_heading.setText('5. Review and build executable')
        self.build_output.clear()
        # Prevent edits while subprocesses are consuming the reviewed inputs.
        self._locked_sections = [frame for frame in self.findChildren(QFrame, 'section') if frame is not self.build_output.parentWidget()]
        for frame in self._locked_sections:
            frame.setEnabled(False)
        self._update_build_actions()
        self._start_next_build_stage()

    def _start_next_build_stage(self):
        stage = self._build_stages.pop(0)
        self._active_build_stage = stage
        label = 'executable' if stage == 'exe' else 'installer'
        self.build_output.append(f'Starting {label} build...')
        script = ROOT / 'Deployment/scripts' / ('build_exe.py' if stage == 'exe' else 'build_installer.py')
        self.build_process.setWorkingDirectory(str(ROOT))
        args = ['-u', '-B', str(script)]
        if stage == 'exe' and self._development_build:
            args.append('--development')
        self.build_process.start(str(environment_check.project_python()), args)

    def _read_build_output(self):
        output = bytes(self.build_process.readAllStandardOutput()).decode('utf-8', errors='replace')
        self.build_output.moveCursor(self.build_output.textCursor().End)
        self.build_output.insertPlainText(output)

    def _build_finished(self, code, status):
        self._read_build_output()
        if code != 0 or status != QProcess.NormalExit:
            self.build_output.append(f'{self._active_build_stage.capitalize()} build failed (exit {code}). Remaining steps were skipped.')
            self.build_heading.setText('5. Review and build executable — <span style="color: #b91c1c;">Failed</span>')
            self._finish_build()
        elif self._build_stages:
            self.build_output.append('Executable build completed. Starting installer step.')
            self._start_next_build_stage()
        else:
            self.build_output.append('Build completed successfully. See the output path above.')
            self._set_heading_status(self.build_heading, '5. Review and build executable', 'Success', True)
            self._finish_build()
            if self._build_action == 'complete':
                output = ROOT / 'Production/release' / f'SelvamPOS-Setup-{self.loaded_values["APP_VERSION"]}.exe'
                message = f'Installer build succeeded.\n\nInstaller: {output}'
            else:
                output = ROOT / 'Production/dist/SelvamPOS/SelvamPOS.exe'
                message = f'Executable build succeeded.\n\nExecutable: {output}'
                if self._development_build:
                    message += '\n\nDevelopment-only build; do not distribute to customers.'
            QMessageBox.information(self, 'Build succeeded', message)

    def _build_error(self, error):
        if error == QProcess.FailedToStart and self._building:
            self.build_output.append('Could not start build: ' + self.build_process.errorString())
            self.build_heading.setText('5. Review and build executable — <span style="color: #b91c1c;">Failed</span>')
            self._finish_build()

    def _finish_build(self):
        self._build_stages = []
        self._building = False
        for frame in self._locked_sections:
            frame.setEnabled(True)
        self.refresh_review(force=True)
        self._update_build_actions()

    def install_dependencies(self):
        if self.process.state() != QProcess.NotRunning:
            return
        python = environment_check.project_python()
        if not python.is_file() or not all((ROOT / item).is_file() for item in environment_check.REQUIREMENTS):
            self.refresh_checks()
            return
        self.install_output.clear()
        self.install_output.append('Installing dependencies into the project .venv...')
        self.check_button.setEnabled(False)
        self.install_button.setEnabled(False)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.start(str(python), ['-m', 'pip', 'install', '-r', str(ROOT / environment_check.REQUIREMENTS[0]),
                                        '-r', str(ROOT / environment_check.REQUIREMENTS[1])])
        self._update_build_actions()

    def _read_install_output(self):
        data = bytes(self.process.readAllStandardOutput()).decode('utf-8', errors='replace')
        self.install_output.moveCursor(self.install_output.textCursor().End)
        self.install_output.insertPlainText(data)

    def _install_finished(self, code, status):
        self._read_install_output()
        self.install_output.append(f'Installation {"completed" if code == 0 and status == QProcess.NormalExit else "failed"} (exit {code}).')
        self.check_button.setEnabled(True)
        self.refresh_checks()

    def _install_error(self, error):
        if error == QProcess.FailedToStart:
            self.install_output.append('Could not start pip: ' + self.process.errorString())
            self.check_button.setEnabled(True)
            self.refresh_checks()

    def closeEvent(self, event):
        if self._building:
            QMessageBox.warning(self, 'Build running', 'Wait for the build to finish before closing.')
            event.ignore()
            return
        if self.process.state() != QProcess.NotRunning:
            QMessageBox.warning(self, 'Installation running', 'Wait for dependency installation to finish before closing.')
            event.ignore()
            return
        super().closeEvent(event)


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    window = BuildLauncher()
    window.show()
    return app.exec_()


if __name__ == '__main__':
    sys.exit(main())
