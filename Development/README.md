# Developing SelvamPOS

Use this guide to run SelvamPOS from source, find the code behind a feature
and test a change against a development database. Windows is the primary
development platform. If Windows is unavailable, use the
[Ubuntu testing guide](../Technical_Docs/Linux/README.md).

- [1. Prepare a checkout](#1-prepare-a-checkout)
- [2. Run the application](#2-run-the-application)
- [3. Find the relevant code](#3-find-the-relevant-code)
- [4. Test a change](#4-test-a-change)
- [5. Troubleshoot startup](#5-troubleshoot-startup)
- [6. Understand earlier decisions](#6-understand-earlier-decisions)

## 1. Prepare a checkout

Start at the repository root. A fresh clone includes the source and tracked
runtime assets. You also need a local Python environment, test data and a
license.

1. **Python** — Follow the [Windows setup](../Technical_Docs/Python_Environment/Python%20Environment.md#4-windows-setup)
   through the dependency checks. Use the repository-root `.venv` and install
   the root `requirements.txt` for the full development and test environment.
2. **Database** — Check `DATABASE_FILENAME` in [src/config.py](src/config.py).
   Place a disposable database with that filename in `Development/db/`.
   [Create a database](../Database_admin/DB_administration.md#3-create-a-fresh-database)
   or [restore an existing copy](../Gitignored_Files_Backup/README.md#restore-on-another-machine).
   Keep the original customer database separate.
3. **License** — Confirm the checkout trusts the key used to sign your test
   license. See the [licensing guide](../Licensing/README.md) for issuing a
   license and checking the trusted key. A signed DEMO license allows testing
   without tying the license to a specific computer.
4. **Devices** — Review `PRODUCTION_MODE` and explicit device overrides in
   [config.py](src/config.py). For a single-screen test without a printer
   or cash drawer, use `CUSTOMER_DISPLAY_MODE='same_screen'`,
   `PRINTER_ENABLED=False` and `CASH_DRAWER_ENABLED=False`. Check your diff
   before sharing local settings.

## 2. Run the application

Open PowerShell at the repository root. The commands below use the project
interpreter directly. Each subsequent command block starts in `Development/src/`.

```powershell
Set-Location Development/src
..\..\.venv\Scripts\python.exe main.py
```

If activation opens, import the signed `.lic` file. SelvamPOS saves an accepted
license in `Development/license/license.lic`. Sign in with a user account from
the test database. Look up a known product to confirm the expected catalogue
loaded. Close the application before changing the database file.

## 3. Find the relevant code

Paths below are relative to `Development/`. For a walkthrough of an entire
transaction, see [How SelvamPOS Works](../Technical_Docs/Architecture/SelvamPOS_System_Overview.md).
For a map of dependencies and components, see
[How SelvamPOS Is Built](../Technical_Docs/Architecture/SelvamPOS_Technical_Overview.md).

| Task | Start here |
|---|---|
| Trace startup, activation or login | [main.py](src/main.py), [runtime](src/modules/runtime/) and [licensing](src/modules/licensing/) |
| Review settings and runtime paths | [config.py](src/config.py) and [configuration notes](src/module_docs/config.md) |
| Change checkout behavior | [Sales](src/modules/sales/), [payment](src/modules/payment/) and [database operations](src/modules/db_operation/) |
| Update menus, devices or the second screen | [Menus](src/modules/menu/), [devices](src/modules/devices/) and [customer display](src/modules/customer_display/) |
| Edit a Qt layout or stylesheet | [UI files](src/ui/), [stylesheets](src/assets/qss/) and [images](src/assets/images/) |
| Locate supporting documentation | [Module guides](src/module_docs/) for developers and [USERGUIDE.md](userguide/USERGUIDE.md) for operators |
| Find tests and utilities | [Automated tests](src/tests/) and [developer tools](src/dev_tools/README.md) |

The application reads runtime JSON and advertisements from `runtime_data/`.
Some of these files are tracked. Review changes before committing. Keep
databases, local licenses, logs and backups private. The
[client configuration archive](client_configs/README.md) records release
settings and build history. Edit the working configuration in `src/config.py`.

### Update the store manual

Edit [USERGUIDE.md](userguide/USERGUIDE.md) and the screenshots in
[userguide_assets/](userguide/userguide_assets/). Run the
[standalone generator](../Deployment/README.md#refresh-the-illustrated-user-manual)
to preview changes. **Build installer** also refreshes the PDF automatically.

## 4. Test a change

From `Development/src/`, run the tests for the feature you changed. For
example, this command checks activation without opening the main sales window.

```powershell
..\..\.venv\Scripts\python.exe -m pytest -q tests/test_activation.py
```

To run the complete application test directory, use the following command.

```powershell
..\..\.venv\Scripts\python.exe -m pytest -q tests
```

For checkout changes, also exercise the workflow manually on test data.

1. Scan or enter a known product and check its price, quantity and total.
2. Hold the sale, reload it and complete payment.
3. Check receipt history and the report for the same period. Restart the
   application and confirm the paid receipt is still available.

Test affected devices on Windows with the intended hardware. For release
packaging and installer checks, continue with the [deployment guide](../Deployment/README.md).

## 5. Troubleshoot startup

| Symptom | First check |
|---|---|
| Missing Python package | Confirm the command uses the root `.venv` and run the [environment checks](../Technical_Docs/Python_Environment/Python%20Environment.md). |
| Activation fails | Check the trusted key, license type and expiry. For TRIAL or PERPETUAL licenses, compare the signed machine ID with the current Windows machine ID. |
| Database missing or wrong catalogue | Compare `DATABASE_FILENAME` with the file in `Development/db/`. Database administration tools have a separate target setting. |
| Product lookup fails | Check the active catalogue and run the [product cache diagnostics](src/module_docs/diagnostics_menu.md). |
| Unexpected application error | Match the time of the failure to the relevant entry in `Development/live_logs/error.log`. See [error logging](src/module_docs/error_logging_and_fallback.md). |

## 6. Understand earlier decisions

Read the [development journal](../Technical_Docs/Development_History/Project_Journal.md)
for past design decisions and dated implementation notes. Use the current
source and module guides to check which decisions still apply.
