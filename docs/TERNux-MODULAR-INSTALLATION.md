# Ternux-first Modular Installation Profile

**Status:** Owner-approved product direction; implementation and device qualification pending.

## Decision

Ternux is the mandatory environment-management foundation for Termux Bridge. A complete Ternux desktop is not mandatory.

**Mandatory Foundation · Optional Capabilities · On-demand Expansion**

The desired baseline is Native Termux + Ternux base management CLI + Bridge Core. No PRoot guest, graphical desktop, GPU workload, NPU runtime, or root access is required for baseline CLI operation.

## Installation profiles

| Component | Requirement | Purpose |
|---|---|---|
| Native Termux host | Mandatory | Android sandbox and package/runtime host |
| Ternux base CLI | Mandatory | Sole owner of environment discovery and lifecycle |
| Bridge Core | Mandatory | Policy, approvals, jobs, audit, adapters |
| Native development tools | Optional | User-selected languages, compilers, databases and build tools |
| Native GUI | Optional | Only for workflows requiring native graphical applications |
| PRoot guest CLI | Optional | Debian/Ubuntu/Kali/Alpine shell environments |
| PRoot desktop, X11, audio | Optional | GUI sessions for a selected guest |
| GPU/graphics workloads | Optional, evidence-gated | Verified acceleration and workload dependencies |
| NPU/HTP/QNN | Future optional; experimental until qualified | Device/backend-specific acceleration |
| Root-aware extensions | Optional, explicit | Only if Ternux documents a supported workflow |

## Ternux bootstrap contract

The Bridge installer must:

1. Run read-only Native Termux preflight.
2. Detect an existing Ternux installation and inspect its version, health and documented capabilities.
3. Reuse a healthy installation; never reinstall or overwrite it unnecessarily.
4. If Ternux is missing, present its official installation route and disclose the exact profile and known footprint before asking permission.
5. Require the Ternux management CLI to pass documented version/help/health checks.
6. Never silently install the full desktop merely to obtain the CLI.
7. Install Bridge Core only after the Ternux foundation is available.
8. Offer optional capability groups independently, with dependencies, target environment, expected changes and size estimates where known.
9. Allow optional capabilities to be installed later through Ternux's documented interfaces.
10. Preserve Ternux as the sole owner of guests, desktop/display lifecycle, GPU configuration and Ternux-managed services.

## Current minimal-install gap

The inspected Ternux source installer documents a base desktop installation of approximately 4–4.6 GB, including a default Debian desktop profile. It offers optional workload groups, but its inspected public installer interface does not expose a distinct management-CLI-only / no-guest / no-GUI installation mode.

Therefore, the intended lightweight mandatory foundation is not yet available as a verified Ternux installation profile. Bridge must not work around this by scraping private internals, copying Ternux scripts, or silently running the full desktop installer. A Ternux-owned minimal-host installation mode (or separately distributable supported base CLI package) is a prerequisite for lightweight onboarding and requires its own approved Ternux engineering work.

Until that exists, Bridge must disclose the current installer footprint and request consent before invoking the documented full installer. It must not claim that minimal Ternux installation is supported.

## Optional capability groups

- Native development: runtimes, compilers, Git, editors, databases and build tools.
- Native GUI: native graphical components only when selected workflows need them.
- Guest CLI: selected Ternux-managed guest without requiring a desktop, if supported by that Ternux release.
- Guest GUI: desktop, X11 and audio/display components only when requested.
- Graphics/compute: optional GPU route and workload-specific dependencies; renderer evidence reported separately.
- AI/NPU: CPU/Vulkan where supported; NPU/HTP/QNN hidden or marked experimental until device qualification.
- Root-aware extensions: separate opt-in; no automatic root escalation and no root requirement for standard operation.

Each group declares dependencies and effects. If a task needs a missing capability, Bridge explains why, shows the target environment and known footprint, asks permission, delegates installation to Ternux, then re-discovers and verifies the capability. Declining must leave the current environment usable and offer a CLI alternative where possible.

## Runtime discovery and truthfulness

Bridge consumes only documented Ternux interfaces. At minimum inspect the installed CLI's version/help and documented status/capability/guest/display snapshots. Validate schema_version; unknown schemas fail closed.

Distinguish detected from installed, installed from healthy, available from verified, Native from named guest, CLI from GUI, GPU presence from verified acceleration, and experimental NPU from release-qualified support.

Do not advertise GUI, GPU, NPU or a guest as usable based solely on package presence.

## On-demand workflow

1. ChatGPT requests a read-only capability snapshot.
2. Bridge identifies the missing capability and target environment.
3. Bridge presents an install plan: Ternux operation, dependencies, expected changes, privilege level, disk requirement and approximate size when known.
4. The user approves or declines.
5. Bridge delegates to the documented Ternux interface.
6. Bridge re-discovers capabilities and verifies the result.
7. The task proceeds only when the capability is verified.

No guest, GUI, service, root action or package installation starts implicitly.

## Root and NPU boundaries

Standard operation is unrooted. Bridge never invokes su or requests root by default. Any future root-aware feature must be documented by Ternux, separately selected and confirmed locally.

NPU support is an extension point, not a current capability claim. A provider is advertised only after device/runtime/backend detection and representative workload correctness, stability and performance evidence. Experimental HTP/QNN paths remain experimental until qualified.

## Acceptance criteria

- Fresh install reaches a supported CLI-only baseline without GUI or PRoot, once Ternux provides that profile.
- Existing Ternux installations are detected and reused.
- GUI, guest, GPU and AI/NPU components are independently optional.
- Missing capabilities generate a permissioned install proposal.
- Declining an optional install does not block unrelated CLI tasks.
- Bridge never duplicates Ternux lifecycle or graphics management.
- Root is never requested by default.
- Tests cover missing/existing Ternux, unsupported version/schema, absent optional capabilities, declined/failed installation and post-install discovery.
- Device acceptance records disk use, install time, selected packages, GUI/guest state and accelerator evidence.

## Source references

- Ternux CLI: https://github.com/soobujmiah/ternux/blob/main/docs/CLI.md
- Ternux installation: https://github.com/soobujmiah/ternux/blob/main/docs/INSTALLATION.md
- Ternux installer: https://github.com/soobujmiah/ternux/blob/main/install.sh
