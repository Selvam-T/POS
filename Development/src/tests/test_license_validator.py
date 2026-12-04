import base64
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from modules.licensing.machine_id import MachineIdResult, Source, Status
from modules.licensing.validator import (
    MAX_LICENSE_BYTES, ValidationStatus as V, canonical_payload,
    validate_license_bytes, validate_license_file,
)

NOW = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)
ID = 'SPOS1-UUID-' + 'A' * 64


class LicenseValidatorTests(unittest.TestCase):
    def setUp(self):
        # Generated for each test; these are never deployment credentials.
        self.private = Ed25519PrivateKey.generate()
        public = self.private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.keys = {'test-key': public}
        self.payload = dict(schema_version=1, license_id='test-1', customer_name='Test Shop',
                            machine_id=ID, license_type='TRIAL', issued_at='2026-11-01T00:00:00Z',
                            expires_at='2026-12-01T00:00:00Z', key_id='test-key')
        self.sources = []

    def signed(self, payload=None):
        payload = dict(self.payload if payload is None else payload)
        signature = self.private.sign(canonical_payload(payload))
        return json.dumps({**payload, 'signature': base64.b64encode(signature).decode('ascii')}).encode()

    def machine(self, *, source):
        self.sources.append(source)
        return MachineIdResult(Status.OK, ID)

    def validate(self, data, **kwargs):
        kwargs.setdefault('now', NOW)
        kwargs.setdefault('machine_id_factory', self.machine)
        return validate_license_bytes(data, self.keys, **kwargs).status

    def test_valid_and_source_is_selected(self):
        self.assertEqual(self.validate(self.signed()), V.VALID)
        self.assertEqual(self.sources, [Source.SYSTEM_UUID])

    def test_canonical_format_is_stable_and_utf8(self):
        self.assertEqual(canonical_payload({'z': 'é', 'a': 1}),
                         '{"a":1,"z":"é"}'.encode('utf-8'))

    def test_every_payload_field_is_protected(self):
        changes = dict(schema_version=2, license_id='changed', customer_name='changed',
                       machine_id='SPOS1-UUID-' + 'B' * 64, license_type='PERPETUAL',
                       issued_at='2026-11-02T00:00:00Z', expires_at='2026-12-02T00:00:00Z',
                       key_id='other')
        data = json.loads(self.signed())
        for field, changed in changes.items():
            with self.subTest(field=field):
                modified = dict(data, **{field: changed})
                status = self.validate(json.dumps(modified).encode())
                self.assertNotEqual(status, V.VALID)
                if field not in ('schema_version', 'key_id'):
                    self.assertEqual(status, V.INVALID_SIGNATURE)

    def test_key_selection_and_wrong_key(self):
        self.assertEqual(validate_license_bytes(self.signed(), {}, now=NOW).status, V.UNKNOWN_KEY)
        other = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.assertEqual(validate_license_bytes(self.signed(), {'test-key': other}, now=NOW).status,
                         V.INVALID_SIGNATURE)
        self.keys['old-key'] = other
        self.assertEqual(self.validate(self.signed()), V.VALID)

    def test_machine_mismatch_and_unavailable(self):
        wrong = lambda **_: MachineIdResult(Status.OK, 'SPOS1-UUID-' + 'B' * 64)
        unavailable = lambda **_: MachineIdResult(Status.IDENTIFIER_UNAVAILABLE)
        self.assertEqual(self.validate(self.signed(), machine_id_factory=wrong), V.MACHINE_MISMATCH)
        self.assertEqual(self.validate(self.signed(), machine_id_factory=unavailable), V.MACHINE_ID_UNAVAILABLE)

    def test_board_source(self):
        self.payload['machine_id'] = 'SPOS1-BOARD-' + 'C' * 64
        def board(*, source):
            self.assertEqual(source, Source.BASEBOARD_SERIAL)
            return MachineIdResult(Status.OK, self.payload['machine_id'])
        self.assertEqual(self.validate(self.signed(), machine_id_factory=board), V.VALID)

    def test_demo_is_signed_expiring_and_machine_independent(self):
        self.payload.update(license_type='DEMO', machine_id=None)
        data = self.signed()
        def no_machine(**_):
            self.fail('Demo validation must not query a machine identifier')
        for machine_factory in (no_machine, lambda **_: MachineIdResult(Status.IDENTIFIER_UNAVAILABLE)):
            self.assertEqual(self.validate(data, machine_id_factory=machine_factory), V.VALID)
        self.assertEqual(self.validate(data, now=datetime(2026, 12, 1, tzinfo=timezone.utc)), V.EXPIRED)
        self.assertEqual(self.validate(data, now=datetime(2026, 10, 31, tzinfo=timezone.utc)), V.NOT_YET_VALID)
        modified = json.loads(data)
        modified['expires_at'] = '2030-01-01T00:00:00Z'
        self.assertEqual(self.validate(json.dumps(modified).encode()), V.INVALID_SIGNATURE)
        for machine in ('', ID):
            self.payload['machine_id'] = machine
            self.assertEqual(self.validate(self.signed()), V.MALFORMED)
        self.payload.update(machine_id=None, expires_at=None)
        self.assertEqual(self.validate(self.signed()), V.MALFORMED)

    def test_expiry_and_issued_boundaries(self):
        self.assertEqual(self.validate(self.signed(), now=datetime(2026, 12, 1, tzinfo=timezone.utc)), V.EXPIRED)
        self.assertEqual(self.validate(self.signed(), now=datetime(2026, 10, 31, tzinfo=timezone.utc)), V.NOT_YET_VALID)
        self.assertEqual(self.validate(self.signed(), now=datetime(2026, 11, 1, tzinfo=timezone.utc)), V.VALID)

    def test_perpetual_and_invalid_dates_types(self):
        self.payload.update(license_type='PERPETUAL', expires_at=None)
        self.assertEqual(self.validate(self.signed(), now=datetime(2099, 1, 1, tzinfo=timezone.utc)), V.VALID)
        self.payload['expires_at'] = '2026-12-01T00:00:00Z'
        self.assertEqual(self.validate(self.signed()), V.MALFORMED)
        self.payload.update(license_type='TRIAL', expires_at=None)
        self.assertEqual(self.validate(self.signed()), V.MALFORMED)
        self.payload.update(license_type='TRIAL', expires_at='2026-10-01T00:00:00Z')
        self.assertEqual(self.validate(self.signed()), V.MALFORMED)
        self.payload['license_type'] = 'ANNUAL'
        self.assertEqual(self.validate(self.signed()), V.MALFORMED)

    def test_invalid_files_and_schema(self):
        for data in (b'', b'\xff', b'{}', b'x' * (MAX_LICENSE_BYTES + 1),
                     b'{"schema_version":1,"schema_version":1}'):
            with self.subTest(data=data[:20]):
                self.assertEqual(self.validate(data), V.MALFORMED)
        self.payload['schema_version'] = 2
        self.assertEqual(self.validate(self.signed()), V.UNSUPPORTED_SCHEMA)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'license.lic'
            self.assertEqual(validate_license_file(path, self.keys).status, V.MISSING)
            self.payload['schema_version'] = 1
            path.write_bytes(self.signed())
            self.assertEqual(validate_license_file(path, self.keys, now=NOW,
                                                   machine_id_factory=self.machine).status, V.VALID)
            self.payload['schema_version'] = 2
            path.write_bytes(self.signed())
            self.assertEqual(validate_license_file(path, self.keys, now=NOW).status, V.UNSUPPORTED_SCHEMA)
            self.assertEqual(validate_license_file(Path(temp), self.keys).status, V.IO_ERROR)


if __name__ == '__main__':
    unittest.main()
