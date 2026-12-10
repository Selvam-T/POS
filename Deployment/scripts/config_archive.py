"""Compare customer configuration archives and prepare their local metadata."""

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import archive_names
from . import review_inputs


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def latest_archive(directory, identifier):
    """Find the latest verified archive for a stable customer ID."""
    directory = Path(directory)
    identifier = archive_names.customer_id(identifier)
    if not directory.is_dir():
        raise ValueError(f'Archive folder is unavailable: {directory}')
    latest = None
    for metadata_path in directory.glob('*_metadata.json'):
        try:
            data = json.loads(metadata_path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or not isinstance(data.get('customer_id'), str):
                raise ValueError('customer_id is missing')
            if archive_names.customer_id(data['customer_id']) != identifier:
                continue
            expected_name = metadata_path.name.removesuffix('_metadata.json') + '_config.py'
            if data.get('config_filename') != expected_name:
                raise ValueError('configuration filename does not match metadata')
            config_path = directory / expected_name
            if metadata_path.is_symlink() or config_path.is_symlink():
                raise ValueError('archive files must not be symbolic links')
            expected_hash = data.get('config_sha256')
            if not isinstance(expected_hash, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_hash):
                raise ValueError('invalid configuration fingerprint')
            if fingerprint(config_path.read_bytes()) != expected_hash:
                raise ValueError('configuration fingerprint does not match the archived file')
            when = datetime.fromisoformat(data['archived_at'].replace('Z', '+00:00'))
            if when.utcoffset() is None:
                raise ValueError('archive timestamp has no timezone')
            order = (when.astimezone(timezone.utc), data.get('sequence', 1))
            if type(order[1]) is not int or order[1] < 1:
                raise ValueError('invalid archive sequence')
            if latest is None or order > latest[0]:
                latest = (order, config_path, data)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError(f'Cannot safely read archive metadata {metadata_path.name}: {exc}') from exc
    return None if latest is None else (latest[1], latest[2])


def compare(directory, identifier, config_bytes):
    latest = latest_archive(directory, identifier)
    digest = fingerprint(config_bytes)
    if latest is None:
        return 'first', digest, None
    path, metadata = latest
    return ('unchanged' if digest == metadata['config_sha256'] else 'changed'), digest, path


def prepare_metadata(*, customer_id, company_name, app_version, config_bytes,
                     config_modified_at, archived_at, trusted_key_id, build_id,
                     installer_filename, config_filename, sequence=1):
    """Prepare metadata; a caller must establish build success before writing it."""
    if not all(isinstance(value, str) and value.strip() for value in
               (company_name, app_version, trusted_key_id, build_id, installer_filename, config_filename)):
        raise ValueError('Archive metadata fields must not be empty')
    if Path(config_filename).name != config_filename or '/' in config_filename or '\\' in config_filename:
        raise ValueError('Configuration archive name must be a filename')
    if not config_filename.endswith('_config.py'):
        raise ValueError('Invalid configuration archive filename')
    if Path(installer_filename).name != installer_filename or '/' in installer_filename or '\\' in installer_filename:
        raise ValueError('Installer name must be a filename')
    if type(sequence) is not int or sequence < 1:
        raise ValueError('Archive sequence must be a positive integer')
    def utc(value):
        if not isinstance(value, datetime) or value.utcoffset() is None:
            raise ValueError('Metadata timestamps must include a timezone')
        return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')
    return {'schema_version': 1, 'customer_id': archive_names.customer_id(customer_id),
            'company_name': company_name, 'app_version': app_version,
            'config_filename': config_filename, 'config_sha256': fingerprint(config_bytes),
            'config_file_modified_at': utc(config_modified_at), 'archived_at': utc(archived_at),
            'trusted_key_id': trusted_key_id, 'build_id': build_id,
            'installer_filename': installer_filename, 'installer_status': 'succeeded', 'sequence': sequence}


def prepare_archive(directory, *, customer_id, company_name, app_version, config_bytes,
                    config_modified_at, archived_at, trusted_key_id, build_id, installer_filename):
    """Prepare archive names, bytes and metadata without writing any files."""
    directory = Path(directory)
    sequence = 1
    while True:
        name = archive_names.config_filename(company_name, archived_at, sequence)
        metadata_name = name.removesuffix('_config.py') + '_metadata.json'
        if not (directory / name).exists() and not (directory / metadata_name).exists():
            break
        sequence += 1
    metadata = prepare_metadata(customer_id=customer_id, company_name=company_name,
                                app_version=app_version, config_bytes=config_bytes,
                                config_modified_at=config_modified_at, archived_at=archived_at,
                                trusted_key_id=trusted_key_id, build_id=build_id,
                                installer_filename=installer_filename, config_filename=name,
                                sequence=sequence)
    return name, metadata_name, config_bytes, metadata


def capture_build(root, config_path, expected_config, identifier, values):
    """Capture reviewed inputs before a production installer build starts."""
    identifier = archive_names.customer_id(identifier)
    config_path = Path(config_path)
    before = config_path.stat()
    data = config_path.read_bytes()
    after = config_path.stat()
    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size) or data != expected_config:
        raise ValueError('config.py changed before the build; reopen or review the settings')
    if values.get('PRODUCTION_MODE') is not True:
        raise ValueError('Only production installer builds can be archived')
    review_inputs.build_exe.validate_production_license_key(root)
    key_id = review_inputs.expected_key_id(root, 'production')
    if not key_id:
        raise ValueError('Cannot determine production trusted key ID')
    return {'customer_id': identifier, 'company_name': values['COMPANY_NAME'],
            'app_version': values['APP_VERSION'], 'config_bytes': data,
            'config_modified_at': datetime.fromtimestamp(after.st_mtime, timezone.utc),
            'trusted_key_id': key_id, 'build_id': str(uuid.uuid4())}


def verify_build_inputs(root, config_path, context):
    if Path(config_path).read_bytes() != context['config_bytes']:
        raise ValueError('config.py changed during the build; the release cannot be recorded')
    review_inputs.build_exe.validate_production_license_key(root)
    if review_inputs.expected_key_id(root, 'production') != context['trusted_key_id']:
        raise ValueError('The production trusted key changed during the build')


def _write_new(path, data):
    path = Path(path)
    output = path.open('xb')
    try:
        with output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise


def record_success(directory, context, installer_filename, now=None):
    """Archive changed settings and record a successful installer build."""
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(f'Archive folder is unavailable: {directory}')
    now = now or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError('Build timestamp must include a timezone')
    if not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}', context['build_id']):
        raise ValueError('Invalid build ID')
    if Path(installer_filename).name != installer_filename or '/' in installer_filename or '\\' in installer_filename:
        raise ValueError('Installer name must be a filename')
    status, digest, previous = compare(directory, context['customer_id'], context['config_bytes'])
    archived = None
    if status != 'unchanged':
        while True:
            name, metadata_name, data, metadata = prepare_archive(
                directory, customer_id=context['customer_id'], company_name=context['company_name'],
                app_version=context['app_version'], config_bytes=context['config_bytes'],
                config_modified_at=context['config_modified_at'], archived_at=now,
                trusted_key_id=context['trusted_key_id'], build_id=context['build_id'],
                installer_filename=installer_filename)
            config_path = directory / name
            metadata_path = directory / metadata_name
            try:
                _write_new(config_path, data)
            except FileExistsError:
                continue
            try:
                _write_new(metadata_path, (json.dumps(metadata, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
            except FileExistsError:
                config_path.unlink(missing_ok=True)
                continue
            except Exception:
                # Remove only files created by this operation, never an existing archive.
                config_path.unlink(missing_ok=True)
                raise
            archived = config_path
            previous = config_path
            break
    history = {'schema_version': 1, 'customer_id': context['customer_id'],
               'company_name': context['company_name'], 'app_version': context['app_version'],
               'build_id': context['build_id'], 'installer_filename': installer_filename,
               'installer_status': 'succeeded', 'built_at': now.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
               'trusted_key_id': context['trusted_key_id'], 'config_sha256': digest,
               'config_filename': previous.name}
    history_path = directory / f'build_{context["build_id"]}.json'
    _write_new(history_path, (json.dumps(history, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
    return archived, history_path
