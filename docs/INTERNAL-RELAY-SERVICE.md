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
| `POST /v1/admin/clients` | Admin bearer token | Set gateway-side client scopes |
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
5. Grant a client locally. Start with read-only scopes:

```sh
termux-bridge remote-client grant --client-id chatgpt-app --scope bridge.inspect --scope bridge.policy.preview
```

6. Start the foreground device agent:

```sh
termux-bridge serve-device --server-url https://relay.example.invalid --poll-interval 15
```

The agent requires a hardware-backed key with non-interactive signing. It opens outbound HTTPS only and stops with Ctrl+C. It does not install a background service, alter Android lifecycle state, or open a local listener.

Terminal scopes require both a device-local remote-client grant and the separate local Native Full Access grant. Do not grant terminal scopes until the gateway's ChatGPT identity authentication and security review are complete.

## Relay server setup

Install the optional server dependencies:

```sh
python -m pip install 'termux-bridge[relay-server]'
```

Configure these environment variables through the hosting platform's secret manager:

- `TERMUX_BRIDGE_RELAY_DB`: absolute path on persistent private storage.
- `TERMUX_BRIDGE_ADMIN_TOKEN`: random secret of at least 32 characters.
- `TERMUX_BRIDGE_GATEWAY_TOKEN`: separate random secret of at least 32 characters.
- `TERMUX_BRIDGE_TLS_CERT` and `TERMUX_BRIDGE_TLS_KEY`: TLS certificate and private key.
- Optional `TERMUX_BRIDGE_BIND` and `TERMUX_BRIDGE_PORT`; defaults are loopback and 8766.

Start with `termux-bridge serve-relay`. The server refuses to start without TLS material. Keep the admin API and gateway service token private. The gateway token must be held only by a trusted server-side ChatGPT MCP/OAuth gateway; never embed it in an app, browser, or device.

## Security and operational limits

- HTTPS certificate validation is mandatory on the device; redirects and plain HTTP relay URLs are rejected.
- Device proofs use P-256 signatures; server-side verification requires `cryptography`.
- Admin and gateway bearer tokens are separate. This API expects a trusted upstream gateway to authenticate the actual ChatGPT user and map that verified identity to a server-side `client_id`.
- **This project does not yet implement that upstream OAuth 2.1 / OpenAI MCP identity layer.** Do not expose the gateway enqueue API directly to ChatGPT clients or treat a caller-supplied `client_id` as authenticated.
- Device-local client grants are an independent second gate. Server-side scopes and local grants must both allow a tool.
- The relay stores request arguments and bounded result payloads in SQLite for up to one hour. Use encrypted persistent storage, restrict database access, and define the host's backup/retention policy.
- Queue capacity is bounded per device; gateway enqueue and device proofs have durable per-minute rate limits; request TTL is at most 120 seconds.
- A request is delivered once. If the device crashes or the response is lost, it is not automatically re-executed. The gateway must show the request as unresolved/expired and ask for a new request.
- A device-side replay claim is durable before execution. An interrupted request remains consumed.
- SQLite is a single-node store, not a multi-region/shared HA database. Do not run multiple relay workers against a local ephemeral filesystem.
- The relay is a trusted operator and can see request arguments and results. TLS does not provide end-to-end encryption from the relay operator.

## Not yet implemented

- ChatGPT-facing MCP Streamable HTTP server with OAuth 2.1 and OpenAI client identity verification.
- Public deployment, domain, managed secrets, encrypted backups, monitoring and incident response.
- Owner-friendly device pairing UI, QR/pairing-code workflow and key rotation.
- Multi-worker shared database and durable response outbox.
- Independent security review and real Android/Termux end-to-end validation.
