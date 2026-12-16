# Native Termux Full-Access Policy

**Status:** The opt-in policy, bounded command runner, local configuration, Core tool, and MCP registration are implemented on the feature branch. Real Android/Termux validation remains pending.

## Permission profiles

- **Safe (default):** discovery plus read/list operations inside explicitly configured workspace roots. No general shell.
- **Auto:** reserved for future owner-authored allow rules; not currently an automatic shell grant.
- **Full Access:** available only when the owner has enabled it in device-local configuration. It permits Native Termux userland filesystem reads/writes and arbitrary shell commands under the Termux app UID.
- **Emergency Lock:** rejects all operations, including inspection.

The Full Access grant is a deliberate, broad capability. It is not a command-by-command approval system. A shell can invoke package managers, modify or delete any data the Termux app UID can access, and change user-level processes. Structured Bridge operations such as direct delete, package-install, service-restart and reboot requests remain approval-gated, but arbitrary shell text can perform equivalent actions. Do not enable Full Access for an untrusted client.

## Android boundary

Full Access means the permissions Termux already has; it does not grant root, escape Android's app sandbox, or access another app's private data. Shared storage remains denied by the structured filesystem policy by default. If the owner previously granted Termux shared-storage permission, an arbitrary shell command may be able to access that storage; Bridge does not scan it automatically and must only do so when the owner explicitly requests it.

## Device-local grant

The remote tool schema cannot enable this mode. The owner must run the local CLI command and type the exact confirmation phrase:

```sh
termux-bridge enable-native-full-access
```

Disable it locally at any time:

```sh
termux-bridge disable-native-full-access
```

The configuration is stored under `$PREFIX/etc/termux-bridge/config.json`, with a private directory and owner-only file permissions. Missing configuration defaults to Safe mode. Invalid, symlinked, foreign-owned, or broadly readable configuration fails closed.

## Terminal tool

When the local grant is valid, Core/MCP advertises `bridge.terminal.execute`. It runs a shell command in Native Termux with:
- explicit Native environment selection;
- optional absolute working directory;
- a maximum command size of 32 KiB;
- bounded execution timeout (30 seconds default, 120 seconds maximum);
- stdout and stderr capped at 64 KiB each with truncation flags;
- POSIX process-group cleanup on timeout and ordinary descendants holding output pipes.

This first implementation is a bounded, non-interactive command call. It does not yet provide a persistent PTY, interactive stdin, long-running job manager, or detached session API. Process descendants that deliberately escape into a new session may survive cleanup.

## Remote exposure gate

The MCP stdio adapter is local transport only. No public listener or hosted relay is created by enabling this local grant. Do not expose this tool through remote ChatGPT connectivity until production device authentication, owner pairing, per-client authorization, transport security, replay protection, rate limits, approval UX, and independent security review are complete.
