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

A focused local harness reconstructed the current relay codec, broker, and their two test modules from the branch source: 21 tests passed and compileall passed. This is not a full repository checkout or the repository's complete test suite, so it is limited validation evidence only. GitHub Actions runs 112 and 113 reported all Python matrix jobs as failed with null step summaries; downloadable logs returned 404. No new run was reported for the latest head during this check. The CI root cause therefore remains unknown and may be runner/service configuration rather than a test assertion. Do not treat the focused harness as full CI evidence.
