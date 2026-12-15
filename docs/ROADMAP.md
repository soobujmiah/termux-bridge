# Roadmap

**Status:** Proposed sequence. No implementation phase is marked complete.

## Phase 0 — Specification
- [x] Create repository.
- [x] Establish documentation-first baseline.
- [ ] Owner review of product, architecture, threat model, distribution strategy.
- [ ] Select license and contribution policy.
- [ ] Freeze initial supported Termux/Ternux targets.

## Phase 1 — Read-only discovery
- [ ] Project skeleton and packaging.
- [ ] Native Termux platform detection.
- [ ] Documented Ternux version/capability/guest discovery.
- [ ] Versioned capability response.
- [ ] Unit tests and CI.

## Phase 2 — Local MCP
- [ ] MCP stdio server.
- [ ] Read-only status/capability tools.
- [ ] Structured errors and bounded output.
- [ ] Client interoperability tests.

## Phase 3 — Policy and jobs
- [ ] Permission engine and Safe mode.
- [ ] Explicit environment command adapter.
- [ ] Job state, timeout, ownership, cancellation.
- [ ] Audit store and redaction.
- [ ] Scoped filesystem operations.

## Phase 4 — Ternux/workload adapters
- [ ] Compatibility fixtures.
- [ ] Guest execution adapter.
- [ ] Dependency plan and approval.
- [ ] GPU/GUI adapter with lifecycle ownership.
- [ ] Integrate existing Blender GPU MCP without duplicating manager.

## Phase 5 — Remote pairing and relay
- [ ] Threat-model review.
- [ ] Pairing, identity, revocation, replay protection.
- [ ] Outbound device connection.
- [ ] Relay authorization/isolation.
- [ ] Remote security tests.

## Phase 6 — Client plugin
- [ ] Provider-specific package and instructions.
- [ ] Authentication and onboarding.
- [ ] Tool descriptions and side-effect disclosures.
- [ ] End-to-end tests.
- [ ] Dated provider submission checklist.

## Phase 7 — Public release
- [ ] Legal privacy policy and terms.
- [ ] Independent security review.
- [ ] Verifiable releases and recovery instructions.
- [ ] Provider review/approval if available.
- [ ] Public support and vulnerability reporting.
