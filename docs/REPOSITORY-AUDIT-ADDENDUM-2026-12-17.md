# Repository Audit Addendum — 2026-12-17

> **Historical pre-merge snapshot.** This document records the repository state before PRs #1–#6 were merged into `main`. For the current merged baseline, see [Post-merge audit — 2026-12-17](POST-MERGE-AUDIT-2026-12-17.md).

**Reviewed branch:** `feat/ternux-first-modular-install`  
**Reviewed code revision before this addendum:** `fe56fbdb02aad6cc76cb2c6aa1882df8eb71ed8b`  
**PR:** [#6](https://github.com/soobujmiah/termux-bridge/pull/6), Draft / Open / Unmerged  
**Latest verified CI for the reviewed code:** [Run #529](https://github.com/soobujmiah/termux-bridge/actions/runs/50112062220), Success (Python 3.11–3.14 unit-test matrix and MCP SDK stdio integration).

This addendum supersedes time-sensitive branch-count and validation statements in the earlier audit where they differ.

## Confirmed repository and branch state

- Repository is public; default branch is `main`.
- The current `main` tree contains 17 tracked files: README, contribution guide and documentation only. It has no `src/`, `tests/`, `pyproject.toml`, or CI workflow, so a fresh clone of `main` is not an installable implementation.
- The reviewed feature branch contained 114 tracked files at the reviewed revision (123 tree entries including 9 directories).
- The six pull requests (#1–#6) are all open. PR #6 is Draft and targets `fix/phase-2-session-ownership`, not `main`.
- The PR dependency chain is material: `fix/phase-2-session-ownership` is 280 commits ahead of `main`; the feature branch was 138 commits ahead of that base before the two hardening commits recorded below. Merging PR #6 alone will not put the executable product on `main`.
- All seven listed branches report `protected=false`. No GitHub Release is published, and no repository license has been selected.

## Second-pass code review

### Fixed: verifier executable selected through inherited PATH

The InRelease verifier previously invoked bare `gpgv` while inheriting the process PATH. A PATH entry controlled by the caller could therefore select a different executable, undermining the trust value of the signature check if the attestor were used for package approval.

The verifier now invokes the fixed Native Termux path `/data/data/com.termux/files/usr/bin/gpgv`, rejects a symlink or missing/non-executable binary, uses a minimal PATH, and runs from `/`. A regression test asserts the executable path and sanitized environment.

Changes:
- `525ed7432ebce1cb74302f19ba45b0b8ad99d0bb` — pin verifier to Native Termux binary.
- `fe56fbdb02aad6cc76cb2c6aa1882df8eb71ed8b` — regression test.

Run #529 passed on all four Python versions and MCP SDK integration.

### Still blocked: signed package-index provenance is not connected to planning

The repository now has separate source parsing, APT index-target mapping, InRelease signature verification, and Release SHA256 index verification modules. However, `core.py` calls the metadata resolver; the resolver does not call the source-discovery/mapping/index-attestation pipeline. The standalone index verifier is therefore not evidence that the package set has been authenticated.

The resolver correctly keeps `approval_eligible=false` and reports `cryptographic_repository_provenance_not_attested`. Do not remove this blocker or enable installation until every package in the complete simulated dependency solution is tied to exactly one configured source, its exact cached InRelease, an owner-approved signer fingerprint/keyring, and the matching signed Release SHA256 index entry. Compression and APT cache filename semantics must be verified against a real Termux device before assuming a cached index file is byte-identical to a Release entry.

The real device's trusted keyring paths and signer-fingerprint policy have not been supplied to this audit. They must not be guessed or silently learned from an untrusted repository.

## Remaining high-priority risks

1. **Default-branch release blocker:** prepare a reviewed integration plan for the entire PR chain; do not retarget or merge PRs blindly.
2. **Full Access:** arbitrary shell access is a broad Termux-UID trust grant, not per-command approval. Keep disabled by default and never grant it implicitly to remote clients.
3. **Execution environment:** terminal/job subprocesses inherit the Bridge process environment. Review an explicit environment allowlist before production remote execution.
4. **PTY concurrency:** reads can hold the session manager lock while waiting; write backpressure and concurrent close/read behavior need dedicated tests.
5. **Job lifecycle:** progress reporting, process-tree/resource quotas, restart survivor reconciliation, cancellation safety for package managers, and artifact retrieval remain incomplete.
6. **Audit/approval:** the approval persistence primitive is not a production local confirmation UI or install workflow; durable tamper-evident audit storage is not wired into execution/relay.
7. **Ternux:** discovery is read-only. There is no verified guest command/package-manager adapter or guest workload acceptance.
8. **Security automation:** CI currently compiles, shell-syntax-checks, runs unit tests across Python 3.11–3.14, and tests MCP stdio. Lint/format, typing, coverage gates, static security analysis, secret scanning and dependency vulnerability auditing are absent.
9. **Public release readiness:** license, final legal policies, operator/security contact, production hosting/OAuth/mTLS configuration, remote E2E and Android acceptance remain open.

## Next implementation sequence

1. Complete signed-index provenance as a fail-closed read-only pipeline, with injected owner-approved keyring/fingerprint policy and device-verified APT cache semantics.
2. Add adversarial tests for source ambiguity, multiple suites/components, architecture mismatch, stale or substituted InRelease files, missing Release hashes, compressed-index representation, and dependency packages drawn from multiple repositories.
3. Only after the provenance evidence is complete, implement a genuine Android-local confirmation surface and bind its approval to the exact plan digest.
4. Only then implement the Native Termux install executor as a tracked job with bounded output, safe cancellation and post-install verification.
5. Continue PTY/job hardening, quality/security CI, and a separate branch-integration plan.

## Explicit non-actions

No PR was merged or retargeted. No key was generated, no Full Access grant was enabled, no Android command or package installation was run, no service/guest/display was started or restarted, no relay was deployed, no reboot occurred, and no shared-storage/SD-card scan was performed.
