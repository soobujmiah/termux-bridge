# Termux Bridge

**Product direction:** ChatGPT-first, universal architecture (Decision C).
**Status:** Documentation-first. No runtime implementation is claimed.

Termux Bridge is a personal AI compute gateway for Android. Its primary purpose is to let ChatGPT, through a supported integration surface, plan and request approved work on the owner's Android device: inspect environments, edit scoped project files, run commands, build and test software, use verified CPU/GPU workloads, and return logs and artifacts.

The phone is the execution computer. The AI client provides reasoning and orchestration. Bridge provides the secure, auditable boundary between them.

## Product priorities

1. **ChatGPT-first experience:** design tool names, workflows, onboarding, results, and acceptance around ChatGPT tool use.
2. **Universal core:** provider-neutral capability registry, policy engine, jobs, audit, and environment adapters; MCP is the primary interoperability protocol.
3. **Android-first execution:** Native Termux is the required host/control plane. Debian PRoot is optional and remains managed by Ternux.
4. **Safe by default:** no root, no implicit shared-storage/SD access, no public device listener, no silent installs or lifecycle changes.
5. **Evidence-based capabilities:** CPU, GPU, GUI, filesystem, and build support are advertised only when detected and verified.

## Architecture at a glance

ChatGPT / other compatible AI clients
→ provider integration adapter (MCP)
→ optional authenticated relay / secure tunnel
→ device-initiated outbound connection
→ Termux Bridge Core on Native Termux
→ policy + approval + job engine
→ Native Termux or Ternux-managed guest / workload adapter.

Ternux remains the owner of guest, desktop, display, GPU configuration, and managed service lifecycle. Bridge integrates with its documented interfaces; it does not replace Ternux.

## ChatGPT integration reality

ChatGPT custom MCP connections are currently documented as **web-only**, not mobile. OpenAI's current availability guidance lists custom MCP for Business and Enterprise/Edu workspaces on ChatGPT web; it explicitly says custom MCP servers cannot be connected on mobile. The Apps SDK/App Directory is a potential distribution path, but listing does not guarantee that every app capability works in every ChatGPT surface or mobile client.

The OpenAI API can connect models to remote MCP servers or private/local servers through Secure MCP Tunnel. That is a separate API-powered application/agent, not the user's ordinary ChatGPT Android conversation, and it has separate API usage/billing. This route may validate the end-to-end compute experience while direct ChatGPT mobile integration remains unavailable.

See [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md).

## Documentation

- [Product specification](docs/PRODUCT-SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Compute capabilities and evidence](docs/COMPUTE-CAPABILITIES.md)
- [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md)
- [Security model](docs/SECURITY.md)
- [MCP API](docs/MCP-API.md)
- [Ternux integration](docs/TERNux-INTEGRATION.md)
- [Installation](docs/INSTALLATION.md)
- [Testing and acceptance](docs/TESTING.md)
- [Plugin and distribution strategy](docs/PLUGIN-DISTRIBUTION.md)
- [Privacy baseline](docs/PRIVACY.md)
- [Roadmap](docs/ROADMAP.md)
- [ADR 0001: boundaries and trust](docs/adr/0001-boundaries-and-trust.md)
- [ADR 0002: ChatGPT-first universal architecture](docs/adr/0002-chatgpt-first-universal-architecture.md)
- [Contributing](CONTRIBUTING.md)

## Current state

This repository contains specifications and decisions only. There is no Bridge daemon, Companion installer, relay, public app, production MCP endpoint, or verified end-to-end ChatGPT-to-phone connection yet. Local MCP client tests, when implemented, will validate protocol compatibility—not by themselves prove the primary ChatGPT product experience.

## Development rule

Documentation and owner approval precede implementation. The first product gate is validating a feasible, supported ChatGPT integration path and clearly separating it from API-based alternatives. No device mutation, package installation, service restart, guest lifecycle action, or display lifecycle action is authorized by this documentation change.

## License

No license has been selected. Until a LICENSE file is added, do not assume redistribution or usage rights.
