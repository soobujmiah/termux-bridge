# Remote relay protocol design

**Status:** Bounded request-envelope codec, SQLite-backed relay service, signed device polling client, device-side durable replay ledger, and OAuth-protected MCP gateway are implemented on the Phase 2 feature branch. No public service is deployed; real Android, production identity-provider, mTLS, and end-to-end ChatGPT validation remain pending.

## Objective

Allow ChatGPT to reach a phone-resident Bridge without opening an inbound port on Android. The phone initiates the network connection; the hosted MCP endpoint brokers narrowly scoped requests to that already-connected device.

## Trust boundaries

1. **ChatGPT / MCP client:** untrusted caller from the phone's perspective. Tool arguments are data, never shell instructions.
2. **Hosted MCP gateway:** public HTTPS surface. It authenticates the ChatGPT app/client and enforces account, device, rate, and request limits.
3. **Relay broker:** routes bounded request envelopes to an authenticated online device. The broker is trusted infrastructure in this MVP and can observe metadata and request payloads.
4. **Native Termux Bridge:** final policy enforcement point. It validates the device-bound request, re-checks policy at execution time, and refuses unapproved operations.
5. **Owner:** only authority that can approve pairing, expand scopes, or approve mutations.

## Connection model

- Android Bridge makes an outbound TLS connection to the relay; no inbound listener, port forwarding, UPnP, or public tunnel on the phone.
- Device registration is bound to a locally generated device identity and an owner-approved pairing transaction.
- The relay issues a short-lived connection lease. Heartbeats renew presence; missed heartbeats expire the lease.
- MCP requests use correlation IDs and bounded JSON envelopes. The broker rejects unknown devices, oversized payloads, stale leases, duplicate request IDs, and unsupported protocol versions.
- Device responses are correlated to the original request. Disconnects fail pending requests explicitly; they are never silently replayed.

## Request envelope (implemented local codec)

```json
{
  "protocol": "termux-bridge-relay/1",
  "request_id": "random-unique-id",
  "device_id": "paired-device-id",
  "issued_at": 0,
  "expires_at": 0,
  "client_id": "approved-client-id",
  "scope": "bridge.inspect",
  "tool": "bridge.inspect",
  "arguments": {}
}
```

The local `termux_bridge.relay` module creates and validates this bounded envelope, enforcing a 1 MiB default frame limit, 120-second maximum lifetime, exact field set, expected device ID, allowlisted tool/scope pairs, JSON depth/size limits, and expiry/skew checks. The Phase 2 device agent claims each request in the durable SQLite replay ledger before dispatch. The relay service authenticates device poll/response proofs with the registered P-256 public key, enforces timestamp and nonce uniqueness, and routes requests through a durable bounded queue. The gateway is trusted for routing over HTTPS; the device still checks the local client grant and Core policy before execution.

## Pairing and identity

- Pairing code issuance is a local owner action only. It must never be a remotely callable tool or public unauthenticated endpoint.
- Pairing codes are high entropy, single-use, short-lived, and scope-bound. The current code store is in-memory and is only a primitive.
- Production pairing must show the requested client identity and scopes on the phone and require explicit owner confirmation before credential issuance.
- Bind the phone's device identity to a public-key credential; use proof-of-possession for connection and request authentication. Do not rely on a long-lived bearer token alone.
- Provide local revocation and remote revocation; revoke all outstanding leases on device unlink.
- Pairing and credential state must use Android-backed secure storage or another reviewed protected store. Plaintext token files are not acceptable.

## Authorization and execution

- Authentication establishes identity; it never grants operation permission.
- Every tool request is checked against the client's granted scope and the phone's current policy.
- Mutations, package installation, network exposure, service restart, and reboot require a separate owner approval bound to the exact operation and arguments.
- The device revalidates the approval immediately before the operation. Approval cannot be replayed for a different path, command, environment, or target.
- Remote Native Termux shell and PTY tools now exist behind server-side client/device scopes and a separate device-local Full Access grant. Do not expose these tools to production clients until client identity (including OpenAI mTLS), approval semantics, session ownership isolation, and independent security review are complete.
- File access remains confined to explicitly approved workspace roots; shared storage and SD-card paths remain denied by default.

## Reliability and abuse controls

- Enforce per-client and per-device request rate limits, connection limits, message-size limits, execution deadlines, and pending-request caps.
- Use bounded queues and backpressure; never buffer unbounded output in memory.
- Do not retry non-idempotent operations automatically. Read-only requests may be retried only with explicit idempotency semantics.
- Record redacted security events. Never log pairing codes, tokens, private keys, or raw command output by default.
- Support disconnect, local emergency lock, client revocation, and device unlink.
- A relay outage must fail closed. No fallback to an unauthenticated direct phone listener.

## Required security tests before exposure

- Pairing expiry, replay, scope escalation, wrong-client, concurrent redemption, and revocation.
- Device identity proof, request signature verification, nonce replay, clock skew, and request expiry.
- Cross-device routing isolation and client-to-device authorization.
- Approval binding to exact operation arguments and one-time approval consumption.
- Oversized frames, queue exhaustion, disconnects, stale leases, and reconnect storms.
- Redaction checks and secret-leak tests for logs and error messages.
- End-to-end test with the real ChatGPT app surface and the owner's Android device.

## Explicit non-goals

No public inbound Android listener, no arbitrary remote shell, no SD/shared-storage scanning, no autonomous approval, no privilege escalation, and no lifecycle actions without owner approval.

## Open decisions

- Hosting provider, domain, deployment owner, data residency, retention, and operating cost.
- Supported relay transport and exact framing.
- Device key generation and protected storage implementation on supported Android/Termux versions.
- Whether end-to-end payload encryption beyond TLS is required for the selected hosting trust model.
- OpenAI app submission requirements and the exact currently supported MCP protocol version.


## Broker prototype

The `termux_bridge.relay_broker` module adds an in-memory broker primitive: verified-device identity context, owner-approved registration and client scope grants, expiring leases and heartbeat renewal, bounded per-device pending capacity, client/device isolation, request correlation, response ownership checks, revocation, and disconnect/expiry cleanup. It includes no network listener and does not perform cryptographic proof verification itself. The gateway must construct trusted identity context only after verifying device proof-of-possession; the owner-approval flag must be sourced from a trusted local confirmation flow. See [Relay broker implementation status](RELAY-BROKER.md). All state is process-local; multi-worker deployment, persistence, transport authentication, and durable replay protection remain unimplemented.
