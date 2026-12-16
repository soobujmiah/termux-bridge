# Termux Bridge

**Product direction:** ChatGPT-first, universal architecture (Decision C).
**Release direction:** Build → verify → submit to Plugins Directory → install and test.
**Status:** Phase 1 Core now includes an opt-in Native Termux full-terminal foundation, local MCP stdio adapter, in-memory authentication primitives, and bounded relay prototypes. Full CI passes on Python 3.11–3.13, including an end-to-end MCP SDK test for the locally enabled terminal; MCP Inspector and real-device validation remain pending.

Termux Bridge is a personal AI compute gateway for Android. Its primary purpose is to let ChatGPT, through a supported integration surface, plan and request approved work on the owner's Android device: inspect environments, use the owner's locally enabled Native Termux terminal, work across Termux-accessible userland files, build and test software, use verified CPU/GPU workloads, and return logs and artifacts.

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

## ChatGPT integration and release plan

Private custom MCP connections are currently documented as web-only for eligible Business and Enterprise/Edu workspaces; they cannot be connected directly on mobile. Separately, OpenAI's Plugins Directory is visible across ChatGPT plans, but whether a specific app can be installed or invoked depends on plan, workspace, role, region, and surface.

Therefore our intended path is to complete development and security checks, submit the ChatGPT app/plugin for review, and after approval install it from the Plugins Directory and test it on the owner's account. We will test ChatGPT web and Android Go independently. Mobile compatibility is not guaranteed until the published app actually works there.

See [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md) and [Plugin release plan](docs/PLUGIN-DISTRIBUTION.md).

## Documentation

- [Product specification](docs/PRODUCT-SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Compute capabilities and evidence](docs/COMPUTE-CAPABILITIES.md)
- [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md)
- [Security model](docs/SECURITY.md)
- [Security vulnerability reporting](SECURITY.md)
- [Authentication primitives](docs/AUTHENTICATION-PRIMITIVES.md)
- [Remote relay protocol and envelope codec](docs/REMOTE-RELAY-PROTOCOL.md)
- [Relay broker prototype and limitations](docs/RELAY-BROKER.md)
- [Native Termux full terminal access](docs/NATIVE-FULL-TERMINAL.md)
- [Safe execution policy engine](docs/POLICY-ENGINE.md)
- [Audit and bounded execution](docs/AUDIT-AND-BOUNDED-EXECUTION.md)
- [Provider-neutral Core API](docs/CORE-API.md)
- [Local MCP stdio adapter](docs/MCP-STDIO-ADAPTER.md)
- [MCP API](docs/MCP-API.md)
- [Ternux integration](docs/TERNux-INTEGRATION.md)
- [Installation](docs/INSTALLATION.md)
- [Testing and acceptance](docs/TESTING.md)
- [Plugin distribution and release](docs/PLUGIN-DISTRIBUTION.md)
- [Privacy baseline](docs/PRIVACY.md)
- [Roadmap](docs/ROADMAP.md)
- [ADR 0001: boundaries and trust](docs/adr/0001-boundaries-and-trust.md)
- [ADR 0002: ChatGPT-first universal architecture](docs/adr/0002-chatgpt-first-universal-architecture.md)
- [ADR 0003: plugin release and owner testing](docs/adr/0003-plugin-release-and-owner-testing.md)
- [Contributing](CONTRIBUTING.md)

## Current state

The feature branch now also includes an owner-enabled Native Termux terminal foundation: fail-closed local permission configuration, broad Termux-userland filesystem policy, bounded non-interactive shell execution, Core API integration, and conditional MCP tool registration. The local owner must explicitly enable Full Access on-device; it is not enabled by default. The terminal is not yet connected to a hosted ChatGPT endpoint, and real Android/Termux validation remains pending. GitHub Actions PR run 220 passed 102 discovered tests on Python 3.11, 3.12, and 3.13 (two optional-SDK integration tests skipped in each base matrix job; 100 passed per interpreter). The dedicated MCP SDK job passed both stdio integration tests, including enabling the terminal through the private local config and executing a real shell command. The HMAC, relay-envelope, and broker prototypes are not wired into a network transport and are not production authentication. Broker state is in-memory only and is not safe to expose publicly. MCP Inspector and hardware validation remain pending. This is not yet a Bridge daemon, hosted ChatGPT endpoint, installer, network relay transport, public app, or verified end-to-end ChatGPT-to-phone connection. The HMAC, relay-envelope, and broker prototypes are not wired into a network transport and are not production authentication. Broker state is in-memory only and is not safe to expose publicly. In-memory credentials disappear on process exit. MCP Inspector and hardware validation remain pending.

## Development rule

Development proceeds through Native Termux Core, secure device connectivity, provider integration, release readiness, public submission, and owner-account installation/testing. Device discovery remains read-only. Native terminal access stays disabled until the owner enables it locally. No device configuration, service, guest, display, shared-storage or reboot operation is performed by development/CI.

## License

No license has been selected. Until a LICENSE file is added, do not assume redistribution or usage rights.
