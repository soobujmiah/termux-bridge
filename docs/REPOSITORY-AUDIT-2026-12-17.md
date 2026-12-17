# Repository Audit — 2026-12-17

> **Historical pre-merge snapshot.** This document records the repository state before PRs #1–#6 were merged into `main`. For the current merged baseline, see [Post-merge audit — 2026-12-17](POST-MERGE-AUDIT-2026-12-17.md).

**Scope:** Full tracked repository inventory, current development branch, PR #6/base relationship, core implementation, job/replay/relay persistence, Native/Ternux discovery, MCP adapters, tests, CI workflow, security/privacy documentation, release and branch posture.

**Audited revision:** `bcf3861c25f1b49ef363480a05648557ee4059d1`  
**PR:** #6 — Draft, open, unmerged.  
**Validation:** The Native APT metadata resolver passed GitHub Actions run #511 (all Python 3.11–3.14 unit-test jobs and MCP SDK integration). The InRelease signature attestor is newly added after that run; its CI validation is pending. This is CI evidence only, not Android/device acceptance.

## 1. Repository inventory and branch posture

The audited feature branch contains 100 tracked files: 30 source files, 27 test files, 32 documentation files, plus workflow, packaging, legal drafts and preflight script.

The default `main` branch currently contains only 17 files (README, contribution guide and 15 docs). It contains no `src/`, `tests/`, `pyproject.toml`, CI workflow or installable Python package. The implementation currently lives on `fix/phase-2-session-ownership` and the feature branch.

PR #6 targets `fix/phase-2-session-ownership`, not `main`. The base branch is 280 commits ahead of main; the feature branch is 97 commits ahead of its PR base. Therefore, merging PR #6 would not by itself publish the implementation to the default branch. This is a release/integration blocker, but the PR target was not changed because retargeting would materially expand the diff and needs an explicit branch-integration decision.

All listed repository branches report `protected=false`. There are no enforced branch protections visible in the branch metadata. The repository has no published GitHub releases. A project license is still unselected.

## 2. Work completed during this audit

- Added read-only Native Termux `pkg` detection and deterministic dependency-plan preview. It never invokes a package manager. Unknown source, version, transitive dependency and storage metadata deliberately produce `preview_only_blocked` and `approval_eligible=false`.
- Added Core and local MCP registration plus tests for the dependency-plan preview.
- Exposed the read-only dependency-plan tool through the authenticated remote MCP gateway, with an explicit `bridge.dependency.plan` client grant and relay scope. The device agent checks the durable local grant before dispatch. Added tests proving the scope is owner-issued/revocable and no approval/install scope is exposed.
- Fixed relay response persistence: the protocol accepted `interrupted`, but the SQLite status constraint did not. Added a transactional migration that preserves existing relay rows and supports the new terminal state.
- Included interrupted relay records in retention cleanup.
- Fixed replay-ledger retention so expired `accepted` claims are eventually pruned after the retention window. Unexpired accepted claims remain consumed, preserving at-most-once semantics.
- Routed recovery messages through the ordinary bounded job-log path.
- Kept the executor single-instance lock held until every job worker exits, even if a bounded shutdown join returns before a worker finishes.
- Fixed the new MCP tool's stale expected-tool tests and corrected invalid Guest target validation.
- Reconciled stale README, roadmap, security, capability and MCP API status descriptions.
- Updated PR #6 description with the current implementation limits and latest validation.

- Added a device-local immutable owner-approval primitive. It requires an injected local confirmation callback, binds owner/device/environment/operation/exact plan digest and payload, expires, and can be consumed exactly once. Append-only SQLite triggers protect approval evidence; use is recorded separately.
- Added a read-only Native APT metadata resolver. It observes `apt-config dump`, `apt-cache policy`, and `apt-get -s --no-install-recommends install`; extracts candidate versions, repository origins, simulated dependency solution, download/install size estimates, metadata age, and available space. It does not refresh indexes, download archives, or install packages.
- Added a separate read-only InRelease signature attestor. It verifies a selected cached InRelease file with `gpgv` against explicit local keyring paths and pinned signer fingerprints, checks Release Date/Valid-Until freshness, rejects symlink inputs, and reports structured blockers. It does not fetch keys or metadata.
- The signature attestor is not yet wired to package-index provenance: package index files still need to be matched to the signed Release SHA256 entries, and repository origin-to-InRelease mapping must be established from the active Termux APT configuration. Therefore the resolver deliberately remains approval-ineligible.
- Integrated metadata resolution into `bridge.dependency.plan` when the local Termux environment is confirmed. The complete top-level digest includes the metadata result. Missing tools, stale/unobserved metadata, insecure APT options, unresolved candidates, simulation failures, missing size data, or insufficient storage are reported as blockers.
- Kept approval issuance and consumption out of MCP. The current dependency plan remains `approval_eligible=false`, so the new primitive cannot approve the existing unverified preview.

## 3. Findings and priority

### P0 — Default-branch integration gap

The default branch does not contain the executable product. A fresh clone of `main` cannot install or run Termux Bridge. PR #6 is based on a non-default branch, so the work needs a deliberate integration path back to `main` after review. Do not blindly retarget the current PR: first prepare and inspect a separate integration plan/diff.

### P1 — Branch governance and security automation

- All branches report unprotected. Require CI before merge and protect `main` against direct pushes.
- Current CI compiles Python, checks shell syntax, runs unittest across four Python versions and performs MCP SDK stdio integration. It does not run lint/format, type checking, coverage thresholds, static security analysis, secret scanning or dependency vulnerability auditing.
- Dependabot weekly updates are configured, but that is not a substitute for security scanning or a reviewed dependency policy.
- Code-scanning and Dependabot alert inventory could not be independently verified during this audit; do not interpret that as zero alerts.

### P1 — Broad Native Full Access boundary

The local Full Access grant intentionally enables arbitrary shell commands with the Termux app UID's accessible permissions. This is substantially broader than per-operation approval and can bypass structured-operation approval gates. Existing local confirmation and remote client grants reduce exposure, but this remains a high-risk capability. Keep it disabled by default and do not expose it to untrusted clients. No command-level approval layer currently makes arbitrary shell commands safe.

### P2 — Dependency planning is only a preview

The planner confirms the Native Termux `pkg` executable and validates package identifiers. The new read-only APT resolver can observe candidate versions and repository origins, simulate dependency selection, estimate archive/download and additional disk sizes, inspect APT secure-option configuration, measure metadata age and query available storage. It does not refresh indexes or download packages. A device-local immutable approval primitive now exists. It verifies the SHA-256 digest against the exact canonical plan payload, binds owner/device/environment/operation, requires an injected local confirmation callback, expires, and is consumed once through a separate append-only use record. It is not exposed through MCP. It refuses plans whose `approval_eligible` flag is false. APT cache origin and configuration are not sufficient cryptographic provenance: this process cannot independently attest which signed Release/InRelease file authenticated each cached index. Every resolved plan therefore includes `cryptographic_repository_provenance_not_attested` and remains blocked from approval and execution. Guest planning/execution is not available until a documented Ternux execution adapter and contract tests exist.

The dependency-plan preview is now exposed through local stdio and the authenticated remote MCP gateway. Remote requests still require an explicit local client grant, active device pairing, relay scope and local Core capability. This is a read-only preview only; no package installation, approval or metadata resolution is exposed.

### P2 — Job and session lifecycle limitations

- Job stdout/stderr logs are bounded and common credential patterns are heuristically redacted before persistence. Redaction is not exhaustive; unknown secret formats may still be retained and returned to an AI client.
- Shell subprocesses inherit the Bridge process environment (`env=None`). Review whether a controlled environment allowlist is needed before production remote execution.
- Job progress is not implemented; the system correctly avoids fabricating percentages.
- Restart reconciliation marks old jobs interrupted but cannot determine whether their child process survived. It does not resume, reattach or kill unknown survivors.
- Cancellation remains best-effort. Package-manager interruption safety is not implemented.
- PTY reads hold the session manager lock while waiting in `select` (up to the configured wait limit), which can block concurrent session writes/closes. Large writes to a non-blocking PTY master may also encounter backpressure; these concurrency/backpressure paths need dedicated tests.
- Resource quotas, descendant containment beyond process groups, checkpointing and artifact retrieval are incomplete.

### P2 — Ternux and device acceptance gap

The Ternux adapter currently performs read-only v3 discovery. It does not yet provide a stable, versioned guest-execution contract or package-manager delegation. The mandatory Ternux base is a product requirement, but actual guest workload execution remains unimplemented. Real Ternux schema fixtures, Android acceptance, GUI/GPU workload qualification and device-side security validation remain open.

### P2 — Audit and approval gap

The audit module currently provides redaction helpers and an event model; durable tamper-evident audit storage is not wired into the execution/relay path. The approval persistence primitive exists, but a production trusted local owner-confirmation UI and install-executor integration are still unimplemented. Do not describe the current `approval_ref` field as a complete approval system.

### P3 — Release and documentation readiness

- License selection is still open.
- Security reporting contact/operator details and legal policy placeholders must be completed before public launch.
- No production release exists.
- MCP/remote ChatGPT integration, artifact handoff and Android acceptance remain incomplete.
- Documentation had stale claims about job execution, restart reconciliation and dependency planning; these were reconciled in this audit. Keep future status changes synchronized with implementation and CI evidence.

## 4. Recommended next implementation order

1. **Complete signed-index provenance:** map every selected repository origin to its exact cached InRelease, validate each signature with the owner-approved Termux keyring/fingerprint policy, and verify each cached Packages index against the signed Release SHA256 entry. Bind the evidence into the plan digest.
2. **Production owner confirmation UI:** implement a genuine Android-local confirmation surface (not a remote callback or stdin prompt) and bind it to the immutable approval authority.
3. **Native-only install executor:** only after provenance and trusted local confirmation are complete; run as a tracked job, use bounded output, safe cancellation semantics and post-install executable/version/smoke-test verification.
4. **Ternux guest adapter:** first confirm the supported public execution interface and build schema/contract fixtures; then implement a separate guest executor. Never infer guest execution from read-only status probes.
5. **Job/session hardening:** broaden and test secret redaction, review controlled subprocess environment, fix PTY lock/backpressure, strengthen descendant ownership and resource limits.
6. **Security/quality CI:** add formatting/lint, static typing, coverage, secret scan, dependency audit and static security checks; protect branches and require checks.
7. **Branch integration and device acceptance:** plan a reviewed integration from the development base into `main`, then perform owner-controlled Android/Ternux acceptance. No device lifecycle action without explicit approval.

## 5. Explicitly not performed

No PR merge or retarget, no Ternux source change, no Android device command, package installation, Keystore creation, Full Access grant, service startup/restart, guest/display lifecycle change, relay deployment, reboot or shared-storage scan was performed.
