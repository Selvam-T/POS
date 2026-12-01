"""Prepare a verified public-key entry for deliberate client provisioning."""

import argparse
import getpass
import hmac
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
import issuer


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
