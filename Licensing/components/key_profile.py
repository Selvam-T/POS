"""Fixed developer-side locations for development and production signing keys."""

from pathlib import Path


def read_profile(root=None):
    licensing = Path(root) / 'Licensing' if root is not None else Path(__file__).resolve().parent.parent
    return {f'{profile.upper()}_{kind.upper()}_KEY':
            licensing / 'keys' / profile / f'{profile}-{kind}.{extension}'
            for profile in ('development', 'production')
            for kind, extension in (('public', 'bin'), ('private', 'pem'))}
