# Licensing

## Purpose and current status

SelvamPOS uses machine-bound, signed licenses. The client generates a machine ID and validates a license; the developer approves customers and issues licenses. Machine ID generation, standalone license validation, the activation dialog, and the developer issuer are implemented. The startup gate and production public key are not yet in place. The existing build-wide trial gate remains active.

Developer approval is the manual decision to issue a license after reviewing the customer and machine ID. A machine ID alone does not prove a customer's identity. Client validation checks the signed license, dates, and current machine; it does not make the approval decision or contain the developer's private key.

## Machine ID

`Development/src/modules/licensing/machine_id.py` queries Windows CIM for the system UUID, falling back to the motherboard serial number if the UUID is unavailable or a placeholder. If neither is usable, it returns an error. A query failure is reported separately and does not silently switch sources.

The format is `SPOS1-<source>-<digest>`: `SPOS1` is version 1, the source is `UUID` or `BOARD`, and the digest is the uppercase SHA-256 hash of UTF-8 `SelvamPOS|machine-id|1|<source>|<normalized identifier>`. Whitespace is trimmed and collapsed, letters uppercased, and UUIDs canonicalized. Raw hardware identifiers are not included.

Example:

```text
SPOS1-UUID-E6C735F38B833E61AFE90DDEE3A45271C7780BDBAB3C1BA969A74B85D3F99FBE
```

Here, `UUID` means the system UUID was used; the last 64 characters are its derived digest. A machine ID is sensitive activation information. Hardware identifiers can change or be duplicated, particularly in cloned virtual machines, and a hardware change can require license reissue.

## License format and validation

`Development/src/modules/licensing/validator.py` verifies a UTF-8 JSON license of up to 16 KiB using a trusted Ed25519 public key. Its fields are `schema_version`, `license_id`, `customer_name`, `machine_id`, `license_type`, `issued_at`, `expires_at`, `key_id`, and `signature`.

Types are `TRIAL` and `PERPETUAL`. Dates use UTC `YYYY-MM-DDTHH:MM:SSZ`. A trial requires an expiry after issuance and expires at that instant; a perpetual license has a null expiry. A clock earlier than issuance makes either type not yet valid. Offline expiry depends on the local clock, so a later clock rollback can extend a trial.

The issuer signs every field except `signature` as UTF-8 JSON with sorted keys, no extra whitespace, and unescaped Unicode. The signature is encoded as Base64. The validator selects a trusted public key using `key_id`, checks the signature and fields, then recalculates the machine ID using the **recorded source**. It does not switch sources if that source cannot be read.

Ed25519 is the selected algorithm. Changing it requires coordinated issuer, client, key, format, and verification changes, plus a compatibility or reissue plan; changing `config.py` alone is insufficient.

| Status | Meaning |
| --- | --- |
| `VALID` | Signature, fields, dates, and current machine ID pass. |
| `MISSING` | License file was not found. |
| `MALFORMED` | File, signature encoding, or fields are invalid, incomplete, or oversized. |
| `INVALID_SIGNATURE` | The signature does not verify with the selected public key and signed contents. |
| `UNKNOWN_KEY` | The license's key ID is absent from the trusted public keys. |
| `MACHINE_MISMATCH` | The recalculated machine ID differs from the signed ID. |
| `MACHINE_ID_UNAVAILABLE` | The recorded machine identifier source could not be used. |
| `EXPIRED` | A trial has reached its expiry instant. |
| `NOT_YET_VALID` | The current time is before the signed issue time. |
| `UNSUPPORTED_SCHEMA` | The license format version is unsupported. |
| `IO_ERROR` | The license file could not be read. |

The validator returns the first applicable status. The activation dialog translates failures into customer-facing error messages.

## Developer issuer

`Licensing/issuer.py` opens the developer interface in `Licensing/issuer_window.py`. It creates passphrase-encrypted Ed25519 private keys and corresponding public keys, issues licenses, and maintains a SQLite registry. Keys and a `.db` registry can be stored directly in `Licensing/`; the registry defaults to `Licensing/registry.db`. The issuer, registry, and private key must not be included in customer builds. Git ignores the private `.pem`, public `.bin`, registry `.db`, and issued `.lic` files; ignoring them does not prevent other users from accessing them or provide a backup. Use Windows access controls and separate secure backups. Keep test and production keys and registries separate.

The private `.pem` signs licenses and must remain secret. The corresponding public `.bin` lets the client verify signatures; it cannot sign a license. The production public key still needs to be configured in the client in a later stage. Preserve the matching key pair and private-key passphrase: losing the private key or passphrase prevents issuing more licenses under that key. Existing signed licenses can still be verified with the trusted public key. A new key needs a client trust update before its licenses can be accepted.

The registry records each signed license, unique ID, customer, machine ID, type, dates, key ID, status, and optional replaced-license ID. It can re-export a recorded license and reuse a customer and machine ID for a new license. If the registry is lost, restore a backup to recover those records and exports. Without a backup, the developer can start a new registry and issue a new license with the same private key and the customer's machine ID, but the previous records and IDs are not recovered. Reissue does not revoke an earlier offline license; offline clients cannot be remotely revoked. A compromised private key requires a trusted-client-key replacement plan.

Start the interface from the repository root with:

```powershell
.\.venv\Scripts\python.exe Licensing\issuer.py
```

Choose **Generate key pair**, enter a name such as `test`, and supply and confirm a passphrase of at least 12 characters. The tool creates `<name>-private.pem` and `<name>-public.bin` in `Licensing/` without overwriting existing files. Keep the passphrase separate from the private key.

Choose **Issue license**, enter the customer name and machine ID, select `PERPETUAL` or `TRIAL`, and select the private key and registry database. The registry may be the default `Licensing/registry.db`, another `.db` directly in `Licensing/`, or a file outside the repository; the tool creates it on first issuance if it does not exist. A trial's **Valid through** date is in UTC and remains valid through that calendar date; expiry is the following midnight UTC. Enter the private-key passphrase when prompted. The issuer derives the key ID from the public key and generates the issue time and license ID; customer information is not read from `config.py`.

The interface exports the license to `Licensing/Customer_keys/`, using a sanitized customer name and the computer's local date and time, for example `anumani_27112026063411.lic` (day, month, year, hour, minute, second). If that name already exists, a numeric suffix is added. The interface displays the resulting path and will not overwrite an existing file. License files are ignored by Git but still need appropriate access controls. Customer import validates the selected `.lic` file and saves it as `license.lic` regardless of its original filename.

The registry retains prior customer and machine information. The interface currently requires re-entering those details for a new license; the command-line interface also supports reuse and recovery of a recorded license. Reissuing does not revoke an earlier license.

Choose **Check license** to select a license and its trusted public `.bin` key and check the signature, dates, and machine ID on the computer running the tool. A machine mismatch on the developer's computer does not establish a problem on the customer's computer. The key ID is derived automatically for keys issued by the window; enter the original key ID for older licenses that used a manually selected ID. This check does not modify the license or contact the customer.

### Reviewing a replacement request

1. Verify the requester and find the customer's original issuance record in the registry, or inspect a securely retained copy of the original `.lic`. The issuer window does not yet provide a customer search screen; use an appropriate SQLite viewer for the registry if needed, without modifying its records.
2. Compare the original signed `machine_id` with the current ID provided by the customer. If they match, investigate the issue and, where appropriate, re-export the original license. If they differ, ask what changed and review supporting information before issuing a replacement.
3. Record the reason and approval for any replacement in your support process, and retain the original record. A replacement license may use the new ID; it does not deactivate the old offline license.

An ID difference does not prove dishonesty: motherboard or virtual-machine changes can alter it. Nor can an offline ID prove that the original machine is no longer in use. Photos or a remote support session may help investigate, but cannot guarantee exclusive use. An online activation service would be needed for stronger central control.

**Example: editing a license for another computer.** A customer copies a working `.lic` from computer A to computer B, obtains B's machine ID, and replaces the `machine_id` field in the copied file. This does not activate B: the original Ed25519 signature covers A's machine ID and all other license fields. Changing that ID invalidates the signature, so validation rejects the edited file before it can replace an existing license. Creating a valid signature for B requires the developer's private key and a newly issued license. Local application code can still be patched, so this is a practical deterrent rather than absolute protection.

## Activation dialog and storage

`Development/src/modules/licensing/activation_dialog.py` displays the machine ID and lets the customer copy an activation request and select a `.lic` file. Validation and storage failures are displayed as errors. A successful import closes the dialog without a success message. The standalone dialog accepts an explicitly supplied mapping of trusted public keys; no production key is embedded yet.

`Development/src/modules/licensing/storage.py` reads a size-limited candidate and validates it before writing. It writes the verified bytes to a temporary file in the license directory and atomically replaces `license.lic`; an invalid candidate or failed save leaves the previous license intact. The original filename is not used for the saved file. `config.py` resolves the destination as `Development/license/license.lic` in development or `<installation root>/license/license.lic` in production, alongside `app/`.

## Planned integration

A later startup gate will validate licenses before the existing login and replace the build-wide trial gate. A new perpetual license can replace an expired trial without reinstalling the application. Customer databases, runtime files, and backups must be preserved.

