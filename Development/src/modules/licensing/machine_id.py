"""Versioned machine IDs based on Windows SMBIOS identifiers."""

import hashlib
import json
import os
import subprocess
import sys
import uuid
from dataclasses import dataclass
from enum import Enum


class Source(str, Enum):
    SYSTEM_UUID = 'UUID'
    BASEBOARD_SERIAL = 'BOARD'


class Status(str, Enum):
    OK = 'OK'
    IDENTIFIER_UNAVAILABLE = 'IDENTIFIER_UNAVAILABLE'
    QUERY_FAILED = 'QUERY_FAILED'
    UNSUPPORTED_PLATFORM = 'UNSUPPORTED_PLATFORM'


@dataclass(frozen=True)
class MachineIdResult:
    status: Status
    machine_id: str | None = None


class IdentifierQueryError(Exception):
    """The Windows identifier query could not be completed."""


class UnsupportedPlatformError(IdentifierQueryError):
    """Windows identifiers are only available on Windows."""


class WindowsIdentifierProvider:
    """Fetch both identifiers in one bounded PowerShell/CIM invocation."""

    def read(self):
        if sys.platform != 'win32':
            raise UnsupportedPlatformError()
        script = ("$ErrorActionPreference='Stop'; $u=$null; $b=$null; $ue=$false; $be=$false; "
                  "try {$u=(Get-CimInstance Win32_ComputerSystemProduct | Select-Object -First 1).UUID} catch {$ue=$true}; "
                  "try {$b=(Get-CimInstance Win32_BaseBoard | Select-Object -First 1).SerialNumber} catch {$be=$true}; "
                  "@{uuid=$u; board=$b; uuid_error=$ue; board_error=$be} | ConvertTo-Json -Compress")
        powershell = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'),
                                  'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
        try:
            result = subprocess.run(
                [powershell, '-NoProfile', '-NonInteractive', '-Command', script],
                capture_output=True, text=True, encoding='utf-8', errors='strict',
                timeout=15, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            data = json.loads(result.stdout)
            if not isinstance(data, dict):
                raise ValueError('Invalid identifier response')
            return {Source.SYSTEM_UUID: _QUERY_ERROR if data.get('uuid_error') else data.get('uuid'),
                    Source.BASEBOARD_SERIAL: _QUERY_ERROR if data.get('board_error') else data.get('board')}
        except (OSError, subprocess.SubprocessError, UnicodeError, ValueError) as exc:
            raise IdentifierQueryError() from exc


_QUERY_ERROR = object()
_PLACEHOLDERS = frozenset({
    'UNKNOWN', 'NONE', 'NULL', 'N/A', 'NA', 'NOT SPECIFIED',
    'NOT AVAILABLE', 'NOT APPLICABLE', 'DEFAULT STRING',
    'TO BE FILLED BY O.E.M.', 'TO BE FILLED BY OEM', 'SYSTEM SERIAL NUMBER',
})


def _normalize(value, source):
    if not isinstance(value, str):
        return None
    value = ' '.join(value.split()).upper()
    if not value or value in _PLACEHOLDERS:
        return None
    if source == Source.SYSTEM_UUID:
        try:
            parsed = uuid.UUID(value)
        except ValueError:
            return None
        if parsed.int in (0, (1 << 128) - 1):
            return None
        return str(parsed).upper()
    # Common firmware defaults such as 00000000 or FFFFFFFF are not unique.
    compact = ''.join(c for c in value if c.isalnum())
    if not compact or set(compact) <= {'0'} or set(compact) <= {'F'}:
        return None
    return value


def generate_machine_id(provider=None, source=None):
    """Return a result; an explicitly selected source never falls back.

    The ID is SPOS1-<source>-<SHA-256 hex>. The hash input is UTF-8 text:
    ``SelvamPOS|machine-id|1|<source>|<normalized identifier>``.
    """
    if source is not None:
        source = Source(source)
    try:
        values = (provider or WindowsIdentifierProvider()).read()
    except UnsupportedPlatformError:
        return MachineIdResult(Status.UNSUPPORTED_PLATFORM)
    except IdentifierQueryError:
        return MachineIdResult(Status.QUERY_FAILED)
    sources = (source,) if source else (Source.SYSTEM_UUID, Source.BASEBOARD_SERIAL)
    for selected in sources:
        value = values.get(selected)
        if value is _QUERY_ERROR:
            return MachineIdResult(Status.QUERY_FAILED)
        normalized = _normalize(value, selected)
        if normalized is not None:
            payload = f'SelvamPOS|machine-id|1|{selected.value}|{normalized}'
            digest = hashlib.sha256(payload.encode('utf-8')).hexdigest().upper()
            return MachineIdResult(Status.OK, f'SPOS1-{selected.value}-{digest}')
    return MachineIdResult(Status.IDENTIFIER_UNAVAILABLE)


if __name__ == '__main__':
    result = generate_machine_id()
    if result.status == Status.OK:
        print(result.machine_id)
    else:
        print(f'Machine ID unavailable ({result.status.value}). Contact SelvamPOS support.',
              file=sys.stderr)
        sys.exit(1)
