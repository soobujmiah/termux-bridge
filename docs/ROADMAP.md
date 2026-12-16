# Roadmap

**Product direction:** ChatGPT-first, universal architecture.
**Release direction:** Complete development, submit to the ChatGPT Plugins Directory, then install and test the published app on the owner's account.
**Status:** Phase 1 Core, local MCP stdio adapter, in-memory auth and relay primitives implemented on `feature/phase-1-native-core`; GitHub Actions passes on Python 3.11–3.13, including a real MCP SDK 1.30.0 stdio integration test. MCP Inspector and device validation remain pending.

## Phase 0 — Product and integration feasibility

- [x] Establish documentation-first baseline.
- [x] Record Decision C: ChatGPT-first UX, provider-neutral Core.
- [x] Record current custom MCP web-only limitation.
- [x] Record Plugins Directory visibility and plan/surface-dependent app access.
- [x] Owner selected post-development Plugin Directory submission and install-test route.
- [ ] Owner approves implementation scope, threat model, and initial supported Termux/Ternux versions.
- [ ] Select license.

**Exit gate:** Architecture has a credible path through development, private web verification where eligible, public app submission, and post-publication install testing. Direct mobile Go compatibility remains an explicit empirical test, not an assumption.

## Phase 1 — Native Termux Core foundation

- [x] Python package skeleton and standard-library-only core.
- [x] Read-only Native Termux detection and Ternux probes.
- [x] Structured capability report; unknown schemas remain unverified.
- [x] Bounded fixed-probe subprocess runner.
- [x] Fail-closed policy preview and audit event helpers.
- [x] Provider-neutral Core API.
- [x] Optional MCP stdio adapter with read-only tools.
- [x] In-memory client credential, scope, expiry, revocation, and replay-guard primitives (not production auth).
- [x] GitHub Actions CI: compile and 79 discovered unit tests pass on Python 3.11, 3.12, and 3.13 (one optional-SDK test skipped in the base matrix).\n- [x] Real MCP SDK 1.30.0 stdio subprocess integration test passes in a dedicated CI job.
- [x] Implement owner-controlled local Full Access configuration (Safe remains default).
- [x] Implement bounded non-interactive Native Termux shell executor and conditional Core/MCP tool registration.
- [x] Add owner-controlled local Full Access config with private permissions; Safe mode remains default.\n- [x] Add bounded non-interactive Native Termux shell executor and conditional Core/MCP terminal tool.\n- [ ] Validate on the owner's actual Native Termux device.
- [ ] Capture real Ternux schema fixtures and approve compatibility allowlist.
- [ ] Validate MCP stdio using pinned SDK and MCP Inspector.

## Phase 2 — Local Core and MCP

- [x] Provider-neutral Core API facade with structured errors and JSON schemas.
- [x] MCP stdio adapter using the official Python SDK version shown in OpenAI's current Plugins MCP guide.
- [x] Read-only discovery and policy-preview tool contracts, plus locally owner-enabled Native Termux terminal execution.
- [x] Real MCP SDK stdio interoperability test (separate subprocess; list tools and call policy preview).\n- [ ] MCP Inspector protocol interoperability test.
- [ ] Hosted Streamable HTTP adapter, authentication middleware, and device-initiated relay design.

## Phase 3 — Policy, execution, and artifacts

- [x] Pure fail-closed policy decision engine (not connected to an executor).
- [x] Workspace path confinement checks, traversal and symlink escape rejection, shared-storage deny rules.
- [x] Approval-required decisions for writes, deletes, installs, network exposure and lifecycle operations.
- [ ] Trusted approval verification and approval UX.
- [x] Initial Native Termux shell adapter with timeout/output bounds and process-group cleanup.
- [ ] Persistent PTY/interactive session and long-running job manager.
- [x] Policy-level Native Termux userland filesystem access under local Full Access; structured filesystem read/write tools remain future work.
- [ ] Job lifecycle, timeout, ownership, cancellation.
- [ ] Artifact collection and controlled retrieval.
- [x] Structured audit event model and common secret-redaction helpers (not yet persisted or tamper-evident).
- [x] Streaming, memory-bounded stdout/stderr collection for fixed discovery probes.
- [x] POSIX process-group isolation and cleanup for bounded discovery probes; escaped descendants and resource quotas remain open.

## Phase 4 — Ternux and workload adapters

- [ ] Versioned Ternux compatibility fixtures.
- [ ] Optional guest execution.
- [ ] Dependency plan and approval workflow.
- [ ] Verified GPU/GUI workload adapter.
- [ ] Integrate existing Blender GPU MCP without duplicating its responsibilities.

## Phase 5 — Secure remote connectivity

- [x] Initial in-memory credential, scope, expiry, revocation, and bounded nonce replay primitives.
- [x] Request authentication primitive with body-bound HMAC proof and replay checks.
- [x] Owner-issued, short-lived, single-use pairing-code primitive (not a pairing UX or remote endpoint).
- [x] HMAC request-binding primitive with scope, body digest, timestamp, nonce, and bounded-body checks (not wired to a transport).
- [x] HMAC request binding, scope checks, bounded clock skew/body size, and nonce replay verification (in-memory credentials only).
- [ ] Owner-approved pairing UX and secure credential persistence.
- [ ] Per-request authentication middleware and request binding.
- [x] Document device-initiated outbound relay trust boundaries and protocol proposal (`docs/REMOTE-RELAY-PROTOCOL.md`; design only).
- [x] Bounded relay request-envelope codec with strict schema, tool/scope allowlist, expiry, size/depth limits, duplicate-key rejection, and device binding (no transport).
- [x] In-memory relay broker prototype: leases, owner-approved scope grants, bounded per-device/global pending and device capacity, request envelope revalidation, bounded request-ID replay history, response-size limits, correlation, client isolation, revocation, and disconnect cleanup (not network-ready).
- [ ] Implement device-initiated outbound channel.
- [x] Implement in-memory relay isolation and authorization primitives (not production auth).
- [ ] Integrate verified device identity, request authentication, and owner approval into a real transport.
- [ ] Remote security, concurrency, and recovery tests.

## Phase 6 — ChatGPT app integration

- [ ] Hosted Streamable HTTP MCP adapter and authentication.
- [ ] Private ChatGPT web testing where eligible access exists.
- [ ] Tool discovery, approval UX, long-running jobs, artifact return.
- [ ] Verify current submission checklist and app surface support.

## Phase 7 — Release and Plugin Directory submission

- [ ] Complete production readiness and security review.
- [ ] Privacy policy, terms, support and incident response.
- [ ] Submit app/plugin for OpenAI review.
- [ ] Address review feedback and obtain approval.
- [ ] Publish and verify directory listing.

## Phase 8 — Owner account install and end-to-end tests

- [ ] Install published listing from Plugins Directory.
- [ ] Test read-only tools first.
- [ ] Test scoped execution, approvals, jobs and artifact handoff.
- [ ] Test ChatGPT web and Android Go independently.
- [ ] Record surface/plan availability and actual results.
- [ ] If Android Go is unsupported, retain web path and document the platform blocker without weakening security.

## Phase 9 — Universal clients and maintenance

- [ ] Other MCP client adapters and interoperability.
- [ ] Optional API-agent example clearly separated from ChatGPT app.
- [ ] Verifiable releases, recovery and support process.
- [ ] Revalidate OpenAI platform behavior and security requirements on every major release.
