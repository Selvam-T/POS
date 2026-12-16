# Running and developing SelvamPOS on Linux

Linux can be used to edit, test, and run the Python source with suitable
dependencies and a valid DEMO license. The current Windows installer cannot run
natively on Linux, and machine-bound licensing is implemented for Windows only.
These are separate limitations; the source application is not wholly Windows-only.

## What works and what is restricted

| Activity | Current position |
|---|---|
| Edit Python, Qt `.ui` files, assets, and documentation | Supported development work on Linux. |
| Run applicable unit tests | Possible with the required dependencies; Windows-specific tests do not establish Linux compatibility. |
| Launch the Python source | Possible with a working desktop/Qt environment, database, trusted public key, and valid DEMO license. |
| Use a TRIAL or PERPETUAL license | Requires a Windows machine ID under the current implementation. |
| Run `SelvamPOS-Setup-*.exe` or the packaged Windows EXE | Not native Linux applications; execute them inside Windows, including a Windows guest VM. |
| Build the existing Windows release | Use Windows. The project build scripts explicitly reject non-Windows platforms. |
| Deploy Linux as a customer production platform | Requires separate licensing, packaging, UI, and hardware validation work. |

Python source and Qt interfaces can run on multiple platforms, but that does not
make a bundled Windows application portable. PyInstaller packages for the build
OS; it is not a cross-compiler. See the [PyInstaller manual](https://www.pyinstaller.org/en/stable/).
Two virt-viewer screens do not change the guest OS or the licensing implementation.

## Why activation opens with a blank machine ID

Starting the source on Linux without a license involves two independent conditions:

1. **The license is missing.** Source execution resolves the license path to
   `Development/license/license.lic`. If that file is absent, validation returns
   `MISSING`, and startup opens activation instead of proceeding to login.
2. **The machine-ID provider supports Windows only.** It checks `sys.platform`
   before querying hardware. Linux returns `UNSUPPORTED_PLATFORM`; no ID is
   generated. Activation leaves the field blank, disables **Copy Machine ID**,
   and displays the identifier warning. **Import license** remains available.

The Windows provider queries `Win32_ComputerSystemProduct.UUID`, with a fallback
to `Win32_BaseBoard.SerialNumber`, through Windows PowerShell/CIM. Linux does not
use that provider. Installing PowerShell on Linux does not implement a Linux
machine-ID source or remove the explicit platform check.

The UUID is a firmware system identifier, not a disk or Windows installation ID.
See [UUID, SMBIOS, and license reuse](../../Development/src/module_docs/licensing.md#uuid-and-smbios)
for its origin, the hashed SelvamPOS ID, SSD/reinstall behavior, and VM exceptions.
Linux may expose firmware information through other interfaces, but this project
does not currently implement a Linux provider for it.

The controller checks trusted keys first, validates the license, and only then
permits database validation, login, and POS-window creation. Missing or invalid
trusted-key configuration is a separate startup error. `PRODUCTION_MODE=False`
does not bypass licensing or authentication in the current code.

Relevant implementation:

- [config.py](../../Development/src/config.py): development and packaged license paths.
- [startup_controller.py](../../Development/src/modules/runtime/startup_controller.py): license, login, and window order.
- [machine_id.py](../../Development/src/modules/licensing/machine_id.py): platform check and Windows identifier queries.
- [activation_dialog.py](../../Development/src/modules/licensing/activation_dialog.py): blank field, warning, and disabled copy button.
- [validator.py](../../Development/src/modules/licensing/validator.py): signature, dates, license type, and machine matching.

## Use a DEMO license for Linux development

A DEMO license is signed and time-limited, but is not machine-bound. Its signed
`machine_id` field must be `null`. After verifying its signature, fields, and UTC
dates, the validator returns `VALID` without calling the machine-ID provider.
Therefore an unavailable Linux machine ID does not block a valid DEMO license.

1. Have the developer issue a **DEMO** license using the issuer described in
   [Licensing/README.md](../../Licensing/README.md). No machine ID is required.
2. Ensure the POS trusts the matching public key and key ID in
   [trusted_keys.py](../../Development/src/modules/licensing/trusted_keys.py).
   The development/production key profile and the DEMO license type are separate
   choices; the signing key must match the key trusted by this checkout.
3. Start the source application and choose **Import license** in activation,
   even though its machine-ID field is blank. The verified license is saved to
   `Development/license/license.lic`.
4. Continue through normal login. Subsequent launches validate the saved license;
   an expired DEMO must be renewed through the issuer.

No licensing-code change is needed for this route when the correct trusted key
is already configured. Changing the type of an existing TRIAL license to DEMO by
editing its JSON will invalidate its signature. Issue a correctly signed license
instead. Keep the private signing key and passphrase out of the POS checkout used
as a client; only the public verification key and issued license are needed there.

## Prepare and launch the source on Ubuntu

Use a separate Linux checkout and Linux `.venv`; do not copy a Windows virtual
environment. The [environment guide](../Environment/Python%20Environment.md)
records Python 3.12.3 for Ubuntu and 3.12.10 for Windows. Use Python 3.12 for the
documented Linux setup; the Windows release baseline remains separate.

From a graphical Ubuntu desktop terminal, with Python 3.12 installed:

```bash
sudo apt update
sudo apt install python3.12-venv libxcb-xinerama0
cd /path/to/POS_dev
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

The root requirements file includes application/build manifests plus pytest,
pyserial, and pyusb. These tools install on the Linux developer machine; they do
not make the Windows release scripts or machine-ID provider Linux-compatible.
See the [dependency arrangement](../Environment/Python%20Environment.md#dependency-files).

Create `.venv` once per checkout; on later sessions activate the existing one.
Ubuntu package names and additional Qt libraries depend on the distribution and
installed Qt wheel. `libxcb-xinerama0` resolved a missing XCB dependency in the
recorded Ubuntu setup; it is not a guarantee that every required system library
is present. Python's [venv documentation](https://docs.python.org/3.12/library/venv.html)
explains why environments should be recreated rather than copied.

Before launching:

- Restore a development database under `Development/db/<DATABASE_FILENAME>`.
  Databases and local `.lic` files are ignored by Git; use the
  [private export guide](../../Gitignored_Files_Backup/README.md) to transfer them.
  Committed runtime JSON/ads under `Development/runtime_data/` come from Git.
  Use disposable development data rather than a live customer's database.
- Arrange the signed DEMO license and matching trusted public key as above.
- Review hardware settings in [config.py](../../Development/src/config.py).
  For local UI work, use `PRINTER_OVERRIDE=False`, `CASH_DRAWER_OVERRIDE=False`,
  and `CUSTOMER_DISPLAY_MODE_OVERRIDE='same_screen'` to avoid sending commands
  to production hardware. These are settings to review, not changes made by
  this guide. `same_screen` means separate cashier and customer windows on one
  monitor. Use `'second_screen'` to exercise an available second monitor.

Run from the repository root in the activated environment:

```bash
python Development/src/main.py
```

Installing pip dependencies does not supply a license, database, desktop session,
or Windows build tools. The [Windows deployment guide](../../Deployment/README.md)
remains the reference for packaging customer Windows releases.

## Troubleshooting and limits

| Symptom | Explanation / next step |
|---|---|
| Linux offers to find an app for a Windows/EFI `.exe` | Run the installer inside Windows; use Python source for Linux development. |
| Activation says the machine identifier is unavailable | Expected with the current Linux provider. Import a valid DEMO license. |
| Unknown key, invalid signature, expired, or not-yet-valid license | Check the signed license, matching trusted public key, and system clock. DEMO still requires these checks. |
| Database Not Found after activation | Restore the configured database. Startup does not silently create an empty business database. |
| Qt XCB/plugin error or `Aborted (core dumped)` | Inspect missing system libraries as described in the environment guide. `pip check` alone does not verify Qt's OS libraries. |
| Keyboard/scanner import or listener fails | Check the desktop session and pynput backend. Under X11, an X server and valid `DISPLAY` are required; Wayland/Xwayland has input-monitoring limitations. |

See the upstream [Qt X11 requirements](https://doc.qt.io/archives/qt-5.15/linux-requirements.html)
and [pynput platform limitations](https://pynput.readthedocs.io/en/latest/limitations.html).
Run UI/scanner checks from a desktop session; a headless or SSH test does not
reproduce normal keyboard and monitor behavior. Do not assume Windows VM results
prove Linux behavior, or vice versa.

Linux development can cover business logic, database work, license validation,
and much of the UI. Real barcode timing, display placement/scaling, date formatting,
printer output, and cash-drawer operation still need platform-specific checks.
Passing unit tests does not certify full Linux production support. This guide
was checked against the repository source; it does not record a new Linux
execution test.

Native Linux customer distribution would need a defined Linux machine-ID policy
and matching issuer/validator support, a Linux packaging process, system-library
requirements, and end-to-end hardware tests. Those changes are not implemented
by this documentation.
