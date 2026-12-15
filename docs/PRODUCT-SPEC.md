# Product Specification

**Status:** Proposed baseline; owner review required before implementation.

## Purpose

Termux Bridge lets an AI client request computing tasks from a user's Android device. The device remains the execution environment and authority boundary. A conversational request must never imply unrestricted device access.

## Users and use cases

For Android/Termux users delegating development, diagnostics, builds, scoped file operations, and approved local workloads.

Supported use cases, subject to permission:
- Inspect Bridge and environment health.
- Run structured commands in an explicitly selected environment.
- Read or modify files inside approved workspace roots.
- Use Git and development toolchains.
- Query Ternux's documented guest, capability, and display status.
- Submit, inspect, and cancel Bridge-owned jobs.
- Run approved GPU/GUI workloads through a verified route.
- Install dependencies only after a plan, environment selection, and approval.

Out of scope:
- Android root access or privilege escalation.
- Silent access to arbitrary app-private data.
- Implicit SD-card or shared-storage enumeration.
- Publicly exposed unrestricted remote shell.
- Replacing Ternux guest, desktop, GPU, or display managers.
- Claiming a cloud model is running on the phone.
- Unattended destructive operations without explicit authorization.

## Components

### Bridge Core
Local service/library for policy, tool registry, environment selection, job ownership, audit events, and MCP transport.

### Device Companion
Termux-side distribution containing Core and configuration/diagnostic commands. Packaging format remains an implementation decision.

### Remote Relay (optional)
Separately deployed service for remote clients. The device initiates an outbound connection. Relay authentication is not device authorization.

### Client Plugin
Provider-specific integration metadata, MCP tool exposure, instructions, authentication, and setup. Compatibility and review rules are provider-specific.

## Environment model

- native: Native Termux host.
- guest: a named Ternux-managed guest, such as Debian PRoot.
- auto: not permitted for privileged or mutating operations; target must be resolved before execution.

Package installation must never silently cross environments.

## Permission modes

- **Safe:** read-only inspection and explicitly allowed file reads.
- **Auto:** only actions covered by narrow user-authored allow rules.
- **Full Access:** broader access only within user-selected workspace roots and declared capabilities; never Android root.
- **Emergency Lock:** reject new mutations and remote execution; allow minimal status and recovery operations.

Mode names alone do not authorize an action. Evaluate every call against tool, scope, risk, client, and pairing.

## Functional requirements

- FR-01: local MCP stdio server.
- FR-02: report version, platform, and detected capabilities.
- FR-03: discover Native Termux and Ternux using documented interfaces.
- FR-04: named environment selection and argument-array execution.
- FR-05: path allowlists for filesystem operations.
- FR-06: Bridge-owned job state and process handles.
- FR-07: cancel only Bridge-created jobs/processes.
- FR-08: structured audit events for requests and policy decisions.
- FR-09: dependency installation requires plan, correct package manager, approval, and verification.
- FR-10: network exposure disabled by default.
- FR-11: optional authenticated pairing and relay.
- FR-12: stable, versioned capability and error schemas.
- FR-13: integrate independent MCP adapters without duplicating their responsibilities.
- FR-14: generic headless GUI only after display ownership and cleanup are proven.

## Non-functional requirements

Test runtime compatibility on supported Termux; avoid shell-string concatenation; bound output, time, memory, and concurrency; distinguish denied, unsupported, unavailable, and failed; maintain deterministic policy tests; redact secrets; version protocols explicitly.

## Success criteria

Read-only discovery works on a clean supported install; Ternux schemas validate; denied actions do not execute; job ownership and cancellation pass; at least two independent MCP clients pass local interoperability; Native and guest commands run in the intended environments; remote security passes if remote mode is shipped; install, recovery, privacy, and release documentation match actual behavior.
