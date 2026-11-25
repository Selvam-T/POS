# Licensing

## Approved design

SelvamPOS will use offline, machine-bound licenses. At startup the application
will validate a signed license before allowing the existing username/password
login. License validation and user authentication are separate.

The customer application will generate a machine ID and verify licenses using
an Ed25519 public key. A separate developer-only issuer will sign licenses using
a private key kept outside the repository and customer build. The customer sends
an activation request to the developer and imports the issued `.lic` file.

The initial license types are perpetual and trial. A trial requires an expiry;
a perpetual license has no expiry. A valid perpetual license can replace an
expired trial license without reinstalling the application. The issuer's registry
will retain the machine ID for subsequent issuance. Signed trial licenses will
replace the existing build-wide trial gate when startup integration is tested.

## Machine ID policy

Use a valid Windows system UUID first, falling back to a usable motherboard
serial number. Reject missing and known placeholder values. If neither is
available, report a clear error and direct the customer to SelvamPOS support.
Normalize and hash the selected identifier; do not expose raw hardware values.
Include the identifier source and algorithm version in the machine ID. License
validation must recalculate the ID using the source recorded in the license;
an unavailable source must not silently switch to another source.

Hardware identifiers can be duplicated or change, especially with virtual
machines or motherboard replacement. Such changes may require license reissue.
Offline licensing is a practical deterrent, not protection against all tampering
or a means of instantaneous remote revocation.

## Paths and implementation stages

- Client modules: `Development/src/modules/licensing/`.
- Developer-only issuer and registry: `DeveloperTools/Licensing/`; never package
  the issuer or private signing key with the customer application.
- Writable license: `Development/license/license.lic` in development and
  `<installation root>/license/license.lic` in production, alongside `app/`.
- Stage 1: machine ID generation and tests.
- Stage 2: license format and public-key validation.
- Stage 3: developer issuer and registry.
- Stage 4: activation dialog, safe import and license path configuration.
- Stage 5: startup gate, existing login and trial-gate transition.
- Stage 6: packaging and upgrade safety; Stage 7: end-to-end acceptance.

The release build uses Python 3.12.10. Preserve existing customer data, backups,
and runtime files during activation, upgrades, and uninstall. The exact license
schema, canonicalization, expiry boundaries and key lifecycle remain to be
finalized and tested before issuance.
