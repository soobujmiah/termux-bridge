# Roadmap

**Product direction:** ChatGPT-first, universal architecture.
**Release direction:** Complete development, submit to the ChatGPT Plugins Directory, then install and test the published app on the owner's account.
**Status:** Phase 1 discovery and a pure fail-closed policy decision layer are implemented on `feature/phase-1-native-core`; CI and device validation remain blocked/pending.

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

- [x] Python package skeleton and standard-library-only initial dependency policy.
- [x] Read-only Native Termux detection.
- [x] Read-only Ternux capability/guest/display discovery probes.
- [x] Versioned capability report shape; unknown schemas remain unverified.
- [x] Initial unit tests authored.
- [ ] Run CI and review results; current GitHub jobs fail before exposing steps or logs.
- [ ] Validate on the owner's actual Native Termux device.
- [ ] Capture real Ternux schema fixtures and approve compatibility allowlist.

## Phase 2 — Local Core and MCP

- [x] Initial provider-neutral Core API facade with structured errors and JSON schemas.
- [ ] MCP stdio transport using a maintained SDK and verified current protocol revision.
- [x] Read-only discovery and policy-preview tool contracts (in-process only).
- [ ] Structured errors and bounded output.
- [ ] Local interoperability tests (protocol only).

## Phase 3 — Policy, execution, and artifacts

- [x] Pure fail-closed policy decision engine (not connected to an executor).
- [x] Workspace path confinement checks, traversal and symlink escape rejection, shared-storage deny rules.
- [x] Approval-required decisions for writes, deletes, installs, network exposure and lifecycle operations.
- [ ] Trusted approval verification and approval UX.
- [ ] Explicit environment command adapter.
- [ ] Scoped filesystem operations.
- [ ] Job lifecycle, timeout, ownership, cancellation.
- [ ] Artifact collection and controlled retrieval.
- [x] Structured audit event model and common secret-redaction helpers (not yet persisted or tamper-evident).
- [x] Streaming, memory-bounded stdout/stderr collection for fixed discovery probes.\n- [ ] Process-group ownership, descendant cleanup, and resource quotas before general execution.

## Phase 4 — Ternux and workload adapters

- [ ] Versioned Ternux compatibility fixtures.
- [ ] Optional guest execution.
- [ ] Dependency plan and approval workflow.
- [ ] Verified GPU/GUI workload adapter.
- [ ] Integrate existing Blender GPU MCP without duplicating its responsibilities.

## Phase 5 — Secure remote connectivity

- [ ] Pairing, identity, revocation, replay protection.
- [ ] Device-initiated outbound channel.
- [ ] Relay isolation and authorization.
- [ ] Remote security and recovery tests.

## Phase 6 — ChatGPT app integration

- [ ] ChatGPT Apps SDK/MCP adapter and authentication.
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
