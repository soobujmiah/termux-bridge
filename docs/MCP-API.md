# MCP Interface and Provider Adapter Contract

**Status:** Proposed API. Tool names/schemas are not implemented and must not be treated as available.

## Design rule

MCP is the primary interoperability boundary, not the whole product. The device Core owns capabilities, policy, jobs, and audit. Provider adapters expose those capabilities in the form supported by each AI surface. ChatGPT is the primary product target; other MCP clients are secondary interoperability targets.

## Transport profiles

- **Local stdio:** Core protocol development, diagnostics, and compatible local-client testing. Not sufficient to prove the ChatGPT-first product experience.
- **Remote MCP:** authenticated HTTP MCP endpoint where the provider supports it.
- **Secure tunnel:** supported tunnel for private/local servers where the provider offers it.
- **Relay channel:** optional device-initiated outbound session for phone reachability; separate from MCP transport and independently authenticated.

Never expose a raw device shell or unauthenticated listener.

## Proposed tool groups

| Tool | Purpose | Default risk |
|---|---|---|
| bridge_status | Version, mode, pairing and health | Read |
| bridge_capabilities | Evidence-backed capability list | Read |
| environment_list | Detected environments | Read |
| environment_inspect | Inspect named environment | Read |
| workspace_list | List configured workspace roots | Read |
| filesystem_read | Read inside approved roots | Scoped read |
| filesystem_write | Write inside approved roots | Approval |
| terminal_run | Run argv in explicit environment | Approval |
| job_get | Inspect Bridge-owned job | Read |
| job_cancel | Cancel Bridge-owned job | Mutating |
| dependency_plan | Prepare install plan | Read |
| dependency_install | Apply approved plan | High risk |
| artifact_get | Retrieve Bridge-produced artifact | Scoped read |
| audit_recent | Read redacted audit events | Read |

Expose only a small read-only subset first. Names are provisional.

## Command contract

A command request includes explicit environment, non-empty argv array, optional cwd inside an approved workspace, bounded timeout, bounded output limit, and a short purpose. Shell mode, if ever added, is a separate high-risk capability.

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
