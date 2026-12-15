# Security Model and Threat Assessment

**Status:** Mandatory requirements; implementation must be tested.

## Objectives and threats

Protect the device, private data, credentials, and user environments from prompt injection, compromised clients or relay, malformed arguments, path traversal, command injection, unauthorized pairing, cross-environment execution, process interference, resource exhaustion, secret leakage, unsafe package installs, and replay attacks.

## Mandatory controls

### Least privilege
No root, su/sudo escalation, Android permission bypass, or unrestricted filesystem mode.

### Filesystem
- Deny shared storage and SD-card access by default.
- Require explicitly approved roots.
- Resolve canonical paths and reject traversal.
- Reject symlinks escaping approved roots.
- Avoid directory-wide discovery unless explicitly requested.
- Never access other Android apps' private data.

### Process execution
- Use executable plus argument array.
- Never concatenate untrusted input into shell scripts.
- Set explicit working directory, environment allowlist, timeout, output cap, and process ownership.
- Never kill by broad process-name matching.
- Cancel only Bridge-created jobs/process groups.

### Network
- Local stdio is default; no public listener by default.
- Remote channel must be outbound, encrypted, authenticated, and revocable.
- Bind credentials to device and client identities; support rotation and revocation.
- Add expiry, nonce, and replay protection.
- Never put secrets in URLs, logs, or command-line arguments.

### Approvals
Require approval for destructive operations, package installs, writes outside preapproved workspaces, service lifecycle changes, network exposure, and high-resource jobs. Approval identifies action, target, environment, and scope.

### Audit
Record timestamp, request/job ID, client, tool, environment, decision, approval reference, exit status, and duration. Redact secrets and sensitive output. Do not claim tamper-proof logs unless cryptographically protected.

## Emergency Lock

Reject new mutations and remote execution; suspend remote sessions; accept no new jobs; permit minimal local status/recovery; never kill unrelated Ternux or user processes.

## Dependency installation

1. Detect dependency and target environment.
2. Present package, source, manager, and expected changes.
3. Obtain approval.
4. Use pkg only for Native Termux and apt only inside the selected Debian guest.
5. Verify version and executable path.
6. Record result and source.

A missing tool never triggers automatic installation.

## Release gates

No remote beta until authentication, pairing, authorization, revocation, replay protection, path confinement, process ownership, audit redaction, and negative tests pass. Public release requires threat-model review and independent security review.
