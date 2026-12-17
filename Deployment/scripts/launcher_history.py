"""Read-only Windows installer and release history for the build launcher."""

from datetime import timedelta, timezone
from pathlib import Path

from PyQt5.QtCore import QSignalBlocker, Qt
from PyQt5.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFrame, QHeaderView,
                             QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from . import archive_names, config_archive


SINGAPORE_TIME = timezone(timedelta(hours=8))


class HistoryPage(QWidget):
    def __init__(self, directory, current_customer):
        super().__init__()
        self.setObjectName('historyPage')
        self.setAttribute(Qt.WA_StyledBackground)
        self.directory = directory
        self.current_customer = current_customer
        self._default_customer = None
        self._records = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 12, 10, 10)
        card = QFrame()
        card.setObjectName('historyCard')
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        filters = QHBoxLayout()
        self.customer = QComboBox()
        customer_label = QLabel('Customer')
        customer_label.setBuddy(self.customer)
        filters.addWidget(customer_label)
        filters.addWidget(self.customer, 1)
        self.view = QComboBox()
        self.view.addItems(['Builds', 'Version changes'])
        self.view.setAccessibleName('History view')
        filters.addWidget(self.view)
        refresh = QPushButton('Refresh')
        refresh.setObjectName('utility')
        refresh.clicked.connect(self.refresh)
        filters.addWidget(refresh)
        layout.addLayout(filters)

        self.status = QLabel()
        self.status.setObjectName('helper')
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 5)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        for column, width in enumerate((138, 110, 72, 140)):
            self.table.setColumnWidth(column, width)
        layout.addWidget(self.table)

        actions = QHBoxLayout()
        self.open_record = QPushButton('Open build record')
        self.open_record.setObjectName('action')
        self.open_archive = QPushButton('Open config archive')
        self.open_archive.setObjectName('utility')
        self.open_archive.setStyleSheet('font-weight: 600;')
        for button in (self.open_record, self.open_archive):
            button.setEnabled(False)
            actions.addWidget(button)
        close_button = QPushButton('Close')
        close_button.setObjectName('closeButton')
        close_button.clicked.connect(lambda: self.window().close())
        actions.addWidget(close_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.open_record.clicked.connect(lambda: self._open_selected(0))
        self.open_archive.clicked.connect(lambda: self._open_selected(1))
        self.table.itemSelectionChanged.connect(self._update_actions)
        self.customer.currentIndexChanged.connect(self._show_records)
        self.view.currentIndexChanged.connect(self._show_records)

    def refresh(self):
        try:
            default = archive_names.customer_id(self.current_customer())
        except ValueError:
            default = ''
        selected = default if default != self._default_customer else self.customer.currentData()
        self._default_customer = default
        try:
            self._records = config_archive.windows_build_records(self.directory)
        except (OSError, ValueError) as exc:
            self._records = []
            self._show_records()
            self.status.setText(str(exc))
            return
        customers = {record['customer_id'].strip().upper() for _, _, record in self._records}
        if default:
            customers.add(default)
        with QSignalBlocker(self.customer):
            self.customer.clear()
            self.customer.addItem('All customers', '')
            for customer in sorted(customers):
                self.customer.addItem(customer, customer)
            self.customer.setCurrentIndex(max(0, self.customer.findData(selected)))
        self._show_records()

    def _show_records(self):
        changes = self.view.currentIndex() == 1
        self.table.setHorizontalHeaderLabels([
            'Built (SGT)', 'Customer ID', 'Version',
            'Previous version' if changes else 'Installer', 'Reason or note',
        ])
        header = self.table.horizontalHeader()
        for column in range(header.count() - 1):
            header.resizeSection(column, max(header.sectionSize(column), header.sectionSizeHint(column)))
        last_column = header.count() - 1
        header.resizeSection(last_column, header.sectionSizeHint(last_column))
        selected = self.customer.currentData()
        previous_by_customer = {}
        rows = []
        for built_at, path, record in self._records:
            customer = record['customer_id'].strip().upper()
            if selected and customer != selected:
                continue
            version = record['app_version']
            previous = record.get('previous_app_version') or previous_by_customer.get(customer)
            previous_by_customer[customer] = version
            if changes and previous == version:
                continue
            values = (built_at.astimezone(SINGAPORE_TIME).strftime('%Y-%m-%d %H:%M:%S'),
                      customer, version, (previous or 'Baseline') if changes else record.get('installer_filename'),
                      record.get('version_change_reason') or record.get('build_note'))
            rows.append((values, (path, record.get('config_filename'))))
        self.table.clearContents()
        self.table.setRowCount(len(rows))
        for row, (values, files) in enumerate(reversed(rows)):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value or ''))
                if column == 0:
                    item.setData(Qt.UserRole, files)
                self.table.setItem(row, column, item)
        self.table.resizeRowsToContents()
        if rows:
            self.status.clear()
        else:
            self.status.setText('No recorded version changes.' if changes else 'No recorded builds.')
        self._update_actions()

    def _selected_paths(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None or not item.isSelected():
            return None, None
        record, archive = item.data(Qt.UserRole)
        archive_path = None
        if isinstance(archive, str) and Path(archive).name == archive and archive.endswith('_config.py'):
            archive_path = self.directory / archive
        return record, archive_path

    def _update_actions(self):
        for button, path in zip((self.open_record, self.open_archive), self._selected_paths()):
            button.setEnabled(path is not None and path.is_file() and not path.is_symlink())

    def _open_selected(self, index):
        path = self._selected_paths()[index]
        if path is None or path.is_symlink() or not path.is_file():
            self.status.setText('The selected file is unavailable.')
            return
        try:
            contents = path.read_text(encoding='utf-8-sig')
        except (OSError, UnicodeError) as exc:
            self.status.setText(f'Could not open the selected file: {exc}')
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(path.name)
        dialog.resize(760, 500)
        layout = QVBoxLayout(dialog)
        viewer = QPlainTextEdit(contents)
        viewer.setReadOnly(True)
        layout.addWidget(viewer)
        actions = QDialogButtonBox(QDialogButtonBox.Close)
        actions.rejected.connect(dialog.reject)
        layout.addWidget(actions)
        dialog.exec_()
