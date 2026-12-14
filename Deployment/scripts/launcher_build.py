"""Build launcher build functionality."""

from PyQt5.QtCore import QProcess
from PyQt5.QtWidgets import QFrame, QMessageBox
from . import archive_names, config_archive, config_editor, environment_check


class LauncherBuild:
    def refresh_checks(self):
        checks = environment_check.check_environment()
        self._environment_checks = checks
        ready = bool(checks) and all(item.ok for item in checks)
        self._set_heading_status(self.environment_heading, '1. Build environment', 'Ready' if ready else 'Needs attention', ready)
        self.results.setPlainText('\n'.join(f'{"OK" if item.ok else "NEEDS ATTENTION"} — {item.name}: {item.detail}'
                                             for item in checks))
        missing = [str(self._root / item) for item in environment_check.REQUIREMENTS if not (self._root / item).is_file()]
        python_missing = not environment_check.project_python().is_file()
        reasons = (['Missing requirements file: ' + path for path in missing]
                   + (['Project Python not found: ' + str(environment_check.project_python())] if python_missing else []))
        self.install_reason.setText('\n'.join(reasons))
        self.install_button.setEnabled(not reasons)
        if hasattr(self, 'build_process'):
            self._update_build_actions()

    def _build_requirements(self, action):
        reasons = []
        checks = self._environment_checks
        relevant = [item for item in checks if not (action == 'exe' and item.name == 'Inno Setup')]
        if not relevant or any(not item.ok for item in relevant):
            reasons.append('Resolve the applicable build environment checks.')
        try:
            values = self._form_values()
            if values != self.loaded_values or self.config_path.read_bytes() != self.config_snapshot:
                reasons.append('Apply all configuration changes or reopen the launcher if config.py changed externally.')
            else:
                config_editor.validate(values, self._root)
            if not self._config_reviewed:
                reasons.append('Review and apply the application settings.')
            if action == 'complete' and values.get('PRODUCTION_MODE') is not True:
                reasons.append('Installer unavailable in development mode.')
        except (OSError, ValueError) as exc:
            reasons.append('Configuration needs attention: ' + str(exc))
        if not getattr(self, '_license_ready', False):
            profile = 'production trusted key and license status' if self.form_fields['PRODUCTION_MODE'].currentData() is True else 'development trusted key'
            reasons.append(f'Review the {profile}.')
        if action != 'exe' and not getattr(self, '_starter_ready', False):
            reasons.append('Review the starter database and runtime data.')
        if action == 'complete':
            try:
                archive_names.customer_id(self.customer_id_field.text())
            except ValueError as exc:
                reasons.append(str(exc))
        if self.process.state() != QProcess.NotRunning:
            reasons.append('Wait for dependency installation to finish.')
        return reasons

    def _update_build_actions(self):
        if not hasattr(self, 'build_process'):
            return
        production = self.form_fields['PRODUCTION_MODE'].currentData() is True
        self.exe_button.setText('Build executable only' if production else 'Build development-only executable')
        self.build_button.setText('Build installer' if production else 'Build installer — unavailable')
        reasons = {action: self._build_requirements(action) for action in ('exe', 'complete')}
        for action, button in (('exe', self.exe_button), ('complete', self.build_button)):
            button.setEnabled(not self._building and not reasons[action])
            button.setToolTip('\n'.join(reasons[action]))
        self.build_guidance.setText('Build in progress.' if self._building else
                                    ('\n'.join(reasons['complete']) if reasons['complete'] else 'Ready to build.'))

    def start_build(self, action):
        if action not in ('exe', 'complete') or self._building:
            return
        self.refresh_checks()
        self.refresh_review(force=True)
        reasons = self._build_requirements(action)
        if reasons:
            self._update_build_actions()
            QMessageBox.warning(self, 'Build not ready', '\n'.join(reasons))
            return
        self._archive_context = None
        if action == 'complete':
            try:
                self._archive_context = config_archive.capture_build(
                    self._root, self.config_path, self.config_snapshot,
                    self.customer_id_field.text(), self.loaded_values)
            except (OSError, ValueError, SyntaxError) as exc:
                QMessageBox.warning(self, 'Build not ready', 'Cannot capture release settings: ' + str(exc))
                return
        self._build_stages = (['exe', 'installer'] if action == 'complete' else [action])
        self._archive_inconsistent = False
        self._build_action = action
        self._development_build = self.loaded_values['PRODUCTION_MODE'] is False
        self._building = True
        self.build_heading.setText('5. Review and build executable')
        self._set_stage_badge(5, 'running', 'Build in progress')
        self.build_output.clear()
        # Prevent edits while subprocesses are consuming the reviewed inputs.
        self._locked_sections = [frame for frame in self.findChildren(QFrame, 'section') if frame is not self.build_output.parentWidget()]
        for frame in self._locked_sections:
            frame.setEnabled(False)
        self._update_build_actions()
        self._start_next_build_stage()

    def _start_next_build_stage(self):
        stage = self._build_stages.pop(0)
        self._active_build_stage = stage
        label = 'executable' if stage == 'exe' else 'installer'
        self.build_output.append(f'Starting {label} build...')
        script = self._root / 'Deployment/scripts' / ('build_exe.py' if stage == 'exe' else 'build_installer.py')
        self.build_process.setWorkingDirectory(str(self._root))
        args = ['-u', '-B', str(script)]
        if stage == 'exe' and self._development_build:
            args.append('--development')
        self.build_process.start(str(environment_check.project_python()), args)

    def _read_build_output(self):
        output = bytes(self.build_process.readAllStandardOutput()).decode('utf-8', errors='replace')
        self.build_output.moveCursor(self.build_output.textCursor().End)
        self.build_output.insertPlainText(output)

    def _build_finished(self, code, status):
        self._read_build_output()
        if code != 0 or status != QProcess.NormalExit:
            self.build_output.append(f'{self._active_build_stage.capitalize()} build failed (exit {code}). Remaining steps were skipped.')
            self._build_failed('Build failed')
        elif self._build_stages:
            try:
                self._verify_archive_inputs()
            except (OSError, ValueError, SyntaxError) as exc:
                self.build_output.append('Installer step skipped: ' + str(exc))
                self._build_failed('Installer step skipped')
                return
            self.build_output.append('Executable build completed. Starting installer step.')
            self._start_next_build_stage()
        else:
            self.build_output.append('Build completed successfully. See the output path above.')
            self._set_heading_status(self.build_heading, '5. Review and build executable', 'Success', True)
            self._finish_build()
            if self._build_action == 'complete':
                output = self._root / 'Production/release' / f'SelvamPOS-Setup-{self.loaded_values["APP_VERSION"]}.exe'
                message = f'Installer build succeeded.\n\nInstaller: {output}'
                try:
                    self._verify_archive_inputs()
                    archived, history = config_archive.record_success(
                        self._root / 'Development/client_configs', self._archive_context, output.name)
                    message += (f'\n\nConfiguration archived: {archived}' if archived else
                                '\n\nConfiguration unchanged; no new archive created.')
                    message += f'\nBuild history: {history}'
                except (OSError, ValueError, SyntaxError, KeyError) as exc:
                    self._set_stage_badge(5, 'attention', 'Archive needs attention')
                    message += f'\n\nArchive or build-history record could not be completed: {exc}'
                    self.build_output.append(message)
                    QMessageBox.warning(self, 'Installer succeeded; archive needs attention', message)
                    return
            else:
                output = self._root / 'Production/dist/SelvamPOS/SelvamPOS.exe'
                message = f'Executable build succeeded.\n\nExecutable: {output}'
                if self._development_build:
                    message += '\n\nDevelopment-only build; do not distribute to customers.'
            QMessageBox.information(self, 'Build succeeded', message)

    def _build_error(self, error):
        if error == QProcess.FailedToStart and self._building:
            self.build_output.append('Could not start build: ' + self.build_process.errorString())
            self._build_failed('Build could not start')

    def _build_failed(self, detail):
        self.build_heading.setText('5. Review and build executable — <span style="color: #b91c1c;">Failed</span>')
        self._set_stage_badge(5, 'failed', detail)
        self._finish_build()

    def _verify_archive_inputs(self):
        if self._archive_inconsistent:
            raise ValueError('Configuration or trusted-key files changed during the build')
        config_archive.verify_build_inputs(self._root, self.config_path, self._archive_context)

    def _finish_build(self):
        self._build_stages = []
        self._building = False
        for frame in self._locked_sections:
            frame.setEnabled(True)
        self.refresh_review(force=True)
        self._update_build_actions()

    def install_dependencies(self):
        if self.process.state() != QProcess.NotRunning:
            return
        python = environment_check.project_python()
        if not python.is_file() or not all((self._root / item).is_file() for item in environment_check.REQUIREMENTS):
            self.refresh_checks()
            return
        self.install_output.clear()
        self.install_output.append('Installing dependencies into the project .venv...')
        self.check_button.setEnabled(False)
        self.install_button.setEnabled(False)
        self.process.setWorkingDirectory(str(self._root))
        self.process.start(str(python), ['-m', 'pip', 'install', '-r', str(self._root / environment_check.REQUIREMENTS[0]),
                                        '-r', str(self._root / environment_check.REQUIREMENTS[1])])
        self._update_build_actions()

    def _read_install_output(self):
        data = bytes(self.process.readAllStandardOutput()).decode('utf-8', errors='replace')
        self.install_output.moveCursor(self.install_output.textCursor().End)
        self.install_output.insertPlainText(data)

    def _install_finished(self, code, status):
        self._read_install_output()
        self.install_output.append(f'Installation {"completed" if code == 0 and status == QProcess.NormalExit else "failed"} (exit {code}).')
        self.check_button.setEnabled(True)
        self.refresh_checks()

    def _install_error(self, error):
        if error == QProcess.FailedToStart:
            self.install_output.append('Could not start pip: ' + self.process.errorString())
            self.check_button.setEnabled(True)
            self.refresh_checks()
