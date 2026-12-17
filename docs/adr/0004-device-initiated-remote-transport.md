# ADR 0004: Device-initiated remote transport

- Status: Proposed; implementation blocked on transport/security acceptance tests.
- Date: 2026-12-17

## Context

The Native Termux Bridge must be reachable by a remote ChatGPT app without opening an inbound listener or exposing an Android port. The phone is frequently behind carrier NAT and may change networks. The hosted MCP endpoint must not be able to grant itself device capabilities, and a relay must not become an unauthenticated remote-shell proxy.

## Decision

Use a split control plane with device-initiated outbound HTTPS polling for the first production-capable relay. Do not start with an inbound Android listener or a public WebSocket server on the phone.

1. **ChatGPT-facing gateway:** a stable public HTTPS MCP Streamable HTTP endpoint at `/mcp`. Authenticate the ChatGPT user with OAuth 2.1 and validate OpenAI's supported MCP client identity mechanism (including OpenAI-managed mTLS where configured). Each MCP tool is annotated with its own security scheme and least-privilege scope.
2. **Device channel:** the phone runs a local Bridge agent that initiates outbound HTTPS long-poll requests to the relay. The phone never accepts inbound connections. Poll requests use short-lived leases and bounded wait durations; the device sends bounded responses over the same authenticated device channel.
3. **Device identity:** use a per-install P-256 ECDSA key pair through the official Termux:API `termux-keystore` interface. The private key remains in Android Keystore; the device signs request proofs with `SHA256withECDSA`. Read the detailed key metadata and require `inside_secure_hardware=true` for the production hardware-backed assurance tier. If the device reports false, allow only an explicitly labelled lower-assurance development mode or refuse production pairing. Never export or copy the private key into a Termux file. The key's actual hardware backing must be measured on the target phone, not assumed from the API name.
4. **Pairing:** pairing is initiated by the authenticated ChatGPT client but cannot complete remotely. The device receives a pending request, displays the exact client identity and requested scopes locally, and requires an explicit owner action before the gateway issues a scoped client-device grant.
5. **Request authorization:** the gateway authenticates the ChatGPT user and routes only to an already paired device. The device verifies the gateway signature, request ID, device ID, client ID, expiry, scope, and payload bounds, then re-evaluates its own current policy immediately before dispatch.
6. **Replay protection:** use durable uniqueness constraints for request IDs/nonces on both gateway and device sides. Fail closed when replay state is unavailable or storage is full. Never rely on a process-local in-memory replay cache for production.
7. **Revocation:** local device revoke is authoritative and immediately invalidates the client grant and device lease. Gateway revoke is also supported but cannot override local deny. A reconnect must perform a fresh authenticated registration.
8. **Storage:** persist pairing grants, revocation state, device public keys, and replay records in a transactional durable store. Keep payloads out of routine logs; store only redacted security metadata.
9. **Limits:** enforce per-user, per-client, and per-device rate limits; maximum pending requests; payload and output sizes; execution deadlines; and one active session owner per remote terminal session.
10. **Failure behavior:** relay outage, lost lease, expired request, failed signature, or database failure denies execution. Never retry a non-idempotent command automatically.

## Trust model

The relay is a trusted routing and authorization service in the first deployment and can observe tool arguments and returned data. TLS protects each network hop, not against the relay operator. End-to-end payload encryption is a later hardening option and must be designed without weakening gateway-side authorization, audit, or abuse controls.

The device is the final policy enforcement point. A valid ChatGPT OAuth token, OpenAI client certificate, relay signature, MCP tool description, or owner pairing grant is not by itself permission to execute an operation. Native Full Access remains a separate device-local broad trust grant.

## Explicitly rejected

- Public inbound ports, UPnP, direct port forwarding, or an unauthenticated tunnel to the phone.
- Long-lived bearer tokens as the sole device identity.
- Treating a relay-supplied `owner_approved=true` field as approval.
- In-memory credentials, leases, or replay state in a hosted multi-worker service.
- Exposing arbitrary shell to an unpaired client or to a client whose device-local grant is disabled.
- Claiming Android Keystore protection when a software key file is used.

## Required implementation gates

- Threat model and protocol review.
- Termux:API keystore generation/signing/proof-of-possession test on the supported Android version; record `inside_secure_hardware` and fail the production hardware-backed gate if false.
- Concurrent pairing redemption, expiry, wrong-client, wrong-device, scope escalation, revoke, and replay tests.
- Gateway signature validation and durable device-side nonce/request replay tests.
- Queue saturation, database failure, lease expiry, clock skew, reconnect, duplicate delivery, and cancellation tests.
- MCP OAuth and OpenAI client identity validation at the public gateway.
- ChatGPT web and Android app acceptance tests. A directory listing alone is not proof of Android Go app invocation support.
- Independent security review before remote Full Access is enabled.

## Device identity implementation notes

The Termux:API Keystore implementation uses Android's `AndroidKeyStore` provider, supports EC keys, and exposes an `inside_secure_hardware` property in detailed key listing. It does not expose Ed25519 in the current API; therefore the device signature algorithm is P-256 ECDSA with SHA-256. The Bridge must pin and test the exact Termux:API CLI syntax and signature encoding before relying on it. Reference implementation: https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/KeystoreAPI.java.

## Consequences

The first remote MVP uses HTTPS long polling rather than WebSockets. It is less efficient but easier to bound, inspect, test through carrier NAT, and implement without an Android inbound service. A WebSocket channel may be considered later if measurements show long polling is inadequate.
