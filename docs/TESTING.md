# Testing and Acceptance Plan

**Status:** Phase 1 unit suite and compile checks pass in GitHub Actions; integration, provider, and device validation remain pending.

## Test layers

- Unit: schemas, policy, path confinement, environment selection, audit redaction, relay/auth primitives, and bounded discovery runner.
- Integration: Native Termux, Ternux discovery, guest routing.
- Protocol: MCP stdio and remote MCP interoperability.
- Provider: ChatGPT tool discovery, authentication, approvals, result/artifact handoff.
- Directory release: submission validation, review outcome, listing, install/connect, update behavior.
- Device: real Android hardware, resource limits, disconnect/recovery, verified CPU/GPU/GUI paths.
- Security: traversal, symlink escape, injection, replay, unauthorized pairing, output exhaustion, privilege boundaries.
- Release: clean install, update, rollback, uninstall, docs and artifact verification.

## Current CI evidence

GitHub Actions run 169 ([push run](https://github.com/soobujmiah/termux-bridge/actions/runs/49898432010)) completed successfully. The workflow compiled `src` and `tests`, then ran `python -m unittest discover -s tests -v`: 79 tests were discovered on each of Python 3.11, 3.12, and 3.13, with one optional-SDK integration test skipped in that base matrix (78 passed per interpreter). A separate job installed the pinned `mcp==1.30.0` extra and passed a real subprocess stdio integration test that initializes a client session, lists the two Bridge tools, and calls the read-only policy preview. This validates the adapter against the pinned SDK on Ubuntu; it does not validate Android/Termux behavior or MCP Inspector.

## Acceptance tiers

### Tier 1 — Core correctness

Read-only discovery and policy tests, plus a real stdio client/server exchange against the pinned MCP SDK, pass in CI. Remaining Tier 1 work includes MCP Inspector interoperability, actual Native Termux validation, and real Ternux schema fixtures. The owner-enabled non-interactive terminal path is implemented, but persistent PTY sessions, long-running jobs, and artifact handling are not.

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
