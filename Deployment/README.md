# SelvamPOS build guide

This guide is for the developer preparing SelvamPOS builds on a Windows computer.
Use the build launcher to review the environment, configuration, licensing and
starter data, then create an executable or customer installer.

## Deployment folder contents

| File or folder | Purpose |
|---|---|
| `README.md` | This guide. |
| `build_launcher.py` | Opens the build preparation window and runs the selected build actions. |
| `build_launcher.qss` | Styling for the build launcher window. |
| `requirements-build.txt` | Python packages required for building, including PyInstaller. |
| `launchers/` | Windows batch files for opening the launcher or running build steps from a command line. |
| `scripts/` | The Python helpers used to check inputs, edit settings, generate metadata and build releases. |
| `installer/` | The Inno Setup installer definition, `SelvamPOS.iss`. |
| `version_info/` | Generated version information used by the executable and installer builds. `.gitkeep` preserves the folder in Git. |
| `tests/` | Automated deployment tests and the separate installer verification script. |

The files in `launchers/` are:

| File | Purpose |
|---|---|
| `open_build_launcher.bat` | Starts the build launcher using the project's `.venv`. |
| `build_release.bat` | Command-line alternative that builds the production executable and then the installer. |
| `build_exe.bat` | Command-line executable build, including a `--development` option. |
| `build_installer.bat` | Command-line installer build using an existing matching production executable. |

The files in `scripts/` are:

| File | Purpose |
|---|---|
| `environment_check.py` | Checks the developer computer's Python environment, build tools and required files. |
| `config_editor.py` | Loads, validates and updates the launcher's selected `config.py` values. |
| `archive_names.py` | Validates archive customer IDs and constructs safe configuration archive filenames. |
| `config_archive.py` | Compares archived configurations and prepares companion metadata. |
| `launcher_settings.py` | Builds the application settings form and handles its review and updates. |
| `launcher_review.py` | Handles the licensing and starter-data review sections. |
| `launcher_build.py` | Handles environment checks, build actions and progress output. |
| `review_inputs.py` | Checks trusted keys and starter data for the review sections. |
| `build_exe.py` | Builds the executable package and records build metadata. |
| `build_installer.py` | Checks the executable package, stages starter data and creates the installer. |
| `generate_version_info.py` | Generates Windows executable and installer version metadata. |
| `__init__.py` | Identifies the scripts directory as a Python package. |

`__pycache__/` directories are generated Python cache files. They are not build
inputs to review or distribute.

## Prepare the build computer

The checks and build run on the **developer's Windows computer**. A new build
computer needs Windows x64, Python **3.12.10**, the project checkout, and Inno
Setup for an installer build. Install Inno Setup separately; it is not a Python
package.

From the `POS_dev` repository root, create the project environment and install
the dependencies if they are not already present:

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Development\requirements.txt -r Deployment\requirements-build.txt
```

Check that the Python version is 3.12.10 before creating `.venv`. The launcher
needs `.venv` and PyQt5 to open. Once it opens, its **Install dependencies**
button can install the requirements into that environment. Package access is
needed for installation.

The compiler check searches for `ISCC.exe` on PATH and in common Inno Setup
locations. If it is installed elsewhere, set the `ISCC_EXE` environment
variable to its full path before opening the launcher.

Prepare the intended starter database in `Development/db/` and starter runtime
files in `Development/runtime_data/`. These are local data and may need to be
restored separately on a new build computer. Keep the intended development and
production public-key files available under `Licensing/keys/`. See the
[Licensing guide](../Licensing/README.md) for key and registry handling.

## Open the build launcher

From the repository root, run:

```powershell
.\Deployment\launchers\open_build_launcher.bat
```

Alternatively, run the Python window directly:

```powershell
.\.venv\Scripts\python.exe Deployment\build_launcher.py
```

Work through the sections from top to bottom. Green status text indicates a
completed check or review; orange indicates attention or review is needed. The
build area explains outstanding requirements, and unavailable buttons have a
tooltip describing their applicable requirements.

## 1. Build environment

The launcher checks Windows, the project `.venv` and Python version, both
requirements files, installed dependencies, Inno Setup, and the application files
and assets needed for the build.

- **Check environment** runs the checks again after correcting a problem.
- **Install dependencies** installs `Development/requirements.txt` and
  `Deployment/requirements-build.txt` into `.venv`; output appears in the window.
  It is unavailable if project Python or a requirements file is missing.
- Inno Setup is needed for an installer. The executable-only action does not
  require the Inno Setup check to pass.

## 2. Application and client settings

The fields load the build settings from `Development/src/config.py`. These are
shared project settings: review them for the intended customer before every
customer build. They include:

**Customer ID** is developer-side metadata for the planned configuration
archive, not a setting in `config.py` or the customer application. Use the same
ID for the customer even if their name changes. It accepts 1–32 letters or
digits, with hyphens and underscores after the first character; IDs are
canonicalized to uppercase. The field is required for a production installer
and lasts only for the open launcher session. **Check saved configuration against archive** compares
the saved `config.py` with the latest archive for that ID; it does not include
unsaved form edits. A successful production installer build archives changed
settings and records build history; executable-only and development builds do
not. The launcher reports the result separately if archiving fails. See
[client_configs/README.md](../Development/client_configs/README.md).

- **Application:** `APP_VERSION`, developer and company names, address, starter
  database filename, login logo and Production Mode. The version uses
  `major.minor.patch` and determines the versioned installer filename.
- **Printer, cash drawer and customer display:** overrides and device settings.
  `Automatic` follows Production Mode. An override of `True` enables the printer
  or drawer; `False` disables it. Device settings remain editable for review.
- **Diagnostics and weighing:** barcode scanner trace and manual-weight fallback.
- **Static PAYNOW QR for Customer Display:** enable a static image and select its
  filename. The filename control is hidden when static QR is disabled. Name the
  image for the customer and verify its payment recipient before release.
- **Dynamic PAYNOW QR generation:** review the intended customer's PayNow details.
  Keep them correct even with static QR enabled: the application falls back to a
  generated QR if the static image cannot be loaded.

Use **Browse** to select the starter database from `Development/db/` or an image.
An image selected outside `Development/src/assets/images/` is copied into that
folder immediately. Login images must be readable; no fixed dimensions are
required. Changing the database filename for an existing customer can cause the
application to use a different database.

Click **Review and apply settings** and confirm after reviewing the fields. The
launcher validates the values and applies changes to `config.py`; when values are
unchanged, the same button records your confirmation. A subsequent edit requires
another review. If `config.py` changes outside the launcher, close and reopen the
window before reviewing. For details of the application settings, see
[config.md](../Development/src/module_docs/config.md).

## 3. Licensing

The trusted-key review shows the expected and found key IDs. Production Mode
expects the **production** public key; development mode expects the **development**
public key. A match identifies the public key the application will trust; it
does not validate a particular customer's license.

If the keys do not match:

1. Open `Licensing/issuer.py` and choose **Prepare Trusted Key**.
2. Select the appropriate production or development profile, then prepare and apply it.
3. Return to the launcher and click **Recheck key**.

For a production build, select whether the customer's license has already been
issued and confirm the review. If it has not, the customer can obtain the machine
ID from the POS activation window after installation; issue the license for the
customer to import. Development builds use the development-key review instead of the
customer-license choice. A customer's `.lic` file is not included in the setup.

The same production key pair normally serves all customers; each customer
receives a separate signed license. Keep the private key and registry on the
developer side. See [licensing.md](../Development/src/module_docs/licensing.md)
and the [Licensing guide](../Licensing/README.md).

## 4. Starter data

The launcher checks the selected SQLite starter database and shows whether the
runtime-data folder exists. Use **Open database folder** and **Open runtime data
folder** to inspect their contents for the intended customer, then tick the two
review confirmations. An integrity check cannot establish whether the data
belongs to the right customer.

Use **Recheck database integrity** after changing the database. Relevant input
changes clear the affected confirmations and require another review.

The installer takes a checked SQLite snapshot of the selected database, including
committed WAL transactions, and stages the starter runtime files and
`Development/USERGUIDE.md`. Existing customer data is intended to be preserved
on upgrade; verify the upgrade workflow on Windows before distribution. There are
no automatic database schema migrations.

## 5. Review and build

The output box shows progress, errors and paths. Resolve the displayed
requirements and complete the applicable reviews before starting a build.

| Button | Result |
|---|---|
| **Build executable only** | In Production Mode, builds the production executable package. |
| **Build development-only executable** | In development mode, builds an executable using the development-key review. Do not distribute it to customers. |
| **Build installer** | In Production Mode, builds the executable first, then packages it and the starter inputs into a versioned setup installer. The installer step is skipped if the executable build fails. |

**Build installer** is unavailable in development mode. An executable-only
build does not require the Inno Setup check or starter-data confirmations.
Installer builds require the environment, application settings, licensing and
starter-data reviews. The section reports success or failure, and a successful
build displays its output path. Old outputs can remain after a failure; use the
current build result and output message to identify the new artifact.

## Build outputs

| Location | Contents |
|---|---|
| `Production/dist/SelvamPOS/SelvamPOS.exe` | Executable in the application package. Keep the accompanying `_internal/` directory with it. |
| `Production/release/SelvamPOS-Setup-<APP_VERSION>.exe` | Versioned customer installer produced by **Build installer**. |
| `Production/build/` | PyInstaller work files, cache and installer staging. |
| `Deployment/version_info/` | Generated executable and installer version metadata. |

The executable package contains the application, Python dependencies, UI and
assets. The installer also stages the starter database, runtime data and user
guide. The issuer, private key, registry and issued license are not included.
Generated build outputs and local data are excluded from Git. See
[Production/README.md](../Production/README.md) for the production output folders
and [licensing.md](../Development/src/module_docs/licensing.md) for activation
and the installed license location.

## Checks and troubleshooting

To run the deployment tests from the repository root:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s Deployment/tests -v
```

For the separate installer staging and data-preservation verification:

```powershell
.\.venv\Scripts\python.exe -B Deployment\tests\verify_installer.py
```

That verification uses a test layout under `Production/build/`; it does not
replace Windows acceptance checks. Test a fresh install, activation and login,
upgrade, data and license preservation, and operation on a second machine before
distribution. Check real client permissions and devices separately.

For a failed build, read the launcher output. PyInstaller warnings are in
`Production/build/SelvamPOS/warn-SelvamPOS.txt`. If inputs or the executable
package changed since a previous build, rebuild the executable before packaging
an installer. See [Production/README.md](../Production/README.md) for the output
folders and the application module documentation for runtime behavior.
