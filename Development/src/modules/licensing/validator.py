"""Read and verify version 1 offline licenses; contains no signing keys."""

import base64
import binascii
import hmac
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from modules.licensing.machine_id import Source, Status as MachineStatus, generate_machine_id

MAX_LICENSE_BYTES = 16384
FIELDS = frozenset({'schema_version', 'license_id', 'customer_name', 'machine_id',
                    'license_type', 'issued_at', 'expires_at', 'key_id', 'signature'})
MACHINE_ID = re.compile(r'SPOS1-(UUID|BOARD)-[0-9A-F]{64}\Z')
UTC_TIMESTAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z')


class ValidationStatus(str, Enum):
    VALID = 'VALID'
    MISSING = 'MISSING'
    MALFORMED = 'MALFORMED'
    INVALID_SIGNATURE = 'INVALID_SIGNATURE'
    UNKNOWN_KEY = 'UNKNOWN_KEY'
    MACHINE_MISMATCH = 'MACHINE_MISMATCH'
    MACHINE_ID_UNAVAILABLE = 'MACHINE_ID_UNAVAILABLE'
    EXPIRED = 'EXPIRED'
    NOT_YET_VALID = 'NOT_YET_VALID'
    UNSUPPORTED_SCHEMA = 'UNSUPPORTED_SCHEMA'
    IO_ERROR = 'IO_ERROR'


@dataclass(frozen=True)
class ValidationResult:
    status: ValidationStatus


def canonical_payload(payload):
    """UTF-8 JSON, sorted keys, no whitespace, Unicode unescaped, no signature."""
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def _timestamp(value):
    if not isinstance(value, str) or not UTC_TIMESTAMP.fullmatch(value):
        raise ValueError('Invalid UTC timestamp')
    return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def validate_license_bytes(data, public_keys, *, now=None, machine_id_factory=generate_machine_id):
    """Verify bytes with a mapping of key IDs to raw Ed25519 public key bytes."""
    def result(status):
        return ValidationResult(status)

    if not isinstance(data, bytes) or len(data) > MAX_LICENSE_BYTES:
        return result(ValidationStatus.MALFORMED)
    try:
        document = json.loads(data.decode('utf-8'), object_pairs_hook=_unique_object,
                              parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        if not isinstance(document, dict) or set(document) != FIELDS:
            return result(ValidationStatus.MALFORMED)
        if type(document['schema_version']) is not int:
            return result(ValidationStatus.MALFORMED)
        if document['schema_version'] != 1:
            return result(ValidationStatus.UNSUPPORTED_SCHEMA)
        key_id = document['key_id']
        if not isinstance(key_id, str) or not key_id or len(key_id) > 128:
            return result(ValidationStatus.MALFORMED)
        key_bytes = public_keys.get(key_id)
        if key_bytes is None:
            return result(ValidationStatus.UNKNOWN_KEY)
        signature = document['signature']
        if not isinstance(signature, str):
            return result(ValidationStatus.MALFORMED)
        signature_bytes = base64.b64decode(signature, validate=True)
        if len(signature_bytes) != 64:
            return result(ValidationStatus.MALFORMED)
        payload = {key: value for key, value in document.items() if key != 'signature'}
        Ed25519PublicKey.from_public_bytes(key_bytes).verify(signature_bytes, canonical_payload(payload))
        for key in ('license_id', 'customer_name'):
            value = document[key]
            if not isinstance(value, str) or not value.strip() or len(value) > 256:
                return result(ValidationStatus.MALFORMED)
        machine = document['machine_id']
        issued = _timestamp(document['issued_at'])
        kind, expires = document['license_type'], document['expires_at']
        if kind == 'PERPETUAL':
            if expires is not None:
                return result(ValidationStatus.MALFORMED)
        elif kind in ('TRIAL', 'DEMO'):
            expires = _timestamp(expires)
            if expires <= issued:
                return result(ValidationStatus.MALFORMED)
        else:
            return result(ValidationStatus.MALFORMED)
        if kind == 'DEMO':
            if machine is not None:
                return result(ValidationStatus.MALFORMED)
            match = None
        else:
            match = MACHINE_ID.fullmatch(machine) if isinstance(machine, str) else None
            if not match:
                return result(ValidationStatus.MALFORMED)
        current = now if now is not None else datetime.now(timezone.utc)
        if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
            raise ValueError('Clock must be timezone-aware')
        current = current.astimezone(timezone.utc)
        if current < issued:
            return result(ValidationStatus.NOT_YET_VALID)
        if kind in ('TRIAL', 'DEMO') and current >= expires:
            return result(ValidationStatus.EXPIRED)
        if kind == 'DEMO':
            return result(ValidationStatus.VALID)
        generated = machine_id_factory(source=Source(match.group(1)))
        if generated.status != MachineStatus.OK or not isinstance(generated.machine_id, str):
            return result(ValidationStatus.MACHINE_ID_UNAVAILABLE)
        if not hmac.compare_digest(generated.machine_id, machine):
            return result(ValidationStatus.MACHINE_MISMATCH)
        return result(ValidationStatus.VALID)
    except InvalidSignature:
        return result(ValidationStatus.INVALID_SIGNATURE)
    except (ValueError, TypeError, UnicodeError, binascii.Error, RecursionError):
        return result(ValidationStatus.MALFORMED)


def validate_license_file(path, public_keys, **kwargs):
    """Read at most the allowed size; never alter the license or business data."""
    try:
        with Path(path).open('rb') as license_file:
            data = license_file.read(MAX_LICENSE_BYTES + 1)
    except FileNotFoundError:
        return ValidationResult(ValidationStatus.MISSING)
    except OSError:
        return ValidationResult(ValidationStatus.IO_ERROR)
    return validate_license_bytes(data, public_keys, **kwargs)
