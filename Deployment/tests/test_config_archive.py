import json
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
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
        self.assertIsNone(config_archive.latest_archive(self.root, 'anu001'))
        name, meta_name, contents, metadata = self.prepare(data=data)
        (self.root / name).write_bytes(contents)
        (self.root / meta_name).write_text(json.dumps(metadata), encoding='utf-8')
        self.assertEqual(config_archive.latest_archive(self.root, 'anu001'), (self.root / name, metadata))
        self.assertIsNone(config_archive.latest_archive(self.root, 'OTHER'))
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
            config_archive.latest_archive(self.root, 'ANU001')

    def test_prepare_does_not_write(self):
        self.prepare()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_record_first_unchanged_and_changed_builds(self):
        context = {'customer_id': 'ANU001', 'company_name': 'Anumani Trading', 'app_version': '1.2.3',
                   'config_bytes': b'first', 'config_modified_at': self.now,
                   'trusted_key_id': 'key', 'build_id': str(uuid.uuid4())}
        first, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertEqual(first.read_bytes(), b'first')
        self.assertEqual(history.name, first.name.removesuffix('_config.py') + '_build.json')
        self.assertEqual(json.loads(history.read_text())['config_filename'], first.name)
        context['build_id'] = str(uuid.uuid4())
        unchanged, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertIsNone(unchanged)
        self.assertTrue(history.name.endswith('_2_build.json'))
        self.assertEqual(json.loads(history.read_text())['config_filename'], first.name)
        context.update(company_name='Renamed Business', config_bytes=b'second', build_id=str(uuid.uuid4()))
        changed, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertTrue(changed.name.startswith('Renamed_Bu_'))
        self.assertEqual(changed.read_bytes(), b'second')
        self.assertEqual(len(list(self.root.glob('*_build.json'))), 3)

    def test_latest_windows_version_uses_success_time_and_accepts_legacy_records(self):
        old = {'customer_id': 'ANU001', 'app_version': '2.0.0',
               'installer_status': 'succeeded', 'built_at': '2026-12-01T22:00:00Z'}
        latest = dict(old, app_version='1.0.9', platform='windows',
                      built_at='2026-12-02T07:00:00+08:00')
        records = (old, latest, dict(latest, platform='linux', built_at='2026-12-03T00:00:00Z'),
                   dict(latest, installer_status='failed', built_at='2026-12-03T00:00:00Z'),
                   dict(latest, customer_id='OTHER', app_version='4.0.0'))
        for index, record in enumerate(records):
            (self.root / f'build_{index}.json').write_text(json.dumps(record), encoding='utf-8')
        self.assertEqual(config_archive.windows_build_versions(self.root, 'anu001'), ('1.0.9', '2.0.0'))
        self.assertEqual(config_archive.windows_build_versions(self.root, 'other'), ('4.0.0', '4.0.0'))
        self.assertEqual(config_archive.windows_build_versions(self.root, 'unknown'), (None, None))
        (self.root / 'build_1.json').unlink()
        self.assertEqual(config_archive.windows_build_versions(self.root, 'anu001'), ('2.0.0', '2.0.0'))
        (self.root / 'build_1.json').write_text('{', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Cannot read build history build_1.json'):
            config_archive.windows_build_versions(self.root, 'anu001')

    def test_capture_rejects_downgrade_even_with_a_reason_and_allows_forward_rollback(self):
        path = self.root / 'config.py'
        path.write_bytes(b'reviewed config')
        directory = self.root / 'Development/client_configs'
        directory.mkdir(parents=True)
        history = {'customer_id': 'TEST1', 'installer_status': 'succeeded'}
        for day, version in ((1, '1.0.10'), (2, '1.0.8')):
            record = dict(history, app_version=version, built_at=f'2026-01-0{day}T00:00:00Z')
            (directory / f'build_{day}.json').write_text(json.dumps(record), encoding='utf-8')
        note = 'Rolled back the receipt layout to restore the previous behavior.'
        values = {'PRODUCTION_MODE': True, 'COMPANY_NAME': 'Test Shop', 'APP_VERSION': '1.0.9', 'CUSTOMER_ID': 'test1'}
        with self.assertRaisesRegex(ValueError, 'below the recorded Windows version 1.0.10'):
            config_archive.capture_build(self.root, path, b'reviewed config', values, note=note)
        values['APP_VERSION'] = '3.0.0'
        with self.assertRaisesRegex(ValueError, 'one Patch, Minor or Major bump'):
            config_archive.capture_build(self.root, path, b'reviewed config', values, note=note)
        values['APP_VERSION'] = '1.1.0'
        with patch.object(config_archive.review_inputs.build_exe, 'validate_production_license_key'), \
             patch.object(config_archive.review_inputs, 'expected_key_id', return_value='key'):
            context = config_archive.capture_build(self.root, path, b'reviewed config', values, note=note)
        self.assertEqual(context['app_version'], '1.1.0')
        self.assertEqual(context['version_change_reason'], note)

    def test_retry_links_the_archive_already_created_for_this_build(self):
        context = {'customer_id': 'ANU001', 'company_name': 'Test Store', 'app_version': '1.2.3',
                   'config_bytes': b'first', 'config_modified_at': self.now,
                   'previous_app_version': '1.2.2', 'version_change_reason': 'Fixed search',
                   'trusted_key_id': 'key', 'build_id': str(uuid.uuid4())}
        write_new = config_archive._write_new

        def fail_history(path, data):
            if path.name.endswith('_build.json'):
                raise OSError('cannot write history')
            write_new(path, data)

        with patch.object(config_archive, '_write_new', side_effect=fail_history):
            with self.assertRaisesRegex(OSError, 'cannot write history'):
                config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        first_archive, = self.root.glob('*_config.py')
        newer = dict(context, app_version='1.2.4', config_bytes=b'newer', build_id=str(uuid.uuid4()))
        config_archive.record_success(self.root, newer, 'Setup.exe', self.now + timedelta(seconds=1))
        archived, history = config_archive.record_success(self.root, context, 'Setup.exe', self.now)
        self.assertEqual(archived, first_archive)
        record = json.loads(history.read_text(encoding='utf-8'))
        self.assertEqual(record['config_filename'], first_archive.name)
        self.assertEqual(record['version_change_reason'], 'Fixed search')
        self.assertEqual(record['built_at'], '2026-12-10T14:30:25Z')
        self.assertEqual(len(list(self.root.glob('*_config.py'))), 2)
        self.assertEqual(config_archive.windows_build_versions(self.root, 'anu001'), ('1.2.4', '1.2.4'))

    def test_changed_file_rejects_build_record(self):
        path = self.root / 'config.py'
        path.write_bytes(b'first')
        (self.root / 'Development/client_configs').mkdir(parents=True)
        values = {'PRODUCTION_MODE': True, 'COMPANY_NAME': 'Test Shop', 'APP_VERSION': '1.2.3', 'CUSTOMER_ID': 'test1'}
        with patch.object(config_archive.review_inputs.build_exe, 'validate_production_license_key'), \
             patch.object(config_archive.review_inputs, 'expected_key_id', return_value='key'):
            context = config_archive.capture_build(self.root, path, b'first', values, note='First build')
            self.assertIsNone(context['previous_app_version'])
            self.assertIsNone(context['version_change_reason'])
            self.assertEqual(context['build_note'], 'First build')
            config_archive.verify_build_inputs(self.root, path, context)
            path.write_bytes(b'changed manually')
            with self.assertRaisesRegex(ValueError, 'changed during'):
                config_archive.verify_build_inputs(self.root, path, context)
        self.assertFalse(list(self.root.glob('*_metadata.json')))


if __name__ == '__main__':
    unittest.main()
