# Termux Bridge — Post-merge Repository Audit

**Audit date:** 2026-12-18  
**Audited baseline:** `main` after PRs #12 and #13; merge commit `06390f361d845498b6a47a2127bf37b51425e02f`  
**Validation:** [Main CI run #50131531646](https://github.com/soobujmiah/termux-bridge/actions/runs/50131531646) — success, Python 3.11–3.14 matrix plus MCP SDK 2.3.0 stdio integration.  
**Scope:** all merged PRs #1–#6, tracked repository inventory, Core, policy, Native execution, Ternux discovery, jobs/sessions, APT planning, relay, OAuth/MCP gateway, tests, CI, documentation, release posture.

## 1. Executive result

Implementation/documentation PRs #1–#6, follow-up hardening/integration PRs #8–#9, Ternux storage-isolation discovery PR #10, PTY concurrency PR #11, subprocess environment/PTy backpressure hardening PR #12, and MCP SDK v2 migration PR #13 have been merged in dependency order. The executable product is now present on the default `main` branch; a fresh clone of `main` contains the Python package, tests, workflow, scripts and project documentation.

This is an integration milestone, **not a production or device-acceptance milestone**. CI passes on Ubuntu. The repository still lacks verified Ternux guest command execution, a trusted Android owner-confirmation UI, an executable package-install workflow, production OAuth/CIMD/mTLS configuration, and a real ChatGPT-to-device end-to-end acceptance run.

The accepted product boundary is Ternux-first: Native Termux is the required Android host/control plane; the current supported Ternux base is the mandatory computing foundation; additional guest distributions, GUI/display, GPU and NPU/HTP capabilities are optional and must be discovered/qualified independently. Bridge must reuse Ternux's public interfaces and must not duplicate its package, guest, desktop, display or GPU lifecycle management.

## 2. Merge and repository state

### PR integration

| PR | Change | Final result |
|---|---|---|
| #1 | Phase 1 Native Termux Core | Merged into `main` |
| #2 | Phase 2 PTY, relay and OAuth MCP gateway | Merged into Phase 1, then included in `main` |
| #3 | Remote session ownership isolation | Merged into Phase 2, then included in `main` |
| #4 | Phase 2 documentation/readiness audit | Merged into Phase 2, then included in `main` |
| #5 | Android preflight and acceptance runbook | Merged into session-ownership branch, then included in `main` |
| #6 | Ternux-first baseline, adaptive discovery and dependency planning | Merged into session-ownership branch, then included in `main` |
| #10 | Detect Ternux's explicit no-shared-storage guest execution feature; keep Bridge execution disabled pending its own owner-approved adapter | Merged into `main` at `9b274428` |
| #11 | Remove manager-wide PTY read lock contention with per-session read/write locks and lifecycle-safe disposal | Merged into `main` at `31286830` |
| #12 | Apply a minimal child-process environment allowlist to shell, PTY and jobs; bound nonblocking PTY writes | Merged into `main` at `eb8a92dd` |
| #13 | Upgrade MCP SDK to 2.3.0; migrate `FastMCP` imports and Streamable HTTP app configuration to v2 | Merged into `main` at `06390f36` |

PRs #1–#6, #8–#13 are closed as merged. The latest main merge commit is `06390f361d845498b6a47a2127bf37b51425e02f`.

### Inventory and governance

- `main` contains 116 tracked files at the audited baseline: 36 Python source modules and 33 test files, plus documentation, packaging, scripts and CI.
- The repository has no `LICENSE` file and no published GitHub Releases.
- All listed branches report `protected=false`; no branch protection is enforced. Require passing checks and protect `main` before accepting future direct changes.
- Dependabot is configured, but code scanning, secret scanning and dependency-alert inventory could not be independently verified through the available repository interface. This is not evidence that the alert count is zero.
- The previous Dependabot-only PR #7 was closed as superseded by PR #13. The v2 migration is now merged, and the main CI run confirms all four Python unit-test jobs and real MCP stdio integration pass on MCP 2.3.0.

## 3. CI and validation evidence

Main CI run #549 passed on the PR #9 merge commit. The workflow:
- compiles `src` and `tests`;
- validates `scripts/android-preflight.sh` shell syntax;
- runs unit tests on Python 3.11, 3.12, 3.13 and 3.14;
- installs the pinned MCP SDK extra and tests real MCP stdio interoperability.

This does not prove Android PTY behavior on the target phone, Android Keystore signing, Ternux guest execution, production TLS/OAuth configuration, OpenAI client identity verification, or ChatGPT product compatibility.

The Android runbook contains an owner-reported earlier run (169 passed, 6 optional SDK tests skipped) on Android 16 / Native Termux / Python 3.14.10. That evidence predates the final merge and must not be represented as acceptance of the current main revision.

## 4. Architecture and implementation status

### Implemented foundations

- Provider-neutral Core and read-only environment/capability discovery.
- Native Termux bounded shell execution behind a device-local Full Access grant.
- Persistent Native Termux PTY sessions with limits and remote per-client session ownership checks.
- SQLite-backed tracked jobs, bounded logs, cancellation and conservative restart reconciliation.
- Local MCP stdio adapter and SDK integration test.
- Device-initiated HTTPS relay agent, signed device proofs, durable relay queue and replay ledger.
- OAuth JWT resource-server verification and Streamable HTTP MCP gateway.
- Durable local client grants, device registration/revocation, relay rate limits and request expiry.
- Read-only Ternux v3 discovery through documented `tx` manager interfaces, with version/schema validation and unknown-schema fail-closed behavior.
- Read-only Native APT metadata preview, source/index parsing primitives, InRelease signature verifier, Release SHA256 index verifier, and an immutable approval persistence primitive.

### P0 — Ternux guest execution conflicts with shared-storage default-deny

The current upstream Ternux `tx distro exec NAME -- COMMAND` route calls `tnx_guest_login`, which automatically binds the host `/sdcard` whenever it is available. This is incompatible with Bridge's default-deny policy for SD-card/shared storage. Bridge PR #10 now detects the exact advertised feature identifier `feature.guest_execution.no_shared_storage` and reports storage isolation separately. It still exposes `ternux.guest_execution` as unavailable and does not invoke the command.

Upstream implementation is proposed in [Ternux PR #423](https://github.com/soobujmiah/ternux/pull/423), which remains open and unmerged. Its Shell/behavior/docs, browser qualification, repository contract, and unsigned package-artifact workflows currently pass; GitHub still reports the PR merge state as `blocked`. Do not merge it without the owner's explicit decision. Even after the upstream option is merged and installed, Bridge command execution remains blocked until its separate owner-approved argv-based executor, bounded execution, and audit controls are implemented. A per-command owner approval is not sufficient to justify an implicit whole-storage mount. Bridge must not bypass Ternux by calling `proot-distro login` directly and must not enumerate shared storage during preflight.

### P0 — Ternux-first product contract is not yet enforced by runtime

The documentation now correctly states that the current supported Ternux base is mandatory and additional guests/GUI/GPU/NPU capabilities are optional. The implementation now validates the documented Ternux v3 status, guest and display snapshots more strictly, checks the required read-only manager operations, and exposes a separate `ternux.base_foundation` capability. It can establish that the manager and at least one guest are observed, but it deliberately does not claim that the complete required Ternux toolset is qualified. The remaining gaps are:
- the current Ternux base is discovered read-only, but Bridge does not provision/reuse/verify the required base through a complete owner-approved onboarding flow;
- `TernuxAdapter` performs read-only discovery only; it does not execute guest commands or delegate package operations;
- Core job execution, PTY sessions and dependency-plan schema currently target `native` only;
- there is no complete explicit Native-vs-Ternux guest workload routing contract or post-install task resumption.

Do not describe guest execution or mandatory-base onboarding as implemented. Next product work must begin with the documented Ternux public contract and versioned fixtures, then add a separate guest execution adapter that preserves Ternux ownership. Native Termux remains the host/control plane; do not replace Ternux's current base with a smaller Bridge-specific shell.

### P1 — Broad Native Full Access boundary

The Native Full Access switch enables arbitrary shell commands under the Termux app UID's accessible permissions. It is not root and not an Android sandbox escape, but it is a broad trust grant: arbitrary shell can perform operations equivalent to structured delete, install, lifecycle or configuration tools. Keep it disabled by default. OAuth authentication and a remote client scope do not themselves constitute local owner approval. Do not silently enable it or expose it to untrusted clients.

### P1 — Approval and audit are incomplete

- The immutable approval persistence primitive exists, but it is not a production Android-local confirmation surface.
- Approval issuance/consumption is not a complete end-to-end installation workflow.
- The audit module provides event/redaction primitives; tamper-evident durable audit storage is not wired across execution and relay paths.
- Heuristic secret redaction is not exhaustive.

Do not represent the current approval reference field as a complete owner-approval system.

### P1 — PTY contention and subprocess environment

- PR #11 resolved manager-wide lock contention with per-session read/write locks and lifecycle-safe disposal.
- PR #12 now bounds nonblocking PTY writes with a configurable deadline and explicit `session_write_backpressure_timeout` failure. Regression coverage verifies a blocked write cannot wait indefinitely.
- PR #12 replaces `env=None` for Native Terminal, persistent PTY sessions and tracked jobs with a shared explicit allowlist (`PATH`, `HOME`, `PREFIX`, `TMPDIR`, `LANG`, `LC_ALL`, `TERM`, plus the selected shell path). Bridge credentials and common interpreter/loader injection variables are not forwarded. Termux shell startup files may still initialize the interactive user environment; verify this behavior on-device before production deployment.
- Process-group cleanup does not provide full descendant containment. Resource quotas, detached-child handling, checkpoint/recovery and safe package-manager cancellation remain incomplete.

### P1 — MCP SDK compatibility

- PR #13 upgraded the optional dependency pin to `mcp==2.3.0` and migrated both local stdio and OAuth Streamable HTTP adapters to `MCPServer`.
- Gateway transport options now live on `streamable_http_app()` rather than the server constructor, matching SDK v2. The stdio integration tests now use snake_case result fields (`is_error`).
- Main CI run #50131531646 passed the Python 3.11–3.14 matrix and real stdio interoperability on the upgraded SDK. Production OAuth provider configuration and ChatGPT client identity/mTLS verification remain separate open requirements.

### P1 — Remote production readiness

- The relay and gateway are code prototypes, not a deployed production service.
- OAuth code/PKCE and client identification are delegated to an external provider; the provider is not configured here.
- OpenAI-managed MCP client mTLS identity verification is not implemented.
- Pairing QR/local owner UX, key rotation and production revocation operations need completion and review.
- Device-side signed proofs, local client grants and replay checks are present, but a harmless read-only end-to-end Android request has not been accepted on the merged main revision.
- No public listener should be started on the phone. The device agent is outbound-only; hosted service deployment must retain TLS and secret-management controls.

### P1 — Native APT provenance remains blocked

The Native APT resolver simulates candidate versions/dependencies and observes download/storage estimates without mutating packages. The signed InRelease verifier and Release index-hash verifier are separate primitives; the dependency resolver does not yet bind the full active source → exact InRelease → signed Packages index → complete dependency solution chain into the canonical plan digest.

Every plan therefore remains `approval_eligible=false` with `cryptographic_repository_provenance_not_attested`. There is no package installer. Do not remove this blocker, issue approval or install packages until:
1. active source stanzas and index targets map unambiguously to exact repository metadata;
2. the InRelease signature validates against an owner-approved Termux keyring and pinned fingerprint;
3. the exact cached index bytes/size match the signed Release SHA256 row;
4. every package in the complete simulated dependency solution is tied to that verified index/source;
5. real Termux cache compression and filename semantics are validated on-device.

The real device's approved keyring paths and signer fingerprints have not been supplied. Never guess or silently trust them.

### P2 — Quality and release gaps

Current CI has no enforced formatter/linter, static typing, coverage threshold, SAST, secret scan, or dependency vulnerability gate. No license has been selected, no release is published, and legal/security drafts still need owner/operator details and review. Main and all listed branches are unprotected.

## 5. New finding fixed on the post-merge audit branch

A second-pass review found a time-of-check/time-of-use gap in `native_apt_index.verify_release_index_hash()`: it verified the InRelease signature, then reopened the path and parsed the Release SHA256 rows without proving the second read contained the same bytes as the signed file. A concurrent file replacement could make the index verifier consume a different Release payload from the one that passed signature verification.

The audit branch now:
- reads the Release bytes used for parsing;
- hashes those exact bytes;
- requires equality with the digest returned by the signature verifier;
- fails closed with `inrelease_changed_after_signature_verification` on mismatch;
- adds a regression test that swaps the Release file after the verifier returns.

This fix was merged in PR #8 and passed CI on the subsequent main run. The dependency planner remains blocked for the separate reason that the complete active source → exact InRelease → signed Packages index → dependency-solution chain is not wired into the canonical plan digest.

## 6. Documentation reconciliation

PR #8 and PR #9 also:
- updates the roadmap to reflect PR #1–#6 merged and the Ternux-first baseline;
- corrects the Android acceptance runbook, which previously called Ternux optional;
- labels the owner-reported device run as pre-merge historical evidence;
- updates README and testing documentation to cite main CI run #544;
- marks the earlier repository audit documents as historical pre-merge snapshots.

## 7. Recommended next implementation sequence

1. Coordinate an upstream Ternux no-shared-storage execution option; until then, keep AI-controlled guest execution disabled.
2. Build the versioned Ternux guest execution adapter and explicit Native-host vs Ternux-managed guest routing once the safe upstream contract exists.
3. Complete mandatory-base onboarding and full toolset qualification; retain unknown/unqualified capability states.
4. Complete local Android owner confirmation and immutable approval binding before any package installation.
5. Only then complete Native/guest dependency provenance, tracked install jobs, cancellation and post-install verification.
6. Continue process containment and Android PTY/device acceptance; subprocess environment allowlisting and bounded PTY write backpressure are merged in PR #12.
7. Complete production OAuth/PKCE/CIMD/mTLS, owner pairing/revocation UX, and end-to-end device acceptance.
8. Add quality/security CI gates, protect `main`, select a license and complete release/legal readiness.
9. MCP SDK v2 migration is merged in PR #13; continue monitoring upstream compatibility and SDK changes.

## 8. Explicit non-actions

No device command was run, no Android key was created, no Full Access grant was enabled, no package was installed or removed, no Ternux/guest/service/display was started or restarted, no relay was deployed, no reboot occurred, and no shared-storage/SD-card scan was performed.
