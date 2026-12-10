import json
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import config_archive


class ConfigArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = datetime(2026, 12, 10, 14, 30, 25, tzinfo=timezone.utc)

    def prepare(self, company='Anumani Trading', data=b'COMPANY_NAME = "Anumani"'):
        return config_archive.prepare_archive(
            self.root, customer_id='anu001', company_name=company, app_version='1.2.3',
            config_bytes=data, config_modified_at=self.now, archived_at=self.now,
            trusted_key_id='ed25519-test', build_id='build-1', installer_filename='Setup.exe')

    def test_first_unchanged_changed_and_customer_rename(self):
        data = b'COMPANY_NAME = "Anumani"'
        self.assertEqual(config_archive.compare(self.root, 'anu001', data)[0], 'first')
        name, meta_name, contents, metadata = self.prepare(data=data)
        (self.root / name).write_bytes(contents)
        (self.root / meta_name).write_text(json.dumps(metadata), encoding='utf-8')
        self.assertEqual(config_archive.compare(self.root, 'ANU001', data)[0], 'unchanged')
        self.assertEqual(config_archive.compare(self.root, 'ANU001', b'changed')[0], 'changed')
        self.assertEqual(config_archive.compare(self.root, 'OTHER', data)[0], 'first')
        self.assertTrue(self.prepare(company='Renamed Company')[0].startswith('Renamed_Co_'))
        self.assertEqual(metadata['customer_id'], 'ANU001')
        self.assertEqual(metadata['config_sha256'], config_archive.fingerprint(data))
        self.assertEqual(metadata['installer_status'], 'succeeded')

    def test_collision_and_corrupted_archive(self):
        name, meta_name, contents, metadata = self.prepare()
        (self.root / name).write_bytes(contents)
        (self.root / meta_name).write_text(json.dumps(metadata), encoding='utf-8')
        next_name, _, _, _ = self.prepare()
        self.assertIn('_2_config.py', next_name)
        (self.root / name).write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            config_archive.compare(self.root, 'ANU001', contents)

    def test_prepare_does_not_write(self):
        self.prepare()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_record_first_unchanged_and_changed_builds(self):
        context = {'customer_id': 'ANU001', 'company_name': 'Anumani Trading', 'app_version': '1.2.3',
                   'config_bytes': b'first', 'config_modified_at': self.now,
                   'trusted_key_id': 'key', 'build_id': str(uuid.uuid4())}
        first, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertEqual(first.read_bytes(), b'first')
        self.assertEqual(json.loads(history.read_text())['config_filename'], first.name)
        context['build_id'] = str(uuid.uuid4())
        unchanged, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertIsNone(unchanged)
        self.assertEqual(json.loads(history.read_text())['config_filename'], first.name)
        context.update(company_name='Renamed Business', config_bytes=b'second', build_id=str(uuid.uuid4()))
        changed, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertTrue(changed.name.startswith('Renamed_Bu_'))
        self.assertEqual(changed.read_bytes(), b'second')
        self.assertEqual(len(list(self.root.glob('build_*.json'))), 3)

    def test_changed_file_rejects_build_record(self):
        path = self.root / 'config.py'
        path.write_bytes(b'first')
        values = {'PRODUCTION_MODE': True, 'COMPANY_NAME': 'Test Shop', 'APP_VERSION': '1.2.3'}
        with patch.object(config_archive.review_inputs.build_exe, 'validate_production_license_key'), \
             patch.object(config_archive.review_inputs, 'expected_key_id', return_value='key'):
            context = config_archive.capture_build(self.root, path, b'first', 'test1', values)
            config_archive.verify_build_inputs(self.root, path, context)
            path.write_bytes(b'changed manually')
            with self.assertRaisesRegex(ValueError, 'changed during'):
                config_archive.verify_build_inputs(self.root, path, context)
        self.assertFalse(list(self.root.glob('*_metadata.json')))


if __name__ == '__main__':
    unittest.main()
