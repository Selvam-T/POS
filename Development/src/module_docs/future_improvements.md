# Future improvements

## Password storage

The current authentication repository stores unsalted SHA-256 password hashes.
Plan a separate, reviewed migration to a password-specific, salted, deliberately
slow algorithm such as Argon2id, with a safe transition for existing users and
tests for login and password changes. Licensing does not require this migration.

## Access module organization

Consider grouping login and licensing under a shared `src/modules/access/`
folder, while keeping them as separate packages. Update imports and
documentation and test login, licensing, and packaging if this is undertaken.
