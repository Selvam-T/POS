"""Build launcher review functionality."""

from html import escape
from pathlib import Path
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QLabel, QPushButton, QCheckBox, QRadioButton, QButtonGroup
from . import review_inputs


class LauncherReview:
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
        db_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._root / 'Development/db'))))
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
        runtime_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._root / 'Development/runtime_data'))))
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
        db_dir = self._root / 'Development/db'
        # Never use an untrusted filename to probe outside the database folder.
        safe = bool(name) and Path(name).name == name and '/' not in name and '\\' not in name
        db = db_dir / name if safe else db_dir / '__invalid_database_name__'
        runtime = self._root / 'Development/runtime_data'
        key_paths = [self._root / 'Development/src/modules/licensing/trusted_keys.py',
                     self._root / 'Licensing/keys/development/development-public.bin', self._root / 'Licensing/keys/production/production-public.bin']
        signatures = (review_inputs.signature(key_paths + [self.config_path]),
                      review_inputs.signature([db, Path(str(db) + '-wal'), self.config_path]),
                      review_inputs.signature([runtime, self.config_path]))
        previous = getattr(self, '_review_signature', None)
        if previous is not None:
            if (getattr(self, '_building', False) and getattr(self, '_archive_context', None) is not None
                    and previous[0] != signatures[0]):
                self._archive_inconsistent = True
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
            self.archive_check_result.clear()
        self._update_config_status()
        try:
            production = self.form_fields['PRODUCTION_MODE'].currentData() is True
            expected_profile = 'production' if production else 'development'
            for widget in self.issuance_widgets:
                widget.setVisible(production)
            self.license_confirm.setText('I have reviewed the trusted key and license status for this customer.' if production else
                                         'I have reviewed the development key for this development build.')
            self.key_guidance.setText(f'1. Open Licensing/issuer.py and select Prepare Trusted Key.\n2. Prepare and apply the {expected_profile} key.\n3. Recheck the key before building.')
            ids, self._key_ok, detail = review_inputs.licensing(self._root, expected_profile)
            expected = review_inputs.expected_key_id(self._root, expected_profile)
            profile = review_inputs.trusted_key_profile(self._root)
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
            path = review_inputs.database(self._root, name)
            self._db_ok = True
            self.database_result.setText('Starter database integrity check passed: ' + str(path))
        except (OSError, ValueError) as exc:
            self._db_ok = False
            self.database_result.setText('Starter database needs attention: ' + str(exc))
        if not self._runtime_ok:
            self.database_result.setText(self.database_result.text() + '\nRuntime data folder is missing: ' + str(self._root / 'Development/runtime_data'))
        self.database_result.setProperty('keyState', 'valid' if self._db_ok and self._runtime_ok else 'error')
        self.database_result.style().unpolish(self.database_result)
        self.database_result.style().polish(self.database_result)

    def recheck_database(self):
        name = self.form_fields['DATABASE_FILENAME'].text().strip()
        safe = bool(name) and Path(name).name == name and '/' not in name and '\\' not in name
        db = self._root / 'Development/db' / (name if safe else '__invalid_database_name__')
        signature = review_inputs.signature([db, Path(str(db) + '-wal'), self.config_path])
        if self._review_signature is not None and signature != self._review_signature[1]:
            self.database_confirm.setChecked(False)
        self._update_database_result(name)
        self._review_headings()
