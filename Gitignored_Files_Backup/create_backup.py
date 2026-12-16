"""Export selected Gitignored inputs to a fixed folder for external storage."""

from __future__ import annotations

import ast
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent.parent
BACKUP_NAME = 'POS_dev-private'
PATTERNS = (
    'Development/license/*.lic',
    'Development/client_configs/*.py',
    'Development/client_configs/*.json',
    'Database_admin/config/.env',
    'Database_admin/data/imports/products.csv',
    'Database_admin/data/reference/*.csv',
    'Database_admin/data/reference/*.xls',
    'Database_admin/data/reference/*.xlsx',
    'Licensing/keys/development/development-private.pem',
    'Licensing/keys/development/development-public.bin',
    'Licensing/keys/production/production-private.pem',
    'Licensing/keys/production/production-public.bin',
    'Licensing/keys/passphrases.local.md',
    'Licensing/*.db',
    'Licensing/Issued_licenses/**/*.lic',
)
SLOTS = {BACKUP_NAME, '.staging', '.previous', '.backup.lock'}


def safe_path(root, relative):
    """Keep every read/write inside its project and reject redirected paths."""
    root = Path(root).resolve()
    relative = Path(relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError(f'Unsafe relative path: {relative}')
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink() or path.is_junction():
            raise ValueError(f'Linked paths are not supported: {relative}')
    if not path.resolve().is_relative_to(root):
        raise ValueError(f'Path escaped the project: {relative}')
    return path


def export_slot(root, name):
    if name not in SLOTS:
        raise ValueError('Unknown backup output slot')
    return safe_path(root, Path('Gitignored_Files_Backup') / 'exports' / name)


def remove_slot(root, name):
    # Validate the resolved absolute target before every recursive deletion.
    path = export_slot(root, name)
    if path.exists():
        if not path.is_dir():
            raise ValueError(f'Expected an export directory: {path}')
        shutil.rmtree(path)


def move_slot(root, source, destination):
    # Both resolved targets must be the known immediate children of exports/.
    source_path = export_slot(root, source)
    destination_path = export_slot(root, destination)
    if not source_path.is_dir() or destination_path.exists():
        raise ValueError(f'Cannot replace backup output: {source} -> {destination}')
    source_path.rename(destination_path)


@contextmanager
def backup_lock(root):
    path = export_slot(root, '.backup.lock')
    try:
        with path.open('x', encoding='utf-8') as stream:
            stream.write(str(os.getpid()) + '\n')
    except FileExistsError as exc:
        raise ValueError('Another backup may be running. See README.md before removing exports/.backup.lock.') from exc
    try:
        yield
    finally:
        export_slot(root, '.backup.lock').unlink(missing_ok=True)


def ignored_paths(root, names):
    """Use NUL separators to handle Windows stdin newlines and spaces safely."""
    result = subprocess.run(
        ['git', '-C', str(root), 'check-ignore', '--no-index', '-z', '--stdin'],
        input=('\0'.join(names) + '\0').encode('utf-8'), capture_output=True,
        check=False, timeout=30,
    )
    if result.returncode not in (0, 1):
        raise ValueError('Git ignore check failed; run this script inside its Git checkout')
    return {name for name in result.stdout.decode('utf-8').split('\0') if name}


def configured_database(root):
    path = safe_path(root, 'Development/src/config.py')
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    assignments = [node.value for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'DATABASE_FILENAME'
                           for target in node.targets)]
    if len(assignments) != 1:
        raise ValueError('config.py must assign DATABASE_FILENAME exactly once')
    name = ast.literal_eval(assignments[0])
    if (not isinstance(name, str) or not name or name in ('.', '..')
            or any(char in name for char in '/\\:\0')):
        raise ValueError('DATABASE_FILENAME must be a simple filename')
    relative = (Path('Development/db') / name).as_posix()
    if not safe_path(root, relative).is_file():
        raise ValueError(f'Required database is missing: {relative}')
    return relative


def collect_inputs(root):
    database = configured_database(root)
    files = {database}
    missing = []
    for pattern in PATTERNS:
        matches = []
        for path in sorted(root.glob(pattern)):
            relative = path.relative_to(root).as_posix()
            path = safe_path(root, relative)
            if path.is_file():
                matches.append(relative)
        files.update(matches)
        if not matches:
            missing.append(pattern)
    if not any(name.startswith('Development/license/') for name in files):
        missing.append('No installed license copy: restore or obtain a valid license before running POS.')
    # A changed policy must never silently export newly public/tracked inputs.
    public = files - ignored_paths(root, sorted(files))
    if public:
        raise ValueError('Selected files are no longer Gitignored: ' + ', '.join(sorted(public)))
    return sorted(files), missing, database


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def snapshot_database(source, target):
    deadline = time.monotonic() + 60

    def progress(*_):
        if time.monotonic() > deadline:
            raise TimeoutError('Database snapshot timed out; close database users and retry')

    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as connection:
        with closing(sqlite3.connect(target)) as backup:
            connection.backup(backup, pages=256, progress=progress, sleep=0.05)
            backup.execute('PRAGMA journal_mode=DELETE')
            if backup.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise ValueError(f'Database integrity check failed: {source.name}')


def git_value(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                            text=True, check=False, timeout=30)
    return result.stdout.strip() if result.returncode == 0 else None


def create_backup(root=ROOT):
    root = Path(root).resolve()
    exports = safe_path(root, 'Gitignored_Files_Backup/exports')
    probe = 'Gitignored_Files_Backup/exports/POS_dev-private/manifest.json'
    if probe not in ignored_paths(root, [probe]):
        raise ValueError('Backup exports must be Gitignored before copying private files')
    exports.mkdir(parents=True, exist_ok=True)
    with backup_lock(root):
        destination = export_slot(root, BACKUP_NAME)
        previous = export_slot(root, '.previous')
        # Recover an interrupted publish before replacing any existing output.
        if previous.exists():
            if destination.exists():
                remove_slot(root, '.previous')
            else:
                move_slot(root, '.previous', BACKUP_NAME)
        files, missing, database = collect_inputs(root)
        remove_slot(root, '.staging')
        staging = export_slot(root, '.staging')
        staging.mkdir()
        records = []
        for relative in files:
            source = safe_path(root, relative)
            target = safe_path(staging, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            is_database = relative == database or relative.startswith('Licensing/') and source.suffix.lower() == '.db'
            if is_database:
                snapshot_database(source, target)
                method = 'sqlite_backup'
            else:
                before = source.stat()
                shutil.copy2(source, target)
                after = source.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise ValueError(f'Source changed while copying: {relative}; close its editor/tool and retry')
                method = 'file_copy'
            records.append({'path': relative, 'bytes': target.stat().st_size,
                            'sha256': fingerprint(target), 'method': method})
        manifest = {'format_version': 1, 'git_commit': git_value(root, 'rev-parse', 'HEAD'),
                    'git_branch': git_value(root, 'branch', '--show-current'),
                    'working_tree_dirty': bool(git_value(root, 'status', '--porcelain')),
                    'files': records, 'missing_optional': missing}
        (staging / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        if destination.exists():
            move_slot(root, BACKUP_NAME, '.previous')
        try:
            move_slot(root, '.staging', BACKUP_NAME)
        except OSError:
            if previous.exists() and not destination.exists():
                move_slot(root, '.previous', BACKUP_NAME)
            raise
        remove_slot(root, '.previous')
        return destination, manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        destination, manifest = create_backup()
    except (OSError, ValueError, SyntaxError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(f'Backup failed: {exc}', file=sys.stderr)
        return 1
    print(f'Backup complete: {destination}')
    print(f'Exported {len(manifest["files"])} files. Source files were not moved or deleted.')
    for item in manifest['missing_optional']:
        print(f'Not present (optional): {item}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
