# Safe Execution Policy Engine

**Status:** Implemented as a fail-closed decision layer. Native Full Access is available only after a local owner grant.

## Permission modes

- `SAFE`: read-only discovery and workspace-confined reads/lists. No general shell.
- `AUTO`: reserved for future owner-authored allow rules; it does not enable shell execution.
- `FULL_ACCESS`: Native Termux userland filesystem access and shell execution are allowed only when `native_full_access_enabled` is true in device-local configuration.
- `EMERGENCY_LOCK`: denies all operations, including inspection.

## Native Full Access

The local owner configuration is loaded from `$PREFIX/etc/termux-bridge/config.json`. Missing configuration defaults to Safe mode. The remote tool schema cannot change the mode. The CLI requires an exact interactive confirmation to enable it:

```sh
termux-bridge enable-native-full-access
termux-bridge disable-native-full-access
```

The config directory/file are private (0700/0600), owner-checked, symlink-rejected and schema-validated. Invalid configuration fails closed.

When enabled, the `bridge.terminal.execute` MCP tool runs bounded non-interactive shell commands in Native Termux. This is a broad trust grant: shell commands can modify/delete data, install packages and change user-level processes accessible to the Termux app UID. Structured delete/install/lifecycle operations still request approval when invoked as separate Bridge operations, but arbitrary shell text can perform equivalent actions. Do not expose Full Access to untrusted remote clients.

## Android boundary

The shell receives the permissions Termux already has. It does not gain root or bypass Android's app sandbox. Structured file tools deny shared-storage roots by default. If Termux has previously been granted shared-storage permission, arbitrary shell commands may access that storage; Bridge does not scan it implicitly.

## Safe execution limits

- command input capped at 32 KiB;
- default timeout 30 seconds, maximum 120 seconds;
- stdout and stderr capped at 64 KiB each;
- timeout cleanup targets the command process group;
- persistent PTY, interactive stdin, long-running jobs and artifact transfer are not implemented yet.

See [Native Termux Full Terminal](NATIVE-FULL-TERMINAL.md) for the complete behavior and limitations.

## Remote exposure

The current MCP adapter uses local stdio. The Full Access toggle does not create a listener or relay. Remote exposure requires production device authentication, pairing, per-client authorization, transport security, replay protection, rate limits, approval UX and independent security review.
