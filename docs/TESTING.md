# Testing and Acceptance Plan

**Status:** Phase 2 unit and MCP SDK integration suites pass in GitHub Actions run #407 (165 unit tests per Python 3.11–3.13 matrix job). A follow-up session-ownership hardening PR has its own passing CI run #408. Android/Termux and production provider validation remain pending.

## Test layers

- Unit: schemas, policy, path confinement, environment selection, audit redaction, relay/auth primitives, and bounded discovery runner.
- Integration: Native Termux, Ternux discovery, guest routing.
- Protocol: MCP stdio integration is CI-tested; remote Streamable HTTP gateway construction and relay components have unit coverage. Real ChatGPT authentication/interoperability is pending.
- Provider: ChatGPT tool discovery, authentication, approvals, result/artifact handoff.
- Directory release: submission validation, review outcome, listing, install/connect, update behavior.
- Device: real Android hardware, resource limits, disconnect/recovery, verified CPU/GPU/GUI paths.
- Security: traversal, symlink escape, injection, replay, unauthorized pairing, output exhaustion, privilege boundaries.
- Release: clean install, update, rollback, uninstall, docs and artifact verification.

## Current CI evidence

GitHub Actions run #407 ([run details](https://github.com/soobujmiah/termux-bridge/actions/runs/49920371349)) completed successfully on the Phase 2 head commit. The Python 3.11, 3.12, and 3.13 jobs each passed 165 unit tests after compiling `src` and `tests`. The dedicated job installed the pinned `mcp==1.30.0` extra and passed the real MCP SDK integration suite. Follow-up run #408 ([run details](https://github.com/soobujmiah/termux-bridge/actions/runs/50030331408)) passed 167 unit tests on each Python 3.11, 3.12, and 3.13 job (six optional tests skipped in each matrix job) plus all three MCP SDK integration tests after adding remote PTY session ownership tests. These results validate Ubuntu CI only; they do not validate Android/Termux behavior, Android Keystore, MCP Inspector, OAuth provider configuration, or ChatGPT product compatibility.

## Acceptance tiers

### Tier 1 — Core correctness

Read-only discovery and policy tests, plus a real stdio client/server exchange against the pinned MCP SDK, pass in CI. Remaining Tier 1 work includes MCP Inspector interoperability, actual Native Termux validation, and real Ternux schema fixtures. The owner-enabled non-interactive terminal path and bounded persistent PTY session tools are implemented. Long-running job lifecycle/cancellation and artifact handling remain incomplete.

### Tier 2 — End-to-end device execution

A compatible AI client securely reaches the paired device, runs an approved task in the explicit environment, and receives structured output/artifacts. Local MCP clients can validate this tier for protocol and device execution, but not ChatGPT product compatibility.

### Tier 3 — ChatGPT integration and directory release

The ChatGPT adapter is accepted by the supported private integration route where eligible access exists, and the app passes the required production checks and OpenAI review. The public listing is discoverable and installable according to its declared plan/surface availability.

### Tier 4 — Owner's published-app test

Install the approved Termux Bridge app from the Plugins Directory using the owner's ChatGPT account. Verify:
- listing is visible and install/connect succeeds;
- authentication and device pairing complete;
- status and capability tools return live device data;
- a harmless scoped file read works;
- an explicitly approved command runs in the intended environment;
- approvals, cancellation, logs, and artifact return work;
- the same tests are repeated separately on ChatGPT web and Android Go;
- failures are classified as app/backend/security defects or plan/surface availability limitations.

A published app that is not available on Android Go does not pass mobile acceptance. Do not claim it does.

### Separate API validation

An OpenAI API-powered agent may prove MCP-to-device execution. Report API model, API billing, wrapper, and setup. Never mark ChatGPT Plugin Directory acceptance based on this route.

## Negative tests

No access outside approved workspace roots in Safe mode; no implicit shared-storage/SD listing even when Termux has permission; no execution after Emergency Lock; no install without approval; no lifecycle mutation without approval; no unrelated process cancellation; no cross-environment package manager; no expired/replayed/revoked remote credential; unknown Ternux schema rejected; quotas enforced.

## Evidence discipline

Record exact command, environment, device, Android/API, Termux source/version, Ternux version/schema, capability evidence, date, ChatGPT plan/surface, plugin listing/version, expected/actual result, and redacted logs. Planned tests are never labelled passed. GPU acceleration requires a representative successful workload and driver/backend evidence; renderer strings alone are insufficient.
