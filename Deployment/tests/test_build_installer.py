import hashlib
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_installer as installer


class InstallerBuildTests(unittest.TestCase):
    def test_license_directory_is_writable_preserved_and_not_seeded(self):
        template = installer.INSTALLER_SCRIPT.read_text(encoding='utf-8')
        directories = template.split('[Dirs]', 1)[1].split('[Files]', 1)[0]
        entry = next(line for line in directories.splitlines() if line.startswith('Name: "{app}\\license"'))
        self.assertIn('Permissions: users-modify', entry)
        self.assertIn('uninsneveruninstall', entry)
        files = template.split('[Files]', 1)[1].split('[Icons]', 1)[0]
        self.assertNotIn('{app}\\license', files)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'src'
        self.source.mkdir()
        self.config = self.source / 'config.py'
        self.config.write_text('APP_VERSION = "1.2.3"\nDEVELOPER_NAME = "Developer"\n'
                               'PRODUCTION_MODE = True\nDATABASE_FILENAME = "Starter.db"\n')
        self.app = self.root / 'app'
        (self.app / '_internal').mkdir(parents=True)
        self.exe = self.app / 'SelvamPOS.exe'
        self.exe.write_bytes(b'executable')
        self.library = self.app / '_internal' / 'library.dll'
        self.library.write_bytes(b'library')
        patcher = patch.object(installer.build_exe, 'SOURCE', self.source)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.metadata = {
            'app_version': '1.2.3', 'production_mode': True,
            'source_sha256': installer.build_exe.source_digest(),
            'executable_sha256': hashlib.sha256(self.exe.read_bytes()).hexdigest(),
            'package_sha256': installer.build_exe.package_digest(self.app),
        }
        self.write_manifest()

    def write_manifest(self):
        (self.app / 'build_metadata.json').write_text(json.dumps(self.metadata))

    def test_matching_production_package_is_accepted(self):
        version, _ = installer.validate_package(self.app, self.config)
        self.assertEqual(version, '1.2.3')
        self.assertEqual(installer.database_filename(self.config), 'Starter.db')

    def test_development_wrong_version_and_old_manifests_are_rejected(self):
        for change in ({'production_mode': False}, {'app_version': '1.2.2'},
                       {'package_sha256': None}, {'source_sha256': 'stale'}):
            with self.subTest(change=change):
                original = self.metadata.copy()
                self.metadata.update(change)
                self.write_manifest()
                with self.assertRaises(ValueError):
                    installer.validate_package(self.app, self.config)
                self.metadata = original

    def test_changed_executable_or_internal_library_is_rejected(self):
        for path in (self.exe, self.library):
            original = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                installer.validate_package(self.app, self.config)
            path.write_bytes(original)

    def test_changed_source_and_missing_manifest_are_rejected(self):
        self.config.write_text(self.config.read_text() + '# changed\n')
        with self.assertRaises(ValueError):
            installer.validate_package(self.app, self.config)
        (self.app / 'build_metadata.json').unlink()
        with self.assertRaises(ValueError):
            installer.validate_package(self.app, self.config)

    def test_database_snapshot_contains_committed_wal_transactions(self):
        source = self.root / 'live.db'
        destination = self.root / 'seed' / 'snapshot.db'
        with closing(sqlite3.connect(source)) as connection:
            connection.execute('PRAGMA journal_mode=WAL')
            connection.execute('PRAGMA wal_autocheckpoint=0')
            connection.execute('CREATE TABLE example (value TEXT)')
            connection.execute("INSERT INTO example VALUES ('committed')")
            connection.commit()
            self.assertGreater(Path(str(source) + '-wal').stat().st_size, 0)
            installer.snapshot_database(source, destination)
        with closing(sqlite3.connect(destination)) as snapshot:
            self.assertEqual(snapshot.execute('SELECT value FROM example').fetchone(), ('committed',))
        self.assertFalse(Path(str(destination) + '-wal').exists())
        self.assertFalse(Path(str(destination) + '-shm').exists())

    def test_missing_database_does_not_create_empty_source(self):
        source = self.root / 'missing.db'
        with self.assertRaises(ValueError):
            installer.snapshot_database(source, self.root / 'snapshot.db')
        self.assertFalse(source.exists())

    def test_runtime_staging_preserves_nested_files_and_excludes_placeholders(self):
        source = self.root / 'runtime'
        (source / 'json' / 'nested').mkdir(parents=True)
        (source / '.gitkeep').write_bytes(b'')
        (source / 'json' / '.gitkeep').write_bytes(b'')
        (source / 'json' / 'nested' / 'settings.json').write_bytes(b'{}')
        destination = self.root / 'seed'
        installer.copy_runtime_data(source, destination)
        self.assertEqual((destination / 'json' / 'nested' / 'settings.json').read_bytes(), b'{}')
        self.assertEqual(list(destination.rglob('.gitkeep')), [])

    def test_invalid_database_filename_and_compiler_fail_clearly(self):
        self.config.write_text('DATABASE_FILENAME = "../escape.db"')
        with self.assertRaises(ValueError):
            installer.database_filename(self.config)
        with self.assertRaises(ValueError):
            installer.find_compiler(self.root / 'missing-iscc.exe')

    @unittest.skipUnless(sys.platform == 'win32', 'Tests exclusive Windows installer publishing')
    def test_no_replace_keeps_an_installer_that_appeared_during_the_build(self):
        stage = self.root / 'stage'
        (stage / 'output').mkdir(parents=True)
        artifact = stage / 'output/SelvamPOS-Setup-1.2.3.exe'
        artifact.write_bytes(b'new installer')
        production = self.root / 'Production'
        target = production / 'release' / artifact.name
        target.parent.mkdir(parents=True)
        target.write_bytes(b'existing installer')
        with patch.object(installer, 'PRODUCTION', production), \
             patch.object(installer, 'find_compiler'), \
             patch.object(installer, 'prepare_inputs', return_value=(stage, '1.2.3', 'Starter.db')), \
             patch.object(installer, 'compile_installer'), \
             patch.object(installer, 'validate_package', return_value=('1.2.3', self.metadata)):
            with self.assertRaisesRegex(ValueError, 'An installer already exists'):
                installer.build(replace=False)
            self.assertEqual(target.read_bytes(), b'existing installer')
            installer.build()
        self.assertEqual(target.read_bytes(), b'new installer')
        self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == '__main__':
    unittest.main()
