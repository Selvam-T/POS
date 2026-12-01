"""Public verification keys trusted by the client; never store private keys here."""

from types import MappingProxyType


class TrustedKeyConfigurationError(ValueError):
    """The application has no usable trusted public-key configuration."""


# Provision deliberately before deployment: key ID -> 64 hexadecimal characters
# encoding the corresponding 32-byte Ed25519 PUBLIC key. Never add a private key.
# Empty by default; tests supply their own keys rather than trusting test keys here.
_PUBLIC_KEYS_HEX = {'ed25519-dffb12b25948b08a1cf3ee828715fc19': '385414beee3ab0aff901eba244acecfb02f9007f5b0584d43a264bfee33e6b4f'}


def trusted_public_keys():
    """Return an immutable key-ID-to-raw-public-key mapping, or fail closed."""
    if not _PUBLIC_KEYS_HEX:
        raise TrustedKeyConfigurationError('No trusted license verification key is configured')
    keys = {}
    for key_id, public_hex in _PUBLIC_KEYS_HEX.items():
        if not isinstance(key_id, str) or not key_id.strip() or len(key_id) > 128:
            raise TrustedKeyConfigurationError('Invalid trusted key ID')
        if not isinstance(public_hex, str) or len(public_hex) != 64:
            raise TrustedKeyConfigurationError('Invalid Ed25519 public key encoding')
        try:
            public_key = bytes.fromhex(public_hex)
        except ValueError as exc:
            raise TrustedKeyConfigurationError('Invalid Ed25519 public key encoding') from exc
        if len(public_key) != 32:
            raise TrustedKeyConfigurationError('Invalid Ed25519 public key length')
        keys[key_id] = public_key
    return MappingProxyType(keys)
