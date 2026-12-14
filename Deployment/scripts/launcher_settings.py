"""Build launcher settings functionality."""

import shutil
from pathlib import Path
from PyQt5.QtWidgets import (QLabel, QLineEdit, QFormLayout, QComboBox, QSizePolicy,
                             QHBoxLayout, QPushButton, QFileDialog, QMessageBox)
from . import archive_names, config_archive, config_editor


class LauncherSettings:
    def _configuration_section(self, parent):
        section = self._section(parent, '2. Application and client settings — Review required')
        self.config_heading = section.itemAt(0).widget()
        self._config_reviewed = False
        self._set_heading_status(self.config_heading, '2. Application and client settings', 'Review required', False)
        explanation = QLabel('Settings are shared by client builds. Review them before applying to config.py. Images selected outside the images folder are copied into it immediately.')
        explanation.setObjectName('helper')
        explanation.setWordWrap(True)
        section.addWidget(explanation)
        archive_heading = QLabel('Customer configuration archive')
        archive_heading.setObjectName('subheading')
        section.addWidget(archive_heading)
        archive_note = QLabel('Customer ID is developer-only archive metadata, separate from config.py and the POS application. Reuse the same ID for this customer, even if the company name changes. The ID is required for production installer builds and is entered for each session.')
        archive_note.setObjectName('helper')
        archive_note.setWordWrap(True)
        section.addWidget(archive_note)
        self.customer_id_field = QLineEdit()
        self.customer_id_field.setPlaceholderText('e.g. ANU001')
        self.customer_id_field.setMaxLength(32)
        self.customer_id_field.setToolTip('Stable identifier for customer configuration archive metadata; not written to config.py.')
        customer_form = QFormLayout()
        customer_form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        customer_form.addRow('Customer ID:', self.customer_id_field)
        customer_form.labelForField(self.customer_id_field).setObjectName('fieldLabel')
        section.addLayout(customer_form)
        self.customer_id_message = QLabel('Use 1–32 letters or digits, with hyphens or underscores after the first character.')
        self.customer_id_message.setObjectName('helper')
        self.customer_id_message.setWordWrap(True)
        section.addWidget(self.customer_id_message)
        self.customer_id_field.textChanged.connect(self._customer_id_changed)
        self.archive_check_button = QPushButton('Check saved configuration against archive')
        self.archive_check_button.setObjectName('action')
        self.archive_check_button.clicked.connect(self._check_archive)
        section.addWidget(self.archive_check_button)
        self.archive_check_result = QLabel('')
        self.archive_check_result.setObjectName('helper')
        self.archive_check_result.setWordWrap(True)
        section.addWidget(self.archive_check_result)
        self.config_path = self._root / 'Development/src/config.py'
        self.images_dir = self._root / 'Development/src/assets/images'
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
        self._add_stage_badge(section, 2)

    def _customer_id_changed(self, value):
        if hasattr(self, 'archive_check_result'):
            self.archive_check_result.clear()
        if not value.strip():
            self.customer_id_message.setText('Use 1–32 letters or digits, with hyphens or underscores after the first character.')
            return
        try:
            identifier = archive_names.customer_id(value)
            self.customer_id_message.setText(f'Archive customer ID: {identifier}.')
        except ValueError as exc:
            self.customer_id_message.setText(str(exc))

    def _check_archive(self):
        try:
            identifier = archive_names.customer_id(self.customer_id_field.text())
            status, _, previous = config_archive.compare(self._root / 'Development/client_configs',
                                                         identifier, self.config_path.read_bytes())
            messages = {'first': 'No previous archive for this customer.',
                        'changed': 'Saved config.py differs from the latest customer archive.',
                        'unchanged': 'Saved config.py matches the latest customer archive.'}
            message = messages[status]
            if previous:
                message += '\nLatest archive: ' + previous.name
            self.archive_check_result.setText(message + '\nComparison uses the saved config.py; unsaved form edits are not included.')
        except (OSError, ValueError) as exc:
            self.archive_check_result.setText('Cannot check archive: ' + str(exc))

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
        self.archive_check_result.clear()
        self._update_config_status()
        self._update_build_actions()

    def apply_settings(self):
        try:
            if self.config_path.read_bytes() != self.config_snapshot:
                raise ValueError('config.py changed outside the launcher; reopen it before reviewing.')
            values = config_editor.validate(self._form_values(), self._root)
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
