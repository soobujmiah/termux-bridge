# Installation and Deployment Model

**Status:** Device-local CLI controls and local MCP stdio are implemented on the feature branch. No Android device installation or real-device validation has been performed.

## Device target

- Native Termux: required first host and control plane; no root.
- Debian PRoot: optional execution environment managed by Ternux.
- Relay/tunnel: optional connectivity service; not required for local Core tests.

## Planned setup

1. Preflight Android architecture, Termux source/version, runtime, storage, and Ternux version.
2. Perform read-only discovery only.
3. Show capabilities and missing dependencies without installing anything.
4. Present a pinned dependency plan, target environment, source, and expected changes.
5. Obtain explicit owner approval.
6. Install Bridge Core in Native Termux from a verifiable release.
7. Run self-test and local MCP protocol checks.
8. Keep the local configuration in Safe mode by default. If the owner deliberately wants full Native Termux shell access, run `termux-bridge enable-native-full-access` locally and type the confirmation phrase. Revoke it with `termux-bridge disable-native-full-access`. The local MCP server reads this owner-only configuration at startup and conditionally advertises `bridge.terminal.execute`.
9. Configure provider adapter/remote connectivity only after the ChatGPT integration feasibility gate is passed and user chooses the supported route.
9. Pair device and client explicitly; begin in Safe mode.

## ChatGPT onboarding constraint

Do not instruct a user to connect a custom MCP server from the ChatGPT Android app: OpenAI currently documents custom MCP connections as web-only. The supported ChatGPT web route is subject to eligible Business or Enterprise/Edu workspace permissions. API-based integration is a separate application and billing path. See [ChatGPT integration reality](CHATGPT-INTEGRATION-REALITY.md).

## Safety and recovery

Enabling Full Access is a broad local owner grant: shell commands can modify or delete any data available to the Termux app UID, install packages, and change user-level processes. Do not expose it to untrusted clients. It does not grant root or bypass Android's sandbox. No public listener is enabled. Shared storage is not scanned implicitly; if Termux already has storage permission, arbitrary shell commands may reach it, so only access it when the owner explicitly requests it. Installer must support dry-run, idempotency, checksums/signature verification, backup, rollback, and uninstall. Never overwrite user configuration without consent.

Uninstall removes only Bridge-owned files/state and preserves Ternux, guests, workspaces, and unrelated packages.
