"""Record and compare local customer configurations and Windows build history."""

import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from itertools import count
from pathlib import Path

from . import archive_names
from . import review_inputs
from .generate_version_info import parse_version, release_targets


WINDOWS_PLATFORM = 'windows'


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def _history_paths(directory):
    return (path for path in directory.iterdir()
            if path.match('build_*.json') or path.match('*_build.json'))


def windows_build_records(directory, identifier=None):
    """Read successful Windows builds in chronological order."""
    identifier = archive_names.customer_id(identifier) if identifier is not None else None
    records = []
    for path in _history_paths(Path(directory)):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            if data.get('platform', WINDOWS_PLATFORM) != WINDOWS_PLATFORM:
                continue
            customer = archive_names.customer_id(data['customer_id'])
            if identifier is not None and customer != identifier:
                continue
            if data['installer_status'] != 'succeeded':
                continue
            parse_version(data['app_version'])
            built_at = datetime.fromisoformat(data['built_at'])
            if built_at.utcoffset() is None:
                raise ValueError('build timestamp has no timezone')
            records.append((built_at, path, data))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f'Cannot read build history {path.name}: {exc}') from exc
    return sorted(records, key=lambda record: (record[0], record[1].name))


def windows_build_versions(directory, identifier):
    """Return this customer's latest and highest recorded Windows versions."""
    versions = [data['app_version'] for _, _, data in windows_build_records(directory, identifier)]
    return (versions[-1], max(versions, key=parse_version)) if versions else (None, None)


def validate_release_version(version, previous, minimum, note):
    """Validate release intent and report whether the version changed."""
    parts = parse_version(version)
    if minimum and parts < parse_version(minimum):
        raise ValueError(f'{version} is below the recorded Windows version {minimum}. Choose {minimum} or higher.')
    if minimum and version not in release_targets(minimum).values():
        raise ValueError(f'Choose a rebuild or one Patch, Minor or Major bump from {minimum}.')
    changed = previous is not None and version != previous
    if changed and not note.strip():
        raise ValueError(f'Enter a version-change reason for {previous} → {version}.')
    return changed


def latest_archive(directory, identifier, *, for_build=None):
    """Find the latest verified archive, preferring this build's archive on retry."""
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
            when = datetime.fromisoformat(data['archived_at'])
            if when.utcoffset() is None:
                raise ValueError('archive timestamp has no timezone')
            sequence = data.get('sequence', 1)
            if type(sequence) is not int or sequence < 1:
                raise ValueError('invalid archive sequence')
            order = (for_build is not None and data.get('build_id') == for_build,
                     when.astimezone(timezone.utc), sequence)
            if latest is None or order > latest[0]:
                latest = (order, config_path, data)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f'Cannot safely read archive metadata {metadata_path.name}: {exc}') from exc
    return None if latest is None else (latest[1], latest[2])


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
        build_name = archive_names.build_filename(company_name, archived_at, sequence)
        if not any((directory / candidate).exists() for candidate in (name, metadata_name, build_name)):
            break
        sequence += 1
    metadata = prepare_metadata(customer_id=customer_id, company_name=company_name,
                                app_version=app_version, config_bytes=config_bytes,
                                config_modified_at=config_modified_at, archived_at=archived_at,
                                trusted_key_id=trusted_key_id, build_id=build_id,
                                installer_filename=installer_filename, config_filename=name,
                                sequence=sequence)
    return name, metadata_name, config_bytes, metadata


def capture_build(root, config_path, expected_config, values, *, note=''):
    """Capture reviewed inputs before a production installer build starts."""
    identifier = archive_names.customer_id(values['CUSTOMER_ID'])
    config_path = Path(config_path)
    before = config_path.stat()
    data = config_path.read_bytes()
    after = config_path.stat()
    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size) or data != expected_config:
        raise ValueError('config.py changed before the build; reopen or review the settings')
    if values.get('PRODUCTION_MODE') is not True:
        raise ValueError('Only production installer builds can be archived')
    version = values['APP_VERSION']
    previous_version, minimum_version = windows_build_versions(Path(root) / 'Development/client_configs', identifier)
    version_changed = validate_release_version(version, previous_version, minimum_version, note)
    note = note.strip() or None
    review_inputs.build_exe.validate_production_license_key(root)
    key_id = review_inputs.expected_key_id(root, 'production')
    if not key_id:
        raise ValueError('Cannot determine production trusted key ID')
    return {'customer_id': identifier, 'company_name': values['COMPANY_NAME'],
            'app_version': version, 'previous_app_version': previous_version,
            'version_change_reason': note if version_changed else None,
            'build_note': None if version_changed else note,
            'config_bytes': data,
            'config_modified_at': datetime.fromtimestamp(after.st_mtime, timezone.utc),
            'trusted_key_id': key_id, 'build_id': str(uuid.uuid4())}


def verify_build_inputs(root, config_path, context):
    if Path(config_path).read_bytes() != context['config_bytes']:
        raise ValueError('config.py changed during the build; the release cannot be recorded')
    review_inputs.build_exe.validate_production_license_key(root)
    if review_inputs.expected_key_id(root, 'production') != context['trusted_key_id']:
        raise ValueError('The production trusted key changed during the build')


def _write_new(path, data):
    """Publish a complete file without overwriting a concurrent writer's file."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.archive-', suffix='.tmp',
                                         delete=False) as output:
            temporary = Path(output.name)
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if os.name == 'nt':
            temporary.rename(path)
        else:
            os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _create_archive(directory, context, installer_filename, now):
    while True:
        name, metadata_name, data, metadata = prepare_archive(
            directory, customer_id=context['customer_id'], company_name=context['company_name'],
            app_version=context['app_version'], config_bytes=context['config_bytes'],
            config_modified_at=context['config_modified_at'], archived_at=now,
            trusted_key_id=context['trusted_key_id'], build_id=context['build_id'],
            installer_filename=installer_filename)
        config_path = directory / name
        try:
            _write_new(config_path, data)
        except FileExistsError:
            continue
        try:
            _write_new(directory / metadata_name,
                       (json.dumps(metadata, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
        except FileExistsError:
            config_path.unlink(missing_ok=True)
            continue
        except Exception:
            config_path.unlink(missing_ok=True)
            raise
        return config_path


def _write_history(directory, history, archived, now):
    data = (json.dumps(history, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    if archived:
        path = directory / (archived.name.removesuffix('_config.py') + '_build.json')
        try:
            _write_new(path, data)
        except FileExistsError:
            pass
        else:
            return path
    for sequence in count(1):
        name = archive_names.build_filename(history['company_name'], now, sequence)
        stem = name.removesuffix('_build.json')
        if any((directory / (stem + suffix)).exists() for suffix in ('_config.py', '_metadata.json')):
            continue
        path = directory / name
        try:
            _write_new(path, data)
        except FileExistsError:
            continue
        return path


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
    for path in _history_paths(directory):
        record = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(record, dict) and record.get('build_id') == context['build_id']:
            raise FileExistsError(f'Build history already exists: {path.name}')
    digest = fingerprint(context['config_bytes'])
    existing = latest_archive(directory, context['customer_id'], for_build=context['build_id'])
    if existing and existing[1]['config_sha256'] == digest:
        config_path, metadata = existing
        archived = config_path if metadata.get('build_id') == context['build_id'] else None
    else:
        archived = config_path = _create_archive(directory, context, installer_filename, now)
    history = {'schema_version': 1, 'platform': WINDOWS_PLATFORM, 'customer_id': context['customer_id'],
               'company_name': context['company_name'], 'app_version': context['app_version'],
               'previous_app_version': context.get('previous_app_version'),
               'version_change_reason': context.get('version_change_reason'), 'build_note': context.get('build_note'),
               'build_id': context['build_id'], 'installer_filename': installer_filename,
               'installer_status': 'succeeded', 'built_at': now.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
               'trusted_key_id': context['trusted_key_id'], 'config_sha256': digest,
               'config_filename': config_path.name}
    history_path = _write_history(directory, history, archived, now)
    return archived, history_path
