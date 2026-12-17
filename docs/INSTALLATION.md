# Installation and Deployment Model

**Status:** Device-local CLI controls and local MCP stdio are implemented on the feature branch. Owner-reported Native Termux validation: MCP SDK installed and 169 base tests passed. Ternux-first installation and end-to-end acceptance remain pending.

## Installation principle

**Mandatory Ternux Computing Base · Optional Extensions · On-demand Expansion.**

The current full supported Ternux installation is mandatory for ChatGPT-driven local computing through Bridge. Its existing Debian/desktop and professional/educational toolset is intentional baseline capacity. Do not create a minimal Native-only shell, management-CLI-only profile, or reduced Ternux installation for Bridge.

Ternux remains independently maintainable. Bridge must adapt to compatible Ternux evolution through documented public interfaces, capability discovery and isolated versioned adapters—not internal paths or duplicated Ternux code.

See the Ternux-first Modular Installation Profile and Ternux Integration Contract.

## Device target

- Native Termux: mandatory Android host/control plane; standard operation requires no root.
- Current supported Ternux base installation and management CLI: mandatory local-computing foundation.
- Bridge Core: mandatory.
- Ternux's existing professional/educational toolset: part of the base, not an optional Bridge package group.
- Additional guests, environments and workload-specific tools: optional where supported.
- GPU/compute: optional and evidence-gated.
- NPU/HTP/QNN: future optional extensions; experimental until qualified.
- Root: optional advanced integration only when documented by Ternux and explicitly approved.

## Bootstrap sequence

1. Run read-only Native Termux preflight (Android API/ABI, Termux source/version, runtime and available disk space).
2. Detect Ternux and inspect version, health and documented public capabilities.
3. Reuse a healthy existing Ternux installation without reinstalling or overwriting it.
4. If Ternux is absent, present the official current installation route, actual profile, expected footprint and required free space; ask permission.
5. Install the current supported Ternux base as documented. Do not request a smaller Bridge-specific profile.
6. Verify Ternux through its documented public health/management interfaces.
7. Install Bridge Core from a verifiable release.
8. Offer independently supported additional capabilities with dependencies, target environment, expected changes and size estimates where known.
9. Run self-tests and local MCP protocol checks.
10. Keep Safe mode by default. Full Native Terminal access remains a separate local owner grant.
11. Configure pairing, OAuth and remote connectivity only after security and provider feasibility gates pass.

## Ternux compatibility

Use a version-independent Bridge core and a Ternux adapter boundary. Discover supported capabilities at runtime; select a tested adapter based on public interface/schema compatibility. Compatible additive Ternux changes should not require Bridge changes. Unknown breaking interfaces must fail safely rather than guessing commands. See `docs/TERNux-INTEGRATION.md`.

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
