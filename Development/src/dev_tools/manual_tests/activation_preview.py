"""Open the standalone activation dialog with an explicitly supplied test public key."""

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PyQt5.QtWidgets import QApplication
from modules.licensing.activation_dialog import ActivationDialog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public', required=True, help='Raw 32-byte test public key')
    parser.add_argument('--key-id', help='Override key ID for older test licenses')
    args = parser.parse_args()
    try:
        with Path(args.public).open('rb') as file:
            public = file.read(33)
        if len(public) != 32:
            raise ValueError('Expected a raw 32-byte Ed25519 public key')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    key_id = args.key_id or 'ed25519-' + hashlib.sha256(public).hexdigest()[:32]
    app = QApplication.instance() or QApplication(sys.argv[:1])
    dialog = ActivationDialog({key_id: public})
    dialog.exec_()
    return 0


if __name__ == '__main__':
    sys.exit(main())
