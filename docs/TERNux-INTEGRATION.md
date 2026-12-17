# Ternux Integration Contract

**Status:** Ternux-first modular integration decision; runtime implementation and device qualification pending.

## Ownership boundary

Native Termux is Bridge's host/control plane. The user's existing supported Ternux installation is the mandatory environment-management foundation. Bridge integrates with Ternux as it exists; it does not require or propose a separate lightweight Native-only shell, reduced base profile, or new Ternux base-shell project.

Ternux exclusively owns its installation model, PRoot guests, desktop profiles, display lifecycle, GPU configuration and Ternux-managed services. Bridge is an integration client, not a parallel manager.

Bridge Core is mandatory. Additional distributions, guest desktops, X11/audio components, GPU workloads, NPU runtimes and root-aware operations remain optional when the installed Ternux release supports independent selection.

## Read-only discovery

Use documented commands supported by the installed release: tx --version, tx --help, tx status, tx distro list, and documented JSON capability/guest/display snapshots. Validate schema_version and maintain fixtures for tested releases. Check installed CLI help before relying on commands such as GPU diagnostics. Commands with lifecycle or installation effects are mutating even if their names look administrative.

## Modular capability model

- Existing supported Ternux installation and management CLI: mandatory foundation.
- Bridge Core: mandatory.
- Native Termux CLI/development tools: user-selected.
- Additional PRoot guest distributions: optional.
- Guest desktop/X11/audio additions: optional where independently supported.
- GPU/graphics workloads: optional and independently verified.
- NPU/HTP/QNN: future optional extension; experimental until qualified.
- Root-aware operations: optional, separately authorized; never required by baseline.

The current Ternux installation footprint is accepted as part of Ternux's own installation model. Bridge must report the actual profile and known disk requirement before a fresh install, but must not demand that Ternux create a smaller profile.

Bridge presents optional missing capabilities as recommendations, not silent installs. A task requiring a missing capability produces an install proposal with target environment, Ternux operation, dependencies, expected changes, privilege level and known footprint. After explicit approval, Bridge delegates to Ternux, then re-discovers and verifies capabilities.

## Ternux installation boundary

Do not implement a minimal host/CLI-only Ternux mode, shrink the current Debian/desktop installation, or create a separate Native base-shell project. Do not copy Ternux internals, duplicate its installer, or assume undocumented commands. Use only the supported installation and management interfaces of the installed Ternux release.

## Guest execution

Use the documented form tx distro exec NAME -- COMMAND [ARG ...]. Environment identity must be explicit. Do not silently start a stopped guest or install an additional guest. Do not infer a CLI-only guest capability unless the installed Ternux release documents it.

## Display and GPU

Query display state before work. A stale session record or open socket does not prove a healthy display. Never stop a display Bridge did not start and own. Do not duplicate Ternux GPU/desktop setup. GPU presence is not proof of acceleration; record the actual renderer/backend and representative workload evidence.

## Root and NPU

Bridge's baseline is unrooted. Never invoke su or request root by default. A future root-aware feature must be documented by Ternux, independently selected and confirmed locally. NPU/HTP/QNN remains unavailable or explicitly experimental until Ternux qualifies the device/runtime/backend combination.

## Compatibility

Maintain a matrix of Bridge version, tested Ternux version and schema versions. Unknown schemas fail closed. Missing public interfaces mean unsupported integration; do not scrape internals, infer hidden commands or vendor Ternux implementation code.
