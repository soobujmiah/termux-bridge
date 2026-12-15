# Installation and Deployment Model

**Status:** Proposed workflow; no installer or release artifact exists yet.

## Targets

- Native Termux: required first target; Bridge runs as Termux user, no root.
- Debian PRoot: optional execution target, managed through Ternux.
- Remote relay: optional hosted service; local MCP remains usable without it.

## Planned install flow

1. Preflight Android/Termux architecture, runtime, storage, and tx version.
2. Read-only discovery of documented Ternux capabilities and guest state.
3. Present dependency plan; install nothing during preflight.
4. Obtain explicit approval.
5. Install Bridge Core in Native Termux from a pinned, verifiable release.
6. Run self-test and local MCP smoke test.
7. Pair remote client only if user chooses remote mode.

## Safety

No reboot, Termux restart, service restart, guest start/stop, or display restart without explicit approval. No automatic PRoot installation, shared-storage permission grant, SSH enablement, or public port exposure. Installer must be idempotent, support dry-run, verify artifacts, and provide uninstall/rollback. Never overwrite user configuration without backup and consent.

## Updates and uninstall

Use verifiable release artifacts, pinned versions, checksums, and changelog. Updates must not silently install. Rollback to known-good version. Uninstall removes only Bridge-owned files/state and preserves Ternux, guests, workspaces, and unrelated packages.
