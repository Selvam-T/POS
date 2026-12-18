# Private File Backup, New-Machine Setup, and Git Maintenance

From the project root:

```powershell
.\.venv\Scripts\python.exe Gitignored_Files_Backup\create_backup.py
```

On Linux, use `.venv/bin/python Gitignored_Files_Backup/create_backup.py`.
The script needs Python 3.12 and Git, with no third-party Python packages. It
locates the project from its own path, so the current working directory can differ.

## Fixed output: replaced on each successful run

```text
Gitignored_Files_Backup/
|-- README.md
|-- create_backup.py
|-- tests/
`-- exports/
    |-- .gitkeep
    `-- POS_dev-private/          Copy this whole folder to external storage
        |-- manifest.json
        |-- Development/...
        |-- Database_admin/...
        `-- Licensing/...
```

There are no timestamped backup folders. A successful run replaces
`exports/POS_dev-private/` completely, removing stale exported files that no
longer exist in the selected source set. Source files are never moved or deleted.
Copy the complete `POS_dev-private` folder to the thumbdrive after the command
reports **Backup complete**. Updating this local export does not update a copy
already on the thumbdrive; replace that external copy separately.

## Included private files

| Project-relative paths | Selection and purpose |
|---|---|
| `Development/db/<DATABASE_FILENAME>` | Required; name read from config.py without executing it. Preserves products, user accounts, and transactions. |
| `Development/license/*.lic` | Installed/retained license copies for activation or re-import. |
| `Development/client_configs/*.py`, `*.json` | Client configurations, metadata, and release/downgrade history for builds and support. |
| `Database_admin/config/.env` | Local admin/integration settings, if present. |
| `Database_admin/data/imports/products.csv` | Product import/re-import input; not needed for daily POS use if products are already in the database. |
| `Database_admin/data/reference/*.csv`, `*.xls`, `*.xlsx` | Manually maintained category lists and reference spreadsheets, not recreated by cloning. |
| `Licensing/keys/{development,production}/<profile>-private.pem`, `<profile>-public.bin` | Matching signing key pairs; retain to keep issuing licenses with the existing identity. Not required merely to run POS. |
| `Licensing/keys/passphrases.md` | Included if present; passphrases unlock encrypted private keys. |
| `Licensing/*.db` | Registry and alternative registries directly under Licensing; retain issuance history and license re-export records. |
| `Licensing/Issued_licenses/**/*.lic` | Issued license copies, including subdirectories, for customer delivery/re-import. The registry can re-export recorded licenses. |

The configured database must exist. Other missing files/patterns are listed in
the console and manifest as optional omissions; a successful backup does not
prove that every key, license, or integration credential exists. Files stored
outside this list or outside the checkout need a separate backup.

`Development/runtime_data/` is now approved for Git tracking and is excluded from
this private export. Commit its JSON/ads before relying on GitHub for them. Source,
public configuration/assets, `.gitkeep`, and requirements come from Git. The
approved `Development/src/config.py`, customer logo/QR images, and public
verification keys in `Development/src/modules/licensing/trusted_keys.py` remain
tracked. Restore the matching code revision so the trusted key accepts the license.

These generated/local outputs are not exported:

- `.venv/`: recreate it and install the root `requirements.txt`.
- Python bytecode and caches (`__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, etc.).
- Logs, product-cache snapshots, query dumps, validation reports, and temporary files.
- `Production/{build,dist,release}/` and `Deployment/version_info/`: rebuild them.
- Historical `Development/backups/` contents: retain chosen recovery copies
  separately; they are not required to launch POS.
- SQLite WAL, SHM, and journal sidecars as standalone restore files. The script
  takes database snapshots instead. Do not discard sidecars from a live database.

**The export is not encrypted.** It can contain business data, encrypted private
keys, and the plaintext passphrase file if present. Use encrypted/access-controlled
external storage. Store a separately secured copy of the passphrases as well.
Git ignore prevents normal tracking; it does not protect files on a thumbdrive.

## Add files to the backup list

Adding a rule to `.gitignore` does not automatically add files to this backup.
The script selects only the configured database and entries in `PATTERNS`;
caches, logs, and build outputs should stay excluded.

1. Ensure the new private file is covered by the root `.gitignore`.
2. Edit `PATTERNS` near the top of [create_backup.py](create_backup.py). Add a
   quoted project-relative path or wildcard, followed by a comma, inside the
   existing tuple. Use forward slashes, without a drive letter or leading slash.
   For example:

   ```python
   'Database_admin/config/api_credentials.json',
   'Private_Settings/*.json',
   ```

   `*.json` selects files directly in that directory; `**/*.json` also includes
   subdirectories. Every matched file must be Gitignored or the backup fails.
   Adding a SQLite database outside `Licensing/*.db` also requires extending the
   database-snapshot selection in `create_backup`; otherwise it is copied as an
   ordinary file, which is unsafe while the database is in use.
3. Update the **Included private files** table above to describe the selection.
4. Run the backup command again. Check the console's optional omissions and
   `exports/POS_dev-private/manifest.json`: its `files` list should contain the
   expected project-relative paths. Then replace the copy on external storage.

## If a selected file does not exist

An entry in `PATTERNS` that matches no files is skipped. The script prints
`Not present (optional): <pattern>` and records the entry in the manifest's
`missing_optional` list. Missing optional entries do not fail the backup.
If a wildcard still matches some files, only those are copied; the script cannot
report individual missing filenames that were never listed explicitly.

The configured `Development/db/<DATABASE_FILENAME>` is required separately:
if it is missing, the backup fails and the previous export is preserved.
If a selected file disappears during copying, that is a backup error rather
than an optional omission, and the previous export is preserved.

On a successful run, files absent from the current selection are removed from
the replacement export, even if an earlier export contained them. Keep any
copies you still need separately before running again. A successful run means
the available selected files were exported, not that every optional input exists.

## Consistency, verification, and errors

- Close POS, the issuer, and editors of private files for a consistent multi-file
  backup. SQLite's backup API includes committed WAL data and checks each exported
  database independently; it does not make all files one transaction.
- `manifest.json` records project-relative paths, exported sizes, SHA-256 hashes,
  copy methods, the source Git commit/branch, and optional omissions. Hashes refer
  to the exported snapshot, not necessarily the original database file's bytes.
  It records no secret values, and does not include uncommitted source changes.
- Collection occurs in the fixed `exports/.staging` directory. The previous export
  stays usable if collection fails. Publishing temporarily uses `.previous` and
  attempts rollback if the final directory rename fails. A later run recovers an
  interrupted publish. Linked paths and paths outside the project are rejected.
- Exit code 0 means completion; nonzero means an error. Filesystem permissions,
  changing inputs, and locked/corrupt databases can cause failure. Read the error
  and retry after correcting it. Do not assume a failed run refreshed the backup.
- `exports/.backup.lock` prevents simultaneous runs. After an interrupted process,
  confirm no backup is running before removing that lock and retrying. The script
  owns its output directories; do not store unrelated files there.

## Restore on another machine

Minimum POS inputs are the configured database (currently `Anumani.db`) and a
valid license accepted by the build and computer. Startup refuses to create an
empty database. The database contains the login accounts; keep the required
login credentials securely outside Git. Signing keys and an issuer registry
are needed for developer functions, not ordinary licensed POS operation.

1. Clone the matching Git revision, recreate `.venv`, and run
   `python -m pip install -r requirements.txt` from the project root. This installs
   application/build dependencies and test/exploration packages. Follow the
   [environment guide](../Technical_Docs/Python_Environment/Python%20Environment.md),
   [Linux guide](../Technical_Docs/Linux/README.md), or
   [Windows build guide](../Deployment/README.md) for platform setup.
2. Copy the project-relative directories **inside** `POS_dev-private` into the
   new project root, restoring only inputs needed on that machine. Preserve any
   existing private data before replacing it. Do not copy the manifest into the
   project as configuration. The committed runtime JSON/ads come from Git.
3. Review config.py before connecting hardware or generating payments. Import
   an appropriate license through activation; source development stores it at
   `Development/license/license.lic`. Renamed files such as `Xlicense.lic` are not
   loaded automatically. A machine-bound license may need replacement on a
   different computer or VM; an unexpired signed DEMO supports Linux development
   without a machine ID. Log in with an account from the restored database.
4. Restore signing keys only on a trusted developer machine. For issuance/builds,
   restore the required key pair, passphrase access, registry, starter inputs,
   and client history. Verify the key pair in the issuer before continuing.

For an installed customer application, live `db/`, `license/`, and user-authored
`runtime_data/` are beside `app/` under the installation root. They need their
own backup; this script selects files in the developer checkout. A fresh
development database must not replace a customer's live database.

The backup does not recreate files absent from the source, replace a missing Git
commit, or provide automatic restore/merge functionality.

## Git rules and the empty folder skeleton

The root `.gitignore` covers databases, credentials, signing keys, licenses,
admin datasets, caches, diagnostics, and build outputs. The source-local
`Development/src/.gitignore` also protects legacy output locations. Sanitized
`.env.example`, `.env.sample`, and `.env.template` files stay trackable.

Git does not track empty directories. Keep `.gitkeep` tracked in these folders;
runtime JSON/ads are tracked contents while private/generated contents stay ignored:

```text
Database_admin/data/{imports,reference,reports/validation_reports}/
Development/{db,license,backups,live_logs,client_configs}/
Development/runtime_data/{json,ads}/
Licensing/keys/{development,production}/
Licensing/Issued_licenses/
Deployment/version_info/
Production/{build,dist,release}/
Gitignored_Files_Backup/exports/
```

To ignore contents while retaining a placeholder, use this pattern in the root
`.gitignore` (already configured for the database directory):

```gitignore
/Development/db/*
!/Development/db/.gitkeep
```

Ignoring the entire `/Development/db/` directory would also hide its placeholder.
Caches and virtual environments do not need placeholders; tools recreate them.

## Safely stop tracking caches or ignored files

Python regenerates `__pycache__/` and bytecode such as `*.pyc`. They vary with
the interpreter and can cause noisy diffs or block branch switching if tracked.
The current ignore rules include `__pycache__/`, `*.py[cod]`, and `.pytest_cache/`.

**Adding `.gitignore` rules does not untrack files already committed.** From the
project root, list tracked files that now match ignore rules:

```powershell
git ls-files -ci --exclude-standard
```

Review the list, then remove only the intended paths from Git's index. For
example, replace the path below with an actual listed bytecode file:

```powershell
git rm --cached -- path/to/tracked-file.pyc
git diff --cached --name-status
```

`--cached` retains the local file and stages its removal from the repository.
For a verified cache directory, use `git rm -r --cached -- <exact-directory>`.
Pass explicit repository-relative paths; do not pass a broad recursive directory
enumeration to Git. Review the staged changes before committing and pushing.

To undo an unintended untracking before committing, restore that path's index entry:

```powershell
git restore --staged -- path/to/tracked-file.pyc
```

This leaves the working copy intact. Untracking does not remove copies from
earlier commits. Previously published secrets require a separate exposure/history
review; these commands do not rewrite Git history.

## Tests

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s Gitignored_Files_Backup/tests -v
```

Tests use disposable Git projects and dummy keys. They check file selection,
checksums, committed-WAL snapshots, repeat-run replacement, failure preservation,
rollback, required/missing inputs, ignore policy, and path/lock guards.
