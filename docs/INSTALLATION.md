# Installation and Deployment Model

**Status:** Device-local CLI controls and local MCP stdio are implemented on the feature branch. Native Termux base-suite validation has been reported by the owner; MCP SDK integration on Android remains to be verified.

## Device target

- Native Termux: required first host and control plane; no root.
- Debian PRoot: optional execution environment managed by Ternux.
- Relay/tunnel: optional connectivity service; not required for local Core tests.

## Planned setup

1. Preflight Android architecture, Termux source/version, runtime, storage, and Ternux version.
2. Perform read-only discovery only.
3. Show capabilities and missing dependencies without installing anything.
4. Present a pinned dependency plan, target environment, source, and expected changes.
5. Obtain explicit owner approval.
6. Install Bridge Core in Native Termux from a verifiable release.
7. Run self-test and local MCP protocol checks.
8. Keep the local configuration in Safe mode by default. If the owner deliberately wants full Native Termux shell access, run `termux-bridge enable-native-full-access` locally and type the confirmation phrase. Revoke it with `termux-bridge disable-native-full-access`. The local MCP server reads this owner-only configuration at startup and conditionally advertises `bridge.terminal.execute`.
9. Configure provider adapter/remote connectivity only after the ChatGPT integration feasibility gate is passed and user chooses the supported route.
10. Pair device and client explicitly; begin in Safe mode.

## Optional MCP SDK dependency on Native Termux

The Core package deliberately keeps the MCP SDK optional. On Android/Termux, the SDK's dependency chain includes `pydantic-core`, a Rust/PyO3 native extension. PyPI's source distribution may trigger a local Rust build, and ordinary Linux wheels are not compatible with Android's Bionic libc.

The MCP dependency tree also includes `rpds-py` through `jsonschema`. The first TUR-based install attempt confirmed that `pydantic-core` has a compatible Android wheel, but pip then tried to build `rpds-py` from source. Flet maintains a separate Android/iOS binary package index and currently publishes `rpds-py==2026.9.1` for CPython 3.14 / Android API 24 / arm64-v8a. Install that one native dependency from Flet's index first, requiring a wheel so pip cannot fall back to a source build:

```sh
python -m pip install --index-url https://pypi.flet.dev --only-binary=rpds-py 'rpds-py==2026.9.1'
```

Flet's index is a third-party binary-wheel source, not the official Termux repository. This command is limited to `rpds-py`; it does not change pip configuration or install a Rust toolchain. The wheel's Android ABI must match the device's CPython 3.14 / arm64-v8a environment.

For Native Termux, use the Termux User Repository (TUR) PyPI index for Android-compatible wheels while installing the project's pinned optional extra:

```sh
python -m pip install --extra-index-url https://termux-user-repository.github.io/pypi/ -e '.[mcp]'
```

This adds the TUR index for this command only; it does not modify the user's persistent pip configuration. TUR publishes Android-tagged `pydantic-core` wheels, including CPython 3.14 / Android API 24 / arm64-v8a. TUR is a community-maintained repository, not the official Termux package repository. The command installs Python dependencies into the active Python environment; it does not install Android packages, create a Keystore key, enable Full Access, or start a service.

Verify the resolved packages and native extension before running the MCP tests:

```sh
python -m pip show mcp pydantic pydantic-core
python -c "import mcp, pydantic_core; print('MCP SDK and pydantic-core imports OK')"
PYTHONPATH=src python -m unittest discover -s tests -v
```

Do not install a Linux `manylinux` wheel on Termux, run an unverified `curl | bash` installer, or install Rust solely to work around this dependency without a separate compatibility review. If pip still selects a source archive or fails to find a matching Android wheel, stop and share the complete error rather than changing the system Python toolchain.

## ChatGPT onboarding constraint

Do not instruct a user to connect a custom MCP server from the ChatGPT Android app: OpenAI currently documents custom MCP connections as web-only. The supported ChatGPT web route is subject to eligible Business or Enterprise/Edu workspace permissions. API-based integration is a separate application and billing path. See [ChatGPT integration reality](CHATGPT-INTEGRATION-REALITY.md).

## Safety and recovery

Enabling Full Access is a broad local owner grant: shell commands can modify or delete any data available to the Termux app UID, install packages, and change user-level processes. Do not expose it to untrusted clients. It does not grant root or bypass Android's sandbox. No public listener is enabled. Shared storage is not scanned implicitly; if Termux already has storage permission, arbitrary shell commands may reach it, so only access it when the owner explicitly requests it. Installer must support dry-run, idempotency, checksums/signature verification, backup, rollback, and uninstall. Never overwrite user configuration without consent.

Uninstall removes only Bridge-owned files/state and preserves Ternux, guests, workspaces, and unrelated packages.
