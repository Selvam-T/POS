import json
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import issuer
from modules.licensing.machine_id import MachineIdResult, Status
from modules.licensing.validator import ValidationStatus, validate_license_file

MACHINE_ID = 'SPOS1-UUID-E6C735F38B833E61AFE90DDEE3A45271C7780BDBAB3C1BA969A74B85D3F99FBE'
PASSWORD = 'test-passphrase-only'
NOW = datetime(2026, 11, 27, tzinfo=timezone.utc)


class IssuerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.private, self.public, self.db = (self.root / name for name in ('key.pem', 'pub.bin', 'registry.db'))
        issuer.provision(self.private, self.public, PASSWORD)

    def issue(self, **overrides):
        kwargs = dict(customer='Test Shop', machine_id=MACHINE_ID, license_type='TRIAL',
                      expires_at='2026-12-30T00:00:00Z',
                      license_id='test-license', now=NOW)
        kwargs.update(overrides)
        return issuer.issue(self.db, self.private, PASSWORD, **kwargs)

    def test_issue_export_validate_and_tamper(self):
        license_id = self.issue()
        path = self.root / 'test.lic'
        issuer.export_license(self.db, license_id, path)
        keys = {issuer.key_id_for_public_key(self.public.read_bytes()): self.public.read_bytes()}
        fake_machine = lambda **_: MachineIdResult(Status.OK, MACHINE_ID)
        self.assertEqual(validate_license_file(path, keys, now=NOW, machine_id_factory=fake_machine).status,
                         ValidationStatus.VALID)
        doc = json.loads(path.read_bytes())
        doc['customer_name'] = 'Changed'
        path.write_text(json.dumps(doc), encoding='utf-8')
        self.assertEqual(validate_license_file(path, keys, now=NOW, machine_id_factory=fake_machine).status,
                         ValidationStatus.INVALID_SIGNATURE)

    def test_signature_date_check_is_independent_of_local_machine(self):
        self.issue()
        path = self.root / 'check.lic'
        issuer.export_license(self.db, 'test-license', path)
        result, machine = issuer.check_signature_and_dates(path, self.public.read_bytes(), now=NOW)
        self.assertEqual(result.status, ValidationStatus.VALID)
        self.assertEqual(machine, MACHINE_ID)
        expired, machine = issuer.check_signature_and_dates(
            path, self.public.read_bytes(), now=datetime(2027, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(expired.status, ValidationStatus.EXPIRED)
        self.assertIsNone(machine)
        future, _ = issuer.check_signature_and_dates(
            path, self.public.read_bytes(), now=datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(future.status, ValidationStatus.NOT_YET_VALID)
        wrong, _ = issuer.check_signature_and_dates(path, b'x' * 32, now=NOW)
        self.assertEqual(wrong.status, ValidationStatus.UNKNOWN_KEY)
        document = json.loads(path.read_bytes())
        document['machine_id'] = 'SPOS1-UUID-' + 'B' * 64
        path.write_text(json.dumps(document), encoding='utf-8')
        tampered, machine = issuer.check_signature_and_dates(path, self.public.read_bytes(), now=NOW)
        self.assertEqual(tampered.status, ValidationStatus.INVALID_SIGNATURE)
        self.assertIsNone(machine)

    def test_demo_works_with_existing_registry_and_can_be_reexported(self):
        self.issue()
        self.issue(license_id='demo', license_type='DEMO', machine_id=None)
        self.assertEqual(issuer.lookup(self.db, 'demo')[:2], ('Test Shop', None))
        path = self.root / 'demo.lic'
        issuer.export_license(self.db, 'demo', path)
        document = json.loads(path.read_text(encoding='utf-8'))
        self.assertIsNone(document['machine_id'])
        self.assertEqual(document['license_type'], 'DEMO')
        def fail_if_queried(**_):
            self.fail('Demo validation must not query the machine')
        result = validate_license_file(path, {issuer.key_id_for_public_key(self.public.read_bytes()): self.public.read_bytes()}, now=NOW,
                                       machine_id_factory=fail_if_queried)
        self.assertEqual(result.status, ValidationStatus.VALID)
        checked, machine = issuer.check_signature_and_dates(path, self.public.read_bytes(), now=NOW)
        self.assertEqual(checked.status, ValidationStatus.VALID)
        self.assertIsNone(machine)
        with self.assertRaises(ValueError):
            self.issue(license_id='bad-demo', license_type='DEMO', machine_id=MACHINE_ID)

    def test_cli_issues_demo_without_machine_id(self):
        with patch.object(issuer, 'ISSUED_LICENSES', self.root), \
             patch('issuer.getpass.getpass', return_value=PASSWORD):
            self.assertEqual(issuer.main(['issue', '--registry', str(self.db), '--private', str(self.private),
                                          '--type', 'DEMO', '--customer', 'Demo',
                                          '--expires-at', '2099-12-31T00:00:00Z']), 0)
        document = json.loads(next(self.root.glob('*.lic')).read_text(encoding='utf-8'))
        self.assertIsNone(document['machine_id'])
        self.assertEqual(document['license_type'], 'DEMO')

    def test_duplicate_id_is_rejected_and_reissue_uses_registry(self):
        self.issue()
        with self.assertRaises(sqlite3.IntegrityError):
            self.issue()
        customer, machine, _ = issuer.lookup(self.db, 'test-license')
        self.issue(customer=customer, machine_id=machine, license_type='PERPETUAL', expires_at=None,
                   license_id='perpetual-1', replaces='test-license')
        self.assertEqual(issuer.lookup(self.db, 'perpetual-1')[:2], (customer, machine))

    def test_invalid_type_dates_key_and_password(self):
        for kwargs in (dict(license_type='ANNUAL'), dict(expires_at=None),
                       dict(expires_at='2026-11-01T00:00:00Z'), dict(machine_id='invalid')):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.issue(**kwargs)
        with self.assertRaises((ValueError, TypeError)):
            issuer.issue(self.db, self.private, 'wrong-password', customer='Test', machine_id=MACHINE_ID,
                         license_type='PERPETUAL', expires_at=None, now=NOW)
        with self.assertRaises(FileNotFoundError):
            issuer.issue(self.db, self.root / 'absent.pem', PASSWORD, customer='Test', machine_id=MACHINE_ID,
                         license_type='PERPETUAL', expires_at=None, now=NOW)

    def test_export_never_overwrites_and_can_be_recovered(self):
        self.issue()
        path = self.root / 'output.lic'
        path.write_text('existing', encoding='utf-8')
        with self.assertRaises(FileExistsError):
            issuer.export_license(self.db, 'test-license', path)
        self.assertEqual(path.read_text(), 'existing')
        issuer.export_license(self.db, 'test-license', self.root / 'recovered.lic')

    def test_provisioning_requires_encryption_and_external_key(self):
        self.assertIn(b'ENCRYPTED PRIVATE KEY', self.private.read_bytes())
        with self.assertRaises(ValueError):
            issuer.provision(issuer.ROOT / 'private.pem', self.root / 'other.pub', PASSWORD)
        with self.assertRaises(ValueError):
            issuer.provision(self.root / 'weak.pem', self.root / 'weak.pub', 'short')

    def test_registry_permitted_in_licensing_and_restricted_elsewhere_in_repository(self):
        with patch.object(issuer, 'ROOT', self.root):
            directory = self.root / 'Licensing'
            directory.mkdir()
            db = issuer.open_registry(directory / 'registry.db')
            db.close()
            self.assertTrue((directory / 'registry.db').is_file())
            with self.assertRaises(ValueError):
                issuer.open_registry(self.root / 'registry.db')
            with self.assertRaises(ValueError):
                issuer.open_registry(directory / 'registry.sqlite')

    def test_default_customer_output_is_safe_and_issued(self):
        with patch.object(issuer, 'ISSUED_LICENSES', self.root), patch('issuer.getpass.getpass', return_value=PASSWORD):
            args = ['issue', '--registry', str(self.db), '--private', str(self.private),
                    '--type', 'PERPETUAL', '--customer', '../Test Shop',
                    '--machine-id', MACHINE_ID, '--license-id', 'test/../id']
            self.assertEqual(issuer.main(args), 0)
            path = next(self.root.glob('*.lic'))
            self.assertEqual(path.parent, self.root)
            self.assertRegex(path.name, r'^Test-Shop_\d{14}\.lic$')
            self.assertTrue(path.is_file())
            second = issuer.export_default_license(self.db, 'test/../id', '../Test Shop')
            self.assertNotEqual(path, second)
            self.assertTrue(second.is_file())

    def test_customer_filename_contains_date_and_time(self):
        timestamp = datetime(2026, 11, 27, 6, 34, 11, tzinfo=timezone.utc)
        self.assertEqual(issuer.default_license_path('anumani', timestamp).name,
                         'anumani_27112026063411.lic')


if __name__ == '__main__':
    unittest.main()
