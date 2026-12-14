# Customer configuration archives

This folder contains developer-side customer configuration archives, companion
metadata and build history. The files are local and excluded from Git;
`.gitkeep` and this guide keep the folder and instructions in the repository.
Archived settings may contain customer and PayNow details. Git exclusion does
not restrict access, so protect the folder and back it up separately.

## Customer ID

**2. Build and client settings** loads **Customer ID** from
`CUSTOMER_ID` in `Development/src/config.py`. If the field is blank, enter an
ID in Production mode and check the review boxes in Sections 2 and 3 to save it.
For an existing customer, copy `customer_id` from their companion or build-history
JSON to continue their history. In Development mode the Customer ID field is
disabled and the launcher skips the history lookup.

Use the same ID for each build for that customer, including after a company
rename. The ID groups multiple archive snapshots and build records, while
`build_id` identifies a specific build. Both JSON files store the Customer ID
because it is used to manage archives and releases. A company rename can
change the next archive filename while the Customer ID keeps the records
linked. Use an ordinary customer reference because the application
configuration is packaged with the executable.

When you save a change to an existing ID, choose **OK** to save the new ID
in the working `config.py` or **Cancel** to restore the saved ID. A new ID
gets its own configuration archive and JSON records on the next successful
production installer build. An ID already in use selects its existing
history. The launcher compares the reviewed configuration with the latest
verified archive automatically when recording the build.

After a successful production installer build from the launcher, the launcher
archives the reviewed `config.py` if this is the customer's first archive or its
contents differ from their latest verified archive. An installer built from a
batch command can exist without local records. Development and executable-only
builds also skip recording. An empty folder means this checkout has no saved
records. The paired archive files use a UTC timestamp, for
example `Anumani_Tr_20261210_143025_config.py` and
`Anumani_Tr_20261210_143025_metadata.json`. A sequence number avoids filename
collisions.

The companion JSON stores the customer ID, full company name, app version,
SHA-256 fingerprint, file-modified and archive timestamps, trusted key ID,
build ID, installer name and success status. The file-modified timestamp is
informational; the fingerprint compares contents.

Each successful production installer build from the launcher also creates a
`<customer-label>_<UTC timestamp>_build.json` history record. When the build
creates a new configuration archive, all three files share the same filename
stem. A rebuild with unchanged settings uses its own build timestamp and
links to the existing snapshot through `config_filename`. A sequence suffix
avoids same-second filename collisions. The record includes the platform, app version, previous
recorded app version for this customer when known, and archive filename.
The launcher also reads earlier `build_<id>.json` records and treats records
without a platform field as Windows builds.

The first recorded installer for a Customer ID establishes its Windows
version baseline. See [Baseline build](../../Deployment/README.md#baseline-build)
for the launcher steps and when the version bump choices become available.

A version change is stored as `version_change_reason`. The optional note for
a first build or same-version rebuild is stored as `build_note`. Notes live
in build history. The companion archive JSON and the corresponding build
record share the same `build_id`.

Archive and history errors are reported separately from installer success.
**Retry saving build history** retries the pending record with the original
build ID, time, settings and note while the launcher is open. If settings or
trusted-key files changed during the build, review the inputs and build
again to create a verified record.
