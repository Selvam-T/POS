import json
import os
import sys
import unittest
import tempfile
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QProcess
import build_launcher
from scripts import config_archive
from scripts.launcher_version import VersionInput


class BuildLauncherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @staticmethod
    def build_context(window, **fields):
        return {'app_version': window.loaded_values['APP_VERSION'], 'previous_app_version': None, **fields}

    def test_release_choices_always_use_the_same_baseline(self):
        version = VersionInput()
        self.addCleanup(version.close)
        version.set_context('1.0.1', '1.0.1', '1.0.1', 'TEST')
        self.assertFalse(version.choice.isEditable())
        self.assertEqual(version.choice.count(), 4)
        for target in ('2.0.0', '1.0.2', '1.1.0', '1.0.1'):
            version.choice.setCurrentIndex(version.choice.findData(target))
            self.assertEqual(version.version(), target)
            self.assertIn(target, version.refresh_preview())
        self.assertEqual(version.choice.findData('3.0.0'), -1)

    def test_release_choices_respect_bounds_and_first_build(self):
        version = VersionInput()
        self.addCleanup(version.close)
        version.set_context('65535.0.1', None, None, 'TEST')
        self.assertEqual(version.choice.count(), 1)
        self.assertEqual(version.version(), '65535.0.1')
        version.set_context('65535.0.1', '65535.0.1', '65535.0.1', 'TEST')
        self.assertEqual(version.choice.count(), 3)
        self.assertEqual(version.choice.findData('65536.0.0'), -1)

    def test_legacy_config_saves_customer_id_and_confirms_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            source = (build_launcher.ROOT / 'Development/src/config.py').read_bytes()
            config.write_bytes(b''.join(line for line in source.splitlines(keepends=True)
                                        if not line.startswith(b'CUSTOMER_ID =')))
            original, _, values = build_launcher.config_editor.read_config(config)
            build_launcher.config_editor.apply_config(config, original, dict(values, PRODUCTION_MODE=True))
            archive = root / 'Development/client_configs'
            archive.mkdir(parents=True)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
                 patch.object(build_launcher.config_editor, 'validate', side_effect=lambda values, _: values), \
                 patch.object(QMessageBox, 'warning', return_value=QMessageBox.Cancel) as warning:
                window = build_launcher.BuildLauncher()
                self.assertEqual(window.customer_id_field.text(), '')
                self.assertIn('Enter Customer ID', window.customer_id_field.placeholderText())
                window.customer_id_field.setText('ANU001')
                window.client_settings_confirm.setChecked(True)
                window.device_settings_confirm.setChecked(True)
                warning.assert_not_called()
                window.close()
                window = build_launcher.BuildLauncher()
                self.assertEqual(window.customer_id_field.text(), 'ANU001')
                saved = config.read_bytes()
                window.customer_id_field.setText('ANU002')
                window.client_settings_confirm.setChecked(True)
                window.device_settings_confirm.setChecked(True)
                self.assertEqual(window.customer_id_field.text(), 'ANU001')
                self.assertEqual(config.read_bytes(), saved)
                self.assertIn('new configuration archive', warning.call_args.args[2])
                warning.return_value = QMessageBox.Ok
                window.customer_id_field.setText('ANU002')
                window.client_settings_confirm.setChecked(True)
                self.assertEqual(build_launcher.config_editor.read_config(config)[2]['CUSTOMER_ID'], 'ANU002')
                self.assertEqual(list(archive.iterdir()), [])
                mode = window.form_fields['PRODUCTION_MODE']
                mode.setCurrentIndex(mode.findData(False))
                self.assertFalse(window.customer_id_field.isEnabled())
                self.assertFalse(window.version_input.isEnabled())
                self.assertTrue(window.build_note_field.isHidden())
                self.assertEqual(window._form_values()['CUSTOMER_ID'], 'ANU002')
                window.close()

    def test_results_and_disabled_build(self):
        result = [build_launcher.environment_check.Check('Dependencies', False, 'Missing package')]
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=result):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            self.assertIn('NEEDS ATTENTION', window.results.toPlainText())
            self.assertIn('Missing package', window.results.toPlainText())
            self.assertIn('Needs attention', window.environment_heading.text())
            self.assertFalse(window.build_button.isEnabled())
            self.assertEqual(set(window.stage_badges), {1, 2, 3, 4, 5, 6})
            self.assertIn('Pending review', window.stage_badges[1].text())
            self.assertIn('Pending build', window.stage_badges[6].text())
            self.assertIs(window.customer_id_field.parentWidget(), window.config_heading.parentWidget())
            self.assertIs(window.form_fields['PRINTER_IP'].parentWidget(), window.device_settings_heading.parentWidget())
            self.assertIs(window.client_settings_confirm.parentWidget(), window.config_heading.parentWidget())
            self.assertIs(window.device_settings_confirm.parentWidget(), window.device_settings_heading.parentWidget())

    def test_missing_requirements_disables_install(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            python = root / 'python.exe'
            python.touch()
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'project_python', return_value=python), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
                window = build_launcher.BuildLauncher()
                self.assertFalse(window.install_button.isEnabled())
                self.assertIn('Development', window.install_reason.text())
                self.assertIn('requirements.txt', window.install_reason.text())
                with patch.object(window.process, 'start') as start:
                    window.install_dependencies()
                    start.assert_not_called()
                window.close()

    def test_install_dependencies_uses_root_requirements(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            guide = build_launcher.environment_check.GUIDE_REQUIREMENTS
            for relative in (*build_launcher.environment_check.REQUIREMENTS, guide):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            python = root / 'python.exe'
            python.touch()
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'project_python', return_value=python), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
                window = build_launcher.BuildLauncher()
                self.addCleanup(window.close)
                with patch.object(window.process, 'start') as start:
                    window.install_dependencies()
                    start.assert_called_once_with(str(python),
                                                  ['-m', 'pip', 'install', '-r', str(root / 'requirements.txt'),
                                                   '-r', str(root / guide)])

    def test_static_qr_selector_follows_mode(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            choice = window.form_fields['CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE']
            choice.setCurrentIndex(choice.findData(False))
            self.assertTrue(window.form_fields['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME'].isHidden())
            self.assertTrue(window.qr_browse.isHidden())
            choice.setCurrentIndex(choice.findData(True))
            self.assertFalse(window.form_fields['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME'].isHidden())
            self.assertFalse(window.qr_browse.isHidden())

    def test_database_recheck_does_not_recheck_licensing(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            with patch.object(build_launcher.review_inputs, 'licensing') as licensing, \
                 patch.object(build_launcher.review_inputs, 'database', return_value=Path('starter.db')) as database:
                window.recheck_database()
                database.assert_called_once()
                licensing.assert_not_called()

    def test_invalid_numeric_input_is_rejected(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            window.form_fields['PRINTER_PORT'].setText('invalid')
            with self.assertRaisesRegex(ValueError, 'PRINTER_PORT'):
                window._form_values()

    def test_apply_from_window_validates_and_saves_to_temporary_config(self):
        original_root = build_launcher.ROOT
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            shutil.copy2(original_root / 'Development/src/config.py', config)
            original, _, values = build_launcher.config_editor.read_config(config)
            build_launcher.config_editor.apply_config(config, original, dict(values, PRODUCTION_MODE=True))
            db = root / 'Development/db' / values['DATABASE_FILENAME']
            db.parent.mkdir(parents=True)
            db.touch()
            images = root / 'Development/src/assets/images'
            images.mkdir(parents=True)
            for name in (values['LOGIN_LOGO_FILENAME'], values['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME']):
                shutil.copy2(original_root / 'Development/src/assets/images' / name, images / name)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
                 patch.object(QMessageBox, 'warning') as warning:
                window = build_launcher.BuildLauncher()
                before = config.read_bytes()
                window.form_fields['PRINTER_PORT'].setText('0')
                window.client_settings_confirm.setChecked(True)
                window.device_settings_confirm.setChecked(True)
                self.assertEqual(config.read_bytes(), before)
                warning.assert_called_once()
                window.form_fields['PRINTER_PORT'].setText(str(values['PRINTER_PORT']))
                window.form_fields['COMPANY_NAME'].setText('Edited company')
                target_version = window.version_input.version()
                window.build_note_field.setText('Release note for the build history')
                window.client_settings_confirm.setChecked(True)
                self.assertEqual(config.read_bytes(), before)
                window.device_settings_confirm.setChecked(True)
                _, _, updated = build_launcher.config_editor.read_config(config)
                self.assertEqual(updated['COMPANY_NAME'], 'Edited company')
                self.assertEqual(updated['APP_VERSION'], target_version)
                self.assertNotIn(b'Release note for the build history', config.read_bytes())
                self.assertEqual(window.build_note_field.text(), 'Release note for the build history')
                window.close()

    def test_review_confirmations_clear_for_changed_inputs(self):
        original_root = build_launcher.ROOT
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            shutil.copy2(original_root / 'Development/src/config.py', config)
            _, _, values = build_launcher.config_editor.read_config(config)
            db = root / 'Development/db' / values['DATABASE_FILENAME']
            db.parent.mkdir(parents=True)
            with closing(sqlite3.connect(db)) as connection:
                connection.execute('CREATE TABLE example (id INTEGER)')
                connection.commit()
            runtime = root / 'Development/runtime_data'
            runtime.mkdir(parents=True)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
                 patch.object(build_launcher.review_inputs, 'licensing', return_value=(['example-key'], True, 'Matches')):
                window = build_launcher.BuildLauncher()
                window.license_choice.button(1).click()
                window.license_confirm.setChecked(True)
                window.database_confirm.setChecked(True)
                window.runtime_confirm.setChecked(True)
                self.assertIn('Reviewed', window.license_heading.text())
                self.assertIn('Reviewed', window.starter_heading.text())
                self.assertIn('Completed', window.stage_badges[4].text())
                self.assertIn('Completed', window.stage_badges[5].text())
                (runtime / 'changed.txt').write_text('changed', encoding='utf-8')
                window.refresh_review()
                self.assertFalse(window.runtime_confirm.isChecked())
                self.assertIn('Pending review', window.stage_badges[5].text())
                self.assertTrue(window.database_confirm.isChecked())
                self.assertTrue(window.license_confirm.isChecked())
                window.form_fields['DATABASE_FILENAME'].setText('different.db')
                self.assertFalse(window.database_confirm.isChecked())
                self.assertTrue(window.license_confirm.isChecked())
                window.form_fields['COMPANY_NAME'].setText('Another client')
                self.assertFalse(window.license_confirm.isChecked())
                self.assertEqual(window.license_choice.checkedId(), -1)
                window.license_choice.button(1).click()
                window.license_confirm.setChecked(True)
                key = root / 'Licensing/keys/production/production-public.bin'
                key.parent.mkdir(parents=True)
                key.write_bytes(b'new key')
                window.refresh_review()
                self.assertFalse(window.license_confirm.isChecked())
                window.form_fields['DATABASE_FILENAME'].setText(values['DATABASE_FILENAME'])
                window.database_confirm.setChecked(True)
                Path(str(db) + '-wal').write_bytes(b'changed')
                window.refresh_review()
                self.assertFalse(window.database_confirm.isChecked())
                window.close()

    def test_license_status_change_clears_confirmation(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
             patch.object(build_launcher.review_inputs, 'licensing', return_value=(['test-key'], False, 'Mismatch')):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            self.assertFalse(window.license_confirm.isEnabled())
            window.license_choice.button(1).click()
            self.assertFalse(window.license_confirm.isEnabled())
            with patch.object(build_launcher.review_inputs, 'licensing', return_value=(['example-key'], True, 'Matches')):
                window.refresh_review(force=True)
            self.assertTrue(window.license_confirm.isEnabled())
            window.license_confirm.setChecked(True)
            window.license_choice.button(2).click()
            self.assertFalse(window.license_confirm.isChecked())
            window._key_ok = False
            window._license_status_changed()
            self.assertFalse(window.license_confirm.isEnabled())

    def test_build_actions_run_expected_steps_and_report_results(self):
        for action, expected in (('exe', ['build_exe.py']), ('complete', ['build_exe.py', 'build_installer.py'])):
            with self.subTest(action=action), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
                window = build_launcher.BuildLauncher()
                window.loaded_values['PRODUCTION_MODE'] = True
                with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                     patch.object(window, '_build_requirements', return_value=[]), \
                     patch.object(window, '_confirm_installer_build', return_value=True), \
                     patch.object(config_archive, 'capture_build', return_value=self.build_context(window)), \
                     patch.object(config_archive, 'verify_build_inputs'), \
                     patch.object(config_archive, 'record_success', return_value=(Path('archive.py'), Path('history.json'))), \
                     patch.object(QMessageBox, 'information') as message, \
                     patch.object(window.build_process, 'start') as start:
                    window.start_build(action)
                    while window._building:
                        window._build_finished(0, QProcess.NormalExit)
                    scripts = [Path(call.args[1][2]).name for call in start.call_args_list]
                    self.assertEqual(scripts, expected)
                    self.assertIn('completed successfully', window.build_output.toPlainText())
                    self.assertIn('Success', window.build_heading.text())
                    self.assertIn('Completed', window.stage_badges[6].text())
                    self.assertIn('SelvamPOS-Setup-' if action == 'complete' else 'SelvamPOS.exe', message.call_args.args[2])
                window.close()

    def test_failed_executable_or_installer_stage_creates_no_history(self):
        for failed_stage in ('exe', 'installer'):
            with self.subTest(stage=failed_stage), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
                window = build_launcher.BuildLauncher()
                with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                     patch.object(window, '_build_requirements', return_value=[]), \
                     patch.object(window, '_confirm_installer_build', return_value=True), \
                     patch.object(config_archive, 'capture_build', return_value=self.build_context(window)), \
                     patch.object(config_archive, 'verify_build_inputs'), \
                     patch.object(config_archive, 'record_success') as record, \
                     patch.object(window.build_process, 'start') as start:
                    window.start_build('complete')
                    if failed_stage == 'installer':
                        window._build_finished(0, QProcess.NormalExit)
                    window._build_finished(1, QProcess.NormalExit)
                    self.assertEqual(start.call_count, 1 if failed_stage == 'exe' else 2)
                    self.assertIn('failed', window.build_output.toPlainText())
                    self.assertIn('Failed', window.build_heading.text())
                    self.assertIn('Failed', window.stage_badges[6].text())
                    self.assertFalse(window._building)
                    record.assert_not_called()
                window.close()

    def test_changed_settings_stop_installer_before_packaging(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(window, '_confirm_installer_build', return_value=True), \
                 patch.object(config_archive, 'capture_build', return_value=self.build_context(window)), \
                 patch.object(config_archive, 'verify_build_inputs', side_effect=ValueError('config.py changed')), \
                 patch.object(config_archive, 'record_success') as record, \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('complete')
                window._build_finished(0, QProcess.NormalExit)
                self.assertEqual(start.call_count, 1)
                self.assertIn('Installer step skipped', window.build_output.toPlainText())
                record.assert_not_called()
            window.close()

    def test_retry_saves_captured_reason_after_history_failure_without_rebuilding(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            context = self.build_context(window, version_change_reason='Original release reason')
            window.build_note_field.setText('Original release reason')
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(window, '_confirm_installer_build', return_value=True), \
                 patch.object(config_archive, 'capture_build', return_value=context), \
                 patch.object(config_archive, 'verify_build_inputs'), \
                 patch.object(config_archive, 'record_success', side_effect=[
                     OSError('disk full'), (Path('archive.py'), Path('history.json'))]) as record, \
                 patch.object(QMessageBox, 'warning') as warning, \
                 patch.object(QMessageBox, 'information') as information, \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('complete')
                window._build_finished(0, QProcess.NormalExit)
                window._build_finished(0, QProcess.NormalExit)
                self.assertIn('Installer build succeeded', warning.call_args.args[2])
                self.assertIn('disk full', warning.call_args.args[2])
                information.assert_not_called()
                self.assertFalse(window.record_actions.isHidden())
                window.build_note_field.setText('Draft for another build')
                window.retry_record_button.click()
                self.assertEqual(start.call_count, 2)
                self.assertEqual(record.call_args_list[0], record.call_args_list[1])
                self.assertEqual(record.call_args.args[1]['version_change_reason'], 'Original release reason')
                self.assertEqual(window.build_note_field.text(), 'Draft for another build')
                self.assertTrue(window.record_actions.isHidden())
                information.assert_called_once()
            window.close()

    def test_settings_changed_during_installer_are_not_archived(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(window, '_confirm_installer_build', return_value=True), \
                 patch.object(config_archive, 'capture_build', return_value=self.build_context(window)), \
                 patch.object(config_archive, 'verify_build_inputs', side_effect=[None, ValueError('config.py changed')]), \
                 patch.object(config_archive, 'record_success') as record, \
                 patch.object(QMessageBox, 'warning') as warning, \
                 patch.object(window.build_process, 'start'):
                window.start_build('complete')
                window._build_finished(0, QProcess.NormalExit)
                window._build_finished(0, QProcess.NormalExit)
                record.assert_not_called()
                self.assertIn('config.py changed', warning.call_args.args[2])
                self.assertTrue(window.record_actions.isHidden())
            window.close()

    def test_successful_installer_creates_archive_once_and_history_each_time(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            shutil.copy2(build_launcher.ROOT / 'Development/src/config.py', config)
            original, _, values = build_launcher.config_editor.read_config(config)
            values['PRODUCTION_MODE'] = True
            values['APP_VERSION'] = '1.0.10'
            values['CUSTOMER_ID'] = 'ANU001'
            build_launcher.config_editor.apply_config(config, original, values)
            saved = config.read_bytes()
            archive = root / 'Development/client_configs'
            archive.mkdir(parents=True)
            legacy = archive / 'build_legacy.json'
            legacy.write_text(json.dumps({'customer_id': 'ANU001', 'app_version': '1.0.9',
                                          'installer_status': 'succeeded', 'built_at': '2026-01-01T00:00:00Z'}),
                              encoding='utf-8')
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
                 patch.object(build_launcher.review_inputs, 'licensing', return_value=(['key'], True, 'Matches')), \
                 patch.object(config_archive.review_inputs.build_exe, 'validate_production_license_key'), \
                 patch.object(config_archive.review_inputs, 'expected_key_id', return_value='key'):
                window = build_launcher.BuildLauncher()
                self.assertEqual(window.customer_id_field.text(), 'ANU001')
                self.assertEqual(window.version_input.choice.currentText(), 'Patch update (1.0.10)')
                self.assertIn('1.0.9', window.build_note_hint.text())
                with patch.object(build_launcher.config_editor, 'validate'):
                    self.assertTrue(any('version-change reason' in item for item in window._build_requirements('complete')))
                    self.assertFalse(any('version-change reason' in item for item in window._build_requirements('exe')))
                with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                     patch.object(QMessageBox, 'information') as message, \
                     patch.object(QMessageBox, 'warning') as warning, \
                     patch.object(window.build_process, 'start') as start:
                    window.start_build('complete')
                    self.assertIn('version-change reason', warning.call_args.args[2])
                    self.assertFalse(window._building)
                    with patch.object(window, '_build_requirements', return_value=[]):
                        for note, expected in (
                            ('Fixed café receipt search', 'Configuration archived:'),
                            ('Rebuilt with the same config', 'Configuration unchanged; no new archive created.'),
                        ):
                            window.build_note_field.setText(note)
                            window.start_build('complete')
                            window._build_finished(0, QProcess.NormalExit)
                            window._build_finished(0, QProcess.NormalExit)
                            self.assertIn('--no-replace', start.call_args.args[1])
                            self.assertIn(expected, message.call_args.args[2])
                            self.assertEqual(window.build_note_field.text(), '')
                self.assertEqual(len(list(archive.glob('*_config.py'))), 1)
                companion, = archive.glob('*_metadata.json')
                records = [json.loads(path.read_text(encoding='utf-8'))
                           for path in archive.glob('*_build.json')]
                release, rebuild = sorted(records, key=lambda data: data['built_at'])
                self.assertEqual(release['app_version'], '1.0.10')
                self.assertEqual(release['previous_app_version'], '1.0.9')
                self.assertEqual(release['platform'], 'windows')
                self.assertEqual(release['version_change_reason'], 'Fixed café receipt search')
                self.assertIsNone(rebuild['version_change_reason'])
                self.assertEqual(rebuild['build_note'], 'Rebuilt with the same config')
                self.assertEqual(rebuild['config_filename'], release['config_filename'])
                metadata = json.loads(companion.read_text(encoding='utf-8'))
                self.assertEqual(metadata['build_id'], release['build_id'])
                self.assertNotIn('version_change_reason', metadata)
                self.assertEqual(config.read_bytes(), saved)
                window.history_page.refresh()
                self.assertEqual(window.history_page.customer.currentData(), 'ANU001')
                self.assertEqual(window.history_page.table.rowCount(), 3)
                window.history_page.table.selectRow(0)
                self.assertTrue(window.history_page.open_record.isEnabled())
                self.assertTrue(window.history_page.open_archive.isEnabled())
                window.history_page.view.setCurrentIndex(1)
                self.assertEqual(window.history_page.table.rowCount(), 2)
                self.assertEqual(window.history_page.table.item(0, 2).text(), '1.0.10')
                self.assertEqual(window.history_page.table.item(0, 4).text(), 'Fixed café receipt search')
                window.close()

    def test_installer_downgrade_is_blocked_before_any_confirmation(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            mode = window.form_fields['PRODUCTION_MODE']
            mode.setCurrentIndex(mode.findData(True))
            window.customer_id_field.setText('TEST1')
            window.build_note_field.setText('Rollback')
            with patch.object(config_archive, 'windows_build_versions', return_value=('1.0.8', '65535.0.10')), \
                 patch.object(QMessageBox, 'warning') as warning, \
                 patch.object(QMessageBox, 'question') as confirm, \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('complete')
                self.assertFalse(window.build_button.isEnabled())
                self.assertIn('Select a valid release target', warning.call_args.args[2])
                self.assertIn('Choose a release target', window.build_note_hint.text())
                self.assertEqual(window.version_input.choice.currentIndex(), -1)
                confirm.assert_not_called()
                start.assert_not_called()

    def test_declining_replacement_stops_build(self):
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(build_launcher, 'ROOT', Path(folder)), \
             patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            output = Path(folder) / 'Production/release/SelvamPOS-Setup-1.0.9.exe'
            output.parent.mkdir(parents=True)
            output.write_bytes(b'prior installer')
            context = {'app_version': '1.0.9', 'previous_app_version': '1.0.9'}
            with patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(config_archive, 'capture_build', return_value=context), \
                 patch.object(QMessageBox, 'question', return_value=QMessageBox.No) as confirm, \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('complete')
                self.assertIn('replace the existing installer', confirm.call_args.args[2])
                start.assert_not_called()
                self.assertEqual(output.read_bytes(), b'prior installer')

    def test_build_gates_distinguish_executable_and_installer(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            window._environment_checks = [build_launcher.environment_check.Check('Windows', True, 'ok'),
                                          build_launcher.environment_check.Check('Inno Setup', False, 'missing'),
                                          build_launcher.environment_check.Check('PDF dependencies', False, 'missing')]
            window._license_ready = True
            window._starter_ready = False
            window._config_reviewed = True
            with patch.object(build_launcher.config_editor, 'validate', return_value=None):
                self.assertEqual(window._build_requirements('exe'), [])
                reasons = window._build_requirements('complete')
                self.assertTrue(any('environment' in reason for reason in reasons))
                self.assertTrue(any('starter' in reason for reason in reasons))
                window.form_fields['COMPANY_NAME'].setText('Unsaved change')
                self.assertTrue(any('Apply' in reason for reason in window._build_requirements('exe')))

    def test_unchanged_settings_require_explicit_review_and_edits_clear_it(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            self.assertIn('Review required', window.config_heading.text())
            with patch.object(build_launcher.config_editor, 'validate', side_effect=lambda values, root: values):
                window.device_settings_confirm.setChecked(True)
                self.assertFalse(window._config_reviewed)
                window.client_settings_confirm.setChecked(True)
            self.assertIn('Reviewed', window.config_heading.text())
            self.assertIn('Completed', window.stage_badges[2].text())
            self.assertIn('Completed', window.stage_badges[3].text())
            self.assertTrue(window._config_reviewed)
            window.form_fields['COMPANY_NAME'].setText('Changed value')
            self.assertIn('Review required', window.config_heading.text())
            self.assertIn('Pending review', window.stage_badges[2].text())
            self.assertIn('Completed', window.stage_badges[3].text())
            self.assertFalse(window._config_reviewed)
            window.form_fields['PRINTER_IP'].setText('192.0.2.10')
            self.assertFalse(window.device_settings_confirm.isChecked())
            self.assertFalse(window._config_reviewed)

    def test_external_config_change_requires_reload(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            shutil.copy2(build_launcher.ROOT / 'Development/src/config.py', config)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
                window = build_launcher.BuildLauncher()
                config.write_bytes(config.read_bytes() + b'\n# external change\n')
                window.refresh_review()
                self.assertIn('Reload required', window.config_heading.text())
                self.assertFalse(window._config_reviewed)
                window.close()

    def test_development_mode_uses_development_flag_and_disables_installer(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
             patch.object(build_launcher.review_inputs, 'licensing', return_value=(['test-key'], True, 'Matches')):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            mode = window.form_fields['PRODUCTION_MODE']
            mode.setCurrentIndex(mode.findData(False))
            self.assertEqual(window.exe_button.text(), 'Build development-only executable')
            self.assertIn('unavailable', window.build_button.text())
            self.assertFalse(window.build_button.isEnabled())
            window.loaded_values['PRODUCTION_MODE'] = False
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(QMessageBox, 'information'), \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('exe')
                self.assertIn('--development', start.call_args.args[1])
                window._build_finished(0, QProcess.NormalExit)


if __name__ == '__main__':
    unittest.main()
