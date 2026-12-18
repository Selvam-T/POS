# SelvamPOS developer licensing guide

Run [`Licensing/issuer.py`](issuer.py) from the repository root to open the
SelvamPOS license issuer. A signed license authorizes a customer to use
SelvamPOS and specifies which computer can run it and how long it remains valid.

For **TRIAL** and **PERPETUAL** licenses, the customer provides the **machine ID**
shown in the POS activation window. On Windows, SelvamPOS generates this ID
using a SHA-256 hash derived from the computer's firmware system UUID, with
the motherboard serial number as a fallback. The issuer includes the ID in
the signed license. SelvamPOS checks that it matches the computer running
the application. A **DEMO** license works across computers until it expires.

The issuer window has four tabs.

| Function | What it does |
|---|---|
| [Generate key pair](#5-generate-a-key-pair) | Creates a private key to sign licenses and a matching public key to verify them. |
| [Apply trusted key](#6-apply-the-trusted-key) | Verifies the key pair and sets the public key that the next SelvamPOS build will trust. |
| [Issue license](#7-issue-a-customer-license) | Signs the customer's license, records it in the registry and exports a `.lic` file for activation. |
| [Check license](#8-check-a-license) | Verifies the signature and dates and displays the signed machine ID, if present, for comparison. |

**Choose a workflow**

[Open the issuer](#4-launch-the-license-issuer), then choose your task.

1. **[Issue a license for a customer](#7-issue-a-customer-license)** — Choose the
   [license type](#2-licensing-concepts), enter the required customer details
   and sign the license with the key that matches the customer's build.
2. **[Apply the trusted key for Development or Production](#6-apply-the-trusted-key)** —
   Choose the [Development profile for testing or Production for customer releases](#3-development-and-production-licensing).
   Verify the key pair and apply the public key before building.
3. **[Check whether a license is valid](#8-check-a-license)** — Verify the
   signature and dates. For TRIAL or PERPETUAL licenses, also compare the signed
   machine ID with the ID in the customer's activation window.

## 1. Licensing folder contents

| File or folder | Purpose |
| --- | --- |
| `issuer.py` | Starts the issuer window without arguments; also provides command-line key generation, issuance, export, and verification. |
| `components/issuer_window.py` | Implements the **Generate key pair**, **Apply trusted key**, **Issue license**, and **Check license** screens. It is launched by `issuer.py`. |
| `components/issuer_style.qss` | Styles the issuer window; it is loaded by `issuer_window.py`. |
| `keys/development/` | Development public and private key pair. |
| `keys/production/` | Production public and private key pair. |
| [`passphrases.md`](passphrases.md) | Local, Git-ignored reference for private-key passphrases. Keep it confidential and back it up separately. |
| `components/key_profile.py` | Provides the fixed key paths to the issuer and production build check. |
| `components/prepare_public_key.py` | Verifies key pairs and provides the trusted-key update used by the issuer window; its command-line interface prints a public-key entry. |
| `registry.db` | Default SQLite registry, created on first issuance. It records customer, machine, license, and signed license details for support and re-export. A different registry can be selected in the issuer. |
| `Issued_licenses/` | Exported customer `.lic` files. The `.gitkeep` file preserves the empty folder in Git. |
| `tests/` | Automated checks for the issuer, window, and public-key preparation. |
| `__pycache__/` | Python-generated cache; created locally. |

## 2. Licensing concepts

The issuer signs each license with an encrypted private key. Its passphrase
unlocks that key for signing. The POS uses the matching public key embedded
in the application to verify the signature. A key ID identifies which key the
application trusts.

| License type | Machine ID | Expiry |
|---|---|---|
| `PERPETUAL` | Required | No expiry |
| `TRIAL` | Required | Final valid date in UTC |
| `DEMO` | Omitted | Final valid date in UTC |

For machine-bound licenses, use the ID displayed in the POS activation window.
SelvamPOS derives it from the firmware UUID or a motherboard serial fallback.
Changing the SSD or reinstalling Windows usually leaves the ID unchanged.
Check [machine ID and license reuse](../Development/src/module_docs/licensing.md#uuid-and-smbios)
before issuing a replacement.

## 3. Development and production licensing

| Profile | Key folder | Use |
|---|---|---|
| Development | `keys/development/` | Local development and testing |
| Production | `keys/production/` | Customer releases |

Choose the signing key that matches the public key trusted by the receiving
application. This applies to all license types, including DEMO. One production
key pair normally serves all customers. Each customer receives a separate
signed license. Keep test and production registries separate.

## 4. Launch the license issuer

Set up the [Python environment](../Technical_Docs/Python_Environment/Python%20Environment.md),
then run this command in PowerShell from the repository root.

```powershell
.\.venv\Scripts\python.exe Licensing\issuer.py
```

The four tabs correspond to sections 5–8. If the customer build already trusts
your production key, go straight to [section 7](#7-issue-a-customer-license).
For command-line options, append `--help` or `<command> --help`.

## 5. Generate a key pair

First check whether the profile already has keys. On a replacement computer,
[restore the original pair](#11-moving-to-another-developer-computer) before
considering new keys.

1. Open **Generate key pair** and select **Development** or **Production**.
2. Enter a passphrase of at least 12 characters and generate the pair.
3. Back up the private `.pem`, public `.bin` and passphrase as described in
   [section 10](#10-backup-and-security).

The issuer disables generation if either key file exists. If one is missing,
check your backups before proceeding.

## 6. Apply the trusted key

1. Open **Apply trusted key** and select the profile.
2. Click **Verify key pair** and enter its passphrase.
3. Compare the displayed key ID with the currently trusted IDs. To switch
   keys, click **Apply trusted key** and confirm.

**Applying a key replaces the trusted keys** in
[trusted_keys.py](../Development/src/modules/licensing/trusted_keys.py).
Selecting a profile alone leaves them unchanged. Rebuild the application
after switching keys. Licenses signed by a removed key will fail validation
in the new build.

Before a [production build](../Deployment/README.md), make both public key
files available. The build checks that they differ and that the application
trusts the production key. Repeat this setup only when the trusted key changes.

## 7. Issue a customer license

1. In **Issue license**, enter the customer name and select the license type.
   Supply the machine ID and final valid UTC date as required by
   [section 2](#2-licensing-concepts).
2. Select the intended registry and the private key matching the customer build.
3. Issue the license and enter the key passphrase when prompted. The issuer
   signs the license, records it and exports a `.lic` file to `Issued_licenses/`.
4. Send only the customer's `.lic` file for import in the POS activation window.

The POS saves the accepted license as `<installation root>/license/license.lic`
or `Development/license/license.lic` when running from source. The installed
license and the developer's exported copy are independent.

## 8. Check a license

In **Check license**, select the `.lic` and matching public `.bin` file.
Click **Verify signature and dates**. The issuer checks the signature and
validity dates using the current computer's clock.

For a machine-bound license, compare the displayed signed machine ID with
the customer's current activation window. The issuer does not make this
comparison automatically.

## 9. License registry and issued licenses

The issuer creates `registry.db` on first issuance unless you select another
registry. It stores customer details, machine IDs and signed license records.
`Issued_licenses/` holds exported copies. If a copy is lost, use its license ID
to re-export the recorded license from the original registry.

From the repository root, replace both placeholders with the recorded ID and
a new output filename. Adjust the registry path if needed.

```powershell
.\.venv\Scripts\python.exe Licensing\issuer.py export --registry Licensing\registry.db --license-id "<license-id>" --output "Licensing\Issued_licenses\<filename>.lic"
```

See [license recovery and replacement](../Development/src/module_docs/licensing.md)
if the original record is unavailable.

## 10. Backup and security

- **Keys** — Back up both key pairs. Losing a private key or its passphrase
  prevents further signing with that key. Keep the issuer, private keys,
  passphrases and registry off customer computers.
- **Passphrases** — Restrict access to the local [`passphrases.md`](passphrases.md).
  Keep an independently secured backup separate from the keys. Git ignores
  this file. The [private export tool](../Gitignored_Files_Backup/README.md)
  includes `Licensing/passphrases.md` when present. Protect the unencrypted
  export because it can contain both the private keys and their passphrases.
- **Registries** — Close the issuer before copying each registry or use a
  SQLite-aware backup. Loss of a registry removes access to its issuance
  history and re-export records unless a backup is available.
- **Support files** — Preserve issued licenses, customer configuration archives
  and build records. Back up customer databases and runtime data separately.
- **Exports** — The private export is unencrypted and replaced on each successful
  run. Secure the external copy and verify that you can restore it.

<a id="moving-to-another-developer-computer"></a>

## 11. Moving to another developer computer

1. Clone the project and recreate the Python environment. Follow the
   [new-machine guide](../Gitignored_Files_Backup/README.md#restore-on-another-machine)
   for other local project files.
2. Restore the original key pairs to their profile folders. Retrieve the
   passphrases from their separate backup. Signing keys can move between computers.
3. Restore each registry and any retained `.lic` copies. Check that the issuer
   points to the intended registry.
4. Verify the key pair and compare the trusted key ID as described in
   [section 6](#6-apply-the-trusted-key). Apply the key only if required.
5. For local POS testing, check the new machine ID. A changed ID requires a
   new TRIAL or PERPETUAL license. An unexpired DEMO license can move between
   computers if the application trusts its signing key.
