# SelvamPOS developer licensing tools

This folder contains the developer-side tools for generating keys, issuing and
checking licenses, and retaining issuance records. Customer-side validation and
activation are in `Development/src/modules/licensing/`. The developer tools,
private keys, and registry do not belong in a customer installation.

## Folder contents

| File or folder | Purpose |
| --- | --- |
| `issuer.py` | Starts the issuer window without arguments; also provides command-line key generation, issuance, export, and verification. |
| `components/issuer_window.py` | Implements the **Generate key pair**, **Prepare trusted key**, **Issue license**, and **Check license** screens. It is launched by `issuer.py`. |
| `components/issuer_style.qss` | Styles the issuer window; it is loaded by `issuer_window.py`. |
| `keys/test/` | Test public and private key pair. |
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

One production key pair normally serves all customers: the developer uses the
same production private key to sign each customer's separate `.lic` containing
their details and machine ID. The matching production public key is included in
the POS build and verifies those licenses. A separate key pair per customer is
not required. Use a different pair for testing.

## Workflow

Run commands from the repository root in Windows PowerShell using the project
environment. Install the dependencies in `Development/requirements.txt` first.

1. **Generate a key pair.** Run the issuer:

   ```powershell
   .\.venv\Scripts\python.exe Licensing\issuer.py
   ```

   In **Generate key pair**, select **Test** or **Production** and provide a
   passphrase of at least 12 characters. The window creates the pair in
   `Licensing/keys/test/` or `Licensing/keys/production/`. It does not
   overwrite existing keys. Preserve the pair; do not generate one per customer.

2. **Prepare the trusted key.** In **Prepare trusted key**, select **Test** or **Production**, click **Load
   profile**, then **Verify key pair**, and enter the
   passphrase. Review the displayed key ID and existing trusted key IDs, then
   click **Apply trusted key** and confirm. This replaces the trusted-key
   mapping in `Development/src/modules/licensing/trusted_keys.py` with the
   selected public key. The private key and passphrase are not written there.

   Changing the selection alone does not change the trusted key:
   load, verify and apply it.
   Do this once for each key used by a given POS source configuration: use the
   test pair for development testing; switch to the separate production pair
   before building a customer release. Rebuild the customer application after
   changing the trusted key. You do not need to repeat this for each customer
   when issuing with the same key. Replacing the mapping removes previously
   trusted keys; licenses signed by them will not validate in the new build.
   The production executable build checks that the production public key
   differs from the test public key, and that the configured
   trusted key matches it. Both public key files must exist for this check.
   This verifies configuration, not whether a developer correctly labelled the
   keys. The customer application does not read the private key.

3. **Issue a customer license.** Run `issuer.py` again if the window is closed.
   In **Issue license**, enter the customer name and the machine ID supplied by
   the customer, select `PERPETUAL` or `TRIAL`, and select the registry and the
   private key corresponding to the public key trusted by the customer build.
   For a trial, select the final valid UTC date. The issuer asks for the key
   passphrase, signs and records the license, and exports a `.lic` file to
   `Issued_licenses/`. Provide that file to the customer for activation.

4. **Check a license when needed.** In **Check license**, select the `.lic` and
   corresponding public `.bin`. The check uses the current computer's machine
   ID and clock; a mismatch on the developer's computer does not mean it will
   fail on the customer's computer.

`issuer.py` also supports command-line operations, including exporting an
existing license by ID. Run `issuer.py --help` for the available commands and
`issuer.py <command> --help` for their options. `prepare_public_key.py` can also
be run from the command line to print the verified public entry; the issuer's
**Prepare trusted key** tab provides the review and apply workflow.

For the license format, activation workflow, registry recovery, and replacement
requests, see [licensing.md](../Development/src/module_docs/licensing.md).
