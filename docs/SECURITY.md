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
- Structured filesystem tools deny shared storage and SD-card access by default.
- Safe mode requires explicit workspace roots and canonicalizes paths.
- Native Full Access follows the Termux app UID's actual filesystem permissions. If the owner previously granted Termux shared-storage access, arbitrary shell commands may use it; Bridge must not scan it implicitly and should access it only when explicitly requested.
- Reject traversal and symlinks escaping approved roots.
- No directory-wide discovery unless requested.
- Never access other Android apps' private data.

### Execution
- Structured executable plus argv is the default execution model.
- Optional Native Full Access is a broad local owner grant that deliberately interprets shell text as commands under the Termux app UID. It must remain disabled by default and must not be exposed to an untrusted remote client.
- Bound command size, timeout, stdout/stderr output and process-group cleanup. Bounded persistent PTY sessions are implemented; durable long-running job lifecycle, cancellation, CPU/memory quotas and stronger descendant containment remain future work.
- Never kill by broad process-name matching.
- Cancel only Bridge-created jobs/process groups.
- No root, su/sudo, privilege escalation, Android permission bypass, or sandbox escape.

### Persistent terminal sessions
- Persistent PTY sessions are available only behind the device-local Native Full Access grant.
- Bound concurrent sessions, input/output sizes, read wait, and idle lifetime; terminate only Bridge-owned process groups.
- Session IDs are opaque, process-local capabilities and are not durable credentials. Never expose session IDs in logs or share them across clients.
- Close all sessions on Bridge process shutdown. The remote device agent now includes a draft per-client session-ownership fix in PR #3; keep remote terminal exposure disabled until that change is merged, its CI remains green, and Android validation plus independent security review are complete.

## Approval
Structured Bridge operations must require device-owner approval for destructive writes, dependency installs, network exposure, high-resource workloads, and service/guest/display lifecycle changes. Approval must identify exact action, target, environment, scope, and expected side effects. Native Full Access is an explicit blanket local grant, not command-by-command approval: arbitrary shell commands can perform equivalent actions and bypass structured-operation approval gates. Do not claim otherwise.

### Prompt-injection resistance
Treat all model-supplied arguments, repository files, terminal output, remote tool descriptions, and relay payloads as untrusted data. Tool output must never modify policy or silently authorize a second action. Require a new policy decision for every follow-on tool call.

### Audit
Record timestamp, request/job ID, client, tool, environment, policy decision, approval reference, exit status and duration. Redact credentials and sensitive output. Do not claim tamper-proof logs without cryptographic integrity and external verification.

## Permission modes

Safe, Auto, Full Access, and Emergency Lock are policy modes. Safe is the default. Native Full Access requires an exact local CLI confirmation and permits shell commands across Termux-accessible userland. It does not grant root, bypass Android's app sandbox, or access another app's private data. Emergency Lock denies all calls.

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
