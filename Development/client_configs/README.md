# Customer configuration archives

This folder is reserved for developer-side customer configuration archives and
their companion JSON metadata. The files are local and excluded from Git;
`.gitkeep` and this guide keep the folder and instructions in the repository.
Keep secure backups because the archived settings can contain customer and
PayNow details.

The build launcher requires a **Customer ID** for a production installer build.
Reuse the same identifier for the customer even if their company name changes;
it identifies the customer for archive comparison. The ID is archive metadata,
not a POS `config.py` setting, and must be entered again when the launcher opens.

The launcher can compare the saved `config.py` with the latest verified archive
for an entered customer ID. It reports a first archive, a match or a change;
unsaved edits in the form are not included. The comparison checks the archive's
SHA-256 fingerprint against its contents.

After a successful production installer build, the launcher archives the
reviewed `config.py` if this is the customer's first archive or its contents
differ from their latest verified archive. A development or executable-only
build does not create an archive. The paired files use a UTC timestamp, for
example `Anumani_Tr_20261210_143025_config.py` and
`Anumani_Tr_20261210_143025_metadata.json`. A sequence number avoids filename
collisions. The filename is a short label; the customer ID in the JSON is used
to associate records, including after a company-name change.

The companion JSON stores the customer ID, full company name, app version,
SHA-256 fingerprint, file-modified and archive timestamps, trusted key ID,
build ID, installer name and success status. The file-modified timestamp is
informational; the fingerprint compares contents. Archived config files may
contain customer-specific payment details. Git exclusion does not restrict
access; protect and back up this directory separately.

Each successful production installer build also creates a `build_<id>.json`
history record, including when the configuration is unchanged. It identifies
the configuration archive associated with that build. The launcher reports
whether it created an archive or reused the unchanged one, and reports archive
or history errors separately from installer success. If settings or trusted-key
files change during the build, the launcher cannot safely record that release;
review the inputs and build again.
