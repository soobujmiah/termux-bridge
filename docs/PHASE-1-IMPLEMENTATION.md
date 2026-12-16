# Phase 1 — Native Termux Core Foundation

**Branch:** `feature/phase-1-native-core`  
**Status:** Initial implementation and local MCP stdio adapter committed; CI and device validation pending.

## Scope implemented

- Provider-neutral Python package and read-only Native Termux/Ternux discovery.
- Bounded subprocess runner for fixed discovery probes.
- Fail-closed policy preview and structured audit event helpers.
- Provider-neutral Core API with read-only inspect and policy-preview contracts.
- Optional MCP stdio adapter mapping the Core API to two read-only tools.
- CLI commands: `python -m termux_bridge inspect --json` and, with the optional MCP extra, `python -m termux_bridge serve-mcp`.
- Unit tests for Core, policy, runner, audit, discovery, Ternux, and MCP adapter contracts.

## MCP boundary

The optional MCP SDK extra is pinned to `mcp==1.30.0`, matching the current OpenAI Plugins MCP server guide's Python example. Stdio is only a local MCP host integration. It is not a ChatGPT remote connection. Hosted ChatGPT integration requires Streamable HTTP, authentication, and a secure device-initiated relay; no device listener is enabled here.

## Explicit non-goals

No remote listener, relay, authentication, file read/write, general shell, package installation, shared-storage permission, SD-card scan, guest start/stop, display lifecycle operation, service restart, or reboot.

## Validation boundary

Unit tests can validate adapter mapping with an injected fake MCP server factory. A separate integration test against the pinned SDK/MCP Inspector and actual Native Termux device validation remain required. CI currently reports failed matrix jobs but its job logs are unavailable from the GitHub API, so the cause is unresolved.
