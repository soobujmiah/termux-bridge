# Privacy and Data Handling Baseline

**Status:** Engineering baseline, not a final legal policy. Legal review required before public service launch.

## Data minimization

Process only data required for an explicit request. No shared-storage, SD-card, unrelated directory, or other app-private-data scanning by default. Workspace roots are user-selected.

## Local-only mode

Keep request processing and results on-device and within the local client where possible. The local AI client may independently transmit prompts/results to its own provider. Bridge telemetry is off by default.

## ChatGPT and cloud AI clients

When a user invokes Bridge through ChatGPT or another cloud AI client, tool arguments, selected file contents, command output, logs, and artifacts returned to that client may be transmitted to and processed by that provider under its terms and settings. Warn before returning sensitive contents. Bridge cannot promise that cloud-client traffic remains on the phone.

## Remote relay mode

Disclose exact categories crossing relay infrastructure, potentially including device/client identifiers, authentication/session metadata, tool names and arguments, job status, bounded output, artifact bytes when explicitly requested, and security audit metadata. Avoid routing file contents through relay unless needed. Define retention and operator access before launch.

## Secrets and logs

Never log passwords, tokens, private keys, pairing secrets, or unrestricted environment variables. Redact sensitive output. Keep credentials out of URLs and command-line arguments.

## User controls

Provide local-only mode, pairing inspection/revocation, remote disconnect, workspace selection, permission modes, job history controls, and explicit artifact sharing.

## Public launch requirements

Replace this baseline with a complete legal policy naming operator/contact, data categories, purposes, processors, retention, security, user rights, deletion procedures, and cross-border transfers.
