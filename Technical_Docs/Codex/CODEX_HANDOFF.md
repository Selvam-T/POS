# Codex handoff

**At the start of each new SelvamPOS chat, provide this document to Codex.**
Attach the file or, if Codex has access to the repository, ask it to read
`Technical_Docs/Codex/CODEX_HANDOFF.md` before starting the task.

Codex should check the current request and working tree before editing.
Update sections 1–5 when project conventions change and section 6 when
priorities or verified results change.

## 1. Project overview

SelvamPOS is a desktop point-of-sale application built with Python, PyQt5 and
SQLite. Developers run it from source on Ubuntu and Windows. Customer releases
use a Windows installer.

## 2. Repository structure

Paths are relative to the repository root.

| Path | Purpose |
|---|---|
| `Development/src/` | Application code, tests, UI assets and module documentation. Start the application with `main.py`. |
| `Development/db/` and `Development/runtime_data/` | Database and runtime inputs used during development and installer preparation. |
| `Development/client_configs/` | Local customer configuration archives and Windows build history. |
| `Database_admin/` | Database administration scripts. |
| `Licensing/` | License issuer, keys and local registry. |
| `Deployment/` | Build launcher, packaging scripts and installer definition. |
| `Production/` | Generated build files, executable packages and customer installers. |
| `Gitignored_Files_Backup/` | Tools for exporting and restoring private project files. |
| `Technical_Docs/` | Architecture, requirements, environment and platform guides. |

## 3. Development environment

**Windows is the primary development platform.** Use it for daily development,
UI and hardware testing, and customer releases. **Ubuntu is secondary.** Use
it to edit source, run compatible tests and compare UI behavior.

Each checkout needs its own local `.venv`. Follow the [Python environment guide](../Python_Environment/Python%20Environment.md)
for setup. To run from source on Ubuntu, provide a working Qt desktop, the
database, a trusted public key and a valid signed DEMO license. TRIAL and
PERPETUAL activation require a Windows machine ID. See the [Linux guide](../Linux/README.md).

### 3.1. Build options

Windows builds run natively on Windows. Linux builds run natively on compatible
Linux systems. [PyInstaller](https://pyinstaller.org/en/stable/) packages for
the platform running it. The existing SelvamPOS build scripts require Windows.

- **Windows release** — Run the [build launcher](../../Deployment/README.md)
  on Windows. From an Ubuntu host, use a Windows VM to run the same workflow.
- **Experimental Linux build** — Run Linux PyInstaller in Ubuntu's virtual
  environment with `Development/src/main.py` as the entry point. Create a
  separate Linux build specification for assets, Qt plugins and runtime paths.
  Test the bundle with a DEMO license. Customer deployment still requires
  Linux licensing support, packaging and UI and hardware validation.
- **Wine on Ubuntu** — [Wine](https://github.com/pyinstaller/pyinstaller/wiki/FAQ)
  can run Windows Python and Windows PyInstaller to produce a Windows executable.
  Wine is not configured here. The SelvamPOS launcher and Inno Setup workflow
  remain unverified under Wine. Validate Windows releases on Windows.

## 4. Documentation references

| Task | Start here |
|---|---|
| Understand application workflows | [System documentation](../Architecture/SelvamPOS_System_Overview.md) and [technical overview](../Architecture/SelvamPOS_Technical_Overview.md) |
| Change application behavior | [Development guide](../../Development/README.md) and [module documentation](../../Development/src/module_docs/) |
| Maintain the database | [Database administration](../../Database_admin/DB_administration.md) |
| Issue licenses or manage keys | [Licensing guide](../../Licensing/README.md) |
| Prepare a customer release | [Deployment guide](../../Deployment/README.md) and [configuration archives](../../Development/client_configs/README.md) |
| Install or upgrade SelvamPOS | [Production guide](../../Production/README.md) |
| Set up another computer | [Private file backup and restoration](../../Gitignored_Files_Backup/README.md) |

## 5. Working rules and precautions

- Review local changes before editing. Preserve user-created files, including
  files in `Development/live_logs/`.
- Check the customer ID, build mode and database filename in
  `Development/src/config.py` before changing settings or running database tools.
  Use a test database for operations that change data.
- Keep virtual environments, private keys, passphrases, customer databases and
  local archives out of Git. Check individual files in `Development/runtime_data/`
  because some starter files are tracked.
- Before distributing a release, test the source application and packaged
  executable on Windows with the intended hardware.

## 6. Current development status

**Active handoff updated 17 December 2026**

- Documentation review is in progress. The Deployment, customer archive,
  Production and Python environment guides have been revised.
- The local Windows environment reports Python 3.12.10. `python -m pip check`
  found no broken requirements. Application behavior and hardware were outside
  the scope of this check.

## 7. Historical notes

Earlier sessions mentioned a receipt formatting test failure, differences in
widget rendering between platforms, and deferred customer display and secondary
monitor work. Their current status is unconfirmed. Revisit them only if relevant
to the current request.

For the scope of device management, see the [project README](../../README.md).
