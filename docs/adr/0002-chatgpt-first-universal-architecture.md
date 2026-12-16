# ADR 0002: ChatGPT-First Product, Universal Execution Architecture

- Status: Accepted by project owner
- Date: 2026-12-16
- Decision: Option C — ChatGPT-first, Universal Architecture

## Context

The project owner clarified that the central goal is to make their Android phone the compute environment that ChatGPT can use for practical work. The product is not primarily a generic MCP server or a plugin-directory project. The AI should reason and orchestrate; the phone should execute approved commands, code changes, builds, tests, GPU workloads, and artifact production.

A provider-specific design would make future clients expensive to support. Conversely, a generic gateway without a ChatGPT-first product target could drift away from the owner's actual use case.

## Decision

1. ChatGPT is the primary product experience and acceptance target.
2. Bridge Core is provider-neutral; MCP is the primary interoperability boundary.
3. Provider-specific ChatGPT/API/other-client adapters handle protocol, identity, and result presentation only.
4. Device-side Bridge policy is authoritative for every operation.
5. Native Termux is the required host/control plane; Debian PRoot is optional and Ternux-managed.
6. Local MCP stdio is for Core/protocol development and compatible local clients, not the sole product objective.
7. Remote connectivity uses a device-initiated authenticated channel, with optional relay/tunnel and no public Android listener by default.
8. API-powered OpenAI agent validation is a separate product path and must never be represented as direct ChatGPT Android integration.
9. Direct ChatGPT mobile custom-MCP support is currently unavailable per official documentation checked on 2026-12-16. Product documentation and tests must reflect this limitation.
10. Plugin/App Directory distribution is optional and provider-controlled; it is not the purpose of Bridge and does not guarantee mobile capability.

## Consequences

- Product specification, architecture, roadmap, and testing prioritize a supported ChatGPT surface.
- The first feasibility gate is verifying an eligible ChatGPT integration path before implementation.
- Core remains reusable by other compatible clients.
- Local MCP interoperability is necessary but insufficient for primary product acceptance.
- An API-agent demonstration can prove device execution, but requires separate credentials/billing and owner approval.
- No promise is made that the current ChatGPT Android/Go app can directly use Bridge.

## Alternatives considered

- ChatGPT-only implementation: rejected because it couples execution policy to one provider and blocks universal clients.
- Generic MCP gateway with no primary product: rejected because it fails to prioritize the owner's ChatGPT compute goal.
- Plugin-directory-first: rejected because listing is a distribution mechanism, not the compute product itself.
