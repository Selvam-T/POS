# Production files and customer installation

`Production/` contains the output created on the developer's build computer.
For build preparation and the build launcher, see the
[Deployment guide](../Deployment/README.md).

## Folder contents

| Folder | Contents |
|---|---|
| `build/` | Temporary PyInstaller work, cache, generated specification files and installer staging. |
| `dist/SelvamPOS/` | Executable package: `SelvamPOS.exe`, its `_internal/` dependencies and build metadata. |
| `release/` | The customer installer, named `SelvamPOS-Setup-<APP_VERSION>.exe`. |

Each output folder has a `.gitkeep` file to retain the empty folder in Git.
Generated build files, executable packages and installers remain local and are
excluded from Git.

## Install on a customer computer

1. Create the customer installer using the
   [Deployment build launcher](../Deployment/README.md#open-the-build-launcher).
2. Copy `release/SelvamPOS-Setup-<APP_VERSION>.exe` to the customer's Windows
   computer and run it. The installer requests administrator permission.
3. Follow the setup prompts. The default installation is `C:\SelvamPOS` on the
   system drive. A Start Menu shortcut is created; a desktop shortcut and launch
   after setup are optional.
4. Open SelvamPOS. If activation is required, the activation window displays the
   machine ID. Obtain the appropriate signed license from the developer and
   import it in that window. The user can then log in.

The setup file contains the application, a starter database, starter runtime
files and the user guide. It does **not** contain an issued customer license.
The developer's private signing key, license issuer and registry are not part
of the customer installation. See the
[licensing documentation](../Development/src/module_docs/licensing.md) for
activation and license types.

## Installed folders

At the default location, the installer creates:

```text
C:\SelvamPOS\
|-- app\             Application executable and supporting files
|-- license\         license.lic after activation
|-- db\              Customer database
|-- runtime_data\    Runtime files, including json and ads folders
|-- live_logs\       Application logs
|-- backups\         Application backups
`-- USERGUIDE.md     User guide
```

The license, database, runtime-data, log and backup folders are writable by
standard Windows users. An imported license is saved as `license\license.lic`;
the name of the file supplied for import can differ.

## Upgrade and uninstall

Before an upgrade, close SelvamPOS and back up the customer's database, license
and other customer data. Run the new versioned installer on the customer
computer and use the existing installation location.

The installer replaces application files and the user guide. It preserves an
existing database and existing runtime files with the same names, and adds
starter files that are missing. It also preserves the license, logs and backups.
If a new build uses a different database filename, the application may use a
different database; check the configured filename before upgrading. Database
schema migrations are not automatic.

Uninstall SelvamPOS through Windows **Settings → Apps → Installed apps**.
Application files, the installed guide and shortcuts are removed; the database,
runtime data, license, logs and backups are retained.
