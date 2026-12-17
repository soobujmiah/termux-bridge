# Ternux-first Modular Installation Profile

**Status:** Owner-approved product direction; implementation and device qualification pending.

## Decision

Ternux's existing supported installation is the mandatory environment-management foundation for Termux Bridge. Bridge will not require Ternux to create a smaller Native-only base shell, a management-CLI-only profile, or a reduced Debian/desktop installation.

**Mandatory Ternux Foundation · Optional Bridge Capabilities · On-demand Expansion**

The existing Ternux installation model and its footprint are accepted. Bridge integrates with the installed Ternux CLI and delegates Ternux-owned operations to Ternux. Bridge Core is then installed on Native Termux.

## Component model

| Component | Requirement | Purpose |
|---|---|---|
| Native Termux host | Mandatory | Android sandbox and package/runtime host |
| Existing supported Ternux installation + management CLI | Mandatory | Environment-management foundation and sole owner of Ternux lifecycle |
| Bridge Core | Mandatory | Policy, approvals, jobs, audit, adapters |
| Additional native development tools | Optional | User-selected languages, compilers, databases and build tools |
| Additional PRoot guest distributions | Optional | Extra Debian/Ubuntu/Kali/Alpine environments where supported |
| Additional guest desktop/X11/audio components | Optional | GUI/display capabilities where independently supported |
| GPU/graphics workloads | Optional, evidence-gated | Verified acceleration and workload dependencies |
| NPU/HTP/QNN | Future optional; experimental until qualified | Device/backend-specific acceleration |
| Root-aware extensions | Optional, explicit | Only if Ternux documents a supported workflow |

The presence of a desktop or guest bundled by Ternux's existing supported installation does not make Bridge independently install or manage that component. Bridge reports the actual installed state and offers only capabilities that can safely be selected independently through documented Ternux interfaces.

## Ternux bootstrap contract

The Bridge installer must:

1. Run read-only Native Termux preflight.
2. Detect an existing Ternux installation and inspect its version, health and documented capabilities.
3. Reuse a healthy installation; never reinstall or overwrite it unnecessarily.
4. If Ternux is missing, present Ternux's official supported installation route, actual profile and known footprint; request permission before installation.
5. Never require or implement a separate minimal Native-only Ternux shell/profile.
6. Require the Ternux management CLI to pass documented version/help/health checks.
7. Install Bridge Core only after the Ternux foundation is available.
8. Offer independently supported optional capability groups with dependencies, target environment, expected changes and size estimates where known.
9. Allow supported optional capabilities to be installed later through Ternux's documented interfaces.
10. Preserve Ternux as the sole owner of guests, desktop/display lifecycle, GPU configuration and Ternux-managed services.

## Optional capability groups

- Native development: runtimes, compilers, Git, editors, databases and build tools.
- Additional guest distributions: selected Ternux-managed guests where supported.
- Guest GUI additions: desktop, X11 and audio/display components only when independently selectable and requested.
- Graphics/compute: optional GPU route and workload-specific dependencies; renderer evidence reported separately.
- AI/NPU: CPU/Vulkan where supported; NPU/HTP/QNN hidden or marked experimental until device qualification.
- Root-aware extensions: separate opt-in; no automatic root escalation and no root requirement for standard operation.

Each optional group declares dependencies and effects. If a task needs a missing capability, Bridge explains why, shows the target environment and known footprint, asks permission, delegates installation to Ternux, then re-discovers and verifies the capability. Declining must leave the current environment usable and offer a CLI alternative where possible.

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

No additional guest, GUI component, service, root action or package installation starts implicitly. Existing components are not removed or modified to make the environment appear more modular.

## Root and NPU boundaries

Standard operation is unrooted. Bridge never invokes su or requests root by default. Any future root-aware feature must be documented by Ternux, separately selected and confirmed locally.

NPU support is an extension point, not a current capability claim. A provider is advertised only after device/runtime/backend detection and representative workload correctness, stability and performance evidence. Experimental HTP/QNN paths remain experimental until qualified.

## Acceptance criteria

- Fresh Bridge install detects and uses Ternux's existing supported installation model without requesting a new minimal profile.
- Existing Ternux installations are detected and reused.
- Additional guest, GUI, GPU and AI/NPU capabilities are independently optional wherever supported by Ternux.
- Missing capabilities generate a permissioned install proposal.
- Declining an optional install does not block unrelated supported tasks.
- Bridge never duplicates Ternux lifecycle or graphics management.
- Root is never requested by default.
- Tests cover missing/existing Ternux, unsupported version/schema, absent optional capabilities, declined/failed installation and post-install discovery.
- Device acceptance records detected Ternux version, disk use, install time, selected optional capabilities and accelerator evidence.

## Source references

- Ternux CLI: https://github.com/soobujmiah/ternux/blob/main/docs/CLI.md
- Ternux installation: https://github.com/soobujmiah/ternux/blob/main/docs/INSTALLATION.md
- Ternux installer: https://github.com/soobujmiah/ternux/blob/main/install.sh
