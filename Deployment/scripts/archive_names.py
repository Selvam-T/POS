"""Validation and safe filenames for customer configuration archives."""

import re
import unicodedata
from datetime import datetime, timezone


def customer_id(value):
    """Return a canonical stable identifier that is safe in archive metadata."""
    value = value.strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,31}', value):
        raise ValueError('Customer ID must be 1–32 letters or digits, with optional hyphens or underscores after the first character.')
    return value.upper()


def _timestamped_stem(company_name, timestamp, sequence):
    if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
        raise ValueError('Archive timestamp must include a timezone')
    if type(sequence) is not int or sequence < 1:
        raise ValueError('Archive sequence must be a positive integer')
    ascii_name = unicodedata.normalize('NFKD', company_name).encode('ascii', 'ignore').decode('ascii')
    words = re.findall(r'[A-Za-z0-9]+', ascii_name)
    if not words:
        raise ValueError('Company name must contain letters or digits for the archive filename')
    # Limit each component to keep paths manageable even with unusually long names.
    company = words[0][:40]
    if len(words) > 1:
        company += '_' + words[1][:2]
    stamp = timestamp.astimezone(timezone.utc).strftime('%Y%m%d_%H%M%S')
    suffix = '' if sequence == 1 else f'_{sequence}'
    return f'{company}_{stamp}{suffix}'


def config_filename(company_name, timestamp, sequence=1):
    return _timestamped_stem(company_name, timestamp, sequence) + '_config.py'


def build_filename(company_name, timestamp, sequence=1):
    return _timestamped_stem(company_name, timestamp, sequence) + '_build.json'
