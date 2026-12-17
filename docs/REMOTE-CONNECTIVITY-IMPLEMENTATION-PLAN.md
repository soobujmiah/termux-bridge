# Remote Connectivity Implementation Plan

**Status:** Core remote-connectivity components are implemented on the Phase 2 feature branch: outbound HTTPS device polling agent, signed device proofs, durable SQLite relay queue, durable device replay ledger, local client grants, OAuth JWT resource verifier, and Streamable HTTP MCP gateway. No public service is deployed or production-ready; external IdP/CIMD/PKCE configuration, OpenAI mTLS verification, Android validation, owner pairing/approval UX, and independent security review remain open.

## Target topology

```text
ChatGPT app
   | OAuth 2.1 + OpenAI MCP client identity
   v
Public HTTPS MCP gateway (/mcp)
   | authenticated request queue / durable lease
   v
Relay service + durable database
   ^ outbound HTTPS long-poll + device proof
   |
Native Termux Bridge agent on Android
   | local Core policy check
   v
Owner-enabled Native Termux terminal / PTY sessions
```

## Components and responsibilities

### Public MCP gateway
- Streamable HTTP endpoint at a stable HTTPS URL.
- OAuth 2.1 user authentication and per-tool security schemes.
- Verify OpenAI-managed MCP client identity according to current platform guidance.
- Resolve the authenticated user's paired devices and scopes.
- Enqueue a request and wait for the correlated device response.
- Never execute a command itself and never treat ChatGPT tool arguments as trusted instructions.

### Relay service
- Durable device/client pairing and grant records.
- Device lease and long-poll request queue.
- Request signature and device proof verification.
- Per-user/client/device rate limits, pending caps, payload caps and timeouts.
- Durable request-id and nonce uniqueness.
- Redacted audit events and explicit revoke/unlink.
- No policy authority: the phone re-checks every operation.

### Native Termux device agent
- Runs only after explicit local setup.
- Generates a per-install identity and requests owner-approved pairing.
- Uses outbound HTTPS only; no listening socket.
- Verifies signed request envelope, target device, client, scope, expiry, nonce, and size.
- Re-evaluates local policy immediately before dispatch.
- Routes only to Bridge-owned Core tools and PTY sessions.
- Sends bounded response and redacted status.
- Stops accepting requests when locally revoked or Emergency Lock is enabled.

## Data model (initial proposal)

- `users`: authenticated gateway subject and status.
- `devices`: device ID, public key, key assurance level, owner, status, created/revoked timestamps.
- `pairing_requests`: one-time digest, client identity, requested scopes, expiry, local approval status.
- `client_device_grants`: client ID, device ID, scopes, grant/revoke timestamps.
- `device_leases`: device ID, lease ID, expiry, last heartbeat, agent version.
- `requests`: request ID, device ID, client ID, scope, payload digest, expiry, status, result digest.
- `replay_nonces`: unique device/client nonce and expiry; retained beyond maximum accepted request lifetime plus clock-skew allowance.
- `audit_events`: timestamp, request ID, client/device IDs, operation, policy decision, status, duration; no secrets or raw terminal output.

## Transport protocol outline

1. Device authenticates with its asymmetric identity and requests/renews a short lease.
2. Gateway validates the key proof and device status; lease is bound to the device ID and key thumbprint.
3. Gateway enqueues a signed, bounded request envelope with unique request ID, nonce, expiry, client ID, device ID, required scope and arguments.
4. Device long-polls with its lease, verifies the envelope and persists replay acceptance before dispatch.
5. Device Core performs local authorization and execution; tool output is bounded.
6. Device returns a signed correlated response. Gateway validates device identity and request correlation before returning the MCP result.
7. Revocation invalidates the lease and pending requests; reconnect requires fresh proof.

## Release sequence

1. **Local runtime hardening:** PTY/session quotas, per-client session ownership (follow-up PR #3), output backpressure, clean shutdown and Android PTY validation.
2. **Device identity helper:** Android Keystore-backed key generation/signing and an auditable Termux bridge interface.
3. **Pairing protocol:** owner-local approval UI/CLI, scoped grants, expiry, revoke and unlink.
4. **Relay service:** implemented durable database, outbound polling, signatures, replay defence, rate limits and unit tests; still requires deployment hardening, operational monitoring, multi-node HA/outbox design and fault testing.
5. **MCP gateway:** Streamable HTTP and JWT resource-server verification are implemented; external OAuth 2.1 authorization-server integration, per-tool security metadata review and OpenAI client mTLS identity verification remain open.
6. **Security verification:** complete adversarial tests and independent review; no remote Full Access before passing.
7. **ChatGPT acceptance:** eligible web test first; Android app surface tested independently. Directory submission follows only after stable public HTTPS deployment and policy review.

## Platform integration constraints

- OpenAI's current help documentation says custom MCP server connections are web-only; direct custom MCP connection from mobile is not supported. Apps SDK directory submission is a separate path and must be tested on the actual Android app and plan.
- OpenAI's plugin guidance expects a stable public HTTPS MCP Streamable HTTP endpoint for public submission; Secure MCP Tunnel is suitable for private testing but is not a replacement for a public endpoint during submission.
- OpenAI's gateway authentication guidance includes OAuth and OpenAI-managed client mTLS. IP allowlisting is an additional control, not a replacement for authentication.
- Protocol and SDK versions must be pinned and tested against the exact OpenAI Apps SDK compatibility target. Do not automatically move the local stdio adapter from its pinned MCP SDK to a newer major version.

Official references:
- Apps SDK overview and app submission: https://help.openai.com/en/articles/12515353-building-with-the-apps-sdk
- Custom MCP server availability and mobile limitation: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- Public MCP endpoint and Streamable HTTP submission guidance: https://developers.openai.com/plugins/build/mcp-server
- OpenAI MCP client authentication and mTLS: https://developers.openai.com/plugins/build/auth
- Termux:API Android Keystore implementation: https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/KeystoreAPI.java

## Hosting decision still required

Before deployment, the owner must choose the hosting account/provider, domain, monthly budget, data region, retention period, and who operates the gateway. No infrastructure has been created and no public endpoint is running.
