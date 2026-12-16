# Installation and Deployment Model

**Status:** Proposed workflow. No installer, package, relay, or release artifact exists.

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
8. Configure provider adapter/remote connectivity only after the ChatGPT integration feasibility gate is passed and user chooses the supported route.
9. Pair device and client explicitly; begin in Safe mode.

## ChatGPT onboarding constraint

Do not instruct a user to connect a custom MCP server from the ChatGPT Android app: OpenAI currently documents custom MCP connections as web-only. The supported ChatGPT web route is subject to eligible Business or Enterprise/Edu workspace permissions. API-based integration is a separate application and billing path. See [ChatGPT integration reality](CHATGPT-INTEGRATION-REALITY.md).

## Safety and recovery

No reboot, Termux restart, service restart, guest start/stop, display restart, shared-storage permission grant, SSH enablement, or public port exposure without explicit approval. Installer must support dry-run, idempotency, checksums/signature verification, backup, rollback, and uninstall. Never overwrite user configuration without consent.

Uninstall removes only Bridge-owned files/state and preserves Ternux, guests, workspaces, and unrelated packages.
