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


class BuildLauncherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_customer_id_is_session_metadata_not_config_setting(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            before = window._form_values()
            window.customer_id_field.setText('anu001')
            self.assertIn('ANU001', window.customer_id_message.text())
            self.assertEqual(window._form_values(), before)
            window.customer_id_field.setText('bad id')
            self.assertIn('must be', window.customer_id_message.text())

    def test_archive_check_reports_first_archive_without_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            shutil.copy2(build_launcher.ROOT / 'Development/src/config.py', config)
            archive = root / 'Development/client_configs'
            archive.mkdir(parents=True)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
                window = build_launcher.BuildLauncher()
                window.customer_id_field.setText('ANU001')
                window._check_archive()
                self.assertIn('No previous archive', window.archive_check_result.text())
                self.assertEqual(list(archive.iterdir()), [])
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
            self.assertEqual(set(window.stage_badges), {1, 2, 3, 4, 5})
            self.assertIn('Pending review', window.stage_badges[1].text())
            self.assertIn('Pending build', window.stage_badges[5].text())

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
            _, _, values = build_launcher.config_editor.read_config(config)
            db = root / 'Development/db' / values['DATABASE_FILENAME']
            db.parent.mkdir(parents=True)
            db.touch()
            images = root / 'Development/src/assets/images'
            images.mkdir(parents=True)
            for name in (values['LOGIN_LOGO_FILENAME'], values['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME']):
                shutil.copy2(original_root / 'Development/src/assets/images' / name, images / name)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
                 patch.object(QMessageBox, 'warning') as warning, \
                 patch.object(QMessageBox, 'information'), \
                 patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
                window = build_launcher.BuildLauncher()
                before = config.read_bytes()
                window.form_fields['PRINTER_PORT'].setText('0')
                window.apply_settings()
                self.assertEqual(config.read_bytes(), before)
                warning.assert_called_once()
                window.form_fields['PRINTER_PORT'].setText(str(values['PRINTER_PORT']))
                window.form_fields['COMPANY_NAME'].setText('Edited company')
                window.apply_settings()
                _, _, updated = build_launcher.config_editor.read_config(config)
                self.assertEqual(updated['COMPANY_NAME'], 'Edited company')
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
                self.assertIn('Completed', window.stage_badges[3].text())
                self.assertIn('Completed', window.stage_badges[4].text())
                (runtime / 'changed.txt').write_text('changed', encoding='utf-8')
                window.refresh_review()
                self.assertFalse(window.runtime_confirm.isChecked())
                self.assertIn('Pending review', window.stage_badges[4].text())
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
                     patch.object(config_archive, 'capture_build', return_value={}), \
                     patch.object(config_archive, 'verify_build_inputs'), \
                     patch.object(config_archive, 'record_success', return_value=(Path('archive.py'), Path('history.json'))), \
                     patch.object(QMessageBox, 'information') as message, \
                     patch.object(window.build_process, 'start') as start:
                    window.start_build(action)
                    while window._building:
                        window._build_finished(0, QProcess.NormalExit)
                    scripts = [Path(call.args[1][-1]).name for call in start.call_args_list]
                    self.assertEqual(scripts, expected)
                    self.assertIn('completed successfully', window.build_output.toPlainText())
                    self.assertIn('Success', window.build_heading.text())
                    self.assertIn('Completed', window.stage_badges[5].text())
                    self.assertIn('SelvamPOS-Setup-' if action == 'complete' else 'SelvamPOS.exe', message.call_args.args[2])
                window.close()

    def test_complete_build_stops_on_executable_failure(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(config_archive, 'capture_build', return_value={}), \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('complete')
                window._build_finished(1, QProcess.NormalExit)
                self.assertEqual(start.call_count, 1)
                self.assertIn('failed', window.build_output.toPlainText())
                self.assertIn('Failed', window.build_heading.text())
                self.assertIn('Failed', window.stage_badges[5].text())
                self.assertFalse(window._building)
            window.close()

    def test_changed_settings_stop_installer_before_packaging(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(config_archive, 'capture_build', return_value={}), \
                 patch.object(config_archive, 'verify_build_inputs', side_effect=ValueError('config.py changed')), \
                 patch.object(config_archive, 'record_success') as record, \
                 patch.object(window.build_process, 'start') as start:
                window.start_build('complete')
                window._build_finished(0, QProcess.NormalExit)
                self.assertEqual(start.call_count, 1)
                self.assertIn('Installer step skipped', window.build_output.toPlainText())
                record.assert_not_called()
            window.close()

    def test_archive_failure_is_reported_separately_from_installer_success(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(config_archive, 'capture_build', return_value={}), \
                 patch.object(config_archive, 'verify_build_inputs'), \
                 patch.object(config_archive, 'record_success', side_effect=OSError('disk full')), \
                 patch.object(QMessageBox, 'warning') as warning, \
                 patch.object(QMessageBox, 'information') as information, \
                 patch.object(window.build_process, 'start'):
                window.start_build('complete')
                window._build_finished(0, QProcess.NormalExit)
                window._build_finished(0, QProcess.NormalExit)
                self.assertIn('Installer build succeeded', warning.call_args.args[2])
                self.assertIn('disk full', warning.call_args.args[2])
                information.assert_not_called()
            window.close()

    def test_settings_changed_during_installer_are_not_archived(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                 patch.object(window, '_build_requirements', return_value=[]), \
                 patch.object(config_archive, 'capture_build', return_value={}), \
                 patch.object(config_archive, 'verify_build_inputs', side_effect=[None, ValueError('config.py changed')]), \
                 patch.object(config_archive, 'record_success') as record, \
                 patch.object(QMessageBox, 'warning') as warning, \
                 patch.object(window.build_process, 'start'):
                window.start_build('complete')
                window._build_finished(0, QProcess.NormalExit)
                window._build_finished(0, QProcess.NormalExit)
                record.assert_not_called()
                self.assertIn('config.py changed', warning.call_args.args[2])
            window.close()

    def test_successful_installer_creates_archive_once_and_history_each_time(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / 'Development/src/config.py'
            config.parent.mkdir(parents=True)
            shutil.copy2(build_launcher.ROOT / 'Development/src/config.py', config)
            original, _, values = build_launcher.config_editor.read_config(config)
            values['PRODUCTION_MODE'] = True
            build_launcher.config_editor.apply_config(config, original, values)
            archive = root / 'Development/client_configs'
            archive.mkdir(parents=True)
            with patch.object(build_launcher, 'ROOT', root), \
                 patch.object(build_launcher.environment_check, 'check_environment', return_value=[]), \
                 patch.object(build_launcher.review_inputs, 'licensing', return_value=(['key'], True, 'Matches')), \
                 patch.object(config_archive.review_inputs.build_exe, 'validate_production_license_key'), \
                 patch.object(config_archive.review_inputs, 'expected_key_id', return_value='key'):
                window = build_launcher.BuildLauncher()
                window.customer_id_field.setText('ANU001')
                with patch.object(window, 'refresh_checks'), patch.object(window, 'refresh_review'), \
                     patch.object(window, '_build_requirements', return_value=[]), \
                     patch.object(QMessageBox, 'information') as message, \
                     patch.object(window.build_process, 'start'):
                    for expected in ('Configuration archived:', 'Configuration unchanged; no new archive created.'):
                        window.start_build('complete')
                        window._build_finished(0, QProcess.NormalExit)
                        window._build_finished(0, QProcess.NormalExit)
                        self.assertIn(expected, message.call_args.args[2])
                self.assertEqual(len(list(archive.glob('*_config.py'))), 1)
                self.assertEqual(len(list(archive.glob('*_metadata.json'))), 1)
                self.assertEqual(len(list(archive.glob('build_*.json'))), 2)
                window.close()

    def test_build_gates_distinguish_executable_and_installer(self):
        with patch.object(build_launcher.environment_check, 'check_environment', return_value=[]):
            window = build_launcher.BuildLauncher()
            self.addCleanup(window.close)
            window._environment_checks = [build_launcher.environment_check.Check('Windows', True, 'ok'),
                                          build_launcher.environment_check.Check('Inno Setup', False, 'missing')]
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
            with patch.object(build_launcher.config_editor, 'validate', side_effect=lambda values, root: values), \
                 patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
                window.apply_settings()
            self.assertIn('Reviewed', window.config_heading.text())
            self.assertIn('Completed', window.stage_badges[2].text())
            self.assertTrue(window._config_reviewed)
            window.form_fields['COMPANY_NAME'].setText('Changed value')
            self.assertIn('Changes not applied', window.config_heading.text())
            self.assertIn('Pending review', window.stage_badges[2].text())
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
