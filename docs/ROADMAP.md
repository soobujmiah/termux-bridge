# Roadmap

**Product direction:** ChatGPT-first, provider-neutral execution core.
**Current integration baseline:** `main` — implementation/documentation PRs #1–#6 and hardening/integration PRs #8–#9 are merged.
**Current state:** Native Termux Core, bounded terminal/PTY and tracked jobs, device-initiated relay, OAuth-protected MCP gateway, owner-scoped grants, read-only Ternux v3 discovery, and blocked Native APT dependency preview are present. Main CI run #549 passed the Python 3.11–3.14 matrix and MCP SDK integration. Real Android, Ternux guest execution, production OAuth/mTLS, and ChatGPT-to-device acceptance remain pending.

## Phase 0 — Product and integration feasibility

- [x] Establish documentation-first baseline.
- [x] Record ChatGPT-first UX and provider-neutral Core decision.
- [x] Record current ChatGPT custom-MCP web/mobile limitations.
- [x] Define Plugin Directory submission and owner-account install-test route.
- [ ] Select project license.
- [ ] Complete full Git-history secret audit and security-alert review.

## Phase 1 — Native Termux Core

- [x] Python package skeleton and standard-library-only core.
- [x] Read-only Native Termux detection and documented Ternux v3 probes, including version/schema checks and manager autostart status.
- [x] Structured capability report; unknown schemas remain unverified.
- [x] Bounded discovery subprocess runner with process-group cleanup.
- [x] Fail-closed policy preview and audit event helpers.
- [x] Provider-neutral Core API.
- [x] Optional MCP stdio adapter.
- [x] In-memory authentication, pairing, replay and relay prototypes (not production authentication).
- [x] Owner-controlled local Full Access configuration; Safe mode remains default.
- [x] Native Termux bounded non-interactive shell executor.
- [x] Conditional Core/MCP terminal tool registration after local owner grant.
- [x] Full CI on Python 3.11, 3.12, 3.13 and 3.14; latest run #489 passed (210 unit tests per interpreter plus 3 MCP SDK integration tests).
- [x] Add read-only Android background lifecycle discovery for Wake Lock command presence and Android build properties (current lock state, battery exemption and OEM policy remain unknown).
- [ ] Validate on the owner's actual Native Termux device.
- [ ] Capture real Ternux schema fixtures and approve compatibility.
- [ ] Validate MCP with MCP Inspector.

## Phase 2 — Terminal and filesystem experience

- [x] Native Termux shell command execution with 32 KiB command cap.
- [x] Per-command timeout (maximum 120 seconds).
- [x] Bounded stdout/stderr (64 KiB per stream) and truncation reporting.
- [x] POSIX process-group cleanup on timeout.
- [x] Device-local enable/disable commands and owner-only config permissions.
- [x] Persistent PTY/interactive terminal sessions (owner-gated, bounded, process-local).
- [x] SQLite-backed durable job metadata: owner-scoped records, parent links, immutable approval references, validated state transitions, and bounded logs.
- [ ] Optional owner-approved, job-scoped Termux Wake Lock acquire/release with strict ownership and cleanup.
- [x] Native Termux tracked job execution with durable metadata, bounded logs, cancellation, process ownership, and conservative restart reconciliation (no automatic resume/reattach).
- [ ] Parent/child task dependency graph so a task can wait for installation and resume only after verification.
- [ ] Structured filesystem read/write/delete tools across Termux userland.
- [ ] Artifact collection and controlled retrieval.
- [ ] Resource quotas and descendant containment beyond ordinary process groups.

## Phase 3 — Policy, approvals and audit

- [x] Safe-mode workspace confinement and traversal/symlink checks.
- [x] Native Full Access filesystem policy when locally enabled.
- [x] Emergency Lock.
- [x] Explicit approval-required decisions for structured delete, package install, network exposure, service restart and reboot operations.
- [ ] Trusted approval verification and owner approval UX.
- [ ] Durable, tamper-evident audit storage.
- [ ] Command-level high-impact action controls before remote Full Access is exposed.

**Full Access warning:** arbitrary shell commands can perform operations equivalent to structured delete/install/lifecycle tools. The local Full Access toggle is therefore a broad trust grant, not per-command approval.

## Phase 4 — Ternux, dependencies and workload orchestration

- [x] Add read-only Native Termux package detection and deterministic dependency-plan preview; it currently supports Native only and remains blocked because signed-index provenance is not wired into the plan digest.
- [x] Reconcile relay interrupted-response schema, legacy SQLite migration, replay-claim retention, bounded recovery logging, and executor lock lifetime.
- [x] Initial read-only Ternux v3 adapter using documented manager interfaces, version/schema validation, and fail-closed unknown-schema handling.
- [ ] Complete stable public Ternux adapter contract and compatibility negotiation with upstream fixtures.
- [ ] Runtime capability discovery across Native Termux and Ternux-managed environments beyond the current read-only snapshots.
- [ ] Versioned Ternux compatibility fixtures and contract tests; isolate release-specific changes to adapters.
- [ ] Explicit Native-vs-Ternux guest environment selection and documented guest execution; Ternux remains the mandatory computing base, while additional guests/extensions remain optional.
- [ ] Ternux guest execution remains blocked until the installed upstream release advertises `feature.guest_execution.no_shared_storage`; Bridge detects storage isolation separately, but still needs an owner-approved argv-based execution adapter and audit controls.
- [ ] Generic dependency discovery and resolver across Native Termux and Ternux-managed targets (not a hard-coded Blender/Rust catalogue).
- [ ] Installation plans with package source, version, target environment, dependencies, storage/download estimates, privileges and side effects.
- [ ] Immutable approval binding between the reviewed plan and the executed install.
- [ ] Native package adapter plus Ternux-owned guest package-manager delegation; Bridge must not duplicate Ternux lifecycle or package-management ownership.
- [ ] Durable tracked jobs for installs, builds, tests and renders; progress, bounded logs, cancellation and recovery semantics.
- [ ] Post-install verification (exit status, executable, version and smoke test) before resuming the parent task.
- [ ] Verified GUI/GPU workload adapter; report headless alternatives where supported.
- [ ] Integrate existing Blender GPU MCP without duplicating its responsibilities.
- [ ] Resource-aware scheduling and storage checks for large workloads.

## Phase 5 — Secure remote connectivity

- [x] Initial in-memory credentials, scopes, expiry, revocation and nonce replay primitives.
- [x] Request-bound HMAC primitive (transitional; not production identity).
- [x] Owner-issued single-use pairing-code primitive.
- [x] Bounded relay envelope codec.
- [x] In-memory relay broker prototype with bounded queues, leases and owner-gated grants.
- [x] Device-identity architecture decision and Termux:API Android Keystore integration design.
- [x] Durable device-side SQLite replay ledger integrated into the outbound polling agent; Android persistence/crash acceptance remains pending.
- [x] Termux:API Android Keystore device identity adapter, P-256 signing, hardware-backing check, and local-only CLI (actual phone validation pending).
- [x] OAuth JWT resource-server verifier and scope checks using an external authorization provider.
- [x] Durable server-side client scopes bound to explicit device IDs; owner revocation.
- [ ] External IdP authorization-code PKCE/CIMD configuration and OpenAI mTLS identity verification.
- [ ] Owner-friendly QR/pairing UI and key rotation.
- [x] Device-initiated outbound HTTPS polling agent, signed device proofs, and durable relay queue (real Android validation pending).
- [x] Durable device replay ledger, relay-side nonce uniqueness, request queue bounds and per-minute rate limits (multi-node HA and response outbox remain open).
- [ ] Remote exposure security review; no public device listener by default.

## Phase 6 — ChatGPT app integration

- [x] Streamable HTTP MCP gateway with OAuth JWT validation and per-client/per-device tool grants.
- [ ] External OAuth provider setup, ChatGPT CIMD/PKCE acceptance, and OpenAI mTLS identity verification.
- [ ] Secure relay/tunnel integration.
- [ ] Tool discovery, approvals, long-running jobs and artifact handoff.
- [ ] Eligible private ChatGPT web testing.
- [ ] Verify current Apps SDK submission and surface requirements.

## Phase 7 — Release and Plugin Directory

- [ ] Complete production security and privacy review.
- [x] Initial privacy policy, terms and security disclosure drafts written (legal review, operator identity, support contact, publication and incident response still open).
- [ ] Submit app/plugin for OpenAI review.
- [ ] Address review feedback and obtain approval.
- [ ] Publish and verify directory listing.

## Phase 8 — Owner account acceptance

- [ ] Install the published listing from the Plugins Directory.
- [ ] Pair the Native Termux device.
- [ ] Test status and read-only tools first.
- [ ] Test owner-enabled terminal, approvals, jobs and artifact return.
- [ ] Test ChatGPT web and Android Go independently.
- [ ] Record actual plan/surface availability and results.

## Phase 9 — Universal clients and maintenance

- [ ] Other MCP client adapters.
- [ ] Optional API-agent example clearly separated from ChatGPT app integration.
- [ ] Verifiable releases, recovery and support process.
- [ ] Revalidate platform behavior and security requirements on major releases.
