# Developing and testing SelvamPOS on Linux

**Windows is the primary development and build platform.** Use Ubuntu only
as an alternative for source development and testing when the Windows
development environment is unavailable.

Run SelvamPOS from Python source on Ubuntu. The current build scripts require
Windows, and the Windows installer and executable cannot run natively on Linux.
A native Linux build is a future offering. Use the
[Windows deployment guide](../../Deployment/README.md) for current releases.

To test the application on Ubuntu, you need a **signed, unexpired DEMO license**.
If activation shows a blank machine ID, you can still import it.

1. [Understand the two activation issues](#1-why-activation-opens-with-a-blank-machine-id)
2. [Prepare Ubuntu and the test data](#2-prepare-ubuntu-and-the-test-data)
3. [Run SelvamPOS and import the DEMO license](#3-run-selvampos-and-import-the-demo-license)
4. [Test the application](#4-what-to-test-on-ubuntu)
5. [Troubleshoot startup problems](#5-troubleshooting)
6. [Review future Linux build requirements](#6-future-linux-build)

## 1. Why activation opens with a blank machine ID

Two independent conditions explain what you see on a fresh checkout.

| Symptom | Cause | What to do |
|---|---|---|
| Activation opens before login | The local license at `Development/license/license.lic` is missing. Git excludes this file. | Obtain a signed DEMO license and import it in section 3. |
| The machine ID is blank and **Copy Machine ID** is disabled | The [machine ID provider](../../Development/src/modules/licensing/machine_id.py) supports Windows only. | Leave the field blank. **Import license** remains available. |

TRIAL and PERPETUAL licenses require a matching Windows machine ID. A DEMO
license has no machine binding. The [validator](../../Development/src/modules/licensing/validator.py)
checks its signature and validity dates without requesting a machine ID.
Development mode still requires a valid license and a user login.

## 2. Prepare Ubuntu and the test data

1. **Set up Python.** Open a terminal in an Ubuntu desktop session. Follow
   [Ubuntu VM setup](../Python_Environment/Python%20Environment.md#5-ubuntu-vm-setup)
   through `python -m pip check`. Create a Linux virtual environment in the
   repository root. A Windows `.venv` cannot be reused.
2. **Prepare a test database.** Check `DATABASE_FILENAME` in
   [config.py](../../Development/src/config.py). Place a disposable test database
   with that name in `Development/db/`. Use the
   [database administration guide](../../Database_admin/DB_administration.md)
   to prepare one if needed. Keep the tracked files in `Development/runtime_data/`.
3. **Review device settings.** For single-screen UI testing, set
   `PRINTER_ENABLED=False`, `CASH_DRAWER_ENABLED=False` and
   `CUSTOMER_DISPLAY_MODE='same_screen'` in the test checkout. This places
   the cashier and customer windows on one monitor.
4. **Obtain a DEMO license.** In the [license issuer](../../Licensing/README.md#7-issue-a-customer-license),
   choose **DEMO**, leave the machine ID blank and select an expiry date.
   The signing key must match the public key in this checkout's
   [trusted_keys.py](../../Development/src/modules/licensing/trusted_keys.py).
   Transfer only the issued `.lic` file to the test machine. If the trusted
   key is missing, resolve that before launching the application.

## 3. Run SelvamPOS and import the DEMO license

From the repository root, run the following commands in an Ubuntu desktop terminal.

```bash
source .venv/bin/activate
cd Development/src
python main.py
```

1. When activation opens, select **Import license** even if the machine ID
   warning is visible.
2. Choose the signed DEMO `.lic` file. SelvamPOS saves the accepted license
   as `Development/license/license.lic`.
3. Sign in with a user account from the test database. Confirm that the main
   sales window opens.

Later launches reuse the saved license. If it expires, issue and import a new
DEMO license. Editing an existing license invalidates its signature.

## 4. What to test on Ubuntu

- **Sales and data** — Look up a product, hold and resume a sale, complete
  a test payment and compare the saved receipt with the sales report.
- **Interface** — Check navigation, dialog layout and the customer display.
  With a second monitor, try `CUSTOMER_DISPLAY_MODE='second_screen'`.
- **Code changes** — Run relevant platform-independent tests and check
  database operations against disposable data.

Repeat release checks on Windows with the packaged application and target
hardware. Pay particular attention to scanner timing, display scaling, date
formatting, receipt printing and cash drawer operation.

## 5. Troubleshooting

| Symptom | Next check |
|---|---|
| Startup stops before activation | Check the trusted public key and key ID. The [startup controller](../../Development/src/modules/runtime/startup_controller.py) checks key configuration first. |
| License import fails | Confirm the license type is DEMO, the signing key matches, and the system clock falls within the signed validity period. |
| Database missing after activation | Verify the configured filename and restore the test database in `Development/db/`. |
| Qt reports an XCB plugin error | Follow the [Qt troubleshooting steps](../Python_Environment/Python%20Environment.md#6-troubleshooting). Python package checks cannot detect missing desktop libraries. |
| Keyboard or scanner input fails | Test in a graphical desktop session. Check `DISPLAY` under X11 and review [pynput limitations](https://pynput.readthedocs.io/en/latest/limitations.html) under Wayland. |

## 6. Future Linux build

A native Linux release will require a Linux packaging process, documented
system dependencies, support for machine-bound licensing and end-to-end tests
with customer hardware. Running the Python source with a DEMO license covers
development and testing only.
