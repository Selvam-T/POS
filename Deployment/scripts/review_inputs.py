"""Read-only checks for licensing and installer starter inputs."""

import ast
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

import build_exe


def expected_key_id(root, profile='production'):
    try:
        public = (Path(root) / 'Licensing/keys' / profile / f'{profile}-public.bin').read_bytes()
    except OSError:
        return None
    if len(public) != 32:
        return None
    return 'ed25519-' + hashlib.sha256(public).hexdigest()[:32]


def trusted_key_profile(root):
    """Identify the trusted key only when both its ID and bytes match a profile."""
    root = Path(root)
    try:
        tree = ast.parse((root / 'Development/src/modules/licensing/trusted_keys.py').read_bytes())
        entries = [n.value for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
                   and isinstance(n.targets[0], ast.Name) and n.targets[0].id == '_PUBLIC_KEYS_HEX']
        if len(entries) != 1:
            return None
        trusted = ast.literal_eval(entries[0])
        for profile in ('development', 'production'):
            try:
                public = (root / 'Licensing/keys' / profile / f'{profile}-public.bin').read_bytes()
            except OSError:
                continue
            if len(public) == 32:
                key_id = 'ed25519-' + hashlib.sha256(public).hexdigest()[:32]
                if trusted == {key_id: public.hex()}:
                    return profile
    except (OSError, ValueError, SyntaxError):
        pass
    return None


def licensing(root, profile='production'):
    root = Path(root)
    path = root / 'Development/src/modules/licensing/trusted_keys.py'
    tree = ast.parse(path.read_bytes())
    entries = [n.value for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
               and isinstance(n.targets[0], ast.Name) and n.targets[0].id == '_PUBLIC_KEYS_HEX']
    if len(entries) != 1:
        raise ValueError('Expected one trusted public-key mapping')
    keys = ast.literal_eval(entries[0])
    if not isinstance(keys, dict) or not keys or any(not isinstance(k, str) or not k for k in keys):
        raise ValueError('No usable trusted key IDs found')
    if profile == 'development':
        public_path = root / 'Licensing/keys/development/development-public.bin'
        try:
            public = public_path.read_bytes()
        except OSError as exc:
            return list(keys), False, f'Cannot read development public key: {exc}'
        if len(public) != 32:
            return list(keys), False, 'Development public key must be a 32-byte Ed25519 key'
        key_id = 'ed25519-' + hashlib.sha256(public).hexdigest()[:32]
        if keys != {key_id: public.hex()}:
            return list(keys), False, f'Trusted key does not match the development key.\nExpected: {key_id}'
        production_path = root / 'Licensing/keys/production/production-public.bin'
        if production_path.is_file() and production_path.read_bytes() == public:
            return list(keys), False, 'Development and production public keys must be different'
        return list(keys), True, 'Trusted key matches the development key.'
    try:
        build_exe.validate_production_license_key(root)
        return list(keys), True, 'Trusted key matches the production key.'
    except (OSError, ValueError, SyntaxError) as exc:
        return list(keys), False, str(exc)


def database(root, name):
    if not isinstance(name, str) or not name or Path(name).name != name or '/' in name or '\\' in name:
        raise ValueError('Select a database filename in Development/db.')
    path = Path(root) / 'Development/db' / name
    if not path.is_file():
        raise ValueError(f'Starter database not found: {path}')
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
            result = conn.execute('PRAGMA quick_check').fetchall()
        if result != [('ok',)]:
            raise ValueError(f'Database integrity check failed: {result}')
    except sqlite3.Error as exc:
        raise ValueError(f'Cannot check starter database: {exc}') from exc
    return path


def signature(paths):
    """Detect additions, removals and changes without reading customer file contents."""
    result = []
    for path in map(Path, paths):
        try:
            entries = [path, *sorted(path.rglob('*'))] if path.is_dir() else [path]
            for item in entries:
                stat = item.lstat()
                result.append((str(item), stat.st_size, stat.st_mtime_ns, stat.st_mode))
        except OSError as exc:
            result.append((str(path), type(exc).__name__, str(exc)))
    return tuple(result)
