# Authentication primitives (local foundation)

**Status:** In-memory credential and replay-guard primitives implemented. Not production authentication.

## Included

- Opaque high-entropy bearer token generation.
- SHA-256 token digest storage; raw tokens are returned once at issuance and are not retained by the store.
- Constant-time digest comparison.
- Per-client scopes, expiry, revocation, and thread-safe credential operations.
- Single-use nonce tracking per client with TTL, a hard capacity limit, and thread-safe replay rejection.
- Fail-closed errors for invalid, expired, revoked, out-of-scope, replayed, or capacity-exceeded requests.

## Deliberate limitations

- State is memory-only and disappears on process exit.
- No pairing code, owner approval UX, secure persistent storage, key rotation workflow, remote middleware, TLS termination, request-signature format, or relay is implemented.
- Nonce guard is process-local; it does not coordinate across replicas or survive restarts.
- Bearer tokens must be sent in an Authorization header, never query parameters or URLs.
- A valid client credential authenticates identity only. It does not authorize a device operation or satisfy an owner approval requirement.

Do not expose this as a remote endpoint. Before remote use, implement a reviewed pairing flow, secure persistence, token rotation, per-request authentication middleware, canonical request signing or equivalent replay binding, distributed replay protection where needed, rate limits, and independent security tests.
