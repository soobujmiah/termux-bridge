# Installation and Deployment Model

**Status:** Device-local CLI controls and local MCP stdio are implemented on the feature branch. Owner-reported Native Termux validation: MCP SDK installed and 169 base tests passed. Ternux-first modular installation is an owner-approved product direction; installer implementation and end-to-end acceptance remain pending.

## Installation principle

**Mandatory Foundation · Optional Capabilities · On-demand Expansion.**

Ternux is mandatory as Bridge's environment-management foundation, but a complete Ternux desktop is not mandatory. The desired baseline is Native Termux + Ternux base management CLI + Termux Bridge Core. GUI, PRoot guests, guest desktops, GPU workloads, NPU runtimes and root-aware extensions remain independently optional.

See the Ternux-first Modular Installation Profile and Ternux Integration Contract.

## Device target

- Native Termux: mandatory host/control plane; standard operation requires no root.
- Ternux base CLI: mandatory environment-management interface.
- Native CLI/development tools: user-selected.
- Native GUI: optional.
- PRoot guest CLI: optional and selected per distro.
- PRoot desktop/X11/audio: optional where supported.
- GPU/compute workloads: optional and evidence-gated.
- NPU/HTP/QNN: future optional extensions; experimental until qualified.
- Root: optional advanced integration only when documented by Ternux and explicitly approved.

## Bootstrap sequence

1. Run read-only Native Termux preflight (Android API/ABI, Termux source/version, runtime and disk availability).
2. Detect Ternux (tx/ternux) and inspect version, health and documented capabilities.
3. Reuse a healthy existing Ternux installation without reinstalling or overwriting it.
4. If Ternux is absent, present its official installation route and disclose the actual profile and footprint before asking permission.
5. Require the Ternux base CLI to pass documented version/help/health checks.
6. Do not silently install a full desktop merely to obtain the management CLI.
7. Install Bridge Core from a verifiable release.
8. Offer independent optional capability groups with dependencies, target environment, expected changes and size estimates where known.
9. Run self-tests and local MCP protocol checks.
10. Keep Safe mode by default. Full Native Terminal access remains a separate local owner grant.
11. Configure pairing, OAuth and remote connectivity only after security and provider feasibility gates pass.

## Current prerequisite gap

The inspected Ternux source installer documents a base desktop installation of approximately 4–4.6 GB, including a default Debian desktop profile. Its inspected public interface does not expose a distinct minimal management-CLI-only/no-guest/no-GUI installation mode. The intended lightweight mandatory Ternux foundation therefore cannot yet be promised. A Ternux-owned minimal host/CLI profile (or separately distributable supported base CLI) is required. Bridge must not copy Ternux internals, scrape private files or silently install the full desktop. Until the supported minimal profile exists, disclose the current footprint and ask before invoking the documented full installer.

## Optional MCP SDK dependency on Native Termux

The Core package deliberately keeps the MCP SDK optional. On Android/Termux, the SDK dependency chain includes pydantic-core, a Rust/PyO3 native extension. PyPI source distributions may trigger a local Rust build, and ordinary Linux wheels are not compatible with Android's Bionic libc.

The MCP dependency tree also includes rpds-py through jsonschema. On the tested CPython 3.14 / arm64-v8a environment, install the Android wheel from Flet's index first:

\`\`\`sh
python -m pip install --index-url https://pypi.flet.dev --only-binary=rpds-py 'rpds-py==2026.9.1'
\`\`\`

Then install the pinned MCP extra with TUR available for Android pydantic-core wheels:

\`\`\`sh
python -m pip install --extra-index-url https://termux-user-repository.github.io/pypi/ -e '.[mcp]'
\`\`\`

These are third-party binary-wheel sources, not the official Termux repository. They affect only the active Python environment and do not create a Keystore key, enable Full Access, start services or change Android permissions.

Verify:

\`\`\`sh
python -m pip show mcp pydantic pydantic-core rpds-py
python -c "import mcp, pydantic_core, rpds; print('MCP SDK native dependencies import OK')"
PYTHONPATH=src python -m unittest discover -s tests -v
\`\`\`

Do not install a Linux manylinux wheel on Termux, run an unverified curl-pipe-bash installer, or install Rust as an improvised workaround.

## ChatGPT onboarding

Do not instruct users to connect a custom MCP server from the ChatGPT Android app. The public ChatGPT App/Plugin route must be validated against Free/Go accounts and Android surfaces; do not assume private custom-MCP workspace access.

## Safety and recovery

Full Access is a broad local owner grant and remains disabled by default. It does not grant root or bypass Android's sandbox. Shared storage is not scanned implicitly. Installer must support dry-run, idempotency, checksums/signature verification, backup, rollback and uninstall. Never overwrite user configuration without consent.

Uninstall removes only Bridge-owned files/state and preserves Ternux, guests, workspaces and unrelated packages.
