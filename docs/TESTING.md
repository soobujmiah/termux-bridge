# Testing and Acceptance Plan

**Status:** Test plan only. No test suite or successful results are claimed.

## Test layers

- Unit: schemas, policy, path confinement, environment selection, job lifecycle, audit redaction.
- Integration: Native Termux, Ternux discovery, guest routing.
- Protocol: MCP stdio and remote MCP interoperability.
- Provider: ChatGPT supported-surface integration, authentication, tool discovery, approvals, result/artifact handoff.
- API-agent: separately labelled OpenAI API MCP integration if approved; not equivalent to ChatGPT app integration.
- Device: real Android hardware, resource limits, disconnect/recovery, verified CPU/GPU/GUI paths.
- Security: traversal, symlink escape, injection, replay, unauthorized pairing, output exhaustion, privilege boundaries.
- Release: clean install, update, rollback, uninstall, docs and artifact verification.

## Acceptance tiers

### Tier 1 — Core correctness
Read-only discovery; versioned capability registry; local MCP interoperability; scoped execution; policy tests; Ternux ownership boundaries; job and artifact handling.

### Tier 2 — End-to-end device execution
A compatible AI client securely reaches the paired device, runs an approved task in the explicit environment, and receives structured output/artifacts. Local MCP clients can validate this tier for protocol and device execution, but not ChatGPT product compatibility.

### Tier 3 — Primary product acceptance (ChatGPT)
From a currently supported ChatGPT surface, the user invokes Bridge tools, the request reaches their Android device, policy/approval is enforced locally, a task executes, and results return into the same ChatGPT workflow. Record exact plan, client, platform, setup, and date.

### Separate API validation
An OpenAI API-powered agent may prove MCP-to-device execution while ChatGPT mobile custom MCP is unavailable. Report API model, API billing, app/client wrapper, and setup. Never mark Tier 3 passed based on this.

## Negative tests

No access outside approved workspace roots; no shared-storage/SD listing by default; no execution after Emergency Lock; no install without approval; no lifecycle mutation without approval; no unrelated process cancellation; no cross-environment package manager; no expired/replayed/revoked remote credential; unknown Ternux schema rejected; quotas enforced.

## Evidence discipline

Record exact command, environment, device, Android/API, Termux source/version, Ternux version/schema, capability evidence, date, expected/actual result, and redacted logs. Planned tests are never labelled passed. GPU acceleration requires a representative successful workload and driver/backend evidence; renderer strings alone are insufficient.
