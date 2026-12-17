"""Build launcher settings functionality."""

import shutil
from pathlib import Path
from PyQt5.QtCore import QSignalBlocker, Qt
from PyQt5.QtWidgets import (QLabel, QLineEdit, QFormLayout, QComboBox, QCheckBox, QSizePolicy,
                             QHBoxLayout, QPushButton, QFileDialog, QMessageBox)
from . import archive_names, config_archive, config_editor
from .launcher_version import VersionInput

CLIENT_SETTINGS_TITLE = '2. Build and client settings'
DEVICE_SETTINGS_TITLE = '3. Devices, diagnostics and payments'


class LauncherSettings:
    def _configuration_section(self, parent):
        section = self._section(parent, CLIENT_SETTINGS_TITLE)
        section.parentWidget().setProperty('compactSubsections', True)
        self.config_heading = section.itemAt(0).widget()
        self._config_reviewed = False
        explanation = QLabel('Settings are shared by client builds. Review them before applying to config.py. Images selected outside the images folder are copied into it immediately.')
        explanation.setObjectName('helper')
        explanation.setWordWrap(True)
        section.addWidget(explanation)
        self.config_path = self._root / 'Development/src/config.py'
        self.images_dir = self._root / 'Development/src/assets/images'
        self.form_fields = {}
        self._previous_app_version = None
        self._minimum_app_version = None
        self._history_error = None
        groups = (
            ('', ('PRODUCTION_MODE', 'CUSTOMER_ID')),
            ('Application', ('DEVELOPER_NAME', 'COMPANY_NAME', 'ADDRESS_LINE_1', 'ADDRESS_LINE_2', 'DATABASE_FILENAME', 'LOGIN_LOGO_FILENAME')),
            ('Printer', ('PRINTER_ENABLED', 'PRINTER_IP', 'PC_IP', 'SUBNET_MASK', 'PRINTER_PORT')),
            ('Cash drawer', ('CASH_DRAWER_ENABLED', 'CASH_DRAWER_PIN', 'CASH_DRAWER_TIMEOUT')),
            ('Customer display', ('CUSTOMER_DISPLAY_MODE', 'CUSTOMER_SCREEN_INDEX', 'CUSTOMER_SCREEN_WIDTH', 'CUSTOMER_SCREEN_HEIGHT')),
            ('Diagnostics', ('BARCODE_SCANNER_TRACE_ENABLED',)),
            ('Weigh Scale', ('VEG_KG_MANUAL_GRAMS_FALLBACK',)),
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
            if title == 'Printer':
                section.addSpacing(12)
                self.client_settings_confirm = QCheckBox('I have reviewed the build and client settings. Apply changes.')
                self.client_settings_confirm.setEnabled(load_error is None)
                section.addWidget(self.client_settings_confirm)
                self._add_stage_badge(section, 2)
                section = self._section(parent, DEVICE_SETTINGS_TITLE)
                section.parentWidget().setProperty('compactSubsections', True)
                self.device_settings_heading = section.itemAt(0).widget()
            if title:
                if title != 'Printer':
                    self._add_subsection_divider(section)
                heading = QLabel(title)
                heading.setObjectName('subheading')
                section.addWidget(heading)
            if title == 'Application':
                self._version_controls(section)
                section.addSpacing(12)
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
            if title == 'Weigh Scale':
                note = QLabel('If no digital scale is set up, enable this setting to enter weight manually in grams in Veg Entry.')
                note.setObjectName('helper')
                note.setWordWrap(True)
                section.addWidget(note)
            form = QFormLayout()
            form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
            form.setHorizontalSpacing(18)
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
                        label = 'Automatic' if choice is None else str(choice)
                        if kind == 'display':
                            label = label.capitalize()
                        widget.addItem(label, choice)
                    index = widget.findData(value)
                    if index < 0:
                        widget.addItem('Invalid existing value: ' + str(value), value)
                        index = widget.count() - 1
                    widget.setCurrentIndex(index)
                else:
                    widget = QLineEdit('' if value is None else str(value))
                self.form_fields[name] = widget
                label = {'CUSTOMER_ID': 'Customer ID', 'logo': 'PAYNOW logo', 'PC_IP': 'PC IP',
                         'PRINTER_IP': 'Printer IP', 'mcc': 'MCC',
                         'VEG_KG_MANUAL_GRAMS_FALLBACK': 'Allow manual grams input in Veg Entry'}.get(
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
        self.customer_id_field = self.form_fields['CUSTOMER_ID']
        self.customer_id_field.setToolTip('Use a stable ID of 1–32 letters or digits. Hyphens and underscores may follow the first character.')
        self.form_fields['PRODUCTION_MODE'].currentIndexChanged.connect(self._build_mode_changed)
        self._build_mode_changed()
        self.form_fields['CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE'].currentIndexChanged.connect(self._update_qr_visibility)
        self._update_qr_visibility()
        section.addSpacing(12)
        self.device_settings_confirm = QCheckBox('I have reviewed the device, diagnostic and payment settings. Apply changes.')
        self.device_settings_confirm.setEnabled(load_error is None)
        section.addWidget(self.device_settings_confirm)
        save_hint = QLabel('Settings are saved to config.py when both Sections 2 and 3 are reviewed.')
        save_hint.setObjectName('helper')
        save_hint.setWordWrap(True)
        section.addWidget(save_hint)
        for checkbox in (self.client_settings_confirm, self.device_settings_confirm):
            checkbox.toggled.connect(self._settings_review_changed)
        if load_error:
            section.addWidget(QLabel('Could not load config.py: ' + load_error))
        self._add_stage_badge(section, 3)
        self._update_config_status()

    def _version_controls(self, section):
        self.version_input = VersionInput()
        section.addWidget(self.version_input)
        self.build_note_label = QLabel()
        self.build_note_label.setObjectName('fieldLabel')
        self.build_note_label.setProperty('releaseNoteLabel', True)
        section.addWidget(self.build_note_label)
        self.build_note_field = QLineEdit()
        self.build_note_field.setPlaceholderText('e.g. Fixed receipt printing after reconnecting the printer')
        self.build_note_label.setBuddy(self.build_note_field)
        section.addWidget(self.build_note_field)
        self.build_note_hint = QLabel()
        self.build_note_hint.setObjectName('helper')
        self.build_note_hint.setTextFormat(Qt.PlainText)
        self.build_note_hint.setWordWrap(True)
        section.addWidget(self.build_note_hint)
        self.version_input.changed.connect(self._version_changed)
        self.build_note_field.textChanged.connect(self._update_build_actions)

    def _build_mode_changed(self):
        production = self.form_fields['PRODUCTION_MODE'].currentData() is True
        self.customer_id_field.setEnabled(production)
        self.customer_id_field.setPlaceholderText('Enter Customer ID, e.g. ANU001' if production else 'No saved Customer ID')
        self.version_input.setEnabled(production)
        for widget in (self.build_note_label, self.build_note_field, self.build_note_hint):
            widget.setVisible(production)
        if not production:
            with QSignalBlocker(self.customer_id_field):
                self.customer_id_field.setText(self.loaded_values.get('CUSTOMER_ID', ''))
        self._refresh_release_history()

    def _version_changed(self):
        self._update_version_details()
        self._settings_changed()

    def _update_version_details(self):
        previous = self._previous_app_version
        version = self.version_input.refresh_preview()
        needs_reason = previous is not None and version is not None and previous != version
        self.build_note_label.setText('Version-change reason' if needs_reason else 'Build note (optional)')
        self.build_note_field.setAccessibleName(self.build_note_label.text())
        if self._history_error:
            hint = 'Build history needs attention: ' + self._history_error
        elif version is None:
            hint = 'Choose a release target from the list.'
        elif previous:
            hint = f'Last recorded Windows version for this customer: {previous}. '
            hint += ('A reason is required for the production installer.' if needs_reason else
                     'A note can be recorded for a production installer build.')
        else:
            hint = 'The note is saved in local build history after a successful production installer build.'
        self.build_note_hint.setText(hint)

    def _refresh_release_history(self):
        self._previous_app_version = None
        self._minimum_app_version = None
        self._history_error = None
        if (self.form_fields['PRODUCTION_MODE'].currentData() is True
                and self.customer_id_field.text().strip()):
            try:
                identifier = archive_names.customer_id(self.customer_id_field.text())
                self._previous_app_version, self._minimum_app_version = config_archive.windows_build_versions(
                    self._root / 'Development/client_configs', identifier)
            except (OSError, ValueError) as exc:
                self._history_error = str(exc)
        self.version_input.set_context(self.loaded_values.get('APP_VERSION'), self._previous_app_version,
                                       self._minimum_app_version, self.customer_id_field.text().strip().upper())
        self._update_version_details()
        self._update_build_actions()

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
        directory = self._root / 'Development/db'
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
        values = {'APP_VERSION': self.version_input.version()}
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
        if values['PRODUCTION_MODE'] is False:
            for name in ('CUSTOMER_ID', 'APP_VERSION'):
                values[name] = self.loaded_values.get(name, values[name])
        return values

    def _update_config_status(self):
        try:
            current = self.config_path.read_bytes() == self.config_snapshot
        except OSError:
            current = False
        for heading, title, checkbox in (
            (self.config_heading, CLIENT_SETTINGS_TITLE, self.client_settings_confirm),
            (self.device_settings_heading, DEVICE_SETTINGS_TITLE, self.device_settings_confirm),
        ):
            ready = current and checkbox.isChecked()
            status = 'Reload required' if not current else 'Reviewed' if ready else 'Review required'
            self._set_heading_status(heading, title, status, ready)

    def _settings_changed(self):
        field = self.sender()
        device_edit = field is not None and self.device_settings_heading.parentWidget().isAncestorOf(field)
        checkbox = self.device_settings_confirm if device_edit else self.client_settings_confirm
        with QSignalBlocker(checkbox):
            checkbox.setChecked(False)
        self._settings_review_changed(False)

    def _settings_review_changed(self, checked):
        if checked and self.client_settings_confirm.isChecked() and self.device_settings_confirm.isChecked():
            self._apply_reviewed_settings()
            return
        self._config_reviewed = False
        self._update_config_status()
        self._update_build_actions()

    def _clear_settings_reviews(self):
        self._config_reviewed = False
        for checkbox in (self.client_settings_confirm, self.device_settings_confirm):
            with QSignalBlocker(checkbox):
                checkbox.setChecked(False)

    def _apply_reviewed_settings(self):
        try:
            if self.config_path.read_bytes() != self.config_snapshot:
                raise ValueError('config.py changed outside the launcher; reopen it before reviewing.')
            values = config_editor.validate(self._form_values(), self._root)
            changed = [name for name in values if values[name] != self.loaded_values[name]]
            message = 'Apply these settings to config.py?\n\n' + '\n'.join(f'{name}: {values[name]}' for name in changed)
            if 'DATABASE_FILENAME' in changed:
                message += '\n\nChanging the database filename can cause an upgrade to use a different database.'
            previous_id = self.loaded_values['CUSTOMER_ID']
            if previous_id and previous_id.strip().upper() != values['CUSTOMER_ID'].upper():
                message += ('\n\nChanging the Customer ID switches the archive and Windows build history. '
                            'A successful installer build for a new ID will create a new configuration archive and JSON records. '
                            'An existing ID uses its own history.')
                if QMessageBox.warning(self, 'Change Customer ID', message,
                                       QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Ok:
                    self.customer_id_field.setText(previous_id)
                    return
            elif 'DATABASE_FILENAME' in changed:
                if QMessageBox.question(self, 'Confirm database change', message,
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    self.client_settings_confirm.setChecked(False)
                    return
            if changed:
                self.config_snapshot = config_editor.apply_config(self.config_path, self.config_snapshot, values)
                self.loaded_values = values.copy()
            self._config_reviewed = True
            self._update_version_details()
            self._update_config_status()
            self._update_build_actions()
        except (ValueError, OSError, SyntaxError) as exc:
            self._clear_settings_reviews()
            self._update_config_status()
            self._update_build_actions()
            QMessageBox.warning(self, 'Cannot apply settings', str(exc))
