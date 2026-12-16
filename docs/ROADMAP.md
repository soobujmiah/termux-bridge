# Roadmap

**Product direction:** ChatGPT-first, universal architecture.
**Status:** Proposed. No implementation phase is complete.

## Phase 0 — Product and integration feasibility (current)

- [x] Establish documentation-first baseline.
- [x] Record Decision C: ChatGPT-first UX, provider-neutral Core.
- [x] Document current ChatGPT custom MCP web/mobile limitation and separate API route.
- [ ] Owner reviews revised product spec, architecture, security, privacy, and acceptance tiers.
- [ ] Validate exact ChatGPT workspace/surface eligibility available to the owner.
- [ ] Decide whether API-agent interim validation is acceptable; do not conflate with ChatGPT app integration.
- [ ] Select license and freeze supported Termux/Ternux versions.
- [ ] Approve initial threat model and implementation scope.

**Exit gate:** credible supported ChatGPT path is documented, with unsupported surfaces and fallback routes stated honestly. No runtime code before owner approval.

## Phase 1 — Native Termux Core foundation

- [ ] Project skeleton and pinned toolchain.
- [ ] Read-only Native Termux detection.
- [ ] Read-only Ternux capability/guest discovery.
- [ ] Versioned capability registry and fixtures.
- [ ] CI and unit tests.

## Phase 2 — Local Core and MCP

- [ ] Provider-neutral Core API.
- [ ] Local MCP stdio transport.
- [ ] Read-only status/capability tools.
- [ ] Structured errors and bounded output.
- [ ] Local interoperability tests (protocol only).

## Phase 3 — Policy, execution, and artifacts

- [ ] Safe policy engine and approvals.
- [ ] Explicit environment command adapter.
- [ ] Scoped filesystem operations.
- [ ] Job lifecycle, timeout, ownership, cancellation.
- [ ] Artifact collection and controlled retrieval.
- [ ] Audit store and secret redaction.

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

## Phase 6 — ChatGPT provider integration (primary)

- [ ] ChatGPT-compatible MCP adapter and auth.
- [ ] Test on supported ChatGPT web workspace/surface.
- [ ] Tool discovery, approval UX, long-running jobs, artifact return.
- [ ] Verify current App Directory submission criteria and supported surfaces.
- [ ] Do not mark Android mobile support until officially supported and tested.

## Phase 7 — Universal clients and public release

- [ ] Other MCP client adapters and interoperability.
- [ ] Optional API-agent example clearly separated from ChatGPT app.
- [ ] Legal privacy policy/terms.
- [ ] Independent security review.
- [ ] Verifiable releases, recovery and support process.
- [ ] Provider review/approval if available.
