"""Developer-facing build preparation window."""

import sys
from pathlib import Path

from PyQt5.QtCore import QProcess, Qt, QTimer
from PyQt5.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMessageBox,
                             QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget,
                             QComboBox)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'Deployment' / 'scripts'))
from scripts import config_editor, environment_check, review_inputs
from scripts.launcher_settings import LauncherSettings
from scripts.launcher_review import LauncherReview
from scripts.launcher_build import LauncherBuild


class BuildLauncher(LauncherSettings, LauncherReview, LauncherBuild, QWidget):
    @property
    def _root(self):
        return ROOT

    def __init__(self):
        super().__init__()
        self.setWindowTitle('SelvamPOS Build Launcher')
        self.resize(900, 760)
        self.setMinimumSize(680, 500)
        self.setStyleSheet((Path(__file__).resolve().parent / 'build_launcher.qss').read_text(encoding='utf-8'))
        self.setObjectName('launcher')
        self.stage_badges = {}
        self._stage_states = {}
        layout = QVBoxLayout(self)
        title = QLabel('SelvamPOS Build Launcher')
        title.setObjectName('title')
        layout.addWidget(title)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName('scrollContent')
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(18)
        scroll.setWidget(content)
        layout.addWidget(scroll)

        environment = self._section(content_layout, '1. Build environment')
        self.environment_heading = environment.itemAt(0).widget()
        explanation = QLabel('Check this developer computer before creating an installer.')
        explanation.setObjectName('helper')
        explanation.setWordWrap(True)
        environment.addWidget(explanation)
        self.results = QTextEdit()
        self.results.setObjectName('logOutput')
        self.results.setReadOnly(True)
        self.results.setMinimumHeight(200)
        environment.addWidget(self.results)
        actions = QHBoxLayout()
        self.check_button = QPushButton('Check environment')
        self.check_button.setObjectName('action')
        self.check_button.clicked.connect(self.refresh_checks)
        actions.addWidget(self.check_button)
        self.install_button = QPushButton('Install dependencies')
        self.install_button.setObjectName('action')
        self.install_button.clicked.connect(self.install_dependencies)
        actions.addWidget(self.install_button)
        actions.addStretch()
        environment.addLayout(actions)
        self.install_reason = QLabel()
        self.install_reason.setWordWrap(True)
        environment.addWidget(self.install_reason)
        self.install_output = QTextEdit()
        self.install_output.setObjectName('logOutput')
        self.install_output.setReadOnly(True)
        self.install_output.setPlaceholderText('Dependency installation output appears here.')
        self.install_output.setMinimumHeight(90)
        environment.addWidget(self.install_output)
        self._add_stage_badge(environment, 1)

        self._configuration_section(content_layout)
        self._licensing_section(content_layout)
        self._starter_section(content_layout)
        section = self._section(content_layout, '5. Review and build executable')
        self.build_heading = section.itemAt(0).widget()
        self.build_guidance = QLabel('Complete the relevant checks and reviews before building.')
        self.build_guidance.setWordWrap(True)
        section.addWidget(self.build_guidance)
        self.build_output = QTextEdit()
        self.build_output.setObjectName('logOutput')
        self.build_output.setReadOnly(True)
        self.build_output.setMinimumHeight(150)
        section.addWidget(self.build_output)
        build_actions = QHBoxLayout()
        self.exe_button = QPushButton('Build executable only')
        self.exe_button.setObjectName('buildAction')
        self.exe_button.clicked.connect(lambda: self.start_build('exe'))
        build_actions.addWidget(self.exe_button)
        build_actions.addStretch()
        section.addLayout(build_actions)
        self._add_stage_badge(section, 5)
        self.build_button = QPushButton('Build installer')
        self.build_button.setObjectName('buildPrimary')
        self.build_button.setEnabled(False)
        self.build_button.clicked.connect(lambda: self.start_build('complete'))
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.build_button)
        close_button = QPushButton('Close')
        close_button.setObjectName('closeButton')
        close_button.clicked.connect(self.close)
        bottom.addWidget(close_button)
        content_layout.addLayout(bottom)
        content_layout.addStretch()

        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read_install_output)
        self.process.finished.connect(self._install_finished)
        self.process.errorOccurred.connect(self._install_error)
        self.build_process = QProcess(self)
        self.build_process.setProcessChannelMode(QProcess.MergedChannels)
        self.build_process.readyReadStandardOutput.connect(self._read_build_output)
        self.build_process.finished.connect(self._build_finished)
        self.build_process.errorOccurred.connect(self._build_error)
        self._build_stages = []
        self._building = False
        self._environment_checks = []
        for field in self.form_fields.values():
            if isinstance(field, QComboBox):
                field.currentIndexChanged.connect(self._settings_changed)
            else:
                field.textChanged.connect(self._settings_changed)
        self.customer_id_field.textChanged.connect(self._update_build_actions)
        self.refresh_checks()
        self._review_signature = None
        self.refresh_review()
        self.review_timer = QTimer(self)
        self.review_timer.setInterval(2000)
        self.review_timer.timeout.connect(self.refresh_review)
        self.review_timer.start()


    @staticmethod
    def _section(parent, title):
        frame = QFrame()
        frame.setObjectName('section')
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 16, 20, 16)
        heading = QLabel(title)
        heading.setObjectName('heading')
        layout.addWidget(heading)
        parent.addWidget(frame)
        return layout

    def _set_heading_status(self, label, title, status, ready):
        color = '#15803d' if ready else '#c25a00'
        label.setText(f'{title} — <span style="color: {color};">{status}</span>')
        stage = int(title.split('.', 1)[0])
        self._set_stage_badge(stage, 'completed' if ready else 'pending', status)

    def _add_stage_badge(self, layout, stage):
        badge = QLabel()
        badge.setObjectName('stageBadge')
        badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(badge, alignment=Qt.AlignHCenter)
        self.stage_badges[stage] = badge
        state, detail = self._stage_states.get(stage, ('pending', 'Pending build' if stage == 5 else 'Review required'))
        self._set_stage_badge(stage, state, detail)

    def _set_stage_badge(self, stage, state, detail):
        self._stage_states[stage] = (state, detail)
        badge = self.stage_badges.get(stage)
        if badge is None:
            return
        text = {'completed': 'Completed', 'pending': 'Pending review',
                'running': 'In progress', 'failed': 'Failed', 'attention': 'Needs attention'}[state]
        if stage == 5 and state == 'pending':
            text = 'Pending build'
        if state == 'pending' and detail not in ('Review required', 'Pending build'):
            text += f' ({detail})'
        if stage == 5 and state == 'completed':
            text += ' (last build)'
        badge.setText(f'Stage {stage} — {text}')
        badge.setProperty('badgeState', state)
        badge.style().unpolish(badge)
        badge.style().polish(badge)


    def closeEvent(self, event):
        if self._building:
            QMessageBox.warning(self, 'Build running', 'Wait for the build to finish before closing.')
            event.ignore()
            return
        if self.process.state() != QProcess.NotRunning:
            QMessageBox.warning(self, 'Installation running', 'Wait for dependency installation to finish before closing.')
            event.ignore()
            return
        super().closeEvent(event)


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    window = BuildLauncher()
    window.show()
    return app.exec_()


if __name__ == '__main__':
    sys.exit(main())
