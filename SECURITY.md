# Security Policy

## Supported versions

Security fixes are currently developed on the `feature/phase-1-native-core` branch. There is no stable release yet.

See [Security Disclosure Draft](legal/SECURITY-DISCLOSURE-DRAFT.md) for the intended private reporting process. A monitored security contact still needs to be configured.

## Reporting a vulnerability

Please do not disclose suspected vulnerabilities in public issues or pull requests.

Use GitHub's private vulnerability reporting or a private security advisory for this repository, if enabled. Include the affected commit, reproduction steps, impact, and any relevant logs with secrets and personal data removed.

If private reporting is unavailable, contact the repository owner through a private GitHub channel before sharing technical details.

## Scope and current limitations

Termux Bridge is pre-release software. The current Phase 1 implementation is not a production remote execution service. In particular, the in-memory authentication and relay broker prototypes must not be exposed as public network endpoints.

Do not use this project to expose an unrestricted shell, bypass Android sandbox boundaries, or access shared storage without explicit owner authorization.
