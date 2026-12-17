# Ternux Integration Contract

**Status:** Ternux-first modular integration decision; runtime implementation and device qualification pending.

## Ownership boundary

Native Termux is Bridge's host/control plane. Ternux is the mandatory environment-management foundation, while its guest, desktop, GUI, GPU and workload components remain independently optional. Ternux exclusively owns PRoot guests, desktop profiles, display lifecycle, GPU configuration and Ternux-managed services. Bridge is an integration client, not a parallel manager.

The required baseline is the Ternux management CLI plus Bridge Core. A PRoot guest, desktop, X11, GPU workload, NPU runtime and root access are not required for baseline CLI use.

See Ternux-first Modular Installation Profile for the full contract and current minimal-installer gap.

## Read-only discovery

Use documented commands supported by the installed release: tx --version, tx --help, tx status, tx distro list, and documented JSON capability/guest/display snapshots. Validate schema_version and maintain fixtures for tested releases. Check installed CLI help before relying on commands such as GPU diagnostics. Commands with lifecycle or installation effects are mutating even if their names look administrative.

## Modular capability model

- Ternux base CLI: mandatory.
- Native Termux CLI/development tools: user-selected.
- Native GUI: optional.
- PRoot guest CLI: optional.
- PRoot desktop/X11/audio: optional and independent from guest CLI where Ternux supports it.
- GPU/graphics workloads: optional and independently verified.
- NPU/HTP/QNN: future optional extension; experimental until qualified.
- Root-aware operations: optional, separately authorized; never required by baseline.

Bridge presents missing capabilities as recommendations, not silent installs. A task requiring a missing capability produces an install proposal with target environment, Ternux operation, dependencies, expected changes, privilege level and known footprint. After explicit approval, Bridge delegates to Ternux, then re-discovers and verifies capabilities.

## Current Ternux minimal-install gap

The inspected Ternux source installer currently documents a base desktop install around 4–4.6 GB and defaults to a Debian desktop profile. Its optional workload groups are selectable, but the inspected installer interface does not expose a dedicated management-CLI-only / no-guest / no-GUI mode. Bridge must not silently run the full desktop installer or duplicate Ternux internals to work around this. A Ternux-owned minimal host/CLI profile is required before Bridge can promise lightweight onboarding.

## Guest execution

Use the documented form tx distro exec NAME -- COMMAND [ARG ...]. Environment identity must be explicit. Do not silently start a stopped guest or install PRoot. Do not infer a CLI-only guest capability unless the installed Ternux release documents it.

## Display and GPU

Query display state before work. A stale session record or open socket does not prove a healthy display. Never stop a display Bridge did not start and own. Do not duplicate Ternux GPU/desktop setup. GPU presence is not proof of acceleration; record the actual renderer/backend and representative workload evidence.

## Root and NPU

Bridge's baseline is unrooted. Never invoke su or request root by default. A future root-aware feature must be documented by Ternux, independently selected and confirmed locally. NPU/HTP/QNN remains unavailable or explicitly experimental until Ternux qualifies the device/runtime/backend combination.

## Compatibility

Maintain a matrix of Bridge version, tested Ternux version and schema versions. Unknown schemas fail closed. Missing public interfaces mean unsupported integration; do not scrape internals, infer hidden commands or vendor Ternux implementation code.
