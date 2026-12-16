import os
import re
import sys


# -----------------------------------------------------------------------------
# Build and client configuration: review before creating a customer installer
# -----------------------------------------------------------------------------
# Release metadata and customer identity. APP_VERSION uses major.minor.patch.
APP_VERSION = '1.0.2'
CUSTOMER_ID = 'ANU001'
DEVELOPER_NAME = 'SelvamPOS'
COMPANY_NAME = 'ANUMANI TRADING PTE LTD'
ADDRESS_LINE_1 = 'BLK 77 INDUS RD, #01-501'
ADDRESS_LINE_2 = 'INDUS GARDEN SINGAPORE'

# Starter database in Development/db and login image in src/assets/images.
DATABASE_FILENAME = 'Anumani.db'
LOGIN_LOGO_FILENAME = 'anumani_logo.png'

# Production mode sets hardware defaults. Overrides may be None, True or False.
PRODUCTION_MODE = True
PRINTER_OVERRIDE = None
CASH_DRAWER_OVERRIDE = None
# None follows the mode; alternatives are 'off', 'same_screen' and 'second_screen'.
CUSTOMER_DISPLAY_MODE_OVERRIDE = 'second_screen'
VEG_KG_MANUAL_GRAMS_FALLBACK = True
BARCODE_SCANNER_TRACE_ENABLED = False

# Printer, drawer and customer-display settings; review against client hardware.
PRINTER_IP = '192.168.0.10'
PC_IP = '192.168.0.5'
SUBNET_MASK = '255.255.255.0'
PRINTER_PORT = 9100
CASH_DRAWER_PIN = 2
CASH_DRAWER_TIMEOUT = 10.0
CUSTOMER_SCREEN_INDEX = 1
CUSTOMER_SCREEN_WIDTH = 1280
CUSTOMER_SCREEN_HEIGHT = 800
# When True, the QR image in src/assets/images is displayed instead of a generated QR.
CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE = False
CUSTOMER_DISPLAY_QR_IMAGE_FILENAME = 'AnumaniQR.png'

# PayNow recipient and payment details: verify these belong to the client.
# Lowercase names are part of the existing QR generator API.
merchant_name = 'Anumani Trading Pte Ltd'
merchant_city = 'Singapore'
country_code = 'SG'
currency = 'SGD'
paynow_proxy_type = 'UEN'
paynow_proxy_value = '201940352W'
paynow_proxy_suffix = '888'  # Three-digit bank intermediary code.
paynow_editable_amount_indicator = '1'
transaction_id = '20270707103059'
bill_reference = 'EPOSSPSW74Y0GVMXU2RYWM33'
mcc = '0000'
logo = 'paynow_logo.png'


# -----------------------------------------------------------------------------
# Deployment paths
# -----------------------------------------------------------------------------

def _resolve_path_layout(module_file=None, executable=None, frozen=None):
    """Resolve development and packaged roots without relying on the CWD."""
    runtime_dir = os.path.abspath(os.path.dirname(module_file or __file__))
    is_packaged = bool(
        getattr(sys, 'frozen', False) if frozen is None else frozen
    )
    if is_packaged:
        app_dir = os.path.abspath(os.path.dirname(executable or sys.executable))
        client_root = os.path.dirname(app_dir)
    else:
        app_dir = runtime_dir
        client_root = os.path.dirname(runtime_dir)

    return {
        'is_packaged': is_packaged,
        'runtime_dir': runtime_dir,
        'app_dir': app_dir,
        'client_root': client_root,
        'assets_dir': os.path.join(runtime_dir, 'assets'),
        'ui_dir': os.path.join(runtime_dir, 'ui'),
        'db_dir': os.path.join(client_root, 'db'),
        'logs_dir': os.path.join(client_root, 'live_logs'),
        'backups_dir': os.path.join(client_root, 'backups'),
        'data_dir': os.path.join(client_root, 'runtime_data'),
        'license_dir': os.path.join(client_root, 'license'),
    }


_PATHS = _resolve_path_layout()
IS_PACKAGED = _PATHS['is_packaged']
RUNTIME_DIR = _PATHS['runtime_dir']
APP_DIR = _PATHS['app_dir']
CLIENT_ROOT = _PATHS['client_root']
ASSETS_DIR = _PATHS['assets_dir']
QSS_DIR = os.path.join(ASSETS_DIR, 'qss')
UI_DIR = _PATHS['ui_dir']
DB_DIR = _PATHS['db_dir']
LOGS_DIR = _PATHS['logs_dir']
BACKUPS_DIR = _PATHS['backups_dir']
DATA_DIR = _PATHS['data_dir']

# License storage is writable and stays outside the application bundle.
LICENSE_DIR = _PATHS['license_dir']
LICENSE_FILENAME = 'license.lic'
LICENSE_PATH = os.path.join(LICENSE_DIR, LICENSE_FILENAME)
LICENSE_EXPIRED_MESSAGE = 'License expired. Please contact SelvamPOS support.'

ERROR_LOG_FILENAME = 'error.log'

# Existing modules still use this alias for runtime resource paths.
_BASE_DIR = RUNTIME_DIR
DB_PATH = os.path.join(DB_DIR, DATABASE_FILENAME)
LOG_PATH = os.path.join(LOGS_DIR, ERROR_LOG_FILENAME)
LOGIN_BACKGROUND = os.path.join(
    ASSETS_DIR, 'images', LOGIN_LOGO_FILENAME
)

# Runtime resources are read-only; mutable state lives outside the app bundle.
JSON_DATA_DIR = os.path.join(DATA_DIR, 'json')
APPDATA_DIR = JSON_DATA_DIR
ADS_DIR = os.path.join(DATA_DIR, 'ads')

# -----------------------------------------------------------------------------
# Localization
# -----------------------------------------------------------------------------

DATE_FMT = 'd MMM yyyy'
DAY_FMT = 'ddd'
TIME_FMT = 'hh : mm ap'

GREETING_STRINGS = [
    'Happy Deepavali !',
    'Happy New Year !!!',
    'Merry Christmas !',
    'Gōng xǐ fā cái !',
    'Selamat Hari Raya !',
    'Happy Vesak Day !',
    'Selamat Hari Raya Haji !',
    'Majulah Singapura !',
    'Happy Labor Day !',
    'Happy Good Friday !',
    'Thanks for shopping with us!',
]

# Runtime selections can override this default through persisted app data.
GREETING_SELECTED = 'Thanks for shopping with us!'


# -----------------------------------------------------------------------------
# Development / production switchboard
# -----------------------------------------------------------------------------

# Resolve printer and drawer settings from the build configuration above.
# None follows PRODUCTION_MODE; True or False overrides it.
for _name in ('PRINTER_OVERRIDE', 'CASH_DRAWER_OVERRIDE'):
    if globals()[_name] is not None and type(globals()[_name]) is not bool:
        raise ValueError(f'{_name} must be None, True, or False')
ENABLE_PRINTER_PRINT = PRODUCTION_MODE if PRINTER_OVERRIDE is None else PRINTER_OVERRIDE
ENABLE_CASH_DRAWER = PRODUCTION_MODE if CASH_DRAWER_OVERRIDE is None else CASH_DRAWER_OVERRIDE

# Resolve the customer display mode from the override and production mode.
# None selects same_screen in development and second_screen in production.
CUSTOMER_DISPLAY_MODE = (
    ('second_screen' if PRODUCTION_MODE else 'same_screen')
    if CUSTOMER_DISPLAY_MODE_OVERRIDE is None else CUSTOMER_DISPLAY_MODE_OVERRIDE
)
if CUSTOMER_DISPLAY_MODE not in ('off', 'same_screen', 'second_screen'):
    raise ValueError('CUSTOMER_DISPLAY_MODE_OVERRIDE must be None, off, same_screen, or second_screen')

# Calculated from the display mode for use by application modules.
# Change CUSTOMER_DISPLAY_MODE_OVERRIDE above, not these calculated values.
CUSTOMER_DISPLAY_ENABLED = CUSTOMER_DISPLAY_MODE != 'off'
CUSTOMER_DISPLAY_SAME_SCREEN = CUSTOMER_DISPLAY_MODE == 'same_screen'
CUSTOMER_DISPLAY_FULLSCREEN = CUSTOMER_DISPLAY_MODE == 'second_screen'
CUSTOMER_DISPLAY_AUTO_DETECT = CUSTOMER_DISPLAY_MODE == 'second_screen'

# Scanner timing: fast-gap classification is separate from candidate expiry.
SCANNER_KEY_INTERVAL_SECONDS = 0.05
SCANNER_CANDIDATE_INACTIVITY_SECONDS = 0.75
SCANNER_MAX_AVERAGE_GAP_SECONDS = 0.10
SCANNER_MIN_FAST_GAP_RATIO = 0.70
SCANNER_LONG_CODE_MIN_LENGTH = 8
SCANNER_UI_SETTLE_MS = 30
SCANNER_UI_SUPPRESS_SECONDS = 0.90

# -----------------------------------------------------------------------------
# Barcode scanner diagnostics
# -----------------------------------------------------------------------------
# Temporary production barcode-scanner trace. This is deliberately independent
# of error.log and the Diagnostics menu, and may be removed after the intermittent
# scan-loss fault has been captured.
BARCODE_SCANNER_TRACE_FILENAME = 'barcode_scanner_trace.log'
BARCODE_SCANNER_TRACE_PATH = os.path.join(LOGS_DIR, BARCODE_SCANNER_TRACE_FILENAME)
BARCODE_SCANNER_TRACE_MAX_BYTES = 1 * 1024 * 1024
BARCODE_SCANNER_TRACE_BACKUP_COUNT = 2
BARCODE_SCANNER_HEALTH_INTERVAL_MS = 5000
BARCODE_SCANNER_SUMMARY_INTERVAL_MS = 5 * 60 * 1000


# -----------------------------------------------------------------------------
# Main UI and dialog presentation
# -----------------------------------------------------------------------------

# Dialog size as a fraction of the main window: (width, height).
DIALOG_RATIOS = {
    'login': (0.25, 0.3),
    'vegetable_entry': (0.5, 0.9),
    'manual_entry': (0.4, 0.3),
    'logout_menu': (0.25, 0.25),
    'admin_menu': (0.45, 0.5),
    'receipt_menu': (0.75, 0.9),
    'report_menu': (0.45, 0.6),
    'greeting_menu': (0.3, 0.3),
    'diagnostics_menu': (0.35, 0.6),
    'todo': (0.45, 0.6),
    'product_menu': (0.45, 0.90),
    'vegetable_menu': (0.32, 0.7),
    'hold_sales': (0.3, 0.3),
    'view_hold': (0.5, 0.7),
    'clear_cart': (0.25, 0.25),
    'refund': (0.35, 0.5),
    'vendor': (0.30, 0.5),
    'MaxRowsDialog': (0.25, 0.25),
}

REPORT_VIEWER_RATIOS = (0.6, 0.85)

PERSISTENT_DURATION_MS = 0

# StatusLabel message durations
STATUS_LABEL_SHORT_DURATION_MS = 2500
STATUS_LABEL_DURATION_MS = 3500
STATUS_LABEL_LONG_DURATION_MS = 5000

# StatusBar message durations
MAIN_STATUS_SHORT_DURATION_MS = 3000
MAIN_STATUS_DURATION_MS = 4000
MAIN_STATUS_EXTENDED_DURATION_MS = 4500
MAIN_STATUS_ERROR_DURATION_MS = 4000
MAIN_STATUS_LONG_DURATION_MS = 5000

# Transaction table row colors. These are used in the main window and in dialogs.
ROW_COLOR_EVEN = '#add8e6'
ROW_COLOR_ODD = '#ffffe0'
ROW_COLOR_DELETE_HIGHLIGHT = '#ff6b6b'

# Absolute runtime paths work in source and PyInstaller layouts.
ICON_DELETE = os.path.join(ASSETS_DIR, 'icons', 'delete.svg')
ICON_ADMIN = os.path.join(ASSETS_DIR, 'icons', 'admin.svg')
ICON_REPORTS = os.path.join(ASSETS_DIR, 'icons', 'reports.svg')
ICON_VEGETABLE = os.path.join(ASSETS_DIR, 'icons', 'vegetable.svg')
ICON_PRODUCT = os.path.join(ASSETS_DIR, 'icons', 'product.svg')
ICON_GREETING = os.path.join(ASSETS_DIR, 'icons', 'greeting.svg')
ICON_RECEIPT = os.path.join(ASSETS_DIR, 'icons', 'receipt.svg')
ICON_DIAGNOSTICS = os.path.join(ASSETS_DIR, 'icons', 'diagnose.svg')
ICON_LOGOUT = os.path.join(ASSETS_DIR, 'icons', 'logout.svg')


# -----------------------------------------------------------------------------
# Sales, products, and local feature data
# -----------------------------------------------------------------------------

MAX_TABLE_ROWS = 50

# vegetable-entry
VEG_SLOTS = 16

# todo list: 12 rows, 40 characters max per item.
TODO_ROWS = 12
TODO_ITEM_MAX_LEN = 40

# -----------------------------------------------------------------------------
# Validation and input limits
# -----------------------------------------------------------------------------

PRODUCT_CODE_MIN_LEN = 1
PRODUCT_CODE_MAX_LEN = 15

QUANTITY_MIN_KG = 0.005
QUANTITY_MAX_KG = 25.0
QUANTITY_MIN_UNIT = 1
QUANTITY_MAX_UNIT = 9999

UNIT_PRICE_MIN = 0.1
UNIT_PRICE_MAX = 5000
CURRENCY_MIN = 0.1
CURRENCY_MAX = 100000
VOUCHER_MIN = 1
VOUCHER_MAX = 1000

STRING_MAX_LENGTH = 40
PASSWORD_MIN_LENGTH = 8

EMAIL_REGEX = re.compile(r'^[\w\.-]+@[\w\.-]+\.\w+$')
ALPHANUMERIC_REGEX = re.compile(r"^[A-Za-z0-9 \-']+$")
NAME_REGEX = re.compile(r"^[A-Za-z0-9\s.,'&()\-/]+$")

# Field-specific rules retained for consumers that use STRING_CONFIG directly.
STRING_CONFIG = {
    'product_code': {'min_len': 1, 'max_len': 15, 'required': True},
    'product_name': {'min_len': 4, 'max_len': 40, 'required': True},
    'supplier': {'min_len': 3, 'max_len': 15, 'required': False},
    'customer': {'min_len': 3, 'max_len': 25, 'required': True},
    'note': {'min_len': 0, 'max_len': 40, 'required': False},
    'category': {'min_len': 3, 'max_len': 25, 'required': False},
}


# -----------------------------------------------------------------------------
# Receipts and PayNow
# -----------------------------------------------------------------------------

RECEIPT_DEFAULT_WIDTH = 47 # 48 max for font a, 60 for font b
RECEIPT_QTY_WIDTH = 9  # Quantity plus unit.
RECEIPT_SUM_AMOUNT_WIDTH = 9  # Summary/payment amounts include "$ ".
RECEIPT_ITEM_AMOUNT_WIDTH = 8  # Item total column; quantity may increase its digits.
RECEIPT_ITEM_PRICE_WIDTH = 6  # Item unit-price column.
RECEIPT_GAP = 1
RECEIPT_PRINTER_FONT = 'a'  # ESC/POS receipt font: 'a' or 'b'.

error_correction = 'H'
box_size = 10
border = 3
expiry_seconds = 600

# -----------------------------------------------------------------------------
# Customer display and advertisements
# -----------------------------------------------------------------------------

MAX_ADS = 20
ALLOWED_EXTS = {'.jpg', '.jpeg', '.png'}
REQ_WIDTH = 1280
REQ_HEIGHT = 800
REQ_RATIO = REQ_WIDTH / REQ_HEIGHT
ADS_SIZE_TOLERANCE_PCT = 2.5

CUSTOMER_DISPLAY_IDLE_TIMEOUT = 4
CUSTOMER_DISPLAY_IDLE_AD_INTERVAL = 6

CUSTOMER_DISPLAY_DATE_FMT = '%#d %b %Y'
CUSTOMER_DISPLAY_TIME_FMT = TIME_FMT
