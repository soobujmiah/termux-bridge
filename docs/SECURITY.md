# Security Model and Threat Assessment

**Status:** Mandatory design constraints. Implementation must prove them with negative tests.

## Security objective

Allow ChatGPT and other explicitly paired AI clients to use Android compute without turning Termux into an unrestricted remote shell. Protect private files, credentials, user workloads, and Ternux-managed environments from prompt injection, compromised clients/relays, malformed requests, command injection, unauthorized pairing, cross-environment execution, replay, resource exhaustion, and lifecycle interference.

## Trust rule

Provider authentication, MCP connection, App Directory approval, relay identity, and ChatGPT-side confirmation are not substitutes for device-side authorization. Bridge Core is the final authority for every operation.

## Mandatory controls

### Identity and remote access
- Device-initiated outbound connection; no public Android listener by default.
- Pair each client/device explicitly; short-lived pairing code, scoped credentials, rotation and revocation.
- Bind every request to client identity, expiry, nonce and request ID.
- Encrypt transport; reject replayed, expired, revoked, or unpaired requests.
- Relay routes only; it cannot grant capabilities.

### Filesystem
- Deny shared storage and SD-card access by default.
- Require explicit workspace roots and canonicalize paths.
- Reject traversal and symlinks escaping approved roots.
- No directory-wide discovery unless requested.
- Never access other Android apps' private data.

### Execution
- Structured executable plus argv; no untrusted shell-string concatenation.
- Explicit environment, cwd, timeout, output cap, resource quotas and process ownership.
- Never kill by broad process-name matching.
- Cancel only Bridge-created jobs/process groups.
- No root, su/sudo, privilege escalation, Android permission bypass, or sandbox escape.

### Approval
Require device-owner approval for destructive writes, dependency installs, network exposure, operations outside preapproved workspace rules, high-resource workloads, and service/guest/display lifecycle changes. Approval must identify exact action, target, environment, scope, and expected side effects.

### Prompt-injection resistance
Treat all model-supplied arguments, repository files, terminal output, remote tool descriptions, and relay payloads as untrusted data. Tool output must never modify policy or silently authorize a second action. Require a new policy decision for every follow-on tool call.

### Audit
Record timestamp, request/job ID, client, tool, environment, policy decision, approval reference, exit status and duration. Redact credentials and sensitive output. Do not claim tamper-proof logs without cryptographic integrity and external verification.

## Permission modes

Safe, Auto, Full Access, and Emergency Lock are policy presets—not blanket grants. Full Access remains limited to selected workspaces and supported capabilities, never root or arbitrary Android app data.

## Dependency installation

1. Detect package, source, version and target environment.
2. Present plan and expected changes.
3. Obtain explicit approval.
4. Use `pkg` only for Native Termux and `apt` only inside selected Debian guest.
5. Verify installed version and executable path.
6. Audit the result.

Missing tools never trigger automatic installation.

## Lifecycle boundaries

Do not reboot, restart Termux, start/stop guests, restart services, or mutate display state without explicit owner approval. Ternux owns its managed service, guest, desktop, display and GPU lifecycle.

## Release gates

No remote beta until identity, pairing, authorization, revocation, replay protection, path confinement, process ownership, approval UX, audit redaction, quotas, and negative tests pass. Public release requires threat-model review and independent security review.
