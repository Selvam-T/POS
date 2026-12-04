"""License activation dialog shown during application startup."""

from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

import config
from modules.licensing.machine_id import Status as MachineStatus, generate_machine_id
from modules.licensing.storage import ImportStatus, import_license
from modules.licensing.validator import ValidationStatus


ERROR_MESSAGES = {
    ValidationStatus.MISSING: 'License file was not found.',
    ValidationStatus.MALFORMED: 'The selected file is not a valid license.',
    ValidationStatus.INVALID_SIGNATURE: 'The license could not be verified. Please contact SelvamPOS support.',
    ValidationStatus.UNKNOWN_KEY: 'The license uses an unrecognized signing key. Please contact SelvamPOS support.',
    ValidationStatus.MACHINE_MISMATCH: 'This license is for a different computer. Please contact SelvamPOS support.',
    ValidationStatus.MACHINE_ID_UNAVAILABLE: 'This computer’s machine identifier is unavailable. Please contact SelvamPOS support.',
    ValidationStatus.EXPIRED: config.LICENSE_EXPIRED_MESSAGE,
    ValidationStatus.NOT_YET_VALID: 'The license is not yet valid. Check the computer’s date and time.',
    ValidationStatus.UNSUPPORTED_SCHEMA: 'This license format is not supported. Please contact SelvamPOS support.',
    ValidationStatus.IO_ERROR: 'The license file could not be read.',
}


class ActivationDialog(QDialog):
    """Import succeeds only after verification and a successful atomic save."""

    def __init__(self, public_keys, parent=None, *, license_path=None, initial_status=None,
                 machine_id_factory=generate_machine_id, importer=import_license):
        super().__init__(parent)
        self.setWindowTitle('SelvamPOS Activation')
        self.setObjectName('activationDialog')
        self.resize(760, 360)
        stylesheet = Path(config.QSS_DIR) / 'activation.qss'
        if stylesheet.is_file():
            self.setStyleSheet(stylesheet.read_text(encoding='utf-8'))
        self.public_keys = public_keys
        self.license_path = config.LICENSE_PATH if license_path is None else license_path
        self.importer = importer

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        heading = QLabel('SelvamPOS Activation')
        heading.setObjectName('activationTitle')
        layout.addWidget(heading)

        card = QFrame()
        card.setObjectName('activationCard')
        layout.addWidget(card)
        content = QVBoxLayout(card)
        content.setContentsMargins(24, 22, 24, 22)
        content.setSpacing(12)
        instruction = QLabel('For a machine-bound license, send your machine ID to SelvamPOS support. '
                             'Import the license file you receive; demo licenses do not require a machine ID.')
        instruction.setObjectName('activationInstruction')
        instruction.setWordWrap(True)
        content.addWidget(instruction)
        machine_label = QLabel('Machine ID:')
        machine_label.setObjectName('activationFieldLabel')
        content.addWidget(machine_label)
        self.machine_id_field = QLineEdit()
        self.machine_id_field.setObjectName('activationMachineId')
        self.machine_id_field.setReadOnly(True)
        content.addWidget(self.machine_id_field)
        self.error_label = QLabel('')
        self.error_label.setObjectName('activationError')
        self.error_label.setWordWrap(True)
        self.error_label.setAccessibleName('Activation error')
        content.addWidget(self.error_label)
        content.addStretch()
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.copy_button = QPushButton('Copy activation request')
        self.import_button = QPushButton('Import license')
        self.cancel_button = QPushButton('Close')
        self.copy_button.setObjectName('activationSecondary')
        self.import_button.setObjectName('activationPrimary')
        self.cancel_button.setObjectName('activationClose')
        for button in (self.copy_button, self.import_button, self.cancel_button):
            button.setCursor(Qt.PointingHandCursor)
        buttons.addWidget(self.copy_button)
        buttons.addWidget(self.import_button)
        buttons.addWidget(self.cancel_button)
        content.addLayout(buttons)
        self.copy_button.clicked.connect(self.copy_request)
        self.import_button.clicked.connect(self.choose_license)
        self.cancel_button.clicked.connect(self.reject)

        machine = machine_id_factory()
        if machine.status == MachineStatus.OK and machine.machine_id:
            self.machine_id_field.setText(machine.machine_id)
            if initial_status not in (None, ValidationStatus.MISSING, ValidationStatus.VALID):
                self.error_label.setText(ERROR_MESSAGES.get(
                    initial_status, 'The license could not be verified. Please contact SelvamPOS support.'))
        else:
            self.copy_button.setEnabled(False)
            self.error_label.setText(ERROR_MESSAGES[ValidationStatus.MACHINE_ID_UNAVAILABLE] +
                                     ' A demo license can still be imported.')

    def copy_request(self):
        machine_id = self.machine_id_field.text()
        if machine_id:
            QApplication.clipboard().setText(f'SelvamPOS activation request\nMachine ID: {machine_id}')

    def choose_license(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Import license', '', 'License files (*.lic)')
        if path:
            self.import_selected(path)

    def import_selected(self, path):
        self.error_label.clear()
        self.import_button.setEnabled(False)
        try:
            result = self.importer(path, self.license_path, self.public_keys)
            if result.status == ImportStatus.IMPORTED:
                self.accept()
            elif result.status == ImportStatus.INVALID:
                self.error_label.setText(ERROR_MESSAGES.get(
                    result.validation_status, 'The license could not be verified. Please contact SelvamPOS support.'))
            elif result.status == ImportStatus.READ_ERROR:
                self.error_label.setText('The selected license file could not be read.')
            else:
                self.error_label.setText('The license could not be saved. Check folder permissions and try again.')
        finally:
            self.import_button.setEnabled(True)
