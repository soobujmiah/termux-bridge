# Device Identity with Android Keystore

**Status:** Adapter and local CLI implemented; actual device validation pending.

## Why

The remote relay needs a stable per-install device identity without storing a private signing key in a normal Termux file. Termux:API exposes Android's `AndroidKeyStore` provider through the `termux-keystore` command. The current API supports EC keys and reports whether a key is inside secure hardware.

## Requirements

- The Termux:API Android app and Termux package scripts must be installed from compatible signing sources.
- The `termux-keystore` command must be available (provided by the Termux API package).
- The Bridge uses P-256 ECDSA with SHA-256 (`ES256`).
- Private key material remains inside Android Keystore. The Bridge never exports it.
- The detailed key listing must contain `inside_secure_hardware`. Production pairing requires this to be `true`.
- A false value is not silently upgraded: it is a lower-assurance software-backed key and production pairing must remain disabled.

## Local commands

Inspect whether the default key exists:

```sh
termux-bridge device-identity status
```

Create the key only after the CLI confirmation:

```sh
termux-bridge device-identity init
```

The exact confirmation phrase is:

```text
CREATE TERMUX BRIDGE DEVICE KEY
```

The CLI returns public JWK metadata and the hardware-backed status. The private key is not printed or written to the repository. The CLI does not delete or rotate keys automatically.

## Implementation

- `TermuxKeystore.status()` calls `termux-keystore list -d`, validates the key metadata, and converts the P-256 public point to a public JWK.
- `TermuxKeystore.generate()` creates an EC 256-bit key using the default `secp256r1` curve.
- `TermuxKeystore.sign(payload)` sends bounded payload bytes to `termux-keystore sign <alias> SHA256withECDSA` and returns the DER-encoded ECDSA signature bytes.
- Production signing refuses a key unless Android reports `inside_secure_hardware=true`.
- No private key is accepted from MCP tool arguments; identity initialization is local CLI-only.

## Important caveats

- `inside_secure_hardware=true` indicates Android reports secure hardware backing; it does not by itself prove StrongBox specifically.
- Hardware backing, key generation, signature interoperability, and Termux:API compatibility must be checked on the actual phone.
- The adapter is used by the outbound device polling agent to sign relay proofs and responses. The local `status` and `init` commands themselves do not make network requests.
- Do not run `init` until the owner is ready to create a device identity key.

## Upstream references

- Termux:API Keystore implementation: https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/KeystoreAPI.java
- Termux API command wrapper: https://github.com/termux/termux-api-package/blob/master/scripts/termux-keystore.in
- Termux:API installation and matching-signature requirement: https://github.com/termux/termux-api
