import base64
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from modules.licensing import trusted_keys
from modules.licensing.machine_id import MachineIdResult, Status
from modules.licensing.validator import ValidationStatus, canonical_payload, validate_license_bytes


class TrustedKeysTests(unittest.TestCase):
    def test_empty_configuration_fails_closed(self):
        with patch.object(trusted_keys, '_PUBLIC_KEYS_HEX', {}):
            with self.assertRaises(trusted_keys.TrustedKeyConfigurationError):
                trusted_keys.trusted_public_keys()

    def test_invalid_configuration_is_rejected(self):
        for mapping in ({'test': 'zz' * 32}, {'test': 'ab'}, {'': 'ab' * 32},
                        {'test': 'ab ' * 21 + 'a'}):
            with self.subTest(mapping=mapping), patch.object(trusted_keys, '_PUBLIC_KEYS_HEX', mapping):
                with self.assertRaises(trusted_keys.TrustedKeyConfigurationError):
                    trusted_keys.trusted_public_keys()

    def test_mapping_verifies_fixture_and_cannot_be_changed(self):
        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        machine = 'SPOS1-UUID-' + 'A' * 64
        payload = {'schema_version': 1, 'license_id': 'test', 'customer_name': 'Test',
                   'machine_id': machine, 'license_type': 'PERPETUAL',
                   'issued_at': '2026-01-01T00:00:00Z', 'expires_at': None, 'key_id': 'test-key'}
        signature = base64.b64encode(private.sign(canonical_payload(payload))).decode('ascii')
        data = json.dumps({**payload, 'signature': signature}).encode('utf-8')
        with patch.object(trusted_keys, '_PUBLIC_KEYS_HEX', {'test-key': public.hex()}):
            keys = trusted_keys.trusted_public_keys()
            with self.assertRaises(TypeError):
                keys['other'] = public
            result = validate_license_bytes(data, keys, now=datetime(2026, 11, 30, tzinfo=timezone.utc),
                machine_id_factory=lambda **_: MachineIdResult(Status.OK, machine))
            self.assertEqual(result.status, ValidationStatus.VALID)


if __name__ == '__main__':
    unittest.main()
