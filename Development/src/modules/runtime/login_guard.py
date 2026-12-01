"""Use the normal barcode protection while login runs before the POS exists."""

from modules.devices.barcode_manager import BarcodeManager
from modules.sales.login import launch_login_dialog


def login_with_scanner_guard(app, *, manager_factory=BarcodeManager, login=launch_login_dialog):
    """Install the existing modal scanner guard for the lifetime of login."""
    manager = manager_factory(app)
    try:
        manager._start_scanner_modal_block()
        app.installEventFilter(manager)
        return login(None, return_user=True)
    finally:
        try:
            app.removeEventFilter(manager)
        finally:
            manager.stop()
            manager.deleteLater()
