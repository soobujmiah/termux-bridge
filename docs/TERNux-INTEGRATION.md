# Ternux Integration Contract

**Status:** Owner-approved product direction; runtime implementation and device qualification pending.

## Ownership boundary

Native Termux is Bridge's Android host/control plane. The current full supported Ternux installation is the mandatory local-computing foundation. Its existing Debian/desktop and professional/educational toolset is part of the expected baseline. Do not create a minimal Native-only shell, ask Ternux to shrink its base, or duplicate its installation and management logic.

Ternux remains a standalone project and owns its installation model, guests, desktop/display lifecycle, GPU configuration and Ternux-managed services. Bridge integrates through Ternux's documented public interfaces. Bridge Core is mandatory; additional environments and workload-specific extensions remain optional.

## Stable integration boundary

Bridge core must not depend on Ternux internal paths, package inventories, private files or implementation details. Use a layered adapter:

- Detect Ternux version and public interface/schema version.
- Discover capabilities at runtime through documented CLI/status interfaces and machine-readable manifests when available.
- Translate Ternux-specific details inside a versioned adapter; keep Bridge policy, task, approval and MCP layers version-independent.
- Use capabilities rather than assumptions about desktop names, guest names, package lists or directory layouts.
- Maintain compatibility fixtures and contract tests for supported public interface versions.
- Additive fields and unknown optional capabilities should not break discovery.
- Unknown or breaking interfaces must fail safely; never guess a mutating command. Continue read-only diagnostics where safe.
- If Ternux preserves its public compatibility contract, internal evolution should not require Bridge changes. If that public contract breaks, isolate the required update to the adapter.

Automatic compatibility with arbitrary breaking upstream changes cannot be guaranteed. The goal is stable-contract compatibility and minimal, localized updates.

## Read-only discovery

Use documented commands supported by the installed release: tx --version, tx --help, and the v3 manager snapshots `tx manager status --json`, `tx manager guests --json`, and `tx manager displays --json`. The v3 `tx manager capabilities` operation is a human-readable registry (do not assume it accepts `--json`). The registry documents `tx manager boot status` as a read-only query for Ternux manager autostart state. Bridge parses only an explicit “autostart is enabled/disabled” result; unrecognized or failed output remains unknown. This state is scoped to the Ternux manager service and is not evidence about Android companion-app installation or other Termux:Boot scripts. Enable/disable are mutating operations and require explicit owner approval. Companion apps such as Termux:Boot, Termux:API and Termux:Styling are Android packages, not necessarily CLI executables. Treat these as examples only when confirmed by the installed CLI help and the current public Ternux documentation; do not assume every release supports every command. Validate schema versions and maintain fixtures. Commands with lifecycle or installation effects are mutating even if their names look administrative.

## Capability model

- Current supported Ternux base installation + management CLI: mandatory.
- Bridge Core: mandatory.
- Additional guest distributions: optional.
- Additional GUI/display/audio components: optional only where independently supported.
- GPU/graphics workloads: optional and independently verified.
- NPU/HTP/QNN: future optional extension; experimental until qualified.
- Root-aware operations: optional, separately authorized; never required by baseline.

Bridge detects what's already included in Ternux's base and does not reinstall or duplicate it. For a missing optional capability, Bridge presents target environment, dependencies, expected changes, privilege level and known disk footprint; asks explicit permission; delegates to Ternux; then re-discovers and verifies.

## Guest execution

Use only the installed release's documented execution interface. The documented form `tx distro exec NAME -- COMMAND [ARG ...]` exists in the current CLI, but **Bridge must not expose it to AI-controlled or remote commands yet**.

The current Ternux implementation routes this command through `tnx_guest_login`, which adds a bind mount for `/sdcard` whenever that path is available on the Native Termux host. That behavior conflicts with Bridge's SD-card/shared-storage default-deny policy. A command-level approval does not make the implicit full shared-storage mount acceptable.

Guest execution remains blocked until the installed Ternux release advertises a documented, tested no-shared-storage mode. The proposed upstream contract uses:

```bash
tx distro exec NAME --no-shared-storage -- COMMAND [ARG ...]
```

Ternux advertises this as the exact human-readable feature identifier
`feature.guest_execution.no_shared_storage` in `tx manager capabilities`.
Bridge detects that identifier and reports storage isolation separately from
command execution. Detecting the feature does **not** enable execution: the
Bridge owner-approved argv-based guest execution adapter is still a separate
implementation gate.

Bridge must:
- default to no shared-storage access;
- never enumerate or scan `/sdcard` as part of preflight;
- never bypass Ternux by invoking `proot-distro login` directly;
- never silently start a stopped guest;
- pass command arguments as an argv array, not through host-shell interpolation;
- verify the installed Ternux version and exact execution contract before enabling guest execution;
- keep guest execution unavailable until local owner approval, bounded execution and audit controls are implemented.

Environment identity must remain explicit and guest execution must be separately owner-granted.

## Display and GPU

Query display state before work. A stale session record or open socket does not prove a healthy display. Never stop a display Bridge did not start and own. Do not duplicate Ternux GPU/desktop setup. GPU presence is not proof of acceleration; record the actual renderer/backend and representative workload evidence.

## Root and NPU

Bridge's baseline is unrooted. Never invoke su or request root by default. A future root-aware feature must be documented by Ternux, independently selected and confirmed locally. NPU/HTP/QNN remains unavailable or explicitly experimental until Ternux qualifies the device/runtime/backend combination.

## Safety

Do not implicitly install packages, start guests/services, alter display state, request root, or scan shared storage. No reboot or service restart without explicit approval.


## Shared-storage default-deny gate

The current upstream Ternux CLI's guest login path automatically binds the host's `/sdcard` when it is available. This is an upstream behavior, not a Bridge permission grant. Until an upstream no-storage option is available and contract-tested, Bridge reports guest execution as unavailable. No AI tool may infer consent from Termux's Android storage permission.
