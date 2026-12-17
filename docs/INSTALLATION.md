# Installation and Deployment Model

**Status:** Device-local CLI controls and local MCP stdio are implemented on the feature branch. Owner-reported Native Termux validation: MCP SDK installed and 169 base tests passed. Ternux-first modular installation is an owner-approved product direction; installer implementation and end-to-end acceptance remain pending.

## Installation principle

**Mandatory Ternux Foundation · Optional Bridge Capabilities · On-demand Expansion.**

Ternux is the mandatory environment-management foundation. Bridge does not require Ternux to provide a separate lightweight Native-only shell, a reduced installation profile, or a new base-shell project. Use Ternux's existing supported installation model and documented management CLI; do not redesign or shrink Ternux's current Debian/desktop installation to satisfy Bridge.

Bridge Core is installed on Native Termux and integrates with the existing Ternux installation. Capabilities beyond the supported Ternux foundation are exposed as independently selectable options wherever Ternux supports them.

See the Ternux-first Modular Installation Profile and Ternux Integration Contract.

## Device target

- Native Termux: mandatory host/control plane; standard operation requires no root.
- Existing supported Ternux installation and management CLI: mandatory foundation; do not create a parallel minimal shell.
- Bridge Core: mandatory.
- Native CLI/development tools: user-selected.
- Native GUI and Ternux desktop/display features: use the existing Ternux-supported model; expose additional components as optional only where independently supported.
- PRoot guest CLI and additional guest distributions: optional where supported by Ternux.
- Additional guest desktop/X11/audio components: optional where supported.
- GPU/compute workloads: optional and evidence-gated.
- NPU/HTP/QNN: future optional extensions; experimental until qualified.
- Root: optional advanced integration only when documented by Ternux and explicitly approved.

## Bootstrap sequence

1. Run read-only Native Termux preflight (Android API/ABI, Termux source/version, runtime and disk availability).
2. Detect Ternux (tx/ternux) and inspect version, health and documented capabilities.
3. Reuse a healthy existing Ternux installation without reinstalling or overwriting it.
4. If Ternux is absent, present Ternux's official supported installation route, actual installation profile and known footprint; ask permission before installing.
5. Do not invent, build or require a separate minimal Native-only Ternux shell/profile.
6. Require the Ternux management CLI to pass documented version/help/health checks.
7. Install Bridge Core from a verifiable release.
8. Offer independently supported optional capability groups with dependencies, target environment, expected changes and size estimates where known.
9. Run self-tests and local MCP protocol checks.
10. Keep Safe mode by default. Full Native Terminal access remains a separate local owner grant.
11. Configure pairing, OAuth and remote connectivity only after security and provider feasibility gates pass.

## Ternux installation boundary

Bridge accepts Ternux's existing supported installation architecture, including its current Debian/desktop footprint where that is the official installation path. The previously considered separate lightweight management-CLI-only/no-guest/no-GUI profile is explicitly out of scope. Do not create a new Ternux base-shell project, shrink the existing Ternux installation, or duplicate its installer and lifecycle logic inside Bridge.

Bridge must disclose the actual current installer profile and known footprint before a fresh Ternux installation and obtain consent. This is ordinary installation transparency, not a blocker requiring Ternux to add a minimal profile.

## Optional MCP SDK dependency on Native Termux

The Core package deliberately keeps the MCP SDK optional. On Android/Termux, the SDK dependency chain includes pydantic-core, a Rust/PyO3 native extension. PyPI source distributions may trigger a local Rust build, and ordinary Linux wheels are not compatible with Android's Bionic libc.

The MCP dependency tree also includes rpds-py through jsonschema. On the tested CPython 3.14 / arm64-v8a environment, install the Android wheel from Flet's index first:

```sh
python -m pip install --index-url https://pypi.flet.dev --only-binary=rpds-py 'rpds-py==2026.9.1'
```

Then install the pinned MCP extra with TUR available for Android pydantic-core wheels:

```sh
python -m pip install --extra-index-url https://termux-user-repository.github.io/pypi/ -e '.[mcp]'
```

These are third-party binary-wheel sources, not the official Termux repository. They affect only the active Python environment and do not create a Keystore key, enable Full Access, start services or change Android permissions.

Verify:

```sh
python -m pip show mcp pydantic pydantic-core rpds-py
python -c "import mcp, pydantic_core, rpds; print('MCP SDK native dependencies import OK')"
PYTHONPATH=src python -m unittest discover -s tests -v
```

Do not install a Linux manylinux wheel on Termux, run an unverified curl-pipe-bash installer, or install Rust as an improvised workaround.

## ChatGPT onboarding

Do not instruct users to connect a custom MCP server from the ChatGPT Android app. The public ChatGPT App/Plugin route must be validated against Free/Go accounts and Android surfaces; do not assume private custom-MCP workspace access.

## Safety and recovery

Full Access is a broad local owner grant and remains disabled by default. It does not grant root or bypass Android's sandbox. Shared storage is not scanned implicitly. Installer must support dry-run, idempotency, checksums/signature verification, backup, rollback and uninstall. Never overwrite user configuration without consent.

Uninstall removes only Bridge-owned files/state and preserves Ternux, guests, workspaces and unrelated packages.
