# Private files and moving to another machine

Git provides the code, UI, approved assets, configuration, requirements, and folder
placeholders. It does not provide the local databases, licenses, signing keys,
or private business data listed below. Keep secure copies separately from the
public repository. This checklist does not create or verify a backup.

## Minimum files to restore for running POS

| File | When needed |
|---|---|
| `Development/db/<DATABASE_FILENAME>` (currently `Anumani.db`) | Restore the required development database, including products and user accounts. The application refuses to create an empty database at startup. |
| A valid issued `.lic`, imported into `Development/license/license.lic` | Required before login. Re-import it through activation if the installed copy is absent. A renamed file such as `Xlicense.lic` is not loaded automatically. |

The restored database contains the user accounts; keep the required login
credentials securely outside Git. A new physical machine or VM may require a new
machine-bound license. An unexpired signed DEMO license supports Linux development
without a machine ID. The application must trust the license's public key.

The approved `Development/src/config.py` and customer logo/QR assets remain
tracked by the owner's choice, as do public verification keys in
`Development/src/modules/licensing/trusted_keys.py`. Restore the matching version
of the code. Private signing keys and an issuer registry are not required merely
to run a licensed POS application.

## Preserve these only when you need the existing data or developer functions

| Files | Why keep a separate copy? |
|---|---|
| `Development/runtime_data/ads/` images | Required to retain existing advertisements; images are not reconstructed by creating the directory. |
| Edited JSON files under `Development/runtime_data/json/` (`categories.json`, `vegetables.json`, `greeting.json`, `todo.json`) | Retain existing selections, mappings, and user-entered content. They are optional to preserve customizations, not part of the minimum startup-file list. Missing files may yield defaults, empty state, or a feature warning; lost edits cannot be regenerated. |
| `Database_admin/data/imports/products.csv` | Product import/re-import input. Not needed for daily POS use when the restored database already contains the products. |
| `Database_admin/data/reference/` spreadsheets and category lists | Retain manually maintained source/reference data for future administration. These are not recreated from a fresh clone. |
| Local `.env` and any real credential/token/API-secret files | Restore only those needed for integrations/admin tools. A sanitized `.env.example` remains in Git; it can be copied when defaults are sufficient. |
| `Licensing/keys/production/production-private.pem` and `production-public.bin` | Required to continue issuing licenses with the existing production signing identity and for the matching production build-key check. The public file is not secret, but the pair is managed locally. |
| `Licensing/keys/development/development-private.pem` and `development-public.bin` | Needed only if continuing to issue/use that development signing identity. |
| Private-key passphrases, including `Licensing/keys/passphrases.local.md` if used | Needed to unlock encrypted signing keys. Store passphrases securely and separately from the key backup. |
| `Licensing/registry.db` and any alternative issuer registry | Preserve customer/license issuance history and the ability to re-export recorded licenses. A registry can be created empty, but its previous records cannot be recreated by running the application. |
| `Licensing/Issued_licenses/*.lic` | Retained signed license copies for customer delivery or re-import. The registry can re-export licenses it still contains. |
| `Development/client_configs/` configuration snapshots, metadata, and build-history JSON | Preserve client settings and release/downgrade history for future builds and support. Routine POS startup does not require these archives. |

For an installed customer system, equivalent business data is beside `app/` under
the installation root: `db/`, `license/`, and any user-authored `runtime_data/`.
Do not treat a fresh development database as a replacement for a customer's live
database.

## Do not copy these to make a new checkout work

- `.venv/`: create a new environment and install the applicable requirements.
- `.pytest_cache/`, `__pycache__/`, `.ruff_cache/`, and other test/type-check caches.
- Logs, generated product-cache snapshots, database query dumps, validation
  reports, temporary files, and SQLite `-wal`, `-shm`, or journal sidecars as
  standalone migration files.
- `Production/build/`, `Production/dist/`, `Production/release/`, and
  `Deployment/version_info/`: regenerate these outputs when needed.
- Historical `Development/backups/` contents are not required to launch POS.
  Retain chosen recovery backups separately if wanted; the empty directory is
  already preserved by `.gitkeep`.

Close database users before copying, or use SQLite's backup API to produce a
consistent standalone snapshot. Do not copy a live `.db` alone while committed
changes may remain in WAL. Sidecars are excluded from the Git/restore checklist,
not permission to discard them from a running database.

## Restore order

1. Clone the repository, recreate `.venv`, and run
   `python -m pip install -r requirements.txt` from the root. This includes
   application/build requirements and test/exploration packages. See the
   [environment guide](../Environment/Python%20Environment.md),
   [Linux guide](../Linux/README.md), or [Windows build guide](../../Deployment/README.md).
2. Restore the database and only the optional private inputs you need. Review
   client-specific settings before connecting hardware or generating payments.
3. Import a license accepted by this computer and this build, then log in with
   the restored database's user account.
4. For issuing/building releases, separately restore the required key pair,
   passphrase access, registry, starter inputs, and client build history. Verify
   the key pair in the issuer before continuing.

## Git rules and the empty folder skeleton

The root `.gitignore` covers sensitive key/credential files, databases, admin
datasets, generated diagnostics, all standard project caches, and build outputs.
`Development/src/.gitignore` also protects legacy source-local output paths.
Sanitized `.env.example`, `.env.sample`, and `.env.template` files stay trackable.

The following private/output directory structure is tracked with `.gitkeep`:

```text
Database_admin/data/{imports,reference,reports/validation_reports}/
Development/{db,license,backups,live_logs,client_configs}/
Development/runtime_data/{json,ads}/
Licensing/keys/{development,production}/
Licensing/Issued_licenses/
Deployment/version_info/
Production/{build,dist,release}/
```

Parent directories also have placeholders where appropriate. Caches and virtual
environments are deliberately not preserved; tools create them locally. Keep
`.gitkeep` files, source code, tests, UI, documentation, and requirements tracked.

Removing a file from Git tracking preserves its working copy but does not remove
copies from earlier commits. Previously published sensitive data needs a separate
history/exposure review; this audit does not rewrite Git history.
