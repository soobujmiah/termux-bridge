# Termux Bridge Privacy Policy (Draft)

**Status:** Engineering draft only. It is not legal advice and must be reviewed, completed with the actual operator identity and hosting details, and published at a stable HTTPS URL before public release.

**Effective date:** To be set before launch  
**Service operator:** To be identified before launch  
**Privacy contact:** To be configured before launch

## 1. What Termux Bridge does

Termux Bridge connects an authenticated ChatGPT/MCP client to a Native Termux environment on an Android device that the device owner has explicitly paired. Depending on the scopes granted by the account owner and the device owner, it can report device capabilities, preview local policy, run shell commands, and manage persistent terminal sessions.

The Android device remains the final execution and policy-enforcement point. Termux Bridge does not gain Android root privileges or bypass the Android application sandbox.

## 2. Information processed

Depending on enabled features, the service may process:

- **Account identity:** the subject identifier and scopes in an OAuth access token issued by the configured identity provider.
- **Device identity:** a device ID derived from the public portion of a P-256 signing key, public key metadata, device status, and connection timestamps.
- **Tool requests:** tool names, arguments, request identifiers, device/client identifiers, timestamps, and authorization decisions.
- **Tool results:** device inspection results, policy decisions, command output, terminal session output, and error status returned by the device.
- **Security metadata:** nonce/replay records, rate-limit events, grant/revocation state, and operational status.
- **Network metadata:** IP addresses and connection metadata may be processed by the hosting provider, reverse proxy, TLS terminator, and infrastructure logs according to their configuration.

The service should not request passwords, Android unlock credentials, private signing keys, or broad shared-storage scans. The device private key is generated and retained in Android Keystore and is not exported by the Bridge.

## 3. Data flow and access

- ChatGPT authenticates through the configured external OAuth identity provider.
- The MCP gateway validates access-token signature, issuer, audience, expiry, and required scope.
- The relay checks server-side client/device scopes.
- The Android agent independently checks the device-local client grant, durable replay ledger, and current Bridge Core policy before dispatch.
- The relay operator can see request arguments and returned results while routing and storing them. TLS protects transport links but does not hide data from the relay operator.
- The device owner can revoke local client grants and disable Native Full Access at any time.

## 4. Retention

Current software defaults are:

- Relay request arguments and bounded results: up to one hour after creation/expiry, subject to the relay database and backup configuration.
- Device-side replay records: accepted claims remain consumed; completed/interrupted/rejected records are retained for at least 30 days before eligible pruning.
- Device-side client grants and revocation records: retained until changed or the database is removed by the device owner.
- OAuth token retention: access tokens are verified in memory for each request; token issuance and refresh retention are controlled by the configured identity provider.
- Infrastructure logs and backups: retention depends on the deployment operator and hosting provider and must be documented before launch.

The operator must configure encrypted persistent storage, restrict database access, and apply the same retention policy to backups and replicas. Deleting a relay record does not necessarily delete provider logs or backups.

## 5. Security

The project uses HTTPS, OAuth resource-server token verification, P-256 device proof-of-possession, per-client/device scopes, device-local grants, durable replay protection, bounded request/result sizes, rate limits, and owner revocation controls.

No security design eliminates all risk. In particular, enabling Native Full Access permits arbitrary commands with the Termux app user's accessible permissions. Those commands may read, modify, or delete data accessible to Termux. The Bridge does not automatically scan shared storage, but an explicitly requested shell command may access it if Android permissions allow.

## 6. Third parties

The deployment may rely on:
- The external OAuth identity provider selected by the operator.
- The hosting, database, DNS, TLS, monitoring, and backup providers selected by the operator.
- ChatGPT/OpenAI as the MCP client and application platform.

Their respective privacy policies and terms apply to the information they process.

## 7. User and device-owner controls

Users may disconnect the MCP app or revoke OAuth access through the identity provider/ChatGPT interface. Device owners may revoke client grants with the local CLI, disable Native Full Access, stop the foreground agent, or revoke the device at the relay administrator interface.

## 8. Children and sensitive information

Termux Bridge is a developer/technical tool and is not designed for children. Do not send passwords, private keys, payment credentials, highly sensitive personal information, or data you are not authorized to process through terminal commands.

## 9. International transfers

The service operator must identify the hosting region, OAuth provider region, backup locations, and any cross-border transfers before public release.

## 10. Changes and contact

This policy may be updated as the product changes. Before launch, replace the placeholders above with the legal operator name, contact address, hosting regions, actual providers, and a monitored privacy contact.

**Privacy contact:** To be configured before launch.
