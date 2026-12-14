"""Windows release selection and target preview."""

from PyQt5.QtCore import QSignalBlocker, pyqtSignal
from PyQt5.QtWidgets import QComboBox, QFrame, QLabel, QVBoxLayout, QWidget

from .generate_version_info import parse_version, release_targets


class VersionInput(QWidget):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._context = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel('Version change')
        label.setObjectName('fieldLabel')
        self.choice = QComboBox()
        label.setBuddy(self.choice)
        self.choice.setPlaceholderText('Select a release target')
        self.choice.currentIndexChanged.connect(self.changed)
        layout.addWidget(label)
        layout.addWidget(self.choice)

        preview = QFrame()
        preview.setObjectName('versionPreview')
        preview_layout = QVBoxLayout(preview)
        self.baseline_label = QLabel()
        self.baseline_label.setObjectName('helper')
        self.baseline_label.setWordWrap(True)
        preview_layout.addWidget(self.baseline_label)
        self.target_label = QLabel()
        self.target_label.setObjectName('versionTarget')
        preview_layout.addWidget(self.target_label)
        layout.addSpacing(16)
        layout.addWidget(preview)
        layout.addSpacing(10)

    def set_context(self, saved, previous, minimum, customer):
        context = (saved, previous, minimum, customer)
        if context == self._context:
            return
        self._context = context
        targets = release_targets(minimum) if minimum else {}
        if not minimum:
            try:
                parse_version(saved)
            except ValueError:
                pass
            else:
                targets['Use saved version'] = saved
        with QSignalBlocker(self.choice):
            self.choice.clear()
            for label, target in targets.items():
                self.choice.addItem(f'{label} ({target})', target)
            self.choice.setCurrentIndex(self.choice.findData(saved) if saved else -1)
        baseline = f'Last recorded Windows version: {previous}' if previous else f'Saved version: {saved or "—"}'
        if minimum and minimum != previous:
            baseline += f' · Release baseline: {minimum}'
        self.baseline_label.setText(baseline)

    def refresh_preview(self):
        version = self.choice.currentData()
        self.target_label.setText(f'Target version: {version or "—"}')
        return version

    def version(self):
        version = self.choice.currentData()
        if version is None:
            raise ValueError('Select a valid release target in Section 2.')
        return version
