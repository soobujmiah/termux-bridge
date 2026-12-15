# MCP Interface and Tool Contract

**Status:** Proposed API. Tool names and schemas are not implemented and must not be treated as available.

## Transport

- Local: MCP over stdio.
- Remote: provider-supported MCP transport through an authenticated relay. Verify transport support per provider/client.
- Do not open a TCP listener unless a user explicitly enables a separately secured mode.

## Protocol rules

Validate every request against versioned JSON schema. Return bounded structured results. Distinguish denied, approval_required, unsupported, unavailable, invalid_argument, timeout, and execution_failed. Tool descriptions must disclose side effects and approval requirements. Never return secrets or unrestricted environment variables.

## Proposed initial tools

| Tool | Purpose | Default risk |
|---|---|---|
| bridge_status | Version, mode, health, pairing state | Read |
| bridge_capabilities | Available environments and capabilities | Read |
| environment_list | List detected environments | Read |
| environment_inspect | Inspect one environment | Read |
| terminal_run | Command in explicit environment | Approval |
| filesystem_read | Read within approved roots | Scoped read |
| filesystem_write | Write within approved roots | Approval |
| filesystem_list | List approved directory | Scoped read |
| job_get | Inspect Bridge-owned job | Read |
| job_cancel | Cancel Bridge-owned job | Mutating |
| dependency_plan | Prepare environment-specific install plan | Read |
| dependency_install | Apply approved plan | High risk |
| audit_recent | Read redacted audit events | Read |

Names are provisional. Initial implementation should expose only a small read-only subset.

## Command request

Fields: environment (native or named guest), argv (non-empty string array), optional cwd within approved root, bounded timeout_seconds, bounded output_limit_bytes, and short request_reason.

Shell execution, if ever supported, must be a separate privileged capability, never the default.

## Job model

States: queued, running, succeeded, failed, cancelled, timed_out.

Each job has opaque ID, owner client, environment, timestamps, exit code if available, and bounded output. A client may inspect or cancel only jobs it owns unless the local owner explicitly grants administration.

## Versioning

Every response includes Bridge API version. Breaking changes require a major version increment. Unknown major versions fail closed. Publish and test schemas with each release.
