# Relay broker implementation status

**Status:** In-memory broker prototype implemented. It is not a network service and is not safe to expose publicly.

The `termux_bridge.relay_broker` module provides:
- Device registration gated by a verified identity assertion and a trusted owner-approval decision.
- Short-lived leases with heartbeat renewal and expiry cleanup.
- Explicit owner-approved client-to-device scope grants and client revocation.
- Per-device bounded queues, request expiry checks, request-ID de-duplication across the bounded replay window, full envelope revalidation, response-size limits, and device/client isolation.
- Device-side dequeue and correlated response completion.
- Explicit disconnect handling that fails pending requests rather than retrying them.

All broker state is process-local and disappears on restart. Request-ID replay history is bounded to 10,000 live entries and fails closed when full; it is not a durable or cross-process replay defense. The broker does not authenticate TLS/MCP peers, verify cryptographic device proofs itself, persist replay state, encrypt payloads end-to-end, or provide a network transport. The integration layer must supply authenticated identity context; never derive `DeviceIdentity(proof_verified=True)` from an untrusted request field. Owner approval must come from a trusted local UI/action, not a public API parameter.

Before hosting: replace the in-memory state with a reviewed shared store, implement cryptographic device proof-of-possession, integrate request HMAC/signature verification and replay protection, add rate limits and per-client quotas, select and test the transport, and complete security review and real-device end-to-end tests.


## Validation note

The broker tests are committed but have not yet been run against the exact repository checkout in this environment. The repository's recent GitHub Actions jobs report failure with no step summaries or downloadable logs, so the CI root cause cannot currently be distinguished from runner/service configuration. Do not treat a commit or a test file as passing evidence.
