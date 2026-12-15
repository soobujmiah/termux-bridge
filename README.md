# Termux Bridge

**Status:** Documentation-first specification. Runtime implementation has not started.

Termux Bridge is a secure, user-controlled gateway that lets compatible AI clients request approved work from an Android device running Termux. It integrates with **Ternux** as the environment manager rather than replacing it.

## Deliverables

1. **Bridge Core / Companion:** runs on the device, exposes local MCP, evaluates permissions, manages jobs, and delegates work to Native Termux or documented Ternux interfaces.
2. **Client Plugin / Remote Connector:** optional provider-specific integration that authenticates a user and routes requests to a paired device through an authenticated outbound connection.

A public Plugin Directory listing is a goal, not an existing capability or guaranteed approval.

## Principles

- Local-first execution; the phone performs the work.
- Explicit consent, least privilege, auditable actions, safe defaults.
- Native Termux is the host/control plane; Debian PRoot is optional.
- Ternux remains owner of guest, desktop, display, and related lifecycle management.
- No root, privilege escalation, or public listener by default.
- No implicit scanning of shared storage, SD cards, or unrelated app-private data.
- Use documented, versioned interfaces; never guess commands.
- Cloud AI inference remains cloud-hosted unless the user separately runs a local model.

## Documentation

- Product specification: docs/PRODUCT-SPEC.md
- Architecture: docs/ARCHITECTURE.md
- Security model: docs/SECURITY.md
- MCP API: docs/MCP-API.md
- Ternux integration: docs/TERNux-INTEGRATION.md
- Installation: docs/INSTALLATION.md
- Testing: docs/TESTING.md
- Plugin distribution: docs/PLUGIN-DISTRIBUTION.md
- Privacy baseline: docs/PRIVACY.md
- Roadmap: docs/ROADMAP.md
- Architecture decision: docs/adr/0001-boundaries-and-trust.md
- Contributing: CONTRIBUTING.md

## Current state

This repository currently establishes the intended behavior and constraints. These documents are not evidence that a server, Android package, relay, Plugin listing, or production deployment exists.

## Development sequence

1. Owner reviews and approves the specification and threat model.
2. Implement read-only device and Ternux discovery.
3. Implement local MCP stdio and permission-gated tools.
4. Implement job lifecycle, audit events, and environment adapters.
5. Test on a real Termux/Ternux device.
6. Design optional remote pairing and relay.
7. Prepare a provider-specific Plugin package and complete its review process.

## License

No license has been selected. Until the owner adds a LICENSE file, do not assume redistribution or usage rights.
