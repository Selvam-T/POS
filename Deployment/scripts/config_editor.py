"""Read, validate and safely update the launcher's editable config literals."""

import ast
import ipaddress
import os
import re
import tempfile
from pathlib import Path

from PyQt5.QtGui import QImageReader

if __package__:
    from .archive_names import customer_id
    from .generate_version_info import parse_version
else:
    from archive_names import customer_id
    from generate_version_info import parse_version

FIELDS = {
    'APP_VERSION': 'str', 'CUSTOMER_ID': 'str', 'DEVELOPER_NAME': 'str', 'COMPANY_NAME': 'str',
    'ADDRESS_LINE_1': 'str', 'ADDRESS_LINE_2': 'str', 'DATABASE_FILENAME': 'str',
    'LOGIN_LOGO_FILENAME': 'str', 'PRODUCTION_MODE': 'bool', 'PRINTER_ENABLED': 'optional_bool',
    'CASH_DRAWER_ENABLED': 'optional_bool', 'CUSTOMER_DISPLAY_MODE': 'display',
    'VEG_KG_MANUAL_GRAMS_FALLBACK': 'bool', 'BARCODE_SCANNER_TRACE_ENABLED': 'bool',
    'PRINTER_IP': 'str', 'PC_IP': 'str', 'SUBNET_MASK': 'str', 'PRINTER_PORT': 'int',
    'CASH_DRAWER_PIN': 'int', 'CASH_DRAWER_TIMEOUT': 'float', 'CUSTOMER_SCREEN_INDEX': 'int',
    'CUSTOMER_SCREEN_WIDTH': 'int', 'CUSTOMER_SCREEN_HEIGHT': 'int',
    'CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE': 'bool', 'CUSTOMER_DISPLAY_QR_IMAGE_FILENAME': 'str',
    'merchant_name': 'str', 'merchant_city': 'str', 'country_code': 'str', 'currency': 'str',
    'paynow_proxy_type': 'proxy', 'paynow_proxy_value': 'str', 'paynow_proxy_suffix': 'str',
    'paynow_editable_amount_indicator': 'str', 'transaction_id': 'str', 'bill_reference': 'str',
    'mcc': 'str', 'logo': 'str',
}

LEGACY_FIELD_NAMES = {
    'PRINTER_OVERRIDE': 'PRINTER_ENABLED',
    'CASH_DRAWER_OVERRIDE': 'CASH_DRAWER_ENABLED',
    'CUSTOMER_DISPLAY_MODE_OVERRIDE': 'CUSTOMER_DISPLAY_MODE',
}


def read_config(path):
    data = Path(path).read_bytes()
    nodes, values = {}, {}
    for node in ast.parse(data).body:
        if not isinstance(node, ast.Assign):
            continue
        names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        # In older configs this assignment computes the mode from the editable override.
        if names == ['CUSTOMER_DISPLAY_MODE'] and any(
            isinstance(part, ast.Name) and part.id == 'CUSTOMER_DISPLAY_MODE_OVERRIDE'
            for part in ast.walk(node.value)
        ):
            continue
        matches = [LEGACY_FIELD_NAMES.get(name, name) for name in names
                   if name in FIELDS or name in LEGACY_FIELD_NAMES]
        if not matches:
            continue
        if len(node.targets) != 1 or len(matches) != 1 or matches[0] in nodes:
            raise ValueError('Editable settings must each have exactly one simple assignment')
        try:
            values[matches[0]] = ast.literal_eval(node.value)
        except (ValueError, TypeError) as exc:
            raise ValueError(f'{matches[0]} must be a literal value') from exc
        nodes[matches[0]] = node.value
    # Existing customer configurations may predate the saved ID.
    values.setdefault('CUSTOMER_ID', '')
    if not isinstance(values['CUSTOMER_ID'], str):
        raise ValueError('CUSTOMER_ID must be a literal string')
    missing = FIELDS.keys() - values.keys()
    if missing:
        raise ValueError('Missing settings: ' + ', '.join(sorted(missing)))
    return data, nodes, values


def image_info(path):
    reader = QImageReader(str(path))
    if not reader.canRead():
        raise ValueError(f'Cannot read image: {Path(path).name}')
    image = reader.read()
    if image.isNull():
        raise ValueError(f'Cannot decode image: {Path(path).name}')
    return image.width(), image.height(), bytes(reader.format()).decode('ascii', errors='replace')


def validate(values, root):
    if set(values) != set(FIELDS):
        raise ValueError('Configuration form is incomplete')
    for name, kind in FIELDS.items():
        value = values[name]
        if kind in ('str', 'proxy') and (not isinstance(value, str) or any(ord(c) < 32 for c in value)):
            raise ValueError(f'{name} must be text without control characters')
        if kind == 'bool' and type(value) is not bool:
            raise ValueError(f'{name} must be True or False')
        if kind == 'optional_bool' and value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be None, True or False')
        if kind == 'display' and value not in (None, 'off', 'same_screen', 'second_screen'):
            raise ValueError('Invalid customer display mode')
        if kind == 'int' and type(value) is not int:
            raise ValueError(f'{name} must be an integer')
        if kind == 'float' and (type(value) not in (int, float) or not 0 < value <= 3600):
            raise ValueError(f'{name} must be greater than zero and at most 3600')
    for name in ('DEVELOPER_NAME', 'COMPANY_NAME', 'merchant_name', 'merchant_city',
                 'country_code', 'currency', 'paynow_proxy_value', 'mcc'):
        if not values[name].strip():
            raise ValueError(f'{name} is required')
    parse_version(values['APP_VERSION'])
    if values['PRODUCTION_MODE'] and values['CUSTOMER_ID']:
        customer_id(values['CUSTOMER_ID'])
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*\.db', values['DATABASE_FILENAME']):
        raise ValueError('DATABASE_FILENAME must be a simple .db filename')
    if not (Path(root) / 'Development/db' / values['DATABASE_FILENAME']).is_file():
        raise ValueError('The selected starter database does not exist in Development/db')
    for name in ('LOGIN_LOGO_FILENAME', 'CUSTOMER_DISPLAY_QR_IMAGE_FILENAME', 'logo'):
        value = values[name]
        if name == 'CUSTOMER_DISPLAY_QR_IMAGE_FILENAME' and not values['CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE']:
            continue
        if not value or Path(value).name != value or '/' in value or '\\' in value:
            raise ValueError(f'{name} must be a filename in the images folder')
    images = Path(root) / 'Development/src/assets/images'
    image_info(images / values['LOGIN_LOGO_FILENAME'])
    if values['CUSTOMER_DISPLAY_USE_STATIC_QR_IMAGE']:
        image_info(images / values['CUSTOMER_DISPLAY_QR_IMAGE_FILENAME'])
    for name in ('PRINTER_IP', 'PC_IP', 'SUBNET_MASK'):
        try:
            ipaddress.IPv4Address(values[name])
        except ipaddress.AddressValueError as exc:
            raise ValueError(f'{name} must be a valid IPv4 address') from exc
    if not 1 <= values['PRINTER_PORT'] <= 65535:
        raise ValueError('PRINTER_PORT must be between 1 and 65535')
    if values['CASH_DRAWER_PIN'] not in (2, 5):
        raise ValueError('CASH_DRAWER_PIN must be 2 or 5')
    if values['CUSTOMER_SCREEN_INDEX'] < 0 or any(values[n] <= 0 for n in ('CUSTOMER_SCREEN_WIDTH', 'CUSTOMER_SCREEN_HEIGHT')):
        raise ValueError('Customer screen index and dimensions are invalid')
    if values['paynow_proxy_type'] not in ('UEN', 'MOBILE'):
        raise ValueError('paynow_proxy_type must be UEN or MOBILE')
    if values['country_code'] != 'SG' or values['currency'] != 'SGD':
        raise ValueError('The current PayNow implementation supports SG and SGD')
    return values


def apply_config(path, expected, values):
    path = Path(path)
    original, nodes, current = read_config(path)
    if original != expected:
        raise ValueError('config.py changed since it was loaded; reload before applying')
    lines = original.splitlines(keepends=True)
    offsets = []
    for name, node in nodes.items():
        if current[name] == values[name] and type(current[name]) is type(values[name]):
            continue
        start = sum(map(len, lines[:node.lineno - 1])) + node.col_offset
        end = sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset
        offsets.append((start, end, repr(values[name]).encode('utf-8')))
    updated = original
    for start, end, replacement in sorted(offsets, reverse=True):
        updated = updated[:start] + replacement + updated[end:]
    if 'CUSTOMER_ID' not in nodes and values.get('CUSTOMER_ID'):
        newline = b'\r\n' if b'\r\n' in original else b'\n'
        if not updated.endswith(b'\n'):
            updated += newline
        updated += f'CUSTOMER_ID = {values["CUSTOMER_ID"]!r}'.encode('utf-8') + newline
    ast.parse(updated)
    if updated == original:
        return original
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.config-', suffix='.tmp', delete=False) as f:
            temporary = f.name
            f.write(updated)
            f.flush()
            os.fsync(f.fileno())
        if path.read_bytes() != expected:
            raise ValueError('config.py changed since it was loaded; reload before applying')
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary:
            Path(temporary).unlink(missing_ok=True)
    return updated
