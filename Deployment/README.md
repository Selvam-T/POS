# SelvamPOS build guide

Run [`build_launcher.py`](build_launcher.py) on Windows to build a SelvamPOS
executable or customer installer. It checks the build computer and lets you
verify the customer settings, licensing key and starter data before packaging.
Use the launcher for customer releases so it records the installer version and
archives the configuration. The command-line build scripts skip that record.

## 1. What the build launcher produces

- **Executable package** — `Production/dist/SelvamPOS/` contains `SelvamPOS.exe`
  and its required `_internal/` folder. Keep them together.
- **Customer installer** — `Production/release/SelvamPOS-Setup-<APP_VERSION>.exe`
  packages the production application, starter database, runtime files and user guide.

[Prepare the computer](#3-prepare-the-build-computer), then
[open the launcher](#4-open-the-build-launcher) and follow the
[six build steps](#5-build-steps). See [Build outputs](#6-build-outputs)
for the full list of files and release history.

## 2. Deployment folder contents

| File or folder | Purpose |
|---|---|
| `README.md` | This guide. |
| `build_launcher.py` | Opens the build preparation window and runs the selected build actions. |
| `build_launcher.qss` | Styling for the build launcher window. |
| `requirements-build.txt` | Python packages required for building, including PyInstaller. |
| `requirements-userguide.txt` | PDF generation and validation dependencies for installer builds. |
| `launchers/` | Windows batch files for opening the launcher or running build steps from a command line. |
| `scripts/` | The Python helpers used to check inputs, edit settings, generate metadata and build releases. |
| `installer/` | The Inno Setup installer definition, `SelvamPOS.iss`. |
| `version_info/` | Generated version information used by the executable and installer builds. `.gitkeep` preserves the folder in Git. |
| `tests/` | Automated deployment tests and the separate installer verification script. |

The files in **`launchers/`** are:

| File | Purpose |
|---|---|
| `open_build_launcher.bat` | Starts the build launcher using the project's `.venv`. |
| `build_release.bat` | Command-line alternative that builds the production executable and then the installer. |
| `build_exe.bat` | Command-line executable build, including a `--development` option. |
| `build_installer.bat` | Command-line installer build using an existing matching production executable. |

The files in **`scripts/`** are:

| File | Purpose |
|---|---|
| `environment_check.py` | Checks the developer computer's Python environment, build tools and required files. |
| `config_editor.py` | Loads, validates and updates the launcher's selected `config.py` values. |
| `archive_names.py` | Validates archive customer IDs and constructs safe configuration archive filenames. |
| `config_archive.py` | Compares archived configurations and prepares companion metadata. |
| `launcher_settings.py` | Builds the application settings form and handles its review and updates. |
| `launcher_version.py` | Provides the Windows release selector and target preview. |
| `launcher_review.py` | Handles the licensing and starter-data review sections. |
| `launcher_build.py` | Handles environment checks, build actions and progress output. |
| `review_inputs.py` | Checks trusted keys and starter data for the review sections. |
| `build_exe.py` | Builds the executable package and records build metadata. |
| `build_installer.py` | Checks the executable package, stages starter data and creates the installer. |
| `generate_userguide.py` | Renders the illustrated PDF from the manual and its screenshots. |
| `generate_version_info.py` | Generates Windows executable and installer version metadata. |
| `__init__.py` | Identifies the scripts directory as a Python package. |

`__pycache__/` directories are generated Python cache files. They are not build
inputs to review or distribute.

## 3. Prepare the build computer

Use Windows x64 and Python **3.12.10**. From the `POS_dev` root, verify the
version, then create the environment and install dependencies on first setup.

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

- **Licensing** — Have the appropriate [public key](../Licensing/README.md) in `Licensing/keys/`.
- **Installer builds** — Install Inno Setup. If detection fails, set `ISCC_EXE`
  to the full path of `ISCC.exe` before opening the launcher.
- **Starter data** — Restore the database to `Development/db/` from the
  [private export](../Gitignored_Files_Backup/README.md) and check the files in
  `Development/runtime_data/`.

<a id='open-the-build-launcher'></a>

## 4. Open the build launcher

From the `POS_dev` root, run the launcher directly.

```powershell
.\.venv\Scripts\python.exe Deployment\build_launcher.py
```

Follow steps 1–6 in the **Build** tab. Orange indicates a pending review or
problem. Hover over a disabled button to see what it requires.

## 5. Build steps

### Step 1. Build environment

Resolve any reported issues with Python, dependencies, build tools or project
files. Use **Install dependencies** for missing packages, then **Check environment**
to repeat the checks. Only installer builds require Inno Setup.

### Step 2. Build and client settings

Enable **Production Mode** for customer releases. Verify the **Customer ID**,
version, company and developer details, address, starter database and login logo.
Keep the same ID when a company changes its name. Changing the database filename
can point the application to a different database.

<a id='baseline-build'></a>

#### Step 2.1. Baseline build

The first production installer recorded for a Customer ID in this checkout
sets its Windows version baseline. Confirm **Use saved version**, complete
steps 3–5 and select **Build installer** in step 6. Verify that the launcher
reports a new [build record](../Development/client_configs/README.md).

For later builds, use **Version change** to rebuild or select a patch, minor
or major update. Check the target version and enter a **Version-change reason**
if it differs from the last recorded version. A **Build note** is optional for
first builds and same-version rebuilds.

### Step 3. Devices, diagnostics and payments

Check the printer, cash drawer, customer display, scanner diagnostics and
weigh scale. Verify the PayNow recipient for both the static QR image and
the dynamic fallback.

Tick the review boxes in steps 2 and 3 to validate and save both sections to
[`config.py`](../Development/src/config.py). Review any section you edit again.

### Step 4. Licensing

Match the trusted public key to the build mode. If the IDs differ, open
`Licensing/issuer.py`, choose **Apply trusted key**, apply the correct profile
and click **Recheck key** in the launcher.

For production, confirm whether the customer’s license has been issued.
The installer excludes the `.lic` file. See the [Licensing guide](../Licensing/README.md)
for issuance and activation.

### Step 5. Starter data

For an installer, inspect the database and runtime files for the intended
customer and tick both confirmations. After a database change, click
**Recheck database integrity**. A passing check only verifies database integrity.

The installer packages a database snapshot, runtime files and user guide.
Test upgrades before distribution. There are no automatic schema migrations.

### Step 6. Review and build

Resolve outstanding requirements, then choose a build action.

| Button | Result |
|---|---|
| **Build executable only** | Builds the production application package. |
| **Build development-only executable** | Builds a development package for internal testing only. |
| **Build installer** | Builds the production executable, refreshes the illustrated PDF and compiles the Windows installer. |

Executable-only builds skip starter-data confirmations. Development builds
skip customer history and archives.

Check the current result and output path. Older files can remain after failure.
If the installer succeeds but recording fails, correct the error and click
**Retry saving build history** before closing the launcher.

## 6. Build outputs

The launcher’s **History** tab reads the local Windows build records. It
defaults to the Customer ID in **Build** and shows timestamps in Singapore
time. **Builds** includes same-version rebuilds. **Version changes** shows
the baseline and each recorded version change. Select a row to open its
build record or linked configuration archive.

| Location | Contents |
|---|---|
| `Production/dist/SelvamPOS/SelvamPOS.exe` | Executable in the application package. Keep the accompanying `_internal/` directory with it. |
| `Production/release/SelvamPOS-Setup-<APP_VERSION>.exe` | Versioned customer installer produced by **Build installer**. |
| `Production/build/` | PyInstaller work files, cache and installer staging. |
| `Deployment/version_info/` | Generated executable and installer version metadata. |

The executable package contains the application, Python dependencies, UI and
assets. The installer also stages the starter database, runtime data and user
guide. The issuer, private key, registry and issued license are not included.
Generated build outputs, databases, licenses, and signing keys are excluded from
Git; approved starter JSON/ads in `Development/runtime_data/` are tracked. See
[Production/README.md](../Production/README.md) for the production output folders
and [licensing.md](../Development/src/module_docs/licensing.md) for activation
and the installed license location.

### Refresh the illustrated user manual

Saving Markdown or a PNG does not trigger generation. **Build installer**
and the command-line installer script regenerate `Production/build/USERGUIDE.pdf`
from the staged manual and screenshots before Inno Setup runs. Executable-only
builds skip PDF generation. The launcher checks the PDF dependencies separately.
Use **Install dependencies** to install both the project and manual requirements.

A successful render replaces the previous PDF at the same path, even if
installer compilation subsequently fails. A rendering failure stops the build
and preserves the previous PDF. If Windows reports a file access error, close
the PDF viewer and retry.

On Windows, run these commands from the repository root with the project
environment available to preview edits without rebuilding the application.
Run the first command only if the PDF dependencies are missing.

```powershell
.\.venv\Scripts\python.exe -m pip install -r Deployment/requirements-userguide.txt
.\.venv\Scripts\python.exe Deployment/scripts/generate_userguide.py
```

Open `Production/build/USERGUIDE.pdf` after generation.
Use `--output "C:\path\to\manual.pdf"` to choose another location.
The generator reads [the manual](../Development/userguide/USERGUIDE.md),
its relative screenshot links and the application version from `config.py`.
It uses Windows Arial fonts. Keep each screenshot on its own line with an
optional italic caption below it. If the cashier layout changes, review
the six marker positions in `LEGEND` in [the generator](scripts/generate_userguide.py).
Setup packages the PDF from its own staging folder. The Markdown and separate
screenshots stay on the build computer. Setup always installs `USERGUIDE.pdf`.

| Shortcut | Fresh installation | Upgrade |
|---|---|---|
| SelvamPOS desktop | Checked | When selected, Setup replaces the existing shared desktop shortcut at the same path. Clearing the option leaves an existing shortcut in place. |
| SelvamPOS User Guide in Start | Unchecked | Selecting the option creates or updates the shortcut. Clearing it removes the previous guide shortcut. |

Setup can remember previous selections on upgrade. The SelvamPOS application
shortcut in Start is always installed.

## 7. Checks and troubleshooting

To run the deployment tests from the repository root:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s Deployment/tests -v
```

For the separate installer staging and data-preservation verification:

```powershell
.\.venv\Scripts\python.exe -B Deployment\tests\verify_installer.py
```

The verification script redirects shortcuts to test folders under
`Production/build/`. It checks PDF replacement, desktop shortcut replacement,
guide shortcut selection and removal, and customer data preservation.
On a Windows test machine, open both shortcuts and confirm the PDF opens in
the default viewer. Test a fresh install, activation and login,
upgrade, data and license preservation, and operation on a second machine before
distribution. Check real client permissions and devices separately.

For a failed build, read the launcher output. PyInstaller warnings are in
`Production/build/SelvamPOS/warn-SelvamPOS.txt`. If inputs or the executable
package changed since a previous build, rebuild the executable before packaging
an installer. See [Production/README.md](../Production/README.md) for the output
folders and the application module documentation for runtime behavior.
