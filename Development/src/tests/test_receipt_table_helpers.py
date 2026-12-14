import sqlite3
import xml.etree.ElementTree as ET
from contextlib import closing

from PyQt5.QtCore import QDate, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLineEdit, QPushButton, QTableWidget

from modules.db_operation.receipt_repo import search_receipts
from modules.menu import receipt_menu
from modules.table_ui.receipt_table_helpers import (
    SORT_ROLE,
    configure_receipt_table,
    fill_receipt_table,
)


def test_receipt_amount_uses_shared_currency_format_and_numeric_sort_role():
    app = QApplication.instance() or QApplication([])
    table = QTableWidget()

    configure_receipt_table(table, status="UNPAID")
    fill_receipt_table(
        table,
        [
            {
                "receipt_no": "R001",
                "status": "UNPAID",
                "created_at": "",
                "amount": 1234.5,
            },
        ],
        status="UNPAID",
    )

    amount_item = table.item(0, 4)

    assert amount_item.text() == "$ 1,234.50"
    assert amount_item.toolTip() == "$ 1,234.50"
    assert amount_item.data(SORT_ROLE) == 1234.5
    assert amount_item.data(Qt.UserRole)["receipt_no"] == "R001"

    table.close()


def test_receipt_menu_uses_close_action_button():
    root = ET.parse("ui/receipt_menu.ui").getroot()
    buttons = {
        widget.attrib.get("name"): widget
        for widget in root.iter("widget")
        if widget.attrib.get("class") == "QPushButton"
    }

    assert "btnReceiptClose" in buttons
    assert "btnReceiptCancel" not in buttons
    close_text = buttons["btnReceiptClose"].find("./property[@name='text']/string")
    assert close_text is not None
    assert close_text.text == "CLOSE"


def test_receipt_menu_searches_historical_item_names_across_product_codes(monkeypatch):
    app = QApplication.instance() or QApplication([])
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.executescript(
            """
            CREATE TABLE receipts (receipt_id INTEGER, receipt_no TEXT, created_at TEXT, status TEXT);
            CREATE TABLE receipt_items (receipt_id INTEGER, product_code TEXT, product_name TEXT);
            INSERT INTO receipt_items VALUES (1, 'P1', 'Green Apple'), (1, 'P1', 'Green Apple'),
                (2, 'P2', 'Apple Juice'), (3, 'P3', 'Orange');
            """
        )
        today = QDate.currentDate().toString("yyyy-MM-dd")
        db.executemany("INSERT INTO receipts VALUES (?, ?, ?, 'PAID')",
                       [(i, f"R{i}", today) for i in range(1, 4)])
        monkeypatch.setattr(receipt_menu.dbop, "search_receipts",
                            lambda **params: search_receipts(conn=db, **params))
        monkeypatch.setattr(receipt_menu.dbop, "PRODUCT_CACHE", {"P1": ("Renamed product",)})
        monkeypatch.setattr(receipt_menu, "generate_receipt_text", lambda receipt_no: receipt_no)
        monkeypatch.setattr(receipt_menu.input_handler, "get_coordinator_lookup",
                            lambda value, source: {"code": "P1", "name": "Renamed product"} if source == "code" else None)

        dialog = receipt_menu.launch_receipt_dialog(None)
        try:
            name = dialog.findChild(QLineEdit, "receiptProductNameLineEdit")
            code = dialog.findChild(QLineEdit, "receiptProductCodeLineEdit")
            search = dialog.findChild(QPushButton, "searchReceiptBtn")
            table = dialog.findChild(QTableWidget, "receiptTable")

            QTest.keyClicks(name, "apple")
            search.click()
            assert table.rowCount() == 2

            QTest.keyClick(name, Qt.Key_Return)
            assert not name.property("input_error")
            search.click()
            assert table.rowCount() == 2

            QTest.keyClicks(code, "P1")
            QTest.keyClick(code, Qt.Key_Return)
            assert name.text() == "Renamed product"
            search.click()
            assert table.rowCount() == 1
        finally:
            dialog.close()
