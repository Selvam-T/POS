"""Enforce the license, login and POS creation order without launching UI itself."""

from dataclasses import dataclass
from enum import Enum

import config
from modules.licensing.trusted_keys import TrustedKeyConfigurationError, trusted_public_keys
from modules.licensing.validator import ValidationStatus, validate_license_file


class StartupStatus(str, Enum):
    READY = 'READY'
    KEY_CONFIGURATION_ERROR = 'KEY_CONFIGURATION_ERROR'
    LICENSE_REJECTED = 'LICENSE_REJECTED'
    LICENSE_CHECK_ERROR = 'LICENSE_CHECK_ERROR'
    ACTIVATION_CANCELLED = 'ACTIVATION_CANCELLED'
    ACTIVATION_ERROR = 'ACTIVATION_ERROR'
    LOGIN_CANCELLED = 'LOGIN_CANCELLED'
    LOGIN_ERROR = 'LOGIN_ERROR'
    WINDOW_ERROR = 'WINDOW_ERROR'


@dataclass(frozen=True)
class StartupResult:
    status: StartupStatus
    license_status: ValidationStatus | None = None
    window: object | None = None


def show_activation(public_keys, license_path, license_status):
    """Show activation and return True only when it accepts a verified import."""
    from PyQt5.QtWidgets import QDialog
    from modules.licensing.activation_dialog import ActivationDialog

    dialog = ActivationDialog(public_keys, license_path=license_path, initial_status=license_status)
    return dialog.exec_() == QDialog.Accepted


class StartupController:
    """Run one fail-closed startup attempt using supplied login/window callbacks."""

    def __init__(self, login, create_window, *, license_path=None, activation=show_activation,
                 key_provider=trusted_public_keys, validator=validate_license_file):
        self.login = login
        self.create_window = create_window
        self.license_path = config.LICENSE_PATH if license_path is None else license_path
        self.key_provider = key_provider
        self.validator = validator
        self.activation = activation

    def run(self):
        try:
            keys = self.key_provider()
            if not keys:
                return StartupResult(StartupStatus.KEY_CONFIGURATION_ERROR)
        except TrustedKeyConfigurationError:
            return StartupResult(StartupStatus.KEY_CONFIGURATION_ERROR)
        except Exception:
            return StartupResult(StartupStatus.LICENSE_CHECK_ERROR)
        try:
            license_result = self.validator(self.license_path, keys)
            if not isinstance(license_result.status, ValidationStatus):
                return StartupResult(StartupStatus.LICENSE_CHECK_ERROR)
        except Exception:
            return StartupResult(StartupStatus.LICENSE_CHECK_ERROR)
        if license_result.status != ValidationStatus.VALID:
            try:
                activated = self.activation(keys, self.license_path, license_result.status)
            except Exception:
                return StartupResult(StartupStatus.ACTIVATION_ERROR, license_result.status)
            if activated is not True:
                return StartupResult(StartupStatus.ACTIVATION_CANCELLED, license_result.status)
            try:
                license_result = self.validator(self.license_path, keys)
                if not isinstance(license_result.status, ValidationStatus):
                    return StartupResult(StartupStatus.LICENSE_CHECK_ERROR)
                if license_result.status != ValidationStatus.VALID:
                    return StartupResult(StartupStatus.LICENSE_REJECTED, license_result.status)
            except Exception:
                return StartupResult(StartupStatus.LICENSE_CHECK_ERROR)
        try:
            user = self.login()
        except Exception:
            return StartupResult(StartupStatus.LOGIN_ERROR)
        if user is None:
            return StartupResult(StartupStatus.LOGIN_CANCELLED)
        if (not isinstance(user, dict) or type(user.get('user_id')) is not int
                or user['user_id'] <= 0 or not isinstance(user.get('username'), str)
                or not user['username'].strip() or type(user.get('is_admin')) is not bool):
            return StartupResult(StartupStatus.LOGIN_ERROR)
        try:
            window = self.create_window(user)
            if window is None:
                return StartupResult(StartupStatus.WINDOW_ERROR)
        except Exception:
            return StartupResult(StartupStatus.WINDOW_ERROR)
        return StartupResult(StartupStatus.READY, window=window)
