# Authentication primitives (local foundation)

**Status:** In-memory credential and replay-guard primitives implemented. Not production authentication.

## Included

- Opaque high-entropy bearer token generation.
- SHA-256 token digest storage; raw tokens are returned once at issuance and are not retained by the store.
- Constant-time digest comparison.
- Per-client scopes, expiry, revocation, and thread-safe credential operations.
- Single-use nonce tracking per client with TTL, a hard capacity limit, and thread-safe replay rejection.
- HMAC-SHA256 request signing over client ID, HTTP method, path, timestamp, nonce, and SHA-256 body digest.
- Request verification enforces credential scope, bounded clock skew, body-size limit, signature comparison, and nonce replay rejection.
- HMAC-SHA256 request proof bound to client ID, HTTP method, exact path, timestamp, nonce, and request-body digest.
- Request verification enforces client scope, bounded clock skew, body-size limits, signature comparison, and nonce replay rejection.
- Invalid pairing redemption parameters are checked before the one-time code is consumed.
- Fail-closed errors for invalid, expired, revoked, out-of-scope, replayed, or capacity-exceeded requests.

## Owner-issued pairing-code primitive

The local foundation now includes an in-memory `PairingCodeStore`:

- A trusted local owner action calls `issue()`; it returns a high-entropy code with a 30–300 second lifetime.
- The code is stored only as a SHA-256 digest, is bound to an explicit scope set, and can be consumed once for a client ID.
- Expired codes are purged; pending entries have a hard capacity limit.
- Pairing code issuance must never be exposed as a remote MCP tool or unauthenticated HTTP route.

This is a protocol primitive, not a completed pairing UX. It does not prove the identity of the remote client, provide device attestation, or replace HTTPS, rate limiting, secure credential storage, or an owner-visible confirmation screen.

## Deliberate limitations

The HMAC helper is a compatibility primitive, not a complete transport security system. It uses the same shared secret as the bearer credential, so the production design should migrate to device/client asymmetric proof-of-possession keys. TLS remains mandatory. The current replay store is in-memory and process-local; request authentication is not wired into an HTTP or MCP transport.

- State is memory-only and disappears on process exit.
- No pairing code, owner approval UX, secure persistent storage, key rotation workflow, remote middleware, TLS termination, request-signature format, or relay is implemented.
- Nonce guard is process-local; it does not coordinate across replicas or survive restarts.
- Bearer tokens must be sent in an Authorization header, never query parameters or URLs.
- HMAC request binding prevents undetected payload alteration and replay, but it does not make a stolen bearer token safe: the token is the HMAC key and must be protected like a password. This is not asymmetric device identity or proof against a compromised client.
- A valid client credential authenticates identity only. It does not authorize a device operation or satisfy an owner approval requirement.

Do not expose this as a remote endpoint. Before remote use, implement a reviewed pairing flow, secure persistence, token rotation, per-request authentication middleware, canonical request signing or equivalent replay binding, distributed replay protection where needed, rate limits, and independent security tests.
