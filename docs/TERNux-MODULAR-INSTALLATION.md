# Ternux-first Modular Installation Profile

**Status:** Owner-approved product direction; runtime implementation and device qualification pending.

## Decision

The current, full supported Ternux installation is the mandatory computing foundation for Termux Bridge. Its existing Debian/desktop and professional/educational toolset is intentional baseline capacity, not an optional oversized profile to be reduced for Bridge.

A user choosing ChatGPT-driven local computing is expected to provision the storage and resources needed for that workload. Bridge must communicate actual disk requirements and check available space before installation; it must not optimize Ternux by removing its current baseline components.

**Mandatory Ternux Computing Base · Optional Extensions · On-demand Expansion**

Bridge does not ask Ternux to create a minimal Native-only shell, management-CLI-only profile, or reduced base installation. Ternux remains a standalone project and may evolve independently. Bridge must adapt through a stable public integration contract and runtime capability discovery rather than depending on Ternux's internal file layout or duplicating its implementation.

## Component model

| Component | Requirement | Purpose |
|---|---|---|
| Native Termux host | Mandatory | Android sandbox and package/runtime host |
| Current supported Ternux base installation + management CLI | Mandatory | Full local computing environment and sole owner of Ternux lifecycle |
| Bridge Core | Mandatory | Policy, approvals, jobs, audit, adapters |
| Ternux-provided professional/educational base toolset | Part of mandatory base | General-purpose development, learning and computing workloads |
| Additional native development tools | Optional | Tools not already included in the current Ternux base |
| Additional PRoot guest distributions | Optional | Extra isolated environments where supported |
| Additional guest desktop/X11/audio components | Optional | Additional GUI/display capabilities where supported |
| GPU/graphics workloads | Optional, evidence-gated | Verified acceleration and workload dependencies |
| NPU/HTP/QNN | Future optional; experimental until qualified | Device/backend-specific acceleration |
| Root-aware extensions | Optional, explicit | Only if Ternux documents a supported workflow |

The Ternux base may already include a guest, desktop, or toolset. Bridge must detect and report what is actually present rather than reinstalling, duplicating, or treating bundled baseline components as optional add-ons.

## Installation contract

The Bridge installer must:

1. Run read-only Native Termux preflight, including ABI, runtime and available disk space.
2. Detect an existing Ternux installation and inspect its version, health and capabilities.
3. Reuse a healthy installation; never reinstall or overwrite it unnecessarily.
4. If Ternux is missing, present the official current Ternux installation route, its actual profile, expected download/install footprint and required free space; obtain explicit approval.
5. Install the current supported Ternux base as documented by Ternux. Do not request or implement a smaller profile for Bridge.
6. Require documented Ternux health and management-interface checks to pass.
7. Install Bridge Core only after the Ternux foundation is available.
8. Offer additional independently supported capabilities separately, with dependencies, target environment, expected changes and size estimates where known.
9. Preserve Ternux as the sole owner of its guests, desktop/display lifecycle, GPU configuration and managed services.

The base is a meaningful local-computing environment. A small free-space check is not a substitute for communicating the full installation requirement. Do not assume a fixed 5–10 GB limit; report Ternux's current published/observed requirement and reserve additional workspace capacity based on the requested workload.

## Future Ternux compatibility: adapt, do not fork

Ternux is expected to evolve independently. Bridge must avoid coupling its core logic to one Ternux release's internal implementation.

Use a layered integration design:

1. **Stable public contract first:** consume documented CLI commands and, when Ternux exposes them, machine-readable capability/status manifests with explicit schema versions.
2. **Capability-driven behavior:** decide what is possible from discovered capabilities, not hard-coded assumptions about a particular desktop, guest name, package list or directory layout.
3. **Versioned adapters:** isolate Ternux-specific command and schema translation behind a small adapter interface. Keep Bridge's task, approval, policy and MCP layers independent of Ternux versions.
4. **Compatibility negotiation:** detect Ternux version and interface/schema version at startup. Select a tested adapter for supported contracts.
5. **Safe unknown-version behavior:** if the public contract is compatible, continue using discovered capabilities. If a breaking/unknown contract prevents safe interpretation, report the incompatibility and use read-only mode; never guess mutating commands.
6. **Fixtures and contract tests:** maintain captured, sanitized outputs for supported Ternux interface versions. Test missing fields, additive fields, unknown capabilities, deprecated commands and breaking schema changes.
7. **No private coupling:** do not parse internal files, scrape private implementation details, copy Ternux code, or depend on undocumented paths.
8. **Upstream change isolation:** when Ternux preserves its published compatibility contract, routine internal changes should require no Bridge changes. If Ternux deliberately breaks that public contract, only the isolated adapter should need updating, not the whole plugin.

No integration can safely promise automatic compatibility with arbitrary breaking upstream changes. The goal is to make compatible Ternux evolution transparent and isolate unavoidable breaking changes to the adapter layer.

## Optional capability groups

- Additional native development tools not already included in the base.
- Additional guest distributions and isolated environments.
- Extra guest GUI/display/audio components where Ternux supports independent selection.
- GPU/graphics/compute paths, installed and advertised only with evidence.
- AI/NPU: CPU/Vulkan where supported; NPU/HTP/QNN hidden or marked experimental until device qualification.
- Root-aware extensions: separate opt-in; no automatic root escalation and no root requirement for standard operation.

If a task needs a missing capability, Bridge explains why, identifies the target environment, shows dependencies, expected changes, privilege level and known disk requirement, asks permission, delegates to Ternux, then re-discovers and verifies the capability. Declining must leave the existing environment usable.

## Runtime discovery and truthfulness

Distinguish detected from installed, installed from healthy, available from verified, Native from named guest, CLI from GUI, GPU presence from verified acceleration, and experimental NPU from release-qualified support. Do not advertise a capability as usable based only on package presence.

No additional guest, service, root action or package installation starts implicitly. Existing components are not removed or modified to make the environment appear more modular.

## Shared-storage execution boundary

Bridge's default policy denies shared Android storage and SD-card access. The current upstream `tx distro exec NAME -- COMMAND` path calls Ternux's guest login helper, which automatically binds `/sdcard` when available. Therefore this command is not safe to expose to an AI-controlled shell yet, even though the CLI syntax is documented.

Guest execution remains disabled until Ternux publishes and tests an explicit no-shared-storage execution option, or a separate narrowly scoped storage grant is implemented and approved. Bridge must not work around this by calling `proot-distro login` directly, must not enumerate shared storage during discovery, and must not treat Android storage permission as owner consent for AI access.

## Root and NPU boundaries

Standard operation is unrooted. Bridge never invokes su or requests root by default. Any future root-aware feature must be documented by Ternux, separately selected and confirmed locally.

NPU support is an extension point, not a current capability claim. A provider is advertised only after device/runtime/backend detection and representative workload correctness, stability and performance evidence. Experimental HTP/QNN paths remain experimental until qualified.

## Acceptance criteria

- Fresh Bridge onboarding installs/reuses the current supported Ternux base, not a newly invented minimal profile.
- Existing Ternux installations are detected and reused.
- Disk requirements are checked and disclosed before installation.
- Bridge's core behavior is independent of Ternux internal paths and package composition.
- Compatible Ternux releases are handled through capability discovery and the adapter contract.
- Breaking/unknown interfaces fail safely without guessed mutations.
- Additional guest, GUI, GPU and AI/NPU capabilities remain optional where supported.
- Missing capabilities generate a permissioned install proposal.
- Bridge never duplicates Ternux lifecycle or graphics management.
- Root is never requested by default.
- Tests cover existing/missing Ternux, supported/unknown interface versions, absent optional capabilities, declined/failed installation and post-install discovery.

## Source references

- Ternux CLI: https://github.com/soobujmiah/ternux/blob/main/docs/CLI.md
- Ternux installation: https://github.com/soobujmiah/ternux/blob/main/docs/INSTALLATION.md
- Ternux installer: https://github.com/soobujmiah/ternux/blob/main/install.sh
