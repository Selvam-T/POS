"""Prepare a verified public-key entry for deliberate client provisioning."""

import argparse
import ast
import getpass
import hmac
import os
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import issuer

TRUSTED_KEYS_PATH = issuer.ROOT / 'Development' / 'src' / 'modules' / 'licensing' / 'trusted_keys.py'


def public_key_entry(public_path, private_path, password):
    """Return the key ID and public hex after checking the encrypted key pair."""
    with Path(public_path).open('rb') as public_file:
        public = public_file.read(33)
    key_id = issuer.key_id_for_public_key(public)
    private = issuer._load_key(private_path, password)
    expected = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    if not hmac.compare_digest(public, expected):
        raise ValueError('Public and private keys do not match')
    return key_id, public.hex()


def read_trusted_keys(path=TRUSTED_KEYS_PATH):
    """Read a literal mapping without executing application code."""
    data = Path(path).read_bytes()
    tree = ast.parse(data)
    matches = [node for node in tree.body if isinstance(node, ast.Assign)
               and any(isinstance(target, ast.Name) and target.id == '_PUBLIC_KEYS_HEX'
                       for target in node.targets)]
    if len(matches) != 1 or len(matches[0].targets) != 1:
        raise ValueError('Expected exactly one trusted-key assignment')
    node = matches[0]
    try:
        keys = ast.literal_eval(node.value)
    except (ValueError, TypeError) as exc:
        raise ValueError('Trusted keys must be a literal mapping') from exc
    if not isinstance(keys, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                                         for k, v in keys.items()):
        raise ValueError('Trusted keys must map strings to strings')
    return data, node, keys


def replace_trusted_keys(path, expected_data, key_id, public_hex):
    """Replace the mapping with one reviewed key, preserving the rest of the file."""
    path = Path(path)
    original, node, _ = read_trusted_keys(path)
    if original != expected_data:
        raise ValueError('Trusted keys changed since review; prepare the key again')
    if not isinstance(public_hex, str) or not re_full_public_key(public_hex, key_id):
        raise ValueError('Invalid public key or key ID')
    lines = original.splitlines(keepends=True)
    start = sum(len(line) for line in lines[:node.lineno - 1]) + node.col_offset
    end = sum(len(line) for line in lines[:node.end_lineno - 1]) + node.end_col_offset
    replacement = f'_PUBLIC_KEYS_HEX = {{{key_id!r}: {public_hex!r}}}'.encode('utf-8')
    updated = original[:start] + replacement + original[end:]
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.trusted-keys-', suffix='.tmp', delete=False) as f:
            temporary = f.name
            f.write(updated)
            f.flush()
            os.fsync(f.fileno())
        if path.read_bytes() != expected_data:
            raise ValueError('Trusted keys changed since review; prepare the key again')
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)


def re_full_public_key(public_hex, key_id):
    try:
        public = bytes.fromhex(public_hex)
        return len(public_hex) == 64 and issuer.key_id_for_public_key(public) == key_id
    except (ValueError, TypeError):
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public', required=True, help='Raw 32-byte Ed25519 public key')
    parser.add_argument('--private', required=True, help='Matching encrypted private key')
    args = parser.parse_args(argv)
    password = getpass.getpass('Private key passphrase: ')
    try:
        key_id, public_hex = public_key_entry(args.public, args.private, password)
    except (OSError, ValueError, TypeError):
        print('Unable to verify the key pair. Check the files and passphrase.', file=sys.stderr)
        return 1
    print('Public key verified. Review and copy this entry into trusted_keys.py:')
    print(f"    '{key_id}': '{public_hex}',")
    return 0


if __name__ == '__main__':
    sys.exit(main())
