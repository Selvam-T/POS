"""Developer-only offline license issuer. Never include in customer builds."""

import argparse
import base64
import getpass
import hashlib
import json
import re
import sqlite3
import sys
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUED_LICENSES = ROOT / 'Licensing' / 'Issued_licenses'
sys.path.insert(0, str(ROOT / 'Development' / 'src'))

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from modules.licensing.machine_id import MachineIdResult, Status
from modules.licensing.validator import (
    MACHINE_ID, MAX_LICENSE_BYTES, ValidationResult, ValidationStatus, canonical_payload, validate_license_bytes,
)


def registry_path(path):
    path = Path(path).resolve()
    if path.is_relative_to(ROOT.resolve()) and (
        path.parent != (ROOT / 'Licensing').resolve() or path.suffix != '.db'
    ):
        raise ValueError('Registry must be a .db file directly in Licensing or outside the repository')
    return path


def private_key_path(path):
    """Permit private keys outside the repo or in the developer licensing folder."""
    path = Path(path).resolve()
    if path.is_relative_to(ROOT.resolve()) and (
        not path.is_relative_to((ROOT / 'Licensing').resolve()) or path.suffix != '.pem'
    ):
        raise ValueError('Private keys must be .pem files in Licensing or outside the repository')
    return path


def _write_new(path, data):
    with Path(path).open('xb') as output:
        output.write(data)


def provision(private_path, public_path, password):
    private_path = private_key_path(private_path)
    public_path = Path(public_path).resolve()
    if not password or len(password) < 12:
        raise ValueError('Passphrase must be at least 12 characters')
    if private_path == public_path:
        raise ValueError('Private and public key paths must differ')
    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.BestAvailableEncryption(password.encode('utf-8')))
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    _write_new(private_path, private)
    try:
        _write_new(public_path, public)
    except Exception:
        private_path.unlink(missing_ok=True)
        raise


def open_registry(path):
    path = registry_path(path)
    db = sqlite3.connect(path)
    db.execute('''CREATE TABLE IF NOT EXISTS licenses (
        license_id TEXT PRIMARY KEY, customer_name TEXT NOT NULL,
        machine_id TEXT NOT NULL, license_type TEXT NOT NULL, issued_at TEXT NOT NULL,
        expires_at TEXT, key_id TEXT NOT NULL, status TEXT NOT NULL,
        replaces_license_id TEXT, license_json BLOB NOT NULL,
        FOREIGN KEY(replaces_license_id) REFERENCES licenses(license_id))''')
    db.execute('PRAGMA foreign_keys = ON')
    return db


def _load_key(path, password):
    key = serialization.load_pem_private_key(private_key_path(path).read_bytes(),
                                             password=password.encode('utf-8'))
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError('Private key must be an Ed25519 key')
    return key


def issue(registry_path, private_path, password, *, customer, machine_id,
          license_type, expires_at, license_id=None, replaces=None, now=None):
    """Sign, self-validate and record. Export separately with export_license."""
    if license_type == 'DEMO':
        if machine_id is not None:
            raise ValueError('Demo licenses must not include a machine ID')
    elif not isinstance(machine_id, str) or not MACHINE_ID.fullmatch(machine_id):
        raise ValueError('Invalid machine ID')
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('Issue time must be timezone-aware')
    now = now.astimezone(timezone.utc).replace(microsecond=0)
    license_id = license_id or str(uuid.uuid4())
    key = _load_key(private_path, password)
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    key_id = key_id_for_public_key(public)
    payload = {'schema_version': 1, 'license_id': license_id, 'customer_name': customer,
               'machine_id': machine_id, 'license_type': license_type,
               'issued_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'expires_at': expires_at,
               'key_id': key_id}
    signature = key.sign(canonical_payload(payload))
    document = {**payload, 'signature': base64.b64encode(signature).decode('ascii')}
    data = (json.dumps(document, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    checked = validate_license_bytes(data, {key_id: public}, now=now,
        machine_id_factory=lambda **_: MachineIdResult(Status.OK, machine_id))
    if checked.status != ValidationStatus.VALID:
        raise ValueError(f'License inputs failed validation: {checked.status.value}')
    with closing(open_registry(registry_path)) as db, db:
        db.execute('''INSERT INTO licenses
          (license_id, customer_name, machine_id, license_type, issued_at, expires_at,
           key_id, status, replaces_license_id, license_json)
          VALUES (?, ?, ?, ?, ?, ?, ?, 'ISSUED', ?, ?)''',
          (license_id, customer, machine_id if machine_id is not None else '', license_type, payload['issued_at'], expires_at,
           key_id, replaces, data))
    return license_id


def lookup(registry_path, license_id):
    with closing(open_registry(registry_path)) as db:
        row = db.execute('SELECT customer_name, machine_id, license_json FROM licenses WHERE license_id = ?',
                         (license_id,)).fetchone()
    if row is None:
        raise ValueError('License ID not found in registry')
    return (row[0], row[1] or None, row[2])


def export_license(registry_path, license_id, output):
    data = lookup(registry_path, license_id)[2]
    _write_new(output, data)


def default_license_path(customer, timestamp=None, sequence=1):
    """Create a safe customer-and-local-time filename."""
    name = re.sub(r'[^A-Za-z0-9_-]+', '-', customer).strip('-_')[:64] or 'customer'
    stamp = (timestamp or datetime.now().astimezone()).strftime('%d%m%Y%H%M%S')
    suffix = f'_{sequence}' if sequence > 1 else ''
    return ISSUED_LICENSES / f'{name}_{stamp}{suffix}.lic'


def export_default_license(registry_path, license_id, customer):
    timestamp = datetime.now().astimezone()
    for sequence in range(1, 10001):
        output = default_license_path(customer, timestamp, sequence)
        try:
            export_license(registry_path, license_id, output)
            return output
        except FileExistsError:
            continue
    raise FileExistsError('No available license filename')


def key_id_for_private_key(path, password):
    key = _load_key(path, password)
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return key_id_for_public_key(public)


def key_id_for_public_key(public):
    if not isinstance(public, bytes) or len(public) != 32:
        raise ValueError('Public key must be a 32-byte Ed25519 public key')
    return 'ed25519-' + hashlib.sha256(public).hexdigest()[:32]


def check_signature_and_dates(path, public, *, now=None):
    """Check a signed license without claiming it matches the local computer."""
    key_id = key_id_for_public_key(public)
    try:
        with Path(path).open('rb') as stream:
            data = stream.read(MAX_LICENSE_BYTES + 1)
    except FileNotFoundError:
        return ValidationResult(ValidationStatus.MISSING), None
    except OSError:
        return ValidationResult(ValidationStatus.IO_ERROR), None
    try:
        candidate = json.loads(data.decode('utf-8'))
        machine = candidate.get('machine_id') if isinstance(candidate, dict) else None
    except (ValueError, UnicodeError, RecursionError):
        machine = None
    # Only use the signed ID as a placeholder for the validator's machine check;
    # the validator verifies the signature and fields before using this value.
    result = validate_license_bytes(data, {key_id: public}, now=now,
                                    machine_id_factory=lambda **_: MachineIdResult(Status.OK, machine))
    return result, machine if result.status == ValidationStatus.VALID else None


def main(argv=None):
    if argv is None and len(sys.argv) == 1:
        from components.issuer_window import launch
        return launch()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    gen = commands.add_parser('keygen', help='Generate an encrypted Ed25519 private key and raw public key')
    gen.add_argument('--private', required=True)
    gen.add_argument('--public', required=True)
    new = commands.add_parser('issue', help='Issue a license after manual customer approval')
    for name in ('registry', 'private', 'type'):
        new.add_argument('--' + name, required=True)
    new.add_argument('--output', help='Optional output path; defaults to Licensing/Issued_licenses')
    new.add_argument('--customer')
    new.add_argument('--machine-id')
    new.add_argument('--from-license', help='Reuse customer and machine ID from a registry record')
    new.add_argument('--expires-at', help='UTC timestamp YYYY-MM-DDTHH:MM:SSZ (trial or demo)')
    new.add_argument('--license-id', help='Optional unique ID; generated if omitted')
    export = commands.add_parser('export', help='Export a previously recorded license')
    export.add_argument('--registry', required=True)
    export.add_argument('--license-id', required=True)
    export.add_argument('--output', required=True)
    verify = commands.add_parser('verify', help='Verify license signature and dates')
    verify.add_argument('--license', required=True)
    verify.add_argument('--public', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'keygen':
            password = getpass.getpass('New private key passphrase (12 or more characters): ')
            if password != getpass.getpass('Confirm passphrase: '):
                raise ValueError('Passphrases do not match')
            provision(args.private, args.public, password)
            print('Encrypted private key and public key created.')
        elif args.command == 'export':
            export_license(args.registry, args.license_id, args.output)
            print('License exported.')
        elif args.command == 'verify':
            result, machine = check_signature_and_dates(args.license, Path(args.public).read_bytes())
            print(f'License status: {result.status.value}')
            if result.status == ValidationStatus.VALID:
                print(f'Recorded machine ID: {machine or "Not required (demo)"}')
            return 0 if result.status == ValidationStatus.VALID else 1
        else:
            if args.from_license:
                if args.customer or args.machine_id:
                    raise ValueError('Use either --from-license or --customer and --machine-id')
                customer, machine, _ = lookup(args.registry, args.from_license)
            else:
                if not args.customer or (args.type != 'DEMO' and not args.machine_id):
                    raise ValueError('Provide --customer and, except for DEMO, --machine-id; or use --from-license')
                customer, machine = args.customer, args.machine_id
            password = getpass.getpass('Private key passphrase: ')
            license_id = issue(args.registry, args.private, password, customer=customer,
                               machine_id=machine, license_type=args.type,
                               expires_at=args.expires_at,
                               license_id=args.license_id, replaces=args.from_license)
            try:
                if args.output:
                    output = Path(args.output)
                    export_license(args.registry, license_id, output)
                else:
                    output = export_default_license(args.registry, license_id, customer)
            except OSError:
                print(f'License {license_id} was recorded but export failed; use export to recover.', file=sys.stderr)
                return 1
            print(f'License issued and exported. License ID: {license_id}\nOutput: {output}')
        return 0
    except (OSError, ValueError, TypeError, sqlite3.Error) as exc:
        print(f'Licensing tool error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
