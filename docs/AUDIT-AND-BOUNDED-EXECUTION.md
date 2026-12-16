# Audit and bounded process output

**Status:** Redaction helpers and a bounded-output probe runner are implemented. Durable audit storage and remote execution remain unimplemented.

## Bounded probe runner

The discovery runner uses `subprocess.Popen` with an argv sequence, `shell=False`, stdin disabled, and concurrently drained stdout/stderr pipes. Each stream retains at most the configured byte limit while continuing to drain excess output, preventing pipe back-pressure without buffering unbounded output in memory. Results indicate when either stream was truncated.

The timeout applies to the direct child process. On timeout the direct child is killed and waited for. This is still a discovery-only runner, not a remote shell or general execution API. Before general workloads are introduced, process-group ownership, descendant cleanup, CPU/memory quotas, and cancellation semantics must be designed and tested.

## Audit event and redaction helpers

`AuditEvent` provides a structured JSON-ready record with request/client identifiers, tool, environment, policy decision, approval reference, exit status, duration, timestamp, and metadata. `to_dict()` applies recursive key-based and pattern-based redaction for common credential forms.

Redaction is defense-in-depth, not a guarantee that arbitrary secrets can be detected. Future audit integration must use an allowlist of fields, avoid storing raw command output by default, and test provider-specific credential formats. The current module does not persist records or claim tamper resistance.

## Validation boundary

Unit tests cover output caps, simultaneous stdout/stderr draining, timeout handling, argv-only invocation, and common secret redaction. These tests do not establish Android device compatibility or remote execution readiness.
