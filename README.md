# Termux Bridge

**Product direction:** ChatGPT-first, universal architecture (Decision C).
**Release direction:** Build → verify → submit to Plugins Directory → install and test.
**Status:** Phase 1 Native Termux execution, Phase 2 persistent PTY sessions, Android Keystore identity adapter, outbound HTTPS device agent, durable relay queue, OAuth-protected Streamable HTTP MCP gateway, and device-side replay protection are implemented on stacked feature branches. Phase 2 GitHub Actions run #407 passed 165 unit tests on each of Python 3.11–3.13 plus the MCP SDK integration job. Real Android/Termux validation, external OAuth configuration, OpenAI client mTLS verification, production hosting, and ChatGPT account acceptance remain pending.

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

See [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md), [Plugin release plan](docs/PLUGIN-DISTRIBUTION.md), and [remote connectivity plan](docs/REMOTE-CONNECTIVITY-IMPLEMENTATION-PLAN.md).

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
- [Persistent terminal sessions](docs/PERSISTENT-TERMINAL-SESSIONS.md)
- [Android Keystore device identity](docs/DEVICE-IDENTITY.md)
- [Durable replay ledger](docs/DURABLE-REPLAY-LEDGER.md)
- [Internal HTTPS relay service](docs/INTERNAL-RELAY-SERVICE.md)
- [OAuth-protected ChatGPT MCP gateway](docs/INTERNAL-RELAY-SERVICE.md#chatgpt-facing-mcp-gateway)
- [Privacy policy draft](legal/PRIVACY-POLICY-DRAFT.md)
- [Terms of service draft](legal/TERMS-OF-SERVICE-DRAFT.md)
- [Security disclosure draft](legal/SECURITY-DISCLOSURE-DRAFT.md)
- [Remote connectivity implementation plan](docs/REMOTE-CONNECTIVITY-IMPLEMENTATION-PLAN.md)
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
- [Implementation and readiness audit — 2026-12-17](docs/AUDIT-2026-12-17.md)
- [ADR 0001: boundaries and trust](docs/adr/0001-boundaries-and-trust.md)
- [ADR 0002: ChatGPT-first universal architecture](docs/adr/0002-chatgpt-first-universal-architecture.md)
- [ADR 0003: plugin release and owner testing](docs/adr/0003-plugin-release-and-owner-testing.md)
- [ADR 0004: device-initiated remote transport](docs/adr/0004-device-initiated-remote-transport.md)
- [Contributing](CONTRIBUTING.md)

## Current state

The feature branch includes:
- Owner-enabled Native Termux non-interactive command execution.
- Persistent PTY sessions with bounded session count, input/output, read wait, idle expiry, and Bridge-owned process cleanup.
- Local Android Keystore device identity adapter using P-256 ECDSA/SHA-256 through Termux:API. Key creation is a local CLI action requiring explicit confirmation; no key has been created on the owner's phone.
- Local MCP stdio integration with conditional terminal/session tools.

GitHub Actions run #288 passed 134 unit tests on Python 3.11, 3.12, and 3.13, plus all three real MCP SDK stdio integration tests. This is Ubuntu CI evidence only. Android PTY behavior, actual Termux:API keystore support, and the reported hardware-backed status must still be verified on the owner's phone.

The outbound HTTPS device polling agent, durable device/client grants, SQLite relay queue, device-side replay ledger, OAuth JWT resource verifier, and Streamable HTTP MCP gateway are implemented in the Phase 2 feature branch. GitHub Actions run #407 passed 165 unit tests on each of Python 3.11–3.13 plus the real MCP SDK integration job. These are Ubuntu CI results, not Android acceptance. No public MCP endpoint has been deployed; the external OAuth authorization server, OpenAI-managed client mTLS verification, production pairing/approval UX, Android Keystore and PTY validation, and ChatGPT-to-phone end-to-end connection remain open. The earlier in-memory relay/auth prototypes are not production components; the durable SQLite relay implementation supersedes the broker prototype for the current path. MCP Inspector validation and independent security review remain pending.

## Development rule

Development proceeds through Native Termux Core, secure device connectivity, provider integration, release readiness, public submission, and owner-account installation/testing. Device discovery remains read-only. Native terminal access stays disabled until the owner enables it locally. No device configuration, service, guest, display, shared-storage or reboot operation is performed by development/CI.

## License

No license has been selected. Until a LICENSE file is added, do not assume redistribution or usage rights.
