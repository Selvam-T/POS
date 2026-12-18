# SelvamPOS Python development environment

Use this guide to set up Python, check dependencies and run SelvamPOS from
source. Follow [Windows setup](#4-windows-setup) or [Ubuntu VM setup](#5-ubuntu-vm-setup)
for your computer. Customer installations include their own Python runtime.

## 1. Environment requirements

| Platform | Project baseline | Use |
|---|---|---|
| Windows x64 | CPython 3.12.10 | Primary development, UI and hardware testing, and Windows releases |
| Ubuntu VM, 64-bit | CPython 3.12.3 | Secondary development, compatible tests and UI comparisons |

The source uses Python 3.12 syntax. Python 3.11 cannot parse it. SelvamPOS
uses PyQt5 for its interface and SQLite for its database.

Before launching from source, check that `Development/db/` contains the file
named by `DATABASE_FILENAME` in [config.py](../../Development/src/config.py).
Source execution also requires a valid license. See the
[Linux guide](../Linux/README.md) for DEMO licensing on Ubuntu.

<a id="dependency-files"></a>

## 2. Dependency files

Install the root `requirements.txt` for a complete developer environment.
It includes both package lists below.

| File | Purpose |
|---|---|
| [requirements.txt](../../requirements.txt) | Combines the application and build packages. Adds pytest for tests and pyserial and pyusb for device experiments. |
| [Development/requirements.txt](../../Development/requirements.txt) | Application, licensing and source maintenance packages. Use this alone for application-only work. |
| [Deployment/requirements-build.txt](../../Deployment/requirements-build.txt) | Pins PyInstaller and its build hooks to specific versions. |

Database administration scripts use the Python standard library. Their tests
use pytest from the root requirements file. Install operating system libraries,
device drivers and Inno Setup separately as needed.

## 3. Environment rules

- Keep one local `.venv` at the repository root per checkout and operating
  system. Leave it out of Git and recreate it when switching platforms.
- Use `python -m pip` with the project environment active. In VS Code, use
  **Python: Select Interpreter** to choose the Python executable inside `.venv`.
- Create the environment once. In later sessions, repeat only the activation
  and launch commands. Rerun the install command when requirements change.
- Most dependencies specify minimum versions. Record exact installed versions
  with `python -m pip freeze` before a release. Follow the
  [Deployment guide](../../Deployment/README.md) for Windows builds and test
  both the source and packaged application with the target hardware.

## 4. Windows setup

Open PowerShell at the repository root. Run `py -3.12 --version` and confirm
it reports **Python 3.12.10** before creating the environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -c "import sys; print(sys.executable)"
python -m pip check
```

Confirm the path ends in `.venv\Scripts\python.exe` and pip reports no broken
requirements. Launch SelvamPOS from the activated environment.

```powershell
Set-Location Development/src
python main.py
```

## 5. Ubuntu VM setup

With Python 3.12 installed, open a terminal at the repository root. Install
virtual environment support and the Xinerama library used by Qt.

```bash
sudo apt update
sudo apt install python3.12-venv libxcb-xinerama0
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python --version
python -c "import sys; print(sys.executable)"
python -m pip check
```

Confirm Python reports 3.12, the path ends in `.venv/bin/python` and pip
reports no broken requirements. Launch SelvamPOS from the activated environment.

```bash
cd Development/src
python main.py
```

## 6. Troubleshooting

### Windows selects the wrong Python version

The `py -3.12` selector can select a different patch release. If needed, use
the full path to the installed Python 3.12.10 executable to create a fresh
environment. Verify with `python --version` after activation.

### Ubuntu cannot initialize the Qt platform plugin

Check the latest startup entry in `Development/live_logs/error.log`. If Qt
reports an XCB plugin failure, inspect its system libraries from the repository
root. The `pip check` command covers Python packages only.

```bash
ldd .venv/lib/python3.12/site-packages/PyQt5/Qt5/plugins/platforms/libqxcb.so
```

If `libxcb-xinerama.so.0` is missing, install `libxcb-xinerama0` as shown in
[Ubuntu VM setup](#5-ubuntu-vm-setup). Check any other `not found` entries
before retrying.

### The interface behaves differently across platforms

Run this command in each activated environment and compare the Python,
PyQt5 and Qt versions.

```text
python -c "import sys; from PyQt5.QtCore import PYQT_VERSION_STR, QT_VERSION_STR; print(sys.version, PYQT_VERSION_STR, QT_VERSION_STR)"
```
