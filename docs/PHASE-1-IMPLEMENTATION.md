# Phase 1 — Native Termux Core Foundation

**Branch:** `feature/phase-1-native-core`  
**Status:** Initial implementation skeleton committed; device validation pending.

## Scope implemented

- Provider-neutral Python package skeleton using the standard library only.
- Native host/Termux environment inspection using environment variables, platform metadata, and executable lookup through PATH.
- Read-only Ternux adapter using only documented probes: `tx --version`, `tx manager capabilities --json`, `tx manager guests --json`, and `tx manager displays --json`.
- Structured capability and environment report with API version.
- Bounded subprocess runner using argv, `shell=False`, timeout, and captured output.
- Unit tests for command boundary, Ternux schema parsing, missing executable behavior, and report shape.
- JSON CLI: `python -m termux_bridge inspect --json`.

## Explicit non-goals in this phase

No remote listener, MCP server, relay, authentication, file read/write, general shell tool, package installation, shared-storage permission, SD-card scan, guest start/stop, display lifecycle operation, service restart, or reboot.

## Schema compatibility

The adapter detects a `schema_version` field but deliberately marks returned Ternux capability payloads `unverified`. A schema version's presence is not proof that Bridge understands its fields. Exact fixtures and a compatibility allowlist must be added only after reviewing real versioned output.

## Local validation

On a development host with Python 3.11+:

```sh
python -m unittest discover -s tests -v
python -m termux_bridge inspect --json
```

The test suite uses mocks for Ternux and subprocess boundaries. It does not claim that the current phone was inspected or that Ternux integration passed on hardware.

## Next gate

Run tests in CI and review the read-only report on the owner's Native Termux device. Compare detected Ternux output with actual documented schemas, add fixtures, and only then qualify compatibility. No mutation is needed for this gate.
