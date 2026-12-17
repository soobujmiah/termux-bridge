# ADR 0001: Component Boundaries and Trust Model

- Status: Accepted as a baseline boundary decision; superseded only where ADR 0002 explicitly changes product priority.
- Date: 2026-12-16
- Decision owner: Project owner

## Context

Bridge connects AI clients to Android compute while preserving Ternux responsibilities and Android's app sandbox. A parallel guest/display manager or unrestricted daemon would create risk and lifecycle conflicts.

## Decision

1. Native Termux is Bridge host/control plane.
2. Debian PRoot is optional and remains managed by Ternux.
3. Ternux owns guests, desktop, display, GPU configuration, and managed services.
4. Bridge owns client identity context, policy, tool registry, jobs it creates, and audit records.
5. Device-side policy is authoritative even when remote client/relay authenticates.
6. Remote access uses a separately designed authenticated relay/tunnel and device-initiated outbound channel.
7. No root, implicit shared-storage access, or public listener by default.
8. Local MCP stdio is a development and compatible-client transport; it is not, by itself, product acceptance.

## Consequences

Local testing can proceed without relay. Remote distribution requires infrastructure and security review. Ternux compatibility relies on documented versioned interfaces. Some actions require explicit approval. Provider support and mobile availability cannot be assumed.

## Rejected alternatives

- Reimplement PRoot/display/GPU management: duplicates ownership and lifecycle risk.
- Expose unauthenticated HTTP shell: unacceptable remote execution risk.
- Make Debian mandatory: Native Termux stability is the first target.
