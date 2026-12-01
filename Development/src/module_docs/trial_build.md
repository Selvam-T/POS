# Trial licenses

A signed `TRIAL` license specifies its issue and expiry times in UTC. The license validator treats the expiry instant as exclusive and reports an expired license after that instant. A `PERPETUAL` license has no expiry.

The activation dialog can import a valid signed license. The startup controller validates the license before login. See [licensing.md](licensing.md) for the license format, activation process, and offline clock limitations.
