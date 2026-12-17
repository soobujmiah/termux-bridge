# Android / Native Termux Acceptance Runbook

**Purpose:** collect the first real-device evidence for Termux Bridge without changing device state.

**Status:** Read-only preflight and the base unit suite have been executed by the owner on a Redmi Turbo 4 Pro / Native Termux environment. Hardware-backed key provisioning, PTY acceptance, and remote connectivity remain unverified.

## Safety boundary

The preflight script is read-only. It does not:

- create, delete, rotate, or export Android Keystore keys;
- enable Native Full Access or change the Bridge policy;
- scan shared storage, `/sdcard`, or an SD card;
- install or update packages;
- start, stop, or restart a service;
- open a network listener or contact a relay;
- reboot the device or change Android permissions.

Do not run `termux-bridge device-identity init` or `termux-bridge enable-native-full-access` as part of preflight. Those are separate owner-authorized actions.

## 1. Prepare the checkout

Use the repository branch being validated. If the project has not yet been installed into the active Termux Python environment, install the local package manually from the repository root:

```sh
python -m pip install -e .
```

This installs the CLI into the current Python environment. It does not install Android packages or enable device permissions.

## 2. Run the read-only preflight

From the repository root:

```sh
bash scripts/android-preflight.sh
```

The script reports:

- whether the shell looks like Native Termux;
- presence of `python`, `pkg`, `termux-keystore`, and `termux-bridge`;
- Android release, API level, and primary ABI when `getprop` is available;
- Bridge version, environment statuses, capability statuses, and warnings;
- whether the configured Bridge device-key alias exists, its algorithm/size, Android's hardware-backed report, and whether user authentication is required.

The script deliberately withholds the device ID and public JWK from its summary. It does not enumerate installed packages or shared-storage files.

A result of `READ_ONLY_CHECKS_PASSED` means only that these preflight commands completed. It does not mean the phone is paired, a hardware-backed key exists, or remote execution works.

## 3. Optional local test suite

After the preflight, run the repository's unit suite from the checkout:

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

Record the exact Python version and test summary. A host CI pass is not a substitute for this on-device run.

## 3.1 Owner-reported first device evidence (2026-12-17; pre-merge snapshot)

The owner ran the preflight and base unit suite on the Native Termux host and shared the output in the project conversation. This evidence predates the final PR #1–#6 merge into `main`; it is not acceptance evidence for the merged revision.

Environment:
- Android 16 / API 36; ABI `arm64-v8a`.
- Native Termux detected; Ternux CLI/environment also detected.
- Python 3.14.10.
- `termux-keystore` and `termux-bridge` commands were present.
- Bridge version 0.1.0.
- Native process, development-tools, and Termux capabilities reported available.
- Ternux capabilities (guests/displays) remain unverified.
- Configured alias `termux-bridge-device-v1` reported `available=false`; no key was created.

Unit test command:
```sh
python -m unittest discover -s tests -v
```

Owner-reported result: **169 tests passed, 6 skipped, 0 failures** in 4.496 seconds. The six skips were optional MCP SDK-dependent tests because the optional SDK was not installed in that environment. This is real-device execution evidence for the base Python suite, not evidence of Android Keystore signing, PTY behavior under Android lifecycle conditions, MCP SDK interoperability on-device, pairing, or remote connectivity.

The preflight and tests did not create a key, change permissions, enable Full Access, start/restart services, contact a relay, or reboot the device.

## 3.2 Optional MCP SDK integration test on Native Termux

The base suite intentionally skips tests that require the optional MCP SDK. Its dependency tree includes two Rust-backed native extensions. Install Android-compatible wheels explicitly rather than allowing pip to fall back to source builds.

First install `rpds-py` from Flet's Android binary package index, requiring a wheel:

```sh
python -m pip install --index-url https://pypi.flet.dev --only-binary=rpds-py 'rpds-py==2026.9.1'
```

Then install the project's pinned MCP extra with TUR available for the Android `pydantic-core` wheel:

```sh
python -m pip install --extra-index-url https://termux-user-repository.github.io/pypi/ -e '.[mcp]'
```

Flet's index and TUR are third-party binary package sources, not the official Termux repository. Both commands affect only the active Python environment and do not modify persistent pip configuration. They do not install Android packages, install Rust, create a device key, enable Native Full Access, start/restart services, access shared storage, or reboot the device.

Verify imports, then rerun the suite:

```sh
python -m pip show mcp pydantic pydantic-core rpds-py
python -c "import mcp, pydantic_core, rpds; print('MCP SDK native dependencies import OK')"
PYTHONPATH=src python -m unittest discover -s tests -v
```

Expected result: the six optional MCP SDK-dependent tests should run rather than skip. This is still local MCP SDK validation, not remote ChatGPT connectivity. If pip attempts to build either Rust-backed package from a source archive or reports no matching Android wheel, stop and share the complete error; do not install Rust or alter the system Python toolchain as an improvised workaround.

## 4. Device identity gate — do not initialize automatically

Inspect the existing alias only:

```sh
termux-bridge device-identity status
```

Expected outcomes:

- `termux-keystore` missing: preflight is incomplete; install or repair the matching Termux:API package manually before continuing.
- `available=false`: no Bridge key exists under the configured alias. This is a valid pre-pairing state.
- `available=true`, `inside_secure_hardware=true`, `user_authentication_required=false`: the device reports a candidate key that meets the current hardware/authentication gate. Signature interoperability still needs a separate test.
- software-backed, unknown hardware status, or user-authentication-required: do not pair the device for production relay use.

Key creation is a separate, irreversible identity-provisioning step until an explicit rotation/deletion workflow exists. Only after the owner approves that step should the following command be considered:

```sh
termux-bridge device-identity init
```

It asks for the exact phrase `CREATE TERMUX BRIDGE DEVICE KEY`. Do not run it as part of the read-only preflight.

## 5. What remains after preflight

The following are later acceptance gates and are not covered by this script:

1. Verify Termux and Termux:API were installed from compatible signing sources.
2. Confirm actual Android Keystore key hardware backing and ES256 signing/verification interoperability.
3. Validate Native Termux PTY behavior, process cleanup, and session isolation on the phone.
4. Configure the external OAuth authorization server and OpenAI client mTLS verification.
5. Deploy the HTTPS relay/gateway and register the device through a reviewed owner provisioning flow.
6. Run a harmless read-only end-to-end request before enabling any terminal scope.
7. Obtain separate explicit approval before enabling Native Full Access or remote terminal scopes.

The Android test plan keeps Native Termux as the required Android host and the current supported Ternux base installation as the mandatory computing foundation. Bridge must detect and reuse the existing Ternux base; it must not create a reduced Bridge-specific base or duplicate Ternux package, guest, desktop, display, or GPU management. Additional guest distributions, GUI/display components, GPU paths, and NPU/HTP extensions remain optional and capability-gated. This acceptance runbook is read-only: it must not install, start, stop, restart, or otherwise modify Ternux or any guest.

## 6. Evidence to share

Share only the redacted preflight summary, Android API level, Termux source/version, Python version, and unit-test summary. Do not post device IDs, public JWKs, bearer tokens, authorization headers, database contents, or terminal output containing personal data.

## Related commands

| Command | Effect |
|---|---|
| `termux-bridge inspect --json` | Read-only environment/capability discovery |
| `termux-bridge device-identity status` | Read-only inspection of the configured key alias |
| `bash scripts/android-preflight.sh` | Read-only summary of the above checks |
| `termux-bridge device-identity init` | Creates a persistent Android Keystore key; owner approval required |
| `termux-bridge enable-native-full-access` | Grants broad shell authority; owner approval required |
| `termux-bridge serve-device` | Starts the outbound relay agent; do not run before relay provisioning and explicit approval |
