# Testing and Acceptance Plan

**Status:** Test plan only. No test suite or successful results are claimed.

## Test layers

- Unit: schemas, policy, path confinement, environment selection, job lifecycle, audit redaction.
- Integration: Native Termux, Ternux discovery, guest routing.
- Protocol: MCP stdio and remote MCP interoperability.
- Provider: ChatGPT tool discovery, authentication, approvals, result/artifact handoff.
- Directory release: submission validation, review outcome, listing, install/connect, update behavior.
- Device: real Android hardware, resource limits, disconnect/recovery, verified CPU/GPU/GUI paths.
- Security: traversal, symlink escape, injection, replay, unauthorized pairing, output exhaustion, privilege boundaries.
- Release: clean install, update, rollback, uninstall, docs and artifact verification.

## Acceptance tiers

### Tier 1 — Core correctness
Read-only discovery; versioned capability registry; local MCP interoperability; scoped execution; policy tests; Ternux ownership boundaries; job and artifact handling.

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

No access outside approved workspace roots; no shared-storage/SD listing by default; no execution after Emergency Lock; no install without approval; no lifecycle mutation without approval; no unrelated process cancellation; no cross-environment package manager; no expired/replayed/revoked remote credential; unknown Ternux schema rejected; quotas enforced.

## Evidence discipline

Record exact command, environment, device, Android/API, Termux source/version, Ternux version/schema, capability evidence, date, ChatGPT plan/surface, plugin listing/version, expected/actual result, and redacted logs. Planned tests are never labelled passed. GPU acceleration requires a representative successful workload and driver/backend evidence; renderer strings alone are insufficient.
