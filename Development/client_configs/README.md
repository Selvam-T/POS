# Customer configuration archives

When you build a production installer with [`build_launcher.py`](../../Deployment/build_launcher.py),
the launcher saves these files after the build succeeds.

| File | What it is |
|---|---|
| [`*_config.py`](#1-archive-configuration-files) | An archived copy of the customer's `config.py`. |
| [`*_metadata.json`](#2-metadata-json) | A companion to the archived `config.py` that identifies the release and stores the file's checksum. |
| [`*_build.json`](#3-build-history) | A record of one installer build and the configuration it used. |

**Naming convention** — `<customer-label>_<YYYYMMDD>_<HHMMSS>_<suffix>`.
The date and time are in UTC. For example, `Anumani_Tr_20261210_143025_config.py`
uses the suffix `config.py`. A sequence number prevents filename collisions.

The first recorded build for a customer and each build with changed settings
create all three files with the same filename stem. A rebuild with unchanged
settings creates only a new `*_build.json` and references the earlier archive.
View these build records in the launcher's **History** tab.

## 1. Archive configuration files

Each `*_config.py` preserves the contents of [`Development/src/config.py`](../src/config.py)
used for a customer release. The launcher uses the **Customer ID** to find the
customer's latest verified archive and reuses it if the contents match.
Keep the same ID after a company rename so the history stays linked even if
the customer label in the filename changes.

## 2. Metadata JSON

Each `*_metadata.json` describes the `*_config.py` with the same filename stem.
For example, `Anumani_Tr_20261210_143025_metadata.json` belongs to
`Anumani_Tr_20261210_143025_config.py`.

The metadata stores the archived file's SHA-256 checksum so the launcher can
verify its contents and compare them with the next build's configuration.
It also records the source modification time, archive time, customer ID,
company name, app version, trusted key ID, installer name, status and
`build_id` of the build that created the archive. Later builds that reuse
the archive leave this metadata unchanged.

## 3. Build history

`Anumani_Tr_20261210_143025_build.json` records one installer build. Start here
to trace a release. Follow `config_filename` to the exact snapshot it used.
Each build has its own `build_id`. Only the build that created the snapshot
shares its ID with the snapshot metadata.

The first recorded installer for a customer establishes the Windows
[version baseline](../../Deployment/README.md#baseline-build). Each record
includes the platform, installer filename, app version and previous version
when known. Version changes use `version_change_reason`. First builds and
same-version rebuilds can include an optional `build_note`.

The History tab also reads valid legacy `build_<id>.json` records and treats
records without a platform as Windows builds.

## 4. Caveats

- **Privacy and backups.** Git ignores the generated files. Restrict access
  and back them up separately because they can contain customer and PayNow
  details. Use a non-sensitive Customer ID because the executable includes
  the application configuration.
- **When not recorded.** Development builds, executable-only builds and direct
  command-line builds skip recording. An empty folder means this checkout
  has no saved history.
- **Save failures.** An installer can succeed even if recording fails. Fix
  the error and select **Retry saving build history** before closing the
  launcher to retain the original build ID, time, settings and note.
- **Inputs changed during the build.** If settings or trusted-key files
  changed, review them and rebuild to create a verified record.
