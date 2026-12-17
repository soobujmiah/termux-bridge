# Internal HTTPS Relay Service

**Status:** Implemented as an internal device relay API and durable SQLite queue. It is not yet a ChatGPT-facing MCP server and does not implement ChatGPT OAuth.

## Components

- `relay_asgi.py`: minimal ASGI HTTP API; no framework dependency.
- `relay_store.py`: durable device registry, client scopes, request queue, replay nonces, bounded results, and revocation.
- `crypto.py`: P-256 / ES256 proof verification using the optional `cryptography` package.
- `device_agent.py`: outbound-only HTTPS polling client on the Android device.
- `grants.py`: device-local owner-issued client scopes.
- `replay_ledger.py`: device-side durable at-most-once request claims.

## API routes

| Route | Authentication | Purpose |
|---|---|---|
| `POST /v1/admin/devices` | Admin bearer token | Register device public JWK |
| `POST /v1/admin/clients` | Admin bearer token | Set client scopes and bind them to one device |
| `POST /v1/admin/devices/{id}/revoke` | Admin bearer token | Revoke device and pending work |
| `POST /v1/admin/clients/{id}/revoke` | Admin bearer token | Revoke client and pending work |
| `POST /v1/gateway/requests` | Gateway service bearer token | Enqueue a scoped tool request |
| `GET /v1/gateway/requests/{id}` | Gateway service bearer token | Retrieve request status/result |
| `POST /v1/devices/{id}/poll` | Device P-256 signature | Device-initiated poll |
| `POST /v1/devices/{id}/responses` | Device P-256 signature | Signed result delivery |
| `GET /health` | HTTPS | Minimal health status |

The device signs the canonical JSON body (excluding the signature field), prefixed with `TERMUX-BRIDGE-POLL/1\n` or `TERMUX-BRIDGE-RESPONSE/1\n`. The server verifies the signature against the registered P-256 public JWK and enforces a short timestamp window and unique nonce.

## Device-side local setup

1. Install matching Termux and Termux:API packages from the same trusted distribution source.
2. Inspect device identity with `termux-bridge device-identity status`. The output includes a SHA-256 device ID derived from the public JWK.
3. Create the key only after the owner chooses to do so: `termux-bridge device-identity init`.
4. Register the public JWK and device ID with the relay administrator through the authenticated admin API.
5. Connect ChatGPT to the MCP gateway and call `bridge_identity` to obtain the authenticated OIDC subject. That exact string is the Bridge `client_id` on both server and device.
6. Grant the client to this exact device through the admin API using `client_id`, `device_id`, and read-only scopes. One client ID is bound to one device at a time; a new device binding revokes its old device binding.
7. Grant the same scopes locally. Start with read-only scopes:

```sh
termux-bridge remote-client grant --client-id '<OIDC-sub-from-bridge_identity>' --scope bridge.inspect --scope bridge.policy.preview
```

8. Configure the MCP gateway environment variables: `TERMUX_BRIDGE_MCP_RESOURCE_URL`, `TERMUX_BRIDGE_OAUTH_ISSUER`, `TERMUX_BRIDGE_OAUTH_AUDIENCE`, `TERMUX_BRIDGE_OAUTH_JWKS_URI`, `TERMUX_BRIDGE_RELAY_DB`, `TERMUX_BRIDGE_TLS_CERT`, and `TERMUX_BRIDGE_TLS_KEY`. The audience must match the value your IdP places in the access token; the issuer must match its `iss` claim exactly.
9. Start `termux-bridge serve-mcp-gateway`; the Streamable HTTP MCP endpoint is `https://<host>/mcp`. Start `termux-bridge serve-relay` for device polling and admin provisioning. These two server processes share the same persistent relay database.
10. Start the foreground device agent:

```sh
termux-bridge serve-device --server-url https://relay.example.invalid --poll-interval 15
```

The agent requires a hardware-backed key with non-interactive signing. It opens outbound HTTPS only and stops with Ctrl+C. It does not install a background service, alter Android lifecycle state, or open a local listener.

Terminal scopes require both a device-local remote-client grant and the separate local Native Full Access grant. Do not grant terminal scopes until the gateway's ChatGPT identity authentication and security review are complete.

## ChatGPT-facing MCP gateway

The repository now includes an OAuth-protected Streamable HTTP MCP gateway. It is a resource server: it validates access tokens issued by an external OAuth 2.1 identity provider and does not host a login page or issue tokens.

The external provider must support authorization-code + PKCE (S256), ChatGPT's current client identification method (CIMD or supported DCR), and issue an access token with scope `bridge.remote`. Configure the exact issuer and audience values that appear in the provider's tokens; the gateway validates issuer, audience, expiry, signature, and scope using the provider's JWKS. The authenticated OIDC `sub` becomes the Bridge client ID. The MCP `bridge_identity` tool reveals that ID for owner provisioning.

Configure the MCP resource URL, OAuth issuer, audience, JWKS URL, the shared relay database path, and TLS key/certificate. Start `termux-bridge serve-mcp-gateway`. The MCP endpoint is `/mcp`; it exposes device listing, read-only inspection/policy preview, bounded terminal execution, and persistent terminal session tools. Every tool is additionally gated by server-side client/device scopes and device-local grants. The remote terminal tools are still unavailable unless the separate Native Full Access grant is active on the phone.

This project supplies the OAuth resource-server verifier, not the external authorization server. It does not verify OpenAI-managed client mTLS certificates yet. Configure an established identity provider that supports ChatGPT's required OAuth/CIMD flow and verify the complete handshake before production use.

## Relay server setup

Install the optional server dependencies:

```sh
python -m pip install 'termux-bridge[mcp,oauth,relay-server]'
```

Configure these environment variables through the hosting platform's secret manager:

- `TERMUX_BRIDGE_RELAY_DB`: absolute path on persistent private storage.
- `TERMUX_BRIDGE_ADMIN_TOKEN`: random secret of at least 32 characters.
- `TERMUX_BRIDGE_GATEWAY_TOKEN`: separate random secret of at least 32 characters.
- `TERMUX_BRIDGE_TLS_CERT` and `TERMUX_BRIDGE_TLS_KEY`: TLS certificate and private key.
- For the MCP gateway: `TERMUX_BRIDGE_MCP_RESOURCE_URL`, `TERMUX_BRIDGE_OAUTH_ISSUER`, `TERMUX_BRIDGE_OAUTH_AUDIENCE`, and `TERMUX_BRIDGE_OAUTH_JWKS_URI`.
- `TERMUX_BRIDGE_MCP_PORT`: optional MCP gateway port (default 8787).
- Optional `TERMUX_BRIDGE_BIND` and `TERMUX_BRIDGE_PORT`; defaults are loopback and 8766.

Start the internal device/admin API with `termux-bridge serve-relay` and the ChatGPT MCP endpoint with `termux-bridge serve-mcp-gateway`. Both require TLS material and share the same persistent database file. Keep admin and gateway service tokens private. The MCP endpoint uses OAuth access tokens, not the static internal gateway token.

## Security and operational limits

- HTTPS certificate validation is mandatory on the device; redirects and plain HTTP relay URLs are rejected.
- Device proofs use P-256 signatures; server-side verification requires `cryptography`.
- Admin and gateway bearer tokens are separate. This API expects a trusted upstream gateway to authenticate the actual ChatGPT user and map that verified identity to a server-side `client_id`.
- The MCP gateway now verifies OAuth 2.1 resource-server tokens from an external provider, but it does not implement the authorization server, login/consent UI, CIMD registration, or OpenAI-managed client mTLS verification. The identity provider must be configured and tested before production.
- Device-local client grants are an independent second gate. Server-side scopes and local grants must both allow a tool.
- The relay stores request arguments and bounded result payloads in SQLite for up to one hour. Use encrypted persistent storage, restrict database access, and define the host's backup/retention policy.
- Queue capacity is bounded per device; gateway enqueue and device proofs have durable per-minute rate limits; request TTL is at most 120 seconds.
- A request is delivered once. If the device crashes or the response is lost, it is not automatically re-executed. The gateway must show the request as unresolved/expired and ask for a new request.
- A device-side replay claim is durable before execution. An interrupted request remains consumed.
- SQLite is a single-node store, not a multi-region/shared HA database. Do not run multiple relay workers against a local ephemeral filesystem.
- The relay is a trusted operator and can see request arguments and results. TLS does not provide end-to-end encryption from the relay operator.

## Not yet implemented

- External OAuth provider registration/configuration, authorization-code PKCE + CIMD/DCR acceptance testing, and OpenAI-managed client mTLS verification.
- Public deployment, domain, managed secrets, encrypted backups, monitoring and incident response.
- Owner-friendly device pairing UI, QR/pairing-code workflow and key rotation.
- Multi-worker shared database and durable response outbox.
- Independent security review and real Android/Termux end-to-end validation.
