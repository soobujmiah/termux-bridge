# ADR 0001: Component Boundaries and Trust Model

- Status: Proposed
- Date: 2026-12-16
- Decision owner: Project owner

## Context

Bridge connects AI clients to Android compute while preserving Ternux responsibilities and Android's app sandbox. An unrestricted daemon or second environment manager would create risk and lifecycle conflicts.

## Decision

1. Native Termux is Bridge host/control plane.
2. Debian PRoot is optional and remains managed by Ternux.
3. Ternux owns guests, desktop, display, GPU configuration, and managed services.
4. Bridge owns client authentication, policy, tool registry, jobs it creates, and audit records.
5. Local MCP stdio is first transport.
6. Remote MCP requires a separately designed authenticated relay and outbound device channel.
7. Device-side policy is authoritative even when remote client/relay authenticates.
8. No root, implicit shared-storage access, or public listener by default.

## Consequences

Local testing can proceed without relay. Public remote distribution requires infrastructure and security review. Ternux compatibility relies on documented versioned interfaces. Some actions require explicit approval. Plugin Directory publication and mobile support are provider-controlled and cannot be promised.

## Rejected alternatives

- Reimplement PRoot/display/GPU management: duplicates ownership and lifecycle risk.
- Expose unauthenticated HTTP shell: unacceptable remote execution risk.
- Make Debian mandatory: Native Termux stability is the first target.
