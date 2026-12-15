# Privacy Policy Baseline

**Status:** Engineering baseline, not final legal policy. Legal review is required before public service launch.

## Data minimization

Process only data required for the user's explicit request. Do not scan shared storage, SD cards, unrelated directories, or other Android apps' private data by default.

## Local mode

In local-only mode, requests/results should remain on device and local client except where that client sends data to its own service. Bridge telemetry is off by default.

## Remote mode

Disclose exactly what traverses the relay. Potential categories include account/device pairing identifiers, authentication/session metadata, tool names and structured arguments, execution status and bounded results, and security/operational audit metadata.

Avoid routing file contents through relay unless necessary. Define retention periods before launch.

## Sensitive information

Never log passwords, tokens, private keys, pairing secrets, or unrestricted environment variables. Redact secrets from errors/output. Warn users before potentially sensitive file contents are sent to a cloud AI client.

## User controls

Users can inspect paired clients/devices, revoke pairing, disconnect remote access, inspect and clear locally retained job history where safe, choose local-only mode, and select workspace roots and permission mode.

## Public release requirements

Replace this baseline with a complete policy identifying operator/contact, data categories, purposes, legal basis where applicable, processors, retention, security, user rights, international transfers, and deletion procedures.
