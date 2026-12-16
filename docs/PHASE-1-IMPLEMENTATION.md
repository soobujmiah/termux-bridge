# Phase 1 — Native Termux Core Foundation

**Branch:** `feature/phase-1-native-core`  
**Status:** Core and opt-in bounded Native Termux terminal implementation complete for the current non-interactive scope; GitHub Actions passes. Native Termux, Ternux schema, and MCP Inspector validation remain pending.

## Scope implemented

- Provider-neutral Python package and read-only Native Termux/Ternux discovery.
- Bounded subprocess runner for fixed discovery probes, with process-group isolation and cleanup for ordinary descendants.
- Fail-closed policy preview and structured audit event helpers.
- Provider-neutral Core API with read-only inspect and policy-preview contracts.
- Optional MCP stdio adapter mapping the Core API to two read-only tools.
- CLI commands: `python -m termux_bridge inspect --json` and, with the optional MCP extra, `python -m termux_bridge serve-mcp`.
- In-memory auth, pairing, request-signing, relay-envelope, and relay-broker prototypes. These are not production authentication or a network service.
- Owner-controlled private local config for Safe/Full Access mode; Safe is default and invalid or permissive config fails closed.\n- Bounded Native Termux shell execution, exposed as an MCP tool only after the local owner grant; timeout, output caps, and process-group cleanup.\n- Unit tests for Core, policy, runner, audit, discovery, Ternux, MCP adapter, authentication, relay, and terminal components.

## MCP boundary

The optional MCP SDK extra is pinned to `mcp==1.30.0`, matching the current OpenAI Plugins MCP server guide's Python example. Stdio is only a local MCP host integration. It is not a ChatGPT remote connection. Hosted ChatGPT integration requires Streamable HTTP, authentication, and a secure device-initiated relay; no device listener is enabled here.

## Explicit non-goals

No remote listener, relay transport, filesystem read/write tools, general shell, package installation, shared-storage permission, SD-card scan, guest start/stop, display lifecycle operation, service restart, or reboot.

## Validation evidence

GitHub Actions run 169 completed successfully on Ubuntu for Python 3.11, 3.12, and 3.13. Each matrix job passed `python -m compileall -q src tests` and discovered 79 tests (78 passed; one optional-SDK test skipped because the SDK is installed only in the dedicated integration job). The dedicated MCP job installed `mcp==1.30.0` and passed a real subprocess stdio client/server test: initialize, list tools, and call the policy preview. This is CI validation, not a local Android device test.

MCP Inspector validation and actual Native Termux device validation remain required.
