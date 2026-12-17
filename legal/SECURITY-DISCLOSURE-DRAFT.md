# Security Disclosure Policy

**Status:** Draft. Configure a monitored security contact and response process before public release.

## Reporting

Report suspected vulnerabilities privately to the project maintainer through a verified security contact configured for the repository. Do not publish exploit details, credentials, private keys, or device identifiers in public issues.

## What to include

- A concise description and impact.
- Affected release, branch, or commit.
- Reproduction steps using a test environment and non-sensitive data.
- Any relevant logs with tokens, command output, personal data, and device identifiers removed.

## Response expectations

The maintainer should acknowledge a report, assess severity, coordinate a fix, and agree on disclosure timing with the reporter. Do not promise response times until a staffed security process exists.

## Scope

In-scope components include the MCP gateway, OAuth resource verifier, relay API, device polling agent, device identity, replay protection, local policy enforcement, and release pipeline.

## Safe harbor

Security testing must be limited to systems you own or have explicit authorization to test. Do not access or alter another user's device or data.
