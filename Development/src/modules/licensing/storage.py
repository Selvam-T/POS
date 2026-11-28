"""Validate a selected license before replacing the installed license."""

import os
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from modules.licensing.validator import MAX_LICENSE_BYTES, ValidationStatus, validate_license_bytes


class ImportStatus(str, Enum):
    IMPORTED = 'IMPORTED'
    READ_ERROR = 'READ_ERROR'
    SAVE_ERROR = 'SAVE_ERROR'
    INVALID = 'INVALID'


@dataclass(frozen=True)
class ImportResult:
    status: ImportStatus
    validation_status: ValidationStatus | None = None


def import_license(source, destination, public_keys, *, validator=validate_license_bytes):
    """Read bounded bytes, validate them, then atomically replace the destination."""
    try:
        with Path(source).open('rb') as candidate:
            data = candidate.read(MAX_LICENSE_BYTES + 1)
    except OSError:
        return ImportResult(ImportStatus.READ_ERROR)
    validation = validator(data, public_keys)
    if validation.status != ValidationStatus.VALID:
        return ImportResult(ImportStatus.INVALID, validation.status)

    destination = Path(destination)
    temporary_path = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_path = tempfile.mkstemp(prefix='.license-', suffix='.tmp', dir=destination.parent)
        with os.fdopen(descriptor, 'wb') as temporary:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, destination)
        temporary_path = None
    except OSError:
        return ImportResult(ImportStatus.SAVE_ERROR)
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
    return ImportResult(ImportStatus.IMPORTED)
