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
| `launcher_version.py` | Provides the Windows release selector and target preview. |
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
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Check that the Python version is 3.12.10 before creating `.venv`. The launcher
needs `.venv` and PyQt5 to open. Once it opens, its **Install dependencies**
button can install the requirements into that environment. Package access is
needed for installation.

The root requirements file is the full developer entry point. Application and
build package lists remain separate; Database_admin has no separate requirements
file because its operational scripts use the standard library. See the
[dependency arrangement](../Technical_Docs/Environment/Python%20Environment.md#dependency-files).

The compiler check searches for `ISCC.exe` on PATH and in common Inno Setup
locations. If it is installed elsewhere, set the `ISCC_EXE` environment
variable to its full path before opening the launcher.

Prepare the intended starter database in `Development/db/` and starter runtime
files in `Development/runtime_data/`. Restore the ignored database on a new build
computer using the [private export](../Gitignored_Files_Backup/README.md); the
committed runtime JSON/ads come from Git. Review both before packaging customer
starter data. Keep the intended development and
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
The centered badge at the bottom of each section repeats its status. The build
badge reports the last build's outcome and highlights archive errors separately.

## 1. Build environment

The launcher checks Windows, the project `.venv` and Python version, the root and
included requirements files, installed dependencies, Inno Setup, and the application files
and assets needed for the build.

- **Check environment** runs the checks again after correcting a problem.
- **Install dependencies** installs the root `requirements.txt` into `.venv`,
  including its application/build manifests, pytest, pyserial, and pyusb; output
  appears in the window.
  It is unavailable if project Python or a requirements file is missing.
- Inno Setup is needed for an installer. The executable-only action does not
  require the Inno Setup check to pass.

## 2. Build and client settings

The fields load shared settings from `Development/src/config.py`. Start with
**Production Mode** and review the settings for the intended customer.
In Development mode, the Customer ID and app version inputs are disabled.
Development builds use that version for executable metadata and skip
customer release history and archive recording.

Review the version, developer and company names, address, starter database
filename and login logo.

**Customer ID** is loaded from `CUSTOMER_ID` in `config.py`. Enter it if the
field is blank and check the review boxes in Sections 2 and 3 to save it. It accepts 1–32
letters or digits, with hyphens and underscores after the first character.
The launcher matches the ID case-insensitively and looks up Windows build
history automatically. Keep the same ID if the company name changes.
Changing a saved ID prompts for confirmation. A successful installer build
uses the selected ID to create or reuse an archive automatically. See the
[archive guide](../Development/client_configs/README.md).

Use **Browse** to select the starter database from `Development/db/` or an image.
An image selected outside `Development/src/assets/images/` is copied into that
folder immediately. Login images must be readable; no fixed dimensions are
required. Changing the database filename for an existing customer can cause the
application to use a different database.

### Windows version and build history

Use **Version change** to rebuild the current version or select one bump.
Choose **Major release** for an incompatible change, **Minor update** for a
compatible feature, or **Patch update** for a compatible fix. From `1.0.1`,
these choices produce `2.0.0`, `1.1.0`, and `1.0.2`, respectively. The
preview shows the recorded and target versions together. If older history
contains a downgrade, choices start from the highest recorded Windows version.

Checking the review boxes in Sections 2 and 3 saves the combined `APP_VERSION`. This value
drives the executable version and the installer version and filename. A
production installer with a different version from the customer's last
recorded Windows build requires a **Version-change reason**. This applies
even if `config.py` already contained the target version when the launcher
opened. For a first recorded build or a same-version rebuild, you can enter
an optional **Build note**. Both kinds of notes are stored in local build
history. The launcher checks the selected target against the customer’s current
Windows history before starting the installer build. To roll back application behavior, ship the
restored behavior under a higher version and describe the rollback in the
reason. Replacing an installer at an existing path requires confirmation.

#### Baseline build

A baseline build is the first production installer the launcher successfully
records for a Customer ID in this checkout. Until that record exists,
**Version change** offers only **Use saved version**. Entering the Customer ID
or having an installer file in `Production/release` does not establish a
baseline by itself.

1. Turn on **Production Mode**, enter the Customer ID, and confirm the saved
   `APP_VERSION` is the version you want to use as the baseline.
2. Check the review boxes in Sections 2 and 3 and complete the licensing and
   starter-data reviews. You can enter an optional **Build note**.
3. Click **Build installer** in Section 6 and confirm that the launcher reports
   a new `<customer-label>_<UTC timestamp>_build.json` in `Development/client_configs`.

After recording a baseline of `1.0.1`, the same Customer ID offers **Rebuild**
(`1.0.1`), **Patch update** (`1.0.2`), **Minor update** (`1.1.0`), and
**Major release** (`2.0.0`).

## 3. Devices, diagnostics and payments

- **Printer Enabled**, **Cash Drawer Enabled**, and **Customer Display Mode**
  follow Production Mode when set to **Automatic**. Choose `True` to enable
  the printer or cash drawer or `False` to disable it. Choose a display mode
  to use it in either Production or Development mode.
- **Diagnostics** includes barcode scanner trace.
- **Weigh Scale** includes manual-weight fallback.
- **Static PAYNOW QR for Customer Display** lets you enable a static image and
  select its filename. Verify the image's payment recipient before release.
- **Dynamic PAYNOW QR generation** uses the intended customer's PayNow details.
  The application falls back to these details if a static image cannot be loaded.

Check the review box at the end of each settings section once you have
reviewed that section. When both are checked, the launcher validates and
saves the settings together in `config.py`. An edit clears the review for
the section you edited. If `config.py` changes outside
the launcher, close and reopen the window before reviewing. See
[config.md](../Development/src/module_docs/config.md) for application settings.

## 4. Licensing

The trusted-key review shows the expected and found key IDs. Production Mode
expects the **production** public key; development mode expects the **development**
public key. A match identifies the public key the application will trust; it
does not validate a particular customer's license.

If the keys do not match:

1. Open `Licensing/issuer.py` and choose **Apply trusted key**.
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

## 5. Starter data

The launcher checks the selected SQLite starter database and shows whether the
runtime-data folder exists. Use **Open database folder** and **Open runtime data
folder** to inspect their contents for the intended customer, then tick the two
review confirmations. An integrity check cannot establish whether the data
belongs to the right customer.

Use **Recheck database integrity** below the database result after changing the database. Relevant input
changes clear the affected confirmations and require another review.

The installer takes a checked SQLite snapshot of the selected database, including
committed WAL transactions, and stages the starter runtime files and
`Development/USERGUIDE.md`. Existing customer data is intended to be preserved
on upgrade; verify the upgrade workflow on Windows before distribution. There are
no automatic database schema migrations.

## 6. Review and build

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
build displays its output path and archive result. If recording the archive or
history fails after installer success, use **Retry saving build history** in
the same launcher session after correcting the error. The retry uses the
original build's version, settings and note. Old outputs can remain after a
failed build, so use the current build result and output message to identify
the new artifact. Use the launcher for recorded releases. The command-line
batch files package artifacts without writing customer archives or history.

## Build outputs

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
