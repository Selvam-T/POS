# Licensing

## Purpose and current status

SelvamPOS uses signed licenses. Trial and perpetual licenses are machine-bound; demo licenses work on any machine until expiry. The client validates a license; the developer approves customers and issues licenses. The startup gate requires a trusted public key and a valid license before login. No production public key is configured yet.

Developer approval is the manual decision to issue a license after reviewing the customer and machine ID. A machine ID alone does not prove a customer's identity. Client validation checks the signed license, dates, and current machine; it does not make the approval decision or contain the developer's private key.

## Machine ID

### UUID and SMBIOS

A **UUID (Universally Unique Identifier)** is a 128-bit identifier, commonly
written as 32 hexadecimal digits and four hyphens (36 characters in total), for
example `550e8400-e29b-41d4-a716-446655440000`. UUID schemes allow identifiers to
be generated without a central registration authority. See [RFC 9562](https://www.rfc-editor.org/rfc/rfc9562.html).

For SelvamPOS, the relevant UUID is the computer's **SMBIOS (System Management
BIOS) system UUID**. On a physical PC, this is normally provided by the
manufacturer through system firmware, in the **Type 1 System Information**
structure. Windows exposes it as `Win32_ComputerSystemProduct.UUID`.
It is a system identifier, not the SSD serial number or a Windows installation
ID. See [Microsoft's UUID property documentation](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-computersystemproduct#properties).

The firmware value normally survives formatting/replacing an SSD or reinstalling
Windows. It is useful for machine-bound licensing, but should not be described
as permanently hardcoded, tamper-proof, or guaranteed unique: firmware servicing,
motherboard replacement, manufacturer defaults, and VM configuration/cloning can
change or duplicate identifiers. A VM exposes its virtual hardware identity,
which may differ from the physical host's identity.

### From firmware identifier to SelvamPOS machine ID

`Development/src/modules/licensing/machine_id.py` queries Windows CIM for the system UUID, falling back to the motherboard serial number if the UUID is unavailable or a placeholder. If neither is usable, it returns an error. A query failure is reported separately and does not silently switch sources.

SelvamPOS reads an existing identifier; it does not create a new random UUID on
each installation. It uses one source, not a combination of disk, network, and
Windows account details:

```text
Firmware system UUID (preferred) or motherboard serial number (fallback)
    -> normalize -> add SelvamPOS/version/source prefix -> SHA-256
    -> SPOS1-UUID-<digest> or SPOS1-BOARD-<digest>
```

The format is `SPOS1-<source>-<digest>`: `SPOS1` is version 1, the source is `UUID` or `BOARD`, and the digest is the uppercase SHA-256 hash of UTF-8 `SelvamPOS|machine-id|1|<source>|<normalized identifier>`. Whitespace is trimmed and collapsed, letters uppercased, and UUIDs canonicalized. Raw hardware identifiers are not included.

Example:

```text
SPOS1-UUID-E6C735F38B833E61AFE90DDEE3A45271C7780BDBAB3C1BA969A74B85D3F99FBE
```

Here, `UUID` means the system UUID was used; the last 64 characters are its derived digest. A machine ID is sensitive activation information. Hardware identifiers can change or be duplicated, particularly in cloned virtual machines, and a hardware change can require license reissue.

### SSD, Windows reinstall, and license reuse

| Change | Expected effect under the current implementation |
| --- | --- |
| Format/replace the SSD, or reinstall Windows on the same physical PC | Normally the same machine ID when the firmware identifier is unchanged. |
| Boot a second Windows installation from another internal SSD in the same PC | Normally the same machine ID; the SSD and Windows installation are not inputs. |
| Replace the motherboard, service/reprogram firmware identity, or move to another PC | The identifier may change; compare it before deciding whether to reissue the license. |
| Run Windows inside a new or recreated VM | The virtual UUID may differ from the host or previous VM; compare IDs. Cloned VMs can also share IDs. |

After reinstalling Windows or POS, import the existing signed `.lic` file first.
Its local copy may be missing even though the hardware ID is unchanged. If the
license is valid, unexpired where applicable, and trusted by that POS build, no
replacement is needed solely because the SSD or Windows installation changed.
For an ID mismatch, review the original signed ID and its `UUID`/`BOARD` source
before issuing a replacement. Validation recalculates the source recorded in the
license, rather than switching to whichever source is currently preferred.

## License format and validation

`Development/src/modules/licensing/validator.py` verifies a UTF-8 JSON license of up to 16 KiB using a trusted Ed25519 public key. Its fields are `schema_version`, `license_id`, `customer_name`, `machine_id`, `license_type`, `issued_at`, `expires_at`, `key_id`, and `signature`.

Types are `TRIAL`, `PERPETUAL`, and `DEMO`. Dates use UTC `YYYY-MM-DDTHH:MM:SSZ`. Trial and demo licenses require an expiry after issuance and expire at that instant; a perpetual license has a null expiry. Trial and perpetual licenses require a machine ID. A demo license has `machine_id: null` and skips hardware identification, including when a machine identifier is unavailable. A clock earlier than issuance makes any license not yet valid. Offline expiry depends on the local clock, so a later clock rollback can extend a trial or demo.

The issuer signs every field except `signature` as UTF-8 JSON with sorted keys, no extra whitespace, and unescaped Unicode. The signature is encoded as Base64. The validator selects a trusted public key using `key_id` and checks the signature and fields. For machine-bound licenses, it recalculates the machine ID using the **recorded source** and does not switch sources if that source cannot be read.

A valid demo license can be copied and used on multiple computers until its expiry; offline validation cannot limit simultaneous copies or remotely revoke it. Login credentials are still required. A demo license does not automatically change the database or restrict POS features.

A demo license may use the development or production signing key: choose the private key matching the public key trusted by the POS build that will use it. Development and production describe the key environment, not the license type.

Ed25519 is the selected algorithm. Changing it requires coordinated issuer, client, key, format, and verification changes, plus a compatibility or reissue plan; changing `config.py` alone is insufficient.

| Status | Meaning |
| --- | --- |
| `VALID` | Signature, fields and dates pass; machine-bound licenses also match the current machine. |
| `MISSING` | License file was not found. |
| `MALFORMED` | File, signature encoding, or fields are invalid, incomplete, or oversized. |
| `INVALID_SIGNATURE` | The signature does not verify with the selected public key and signed contents. |
| `UNKNOWN_KEY` | The license's key ID is absent from the trusted public keys. |
| `MACHINE_MISMATCH` | The recalculated machine ID differs from the signed ID. |
| `MACHINE_ID_UNAVAILABLE` | The recorded machine identifier source could not be used. |
| `EXPIRED` | A trial or demo has reached its expiry instant. |
| `NOT_YET_VALID` | The current time is before the signed issue time. |
| `UNSUPPORTED_SCHEMA` | The license format version is unsupported. |
| `IO_ERROR` | The license file could not be read. |

The validator returns the first applicable status. The activation dialog translates failures into customer-facing error messages.

## Developer issuer

`Licensing/issuer.py` opens the developer interface in `Licensing/components/issuer_window.py`. It creates passphrase-encrypted Ed25519 private keys and corresponding public keys, issues licenses, and maintains a SQLite registry. Key pairs reside in `Licensing/keys/development/` and `Licensing/keys/production/`; the registry defaults to `Licensing/registry.db`. The issuer, registry, and private key must not be included in customer builds. Git ignores the private `.pem`, public `.bin`, registry `.db`, and issued `.lic` files; ignoring them does not prevent other users from accessing them or provide a backup. Use Windows access controls and separate secure backups. Keep development and production keys and registries separate.

The private `.pem` signs licenses and must remain secret. The corresponding public `.bin` lets the client verify signatures; it cannot sign a license. Preserve the matching key pair and private-key passphrase: losing the private key or passphrase prevents issuing more licenses under that key. Existing signed licenses can still be verified with the trusted public key. A new key needs a client trust update before its licenses can be accepted.

Key pairs are not tied to a developer computer. The `.pem` and `.bin` files and registry databases are ignored by Git, so back them up and restore them when moving to another developer computer; keep the private-key passphrase securely and separately. See [Licensing/README.md](../../../Licensing/README.md#moving-to-another-developer-computer) for the local files to preserve and restore.

One production key pair normally serves all customers. The developer signs a separate `.lic` for each customer with the same production private key; each license contains that customer's details and machine ID. The corresponding public key in the POS build verifies those licenses. Separate customer key pairs are not required.

Client trust is configured in `Development/src/modules/licensing/trusted_keys.py` as a mapping of key IDs to 32-byte Ed25519 public keys encoded as 64 hexadecimal characters. The module exposes an immutable mapping to the validator and rejects empty or malformed configuration. It currently contains no production key. Before a customer release, provision the intended production **public** key and matching key ID deliberately; never put a private key or passphrase in the client. A trusted key or key ID change requires a client update and a plan for existing licenses.

### Provisioning a production public key

1. Generate a dedicated production key pair in the developer issuer, separate from all development keys. Protect and back up the encrypted private key and its passphrase separately.
2. In **Apply trusted key**, select **Production** to load its key paths, click **Verify key pair**, and enter the passphrase. Review the verified key ID and currently trusted IDs.
3. Click **Apply trusted key** and confirm. The tool replaces the mapping in `trusted_keys.py` with the verified public key. Existing keys are removed from that source configuration, so licenses signed by them will not validate in a build using it. Build the customer application after applying the production key. Deploy only the public key in the client; never include the private key, passphrase, or registry.

Prepare a key when configuring a test environment or changing the key trusted by a future build; it is not necessary for every license issued with the same key. Existing customer installations require a software update to trust a newly configured key. The separate `prepare_public_key.py` command-line interface can also verify a pair and print its public entry without modifying files.

The issuer's dropdown selects a pair from the fixed development or production key folder. Selecting a profile alone does not update the trusted mapping. The production build checks the production public key against the mapping and rejects an identical development key. Trial and perpetual licenses both require a machine ID; development and production refer to distinct signing keys, not license types.

The registry records each signed license, unique ID, customer, machine ID, type, dates, key ID, status, and optional replaced-license ID. It can re-export a recorded license and reuse a customer and machine ID for a new license. If the registry is lost, restore a backup to recover those records and exports. Without a backup, the developer can start a new registry and issue a new license with the same private key and the customer's machine ID, but the previous records and IDs are not recovered. Reissue does not revoke an earlier offline license; offline clients cannot be remotely revoked. A compromised private key requires a trusted-client-key replacement plan.

Start the interface from the repository root with:

```powershell
.\.venv\Scripts\python.exe Licensing\issuer.py
```

Choose **Generate key pair**, select **Development** or **Production**, and supply and confirm a passphrase of at least 12 characters. The tool creates the pair in the matching `Licensing/keys/` folder without overwriting existing files. Keep the passphrase separate from the private key.

Choose **Issue license**, enter the customer name, select `PERPETUAL`, `TRIAL`, or `DEMO`, and select the private key and registry database. A machine ID is required for trial and perpetual licenses and disabled for demo. The registry may be the default `Licensing/registry.db`, another `.db` directly in `Licensing/`, or a file outside the repository; the tool creates it on first issuance if it does not exist. A trial or demo's **Valid through** date is in UTC and remains valid through that calendar date; expiry is the following midnight UTC. Enter the private-key passphrase when prompted. The issuer derives the key ID from the public key and generates the issue time and license ID; customer information is not read from `config.py`. In the registry, an empty machine ID represents a demo license.

The interface exports the license to `Licensing/Issued_licenses/`, using a sanitized customer name and the computer's local date and time, for example `anumani_27112026063411.lic` (day, month, year, hour, minute, second). If that name already exists, a numeric suffix is added. The interface displays the resulting path and will not overwrite an existing file. License files are ignored by Git but still need appropriate access controls. Customer import validates the selected `.lic` file and saves it as `license.lic` regardless of its original filename.

The registry retains prior customer and machine information. The interface currently requires re-entering those details for a new license; the command-line interface also supports reuse and recovery of a recorded license. Reissuing does not revoke an earlier license.

Choose **Check license** to select a license and its public `.bin` key and verify the signature and dates. The issuer derives the key ID automatically and displays the signed machine ID after successful verification. The check does not compare that ID with the current computer or establish whether it matches the customer's machine. It does not modify the license or contact the customer.

### Reviewing a replacement request

1. Verify the requester and find the customer's original issuance record in the registry, or inspect a securely retained copy of the original `.lic`. The issuer window does not yet provide a customer search screen; use an appropriate SQLite viewer for the registry if needed, without modifying its records.
2. Compare the original signed `machine_id` with the current ID provided by the customer. If they match, investigate the issue and, where appropriate, re-export the original license. If they differ, ask what changed and review supporting information before issuing a replacement.
3. Record the reason and approval for any replacement in your support process, and retain the original record. A replacement license may use the new ID; it does not deactivate the old offline license.

An ID difference does not prove dishonesty: motherboard or virtual-machine changes can alter it. Nor can an offline ID prove that the original machine is no longer in use. Photos or a remote support session may help investigate, but cannot guarantee exclusive use. An online activation service would be needed for stronger central control.

**Example: editing a license for another computer.** A customer copies a working `.lic` from computer A to computer B, obtains B's machine ID, and replaces the `machine_id` field in the copied file. This does not activate B: the original Ed25519 signature covers A's machine ID and all other license fields. Changing that ID invalidates the signature, so validation rejects the edited file before it can replace an existing license. Creating a valid signature for B requires the developer's private key and a newly issued license. Local application code can still be patched, so this is a practical deterrent rather than absolute protection.

## Activation dialog and storage

`Development/src/modules/licensing/activation_dialog.py` displays the machine ID and lets the customer copy the complete ID and select a `.lic` file. The customer sends the ID to the developer, receives a signed license, and selects that file in the dialog. Validation and storage failures are displayed as errors. A successful import closes the dialog without a success message.

The issuer's `Licensing/Issued_licenses/` contains developer-side copies of issued licenses. The POS does not read that folder at startup. After import, the POS reads the separately stored `license/license.lic` on its own machine; this license file is not embedded in the executable. The application build contains the trusted public verification key, while the developer retains the private signing key. Deleting an issuer copy does not delete the installed license, and deleting the installed license does not delete the issuer copy.

`Development/src/modules/licensing/storage.py` reads a size-limited candidate and validates it before writing. It writes the verified bytes to a temporary file in the license directory and atomically replaces `license.lic`; an invalid candidate or failed save leaves the previous license intact. The original filename is not used for the saved file. `config.py` resolves the destination as `Development/license/license.lic` in development or `<installation root>/license/license.lic` in production, alongside `app/`.

The Windows installer creates the license directory with modify permission for standard users and preserves it during upgrades and uninstall. The installer does not include an issued license; activation saves it in this directory.

### Client access and license integrity

`license.lic` is a readable JSON file on the customer's computer. It contains the customer name, derived machine ID, license type and dates; it does not contain the private signing key. A customer or administrator who can access the file can read, copy, delete or edit it. File permissions can restrict ordinary access, but cannot reliably prevent the owner or an administrator from accessing or changing it.

The Ed25519 signature protects the signed license fields. Editing a field, such as the machine ID, license type or expiry date, without a new valid signature causes verification to fail. Deleting, corrupting or modifying the installed license prevents login at the next startup and opens activation; importing a valid license restores access. An invalid import does not replace an existing license. Copying an unchanged machine-bound license to a different computer does not normally activate it because the machine IDs differ.

The signature does not make the license confidential or prevent changes to the application itself. Offline validation also cannot remotely revoke copied licenses or reliably prevent clock manipulation. Protect the developer's private signing key, and use appropriate access controls and backups for customer systems.

The activation dialog uses `config.LICENSE_EXPIRED_MESSAGE` for an expired license.

## Startup

`main.py` delegates to `Development/src/modules/runtime/startup_controller.py`: obtain trusted public keys → validate the saved license → authenticate a user → create and show the POS window. If validation fails, the activation dialog permits a license import and displays applicable errors. Dismissing the dialog stops startup. After an import, the controller revalidates the saved license before allowing login; errors stop the attempt without opening the POS. A missing or malformed trusted-key configuration stops startup before activation. A temporary barcode manager protects login inputs. Customer databases, runtime files, and backups are preserved during activation.

