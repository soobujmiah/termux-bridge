# Audit and bounded process output

**Status:** Redaction helpers and a bounded-output discovery runner are implemented. Durable audit storage and remote execution remain unimplemented.

## Bounded probe runner

The discovery runner uses `subprocess.Popen` with an argv sequence, `shell=False`, stdin disabled, and concurrently drained stdout/stderr pipes. Each stream retains at most the configured byte limit while continuing to drain excess output, preventing pipe back-pressure without buffering unbounded output in memory. Results indicate when either stream was truncated.

On POSIX systems, each probe starts in a new session. A timeout kills the complete process group rather than only the direct child. If the direct child exits while a descendant still holds an inherited stdout/stderr descriptor, the runner gives the readers a short EOF grace period and then kills the remaining process group before its bounded final join. This closes an important descendant/pipe-lifetime gap for ordinary child processes.

This remains a discovery-only runner, not a remote shell or general execution API. It does not guarantee cleanup of descendants that deliberately escape the process group (for example, by creating a new session), and it does not enforce CPU or memory quotas or expose cancellation for general workloads. Those controls must be designed and independently tested before arbitrary execution is introduced.

## Audit event and redaction helpers

`AuditEvent` provides a structured JSON-ready record with request/client identifiers, tool, environment, policy decision, approval reference, exit status, duration, timestamp, and metadata. `to_dict()` applies recursive key-based and pattern-based redaction for common credential forms.

Redaction is defense-in-depth, not a guarantee that arbitrary secrets can be detected. Future audit integration must use an allowlist of fields, avoid storing raw command output by default, and test provider-specific credential formats. The current module does not persist records or claim tamper resistance.

## Validation boundary

Unit tests cover output caps, simultaneous stdout/stderr draining, direct-child timeout, POSIX process-group cleanup for inherited pipes, argv-only invocation, and common secret redaction. GitHub Actions must still execute the full repository suite successfully across the configured Python versions; missing job logs are an infrastructure/runner diagnostic blocker, not evidence that tests passed. These tests do not establish Android device compatibility or remote execution readiness.
