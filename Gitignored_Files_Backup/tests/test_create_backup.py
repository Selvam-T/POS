from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'create_backup.py'
spec = importlib.util.spec_from_file_location('private_backup', SCRIPT)
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class BackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='spos-backup-tests-')
        self.root = Path(temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(Path(tempfile.gettempdir()).resolve()))
        self.addCleanup(temp.cleanup)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True, capture_output=True)
        (self.root / '.gitignore').write_bytes((SCRIPT.parents[1] / '.gitignore').read_bytes())
        self.write('Development/src/config.py',
                   'DATABASE_FILENAME = "example.db"\nraise AssertionError("do not execute config")\n')
        database = self.root / 'Development/db/example.db'
        database.parent.mkdir(parents=True)
        with closing(sqlite3.connect(database)) as connection:
            connection.execute('CREATE TABLE example (value TEXT)')
            connection.execute("INSERT INTO example VALUES ('preserved')")
            connection.commit()
        self.database = database
        self.write('Development/license/license.lic', 'signed-license-placeholder')
        self.write('Database_admin/config/.env', 'LOCAL_SETTING=private-value\n')
        self.write('Development/client_configs/client_config.py', 'CLIENT_SETTING = 1\n')
        self.write('Development/client_configs/client_metadata.json', '{}')
        self.write('Database_admin/data/imports/products.csv', 'product_code,name\n1,Example\n')
        self.write('Licensing/keys/development/development-private.pem', 'encrypted-key-placeholder')
        self.write('Licensing/keys/development/development-public.bin', 'public-key-placeholder')
        self.write('Licensing/passphrases.md', 'test-only passphrase placeholder')
        self.write('Licensing/Issued_licenses/customer.lic', 'issued-license-placeholder')
        self.write('Development/runtime_data/json/settings.json', '{"public":true}')
        self.write('Development/live_logs/error.log', 'runtime log')
        self.write('.pytest_cache/state.json', '{}')

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        return path

    def test_curated_export_and_checksums_exclude_public_runtime_and_outputs(self):
        destination, manifest = backup.create_backup(self.root)
        names = {record['path'] for record in manifest['files']}
        self.assertIn('Licensing/passphrases.md', names)
        self.assertEqual((destination / 'Licensing/passphrases.md').read_text(encoding='utf-8'),
                         'test-only passphrase placeholder')
        self.assertIn('Development/db/example.db', names)
        self.assertIn('Development/license/license.lic', names)
        self.assertIn('Development/client_configs/client_config.py', names)
        self.assertFalse(any('runtime_data' in name or 'cache' in name or 'live_logs' in name for name in names))
        for record in manifest['files']:
            self.assertEqual(backup.fingerprint(destination / record['path']), record['sha256'])
        self.assertTrue(any('production-private.pem' in name for name in manifest['missing_optional']))
        self.assertEqual(destination, self.root / 'Gitignored_Files_Backup/exports/POS_dev-private')
        self.assertEqual(backup.ignored_paths(self.root, ['Development/runtime_data/json/settings.json']), set())

    def test_database_snapshot_includes_committed_wal_and_closes_handles(self):
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute('PRAGMA journal_mode=WAL')
            connection.execute('PRAGMA wal_autocheckpoint=0')
            connection.execute("INSERT INTO example VALUES ('committed WAL')")
            connection.commit()
            self.assertGreater(Path(str(self.database) + '-wal').stat().st_size, 0)
            destination, _ = backup.create_backup(self.root)
        copied = destination / 'Development/db/example.db'
        with closing(sqlite3.connect(copied)) as connection:
            self.assertEqual(connection.execute('SELECT value FROM example ORDER BY rowid').fetchall(),
                             [('preserved',), ('committed WAL',)])
        self.assertFalse(Path(str(copied) + '-wal').exists())
        self.assertFalse(Path(str(copied) + '-shm').exists())
        self.assertTrue(self.database.is_file())

    def test_repeat_run_overwrites_fixed_export_and_removes_stale_files(self):
        destination, _ = backup.create_backup(self.root)
        (destination / 'stale.txt').write_text('stale')
        (self.root / 'Licensing/Issued_licenses/customer.lic').unlink()
        self.write('Database_admin/config/.env', 'LOCAL_SETTING=updated\n')
        second, _ = backup.create_backup(self.root)
        self.assertEqual(destination, second)
        self.assertFalse((second / 'stale.txt').exists())
        self.assertFalse((second / 'Licensing/Issued_licenses/customer.lic').exists())
        self.assertEqual((second / 'Database_admin/config/.env').read_text(), 'LOCAL_SETTING=updated\n')
        self.assertEqual([path.name for path in second.parent.iterdir()], [backup.BACKUP_NAME])

    def test_copy_failure_keeps_previous_export_and_source_files(self):
        destination, _ = backup.create_backup(self.root)
        original = (destination / 'manifest.json').read_bytes()
        with patch.object(backup.shutil, 'copy2', side_effect=OSError('simulated copy failure')):
            with self.assertRaises(OSError):
                backup.create_backup(self.root)
        self.assertEqual((destination / 'manifest.json').read_bytes(), original)
        self.assertTrue((self.root / 'Database_admin/config/.env').is_file())
        self.assertFalse((destination.parent / '.backup.lock').exists())

    def test_publish_failure_restores_previous_export(self):
        destination, _ = backup.create_backup(self.root)
        original = (destination / 'manifest.json').read_bytes()
        real_move = backup.move_slot

        def fail_publish(root, source, target):
            if source == '.staging':
                raise OSError('simulated publish failure')
            return real_move(root, source, target)

        with patch.object(backup, 'move_slot', side_effect=fail_publish):
            with self.assertRaises(OSError):
                backup.create_backup(self.root)
        self.assertEqual((destination / 'manifest.json').read_bytes(), original)
        self.assertFalse((destination.parent / '.previous').exists())

    def test_missing_required_database_fails_without_creating_empty_source(self):
        self.database.unlink()
        with self.assertRaisesRegex(ValueError, 'Required database is missing'):
            backup.create_backup(self.root)
        self.assertFalse(self.database.exists())
        self.assertFalse(backup.export_slot(self.root, backup.BACKUP_NAME).exists())

    def test_unignored_input_or_output_is_rejected(self):
        gitignore = self.root / '.gitignore'
        original = gitignore.read_text()
        gitignore.write_text(original + '\n!Database_admin/config/.env\n')
        with self.assertRaisesRegex(ValueError, 'no longer Gitignored'):
            backup.create_backup(self.root)
        gitignore.write_text(original + '\n!/Gitignored_Files_Backup/exports/POS_dev-private/\n'
                                       '!/Gitignored_Files_Backup/exports/POS_dev-private/**\n')
        with self.assertRaisesRegex(ValueError, 'must be Gitignored'):
            backup.create_backup(self.root)

    def test_unsafe_paths_and_concurrent_backup_are_rejected(self):
        for relative in ('../outside', self.root.parent):
            with self.assertRaises(ValueError):
                backup.safe_path(self.root, relative)
        with self.assertRaises(ValueError):
            backup.remove_slot(self.root, '../outside')
        lock = self.write('Gitignored_Files_Backup/exports/.backup.lock', 'existing process')
        with self.assertRaisesRegex(ValueError, 'Another backup'):
            backup.create_backup(self.root)
        self.assertEqual(lock.read_text(), 'existing process')


if __name__ == '__main__':
    unittest.main()
