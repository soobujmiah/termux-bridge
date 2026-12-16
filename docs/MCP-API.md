# MCP Interface and Provider Adapter Contract

**Status:** Initial local stdio adapter implemented. The hosted ChatGPT adapter and remote endpoint are not implemented.

## Design rule

MCP is the primary interoperability boundary, not the whole product. The device Core owns capabilities, policy, jobs, and audit. Provider adapters expose those capabilities in the form supported by each AI surface. ChatGPT is the primary product target; other MCP clients are secondary interoperability targets.

## Implemented transport profile

- **Local stdio:** implemented through the optional official Python MCP SDK extra. Exposes only `bridge_inspect` and `bridge_policy_preview`. Suitable for local MCP host/Inspector testing, not a direct connection from the ChatGPT Android app.
- **Remote Streamable HTTP:** required for a hosted ChatGPT MCP app, not implemented yet.
- **Device-initiated relay/tunnel:** required to reach the Android process without opening a public listener on the phone; not implemented.
- **Secure tunnel:** may be used only where the provider officially supports it and after identity/policy boundaries are verified.

Never expose a raw device shell or unauthenticated listener.

## Current tools

| Tool | Purpose | State |
|---|---|---|
| bridge_inspect | Read-only Native Termux/Ternux discovery | Implemented |
| bridge_policy_preview | Preview a fail-closed policy decision | Implemented |
| bridge_status | Version, mode, pairing and health | Planned |
| bridge_capabilities | Evidence-backed capability list | Planned |
| environment_list | Detected environments | Planned |
| workspace_list | List configured workspace roots | Planned |
| filesystem_read | Read inside approved roots | Planned |
| filesystem_write | Write inside approved roots | Approval-gated, not implemented |
| terminal_run | Run argv in explicit environment | Approval-gated, not implemented |
| job_get / job_cancel | Inspect/cancel Bridge-owned jobs | Planned |
| dependency_plan / dependency_install | Plan and apply approved installs | Not implemented |
| artifact_get | Retrieve Bridge-produced artifact | Planned |
| audit_recent | Read redacted audit events | Planned |

## Command contract

A future command request includes explicit environment, non-empty argv array, optional cwd inside an approved workspace, bounded timeout, bounded output limit, and a short purpose. Shell mode, if ever added, is a separate high-risk capability.

## Job and artifact model

Jobs: queued, awaiting_approval, running, succeeded, failed, cancelled, timed_out. Each job has opaque ID, owner client, environment, timestamps, exit status, bounded output, and artifact references. Clients may inspect/cancel only their own jobs unless owner policy explicitly grants administration.

Artifacts must be created inside Bridge-managed output roots, have size/type limits, and be retrievable through supported client surfaces. Never return guessed local file paths as downloadable links.

## Provider adapter requirements

- Preserve caller identity and request correlation.
- Map provider confirmation UX to Bridge approvals without weakening device policy.
- Expose accurate side-effect descriptions and risk levels.
- Handle streaming, timeouts, cancellation, and large outputs within provider limits.
- Never cache or broaden device permissions in provider-specific code.
- Keep API-agent integration clearly separate from ordinary ChatGPT app integration.

## Errors and versioning

Return structured statuses: denied, approval_required, unsupported, unavailable, invalid_argument, timeout, execution_failed, quota_exceeded, and stale_capability. Every response includes API version. Unknown major versions fail closed.
