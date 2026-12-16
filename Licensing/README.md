# SelvamPOS developer licensing tools

This folder contains the developer-side tools for generating keys, issuing and
checking licenses, and retaining issuance records. Customer-side validation and
activation are in `Development/src/modules/licensing/`. The developer tools,
private keys, and registry do not belong in a customer installation.

## Folder contents

| File or folder | Purpose |
| --- | --- |
| `issuer.py` | Starts the issuer window without arguments; also provides command-line key generation, issuance, export, and verification. |
| `components/issuer_window.py` | Implements the **Generate key pair**, **Apply trusted key**, **Issue license**, and **Check license** screens. It is launched by `issuer.py`. |
| `components/issuer_style.qss` | Styles the issuer window; it is loaded by `issuer_window.py`. |
| `keys/development/` | Development public and private key pair. |
| `keys/production/` | Production public and private key pair. |
| `components/key_profile.py` | Provides the fixed key paths to the issuer and production build check. |
| `components/prepare_public_key.py` | Verifies key pairs and provides the trusted-key update used by the issuer window; its command-line interface prints a public-key entry. |
| `registry.db` | Default SQLite registry, created on first issuance. It records customer, machine, license, and signed license details for support and re-export. A different registry can be selected in the issuer. |
| `Issued_licenses/` | Exported customer `.lic` files. The `.gitkeep` file preserves the empty folder in Git. |
| `tests/` | Automated checks for the issuer, window, and public-key preparation. |
| `__pycache__/` | Python-generated cache; created locally. |

`Issued_licenses/` holds developer-side copies of issued **licenses**, not signing
keys. The POS does not read this folder at startup. The developer gives an
issued `.lic` to the customer, who imports it in the activation window. The POS
validates it and stores the accepted license as `license/license.lic` on that
computer. For source development that path is `Development/license/license.lic`;
for an installed customer application it is `<installation root>/license/license.lic`,
beside `app/`. This installed file is separate from the application executable;
the trusted public verification key is embedded in the application build.
Removing an exported copy from `Issued_licenses/` does not remove an installed
license, and removing the installed license does not remove the developer's copy.

The key and registry filenames above are examples of local files; production
should use a separate key pair and registry. The `.pem`, `.bin`, `.db`, and
`.lic` files are ignored by Git. Git ignore is not access control or backup:
restrict access to the private key and registry, and keep secure backups of the
private key, passphrase, and registry. Losing the private key or its passphrase
prevents issuing new licenses with that key; losing the registry loses its
issuance history unless restored from backup.

## Backup attention

The [private export tool](../Gitignored_Files_Backup/README.md) collects the key
pairs, registry databases, issued licenses, client archives, and local passphrase
file if present. Its fixed local export is overwritten on each successful run.
Copy it to secure external storage and verify restoration; a local export alone
does not establish an external backup. The export is not encrypted.

Back up:

- The production private key and matching public key in `keys/production/`.
  Preserve the private key's passphrase securely and separately from the key.
- The Development key pair if it is needed for development licenses.
- `registry.db` and any other issuance registries; use a SQLite-aware backup or
  close the issuer first. They contain the records needed to re-export licenses.
- `Issued_licenses/` copies and `Development/client_configs/` archives and build
  history, if needed for customer support and release records.

Also back up customer databases and runtime data as appropriate. Losing the
production private key or its passphrase prevents issuing further licenses with
that key. Keep an independently secured copy of the passphrases as well.

## Moving to another developer computer

For the project-wide minimum POS inputs, optional private data, and files that
can be regenerated, see the [backup and new-machine guide](../Gitignored_Files_Backup/README.md#restore-on-another-machine).

GitHub does not contain the following ignored local files. Keep secure backups
and restore the files you need after cloning the repository:

- `Licensing/keys/development/` and `Licensing/keys/production/`: the private `.pem`
  and matching public `.bin` files. They are not tied to a computer and remain
  valid on the replacement machine. Store each private-key passphrase securely
  and separately; it is not in Git or in the public key.
- `Licensing/registry.db` and any other licensing registry databases: issuance
  history and the signed license records used for support and re-export. Close
  the issuer before copying a registry, or use a SQLite-aware backup.
- `Licensing/Issued_licenses/*.lic`: retained exported copies of licenses. The
  registry can re-export licenses recorded in it if those copies are missing.
- `Development/license/license.lic`: the locally installed development license,
  if needed. A machine-bound trial or perpetual license for the old computer
  will not normally validate on the new one; issue a license for the new
  machine ID. An unexpired demo license is not machine-bound.

Other ignored local project data includes `Development/db/`,
`Development/backups/`, and `Development/live_logs/`. The repository's
`Development/runtime_data/` JSON and ads are approved for Git tracking; commit
their changes before relying on a new clone. Customer-installed runtime data
still needs its own backup. Retain chosen historical backups separately; logs
are optional for troubleshooting. Copy SQLite databases safely, including committed
WAL data, using a SQLite-aware backup or after all connections are closed.
Local `.env` files and credential or token files are also ignored if used; move
only those needed, using appropriate security. `.venv/` is ignored and should be
recreated and dependencies installed on the new computer. Generated build and
release outputs are ignored and can be rebuilt or retained separately if needed.

On the new computer, restore the key files to their original folders and the
registry to its intended location. Verify the key pair in the issuer, then
apply the appropriate public key before running or building the POS. Keep the
production private key and passphrase out of customer installations.

One production key pair normally serves all customers: the developer uses the
same production private key to sign each customer's separate `.lic` containing
their details and machine ID. The matching production public key is included in
the POS build and verifies those licenses. A separate key pair per customer is
not required. Use a different pair for testing.

## Workflow

For customer machine binding, SelvamPOS hashes the firmware system UUID, or a
motherboard serial fallback. It does not use an SSD or Windows installation ID.
A second Windows installation on another SSD in the same physical PC normally
accepts the existing license when its recorded identifier is unchanged. See
[UUID/SMBIOS and license reuse](../Development/src/module_docs/licensing.md#uuid-and-smbios)
before issuing a replacement after a hardware or OS change.

Run commands from the repository root in Windows PowerShell using the project
environment. Install the repository-root `requirements.txt` for full developer
setup; licensing packages are supplied by its Development include.

1. **Generate a key pair.** Run the issuer:

   ```powershell
   .\.venv\Scripts\python.exe Licensing\issuer.py
   ```

   In **Generate key pair**, select **Development** or **Production** and provide a
   passphrase of at least 12 characters. The window creates the pair in
   `Licensing/keys/development/` or `Licensing/keys/production/`. The tab shows
   existing files and the public key ID; generation is disabled if either key
   file exists. Verify the pair in **Apply trusted key**. It does not
   overwrite existing keys. Preserve the pair; do not generate one per customer.

2. **Prepare the trusted key.** In **Apply trusted key**, select **Development** or **Production** to load its key paths, click **Verify key pair**, and enter the
   passphrase. Review the displayed key ID and existing trusted key IDs, then
   click **Apply trusted key** and confirm. This replaces the trusted-key
   mapping in `Development/src/modules/licensing/trusted_keys.py` with the
   selected public key. The tab’s information card shows which profile was
   applied. If you select **No**, the card shows the trusted key IDs still in
   use.

   Changing the selection alone does not change the trusted key:
   verify and apply it.
   Do this once for each key used by a given POS source configuration: use the
   development pair for development testing; switch to the separate production pair
   before building a customer release. Rebuild the customer application after
   changing the trusted key. You do not need to repeat this for each customer
   when issuing with the same key. Replacing the mapping removes previously
   trusted keys; licenses signed by them will not validate in the new build.
   The production executable build checks that the production public key
   differs from the development public key, and that the configured
   trusted key matches it. Both public key files must exist for this check.
   This verifies configuration, not whether a developer correctly labelled the
   keys. The customer application does not read the private key.

3. **Issue a customer license.** Run `issuer.py` again if the window is closed.
   In **Issue license**, enter the customer name and the machine ID supplied by
   the customer for a machine-bound license, select `PERPETUAL`, `TRIAL`, or
   `DEMO`, and select the registry and the
   private key corresponding to the public key trusted by the customer build.
   For a trial or demo, select the final valid UTC date. Demo requires no machine
   ID and can be copied to any computer until expiry. The issuer asks for the key
   passphrase, signs and records the license, and exports a `.lic` file to
   `Issued_licenses/`. Provide that file to the customer for activation.

   A demo may be signed with the development or production private key, depending on
   the POS application receiving it. Use the development private key when that POS
   trusts the development public key; use the production private key when it trusts
   the production public key. The license type does not select the signing key.

4. **Check a license when needed.** In **Check license**, select the `.lic` and
   corresponding public `.bin`, then select **Verify signature and dates**.
   The check uses the current computer's clock and displays the signed machine
   ID when validation succeeds. It does not compare that ID with this computer
   or establish that the license matches the customer's current machine.

`issuer.py` also supports command-line operations, including exporting an
existing license by ID. Run `issuer.py --help` for the available commands and
`issuer.py <command> --help` for their options. `prepare_public_key.py` can also
be run from the command line to print the verified public entry; the issuer's
**Apply trusted key** tab provides the review and apply workflow.

For the license format, activation workflow, registry recovery, and replacement
requests, see [licensing.md](../Development/src/module_docs/licensing.md).
