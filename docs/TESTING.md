# Testing and Acceptance Plan

**Status:** Test plan only; no test suite or results are claimed yet.

## Test layers

- Unit: schemas, path policy, permission evaluation, environment selection, job state machine, audit redaction.
- Integration: Termux execution, Ternux discovery, guest routing.
- Protocol: MCP stdio interoperability and malformed requests.
- Device: real Android hardware, resource limits, disconnect/recovery.
- Security: traversal, symlink escape, injection, token replay, unauthorized pairing, output exhaustion, privilege boundaries.
- Release: clean install, upgrade, rollback, uninstall, docs and artifact verification.

## Negative tests

Prove no access outside workspace roots; no shared-storage/SD listing by default; no execution after Emergency Lock; no package install without approval; no service/display/guest mutation without approval; no unrelated process cancellation; no cross-environment package manager; no expired/replayed/revoked remote credential; unknown Ternux schema rejected; output and runtime bounded.

## Device matrix

Record exact Android/API, architecture, Termux source/version, runtime, Ternux version/schema, native capabilities, guest distro/version/qualification, GPU/display route, and memory/storage at test time.

## Acceptance gates

A. Read-only discovery without mutation.
B. Scoped local execution and passing policy tests.
C. Ternux integration through documented interfaces.
D. At least two independent MCP clients pass local smoke tests.
E. Remote pairing/auth/revocation/replay/isolation/audit tests pass.
F. Clean install, update, rollback, privacy/legal disclosures, security review, provider-specific publication checks complete.

## Evidence discipline

Each report includes exact command, environment, version, timestamp, expected and actual result, and redacted logs. Planned tests are never labelled passed. GPU claims require diagnostics and workload evidence, not renderer name alone.
