# Product Specification

**Decision:** ChatGPT-first, universal architecture (C).
**Status:** Revised proposal; owner review required before implementation.

## 1. Product purpose

Termux Bridge turns the owner's Android phone into a secure, user-controlled compute backend for AI-assisted work. ChatGPT is the primary intended operator: it should be able to reason about a task, request approved device-side actions through tools, inspect results, iterate, and return completed work.

The device—not a cloud shell—is the execution computer. Bridge is the controlled execution and connectivity layer. It is not a new AI model, not a replacement for Termux/Ternux, and not merely a generic MCP server or Plugin Directory submission.

Typical end-to-end work includes:
- inspect device and environment capabilities;
- read/write code in approved project workspaces;
- run structured commands and tests;
- install dependencies after presenting a plan and receiving approval;
- build Android, web, and native software where the toolchain supports it;
- run verified CPU/GPU/GUI workloads;
- collect logs, reports, and build artifacts and return them to the AI client.

## 2. Product strategy

### Primary: ChatGPT-first

Design the product experience, tool descriptions, task lifecycle, error messages, result packaging, onboarding, and acceptance tests around ChatGPT. The intended outcome is direct tool use from a supported ChatGPT surface, not asking the user to copy commands between apps.

### Foundation: universal architecture

Keep the device Core provider-neutral. MCP is the principal protocol boundary, with provider-specific adapters for ChatGPT, API-powered agents, and other compatible clients. A provider adapter must not contain device execution policy or bypass the Core.

### Platform reality is a product constraint

As checked on 2026-12-16, OpenAI documents custom MCP connections in ChatGPT as web-only and explicitly says they cannot be connected on mobile. Its listed custom MCP availability is Business and Enterprise/Edu workspaces on ChatGPT web. The OpenAI API can use remote MCP or Secure MCP Tunnel, but that is a separately built API application with separate API billing—not the user's regular ChatGPT Android app session.

Therefore:
- do not promise direct ChatGPT Android/Go integration today;
- do not claim an App Directory listing overrides mobile custom-MCP limitations;
- validate each ChatGPT surface and distribution route independently;
- keep direct ChatGPT integration as the product's primary acceptance target;
- use an API-powered agent only as a clearly labelled interim end-to-end validation route if the owner approves it.

See [ChatGPT integration reality](CHATGPT-INTEGRATION-REALITY.md).

## 3. Target users and jobs

The owner is an Android/Termux user who wants AI-assisted development and computing on-device, including local repository work, diagnostics, code generation/editing, tests, builds, GPU workloads, and artifact retrieval. The product must remain useful under constrained hardware, network, and budget conditions.

## 4. Components

- **Bridge Core:** provider-neutral tool registry, authentication context, policy engine, approvals, job manager, audit, capability discovery.
- **Device Companion:** Native Termux package/configuration that hosts Core and manages its own process lifecycle.
- **Provider adapters:** ChatGPT/MCP adapter and optional adapters for other AI clients. They translate identity, protocol, and result presentation—not device policy.
- **Remote relay (optional):** routes authenticated requests over a device-initiated outbound channel. It cannot grant device permissions.
- **Workload adapters:** Ternux, filesystem, build tools, GPU workloads, and independently maintained MCP services such as Blender GPU MCP.

## 5. Environment model

- `native`: Native Termux host; required baseline.
- `guest:<name>`: a named Ternux-managed guest such as Debian PRoot; optional.
- No implicit `auto` target for mutating commands. Resolve the target before execution and show it to the user.

Ternux exclusively manages guests, desktops, displays, GPU configuration, and managed services.

## 6. Capability families

1. Status and capability discovery.
2. Scoped filesystem operations.
3. Structured terminal/process execution.
4. Git and software development workflows.
5. Dependency planning and approved installation.
6. Build/test job management and artifact retrieval.
7. CPU and memory-bounded workloads.
8. GPU/GUI workloads only through a detected, tested route.
9. Ternux guest and display inspection/integration.
10. Optional remote pairing and relay.

The advertised capability set must be generated from runtime detection and tested adapter support. See [Compute capabilities](COMPUTE-CAPABILITIES.md).

## 7. Permission modes

- **Safe:** read-only discovery and approved file reads.
- **Auto:** narrowly scoped user-authored allow rules only.
- **Full Access:** broader operations only within selected workspaces and declared capabilities; never root or unrestricted Android access.
- **Emergency Lock:** reject new mutations and remote execution; allow minimal status/recovery.

Every call is checked by device-side policy regardless of mode, client, or relay authentication.

## 8. Functional requirements

- FR-01: provider-neutral Core with versioned capability registry.
- FR-02: MCP server transport for compatible clients; local stdio is a development/test transport, not the product's sole goal.
- FR-03: ChatGPT adapter and documented setup for every currently supported ChatGPT surface.
- FR-04: read-only Native Termux and Ternux capability discovery.
- FR-05: explicit environment targeting and argv-based execution.
- FR-06: scoped filesystem access; deny shared storage/SD by default.
- FR-07: Bridge-owned jobs, bounded output, timeout, cancellation, and artifact handoff.
- FR-08: plan/approval/verification for package installation and other high-impact actions.
- FR-09: audit events with secret redaction.
- FR-10: optional remote pairing/relay using device-initiated outbound connections.
- FR-11: provider-independent Core and independently versioned adapters.
- FR-12: capability claims linked to runtime evidence and hardware/software qualification.

## 9. Non-functional requirements

Fail closed on unknown schemas; use structured arguments; enforce path confinement, quotas, timeouts, and concurrency limits; distinguish denied/unsupported/unavailable/failed; preserve user-owned configuration; keep local-only mode useful; never silently install, restart, reboot, start/stop guests, or change display/service state.

## 10. Product acceptance

**Primary acceptance:** from a supported ChatGPT surface, the user can invoke Bridge tools, have the request securely reach the paired Android device, perform an approved task in the selected environment, and receive structured results/artifacts in the same ChatGPT workflow.

**Interim acceptance:** an API-powered OpenAI agent may demonstrate the same device workflow, but must be reported separately and must not be described as direct ChatGPT app integration.

**Core acceptance:** local MCP interoperability, security, policy, environment isolation, and job tests validate the provider-neutral foundation. These tests alone do not satisfy primary product acceptance.

No phase is complete until evidence is recorded. No implementation begins until the owner approves the revised specification, feasibility gate, and threat model.
