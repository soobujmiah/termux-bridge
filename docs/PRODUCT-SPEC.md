# Product Specification

**Decision:** ChatGPT-first, universal architecture (C).
**Release decision:** Complete development, submit the ChatGPT app/plugin, then install and test the published listing from the owner's ChatGPT account.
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

### Distribution: build first, publish, then test on the owner's account

The Plugin Directory is the intended post-development installation path. The release sequence is: finish the Bridge implementation, pass security/privacy/reliability gates, prepare the ChatGPT Apps SDK/MCP integration, submit it for OpenAI review, obtain approval, publish, then install/connect the listing from the owner's ChatGPT account and run end-to-end tests.

Directory availability does not guarantee that a particular app works on every plan or surface. The owner's ChatGPT Go Android app must be tested with the actual published listing; no mobile compatibility claim is made in advance.

### Platform reality is a product constraint

As checked on 2026-12-16:
- private custom MCP server connections are documented as web-only for eligible Business and Enterprise/Edu workspaces; they cannot be connected directly on mobile;
- the Plugins Directory is visible across ChatGPT plans, but installing or invoking a particular app depends on plan, workspace, role, region, surface, and app capabilities;
- the OpenAI API can use remote MCP or Secure MCP Tunnel, but that is a separately built API application with separate API billing—not the user's regular ChatGPT Android conversation.

Therefore:
- do not promise direct Android/Go integration before the published app is tested there;
- do not claim directory listing overrides the private custom-MCP mobile limitation;
- use eligible ChatGPT web private testing where available;
- treat the published listing install/test as the owner's requested final validation route;
- use an API-powered agent only as a clearly labelled separate validation route if the owner approves it.

See [ChatGPT integration reality](CHATGPT-INTEGRATION-REALITY.md) and [Plugin release plan](PLUGIN-DISTRIBUTION.md).

## 3. Target users and jobs

The owner is an Android/Termux user who wants AI-assisted development and computing on-device, including local repository work, diagnostics, code generation/editing, tests, builds, GPU workloads, and artifact retrieval. The product must remain useful under constrained hardware, network, and budget conditions.

## 4. Components

- **Bridge Core:** provider-neutral tool registry, authentication context, policy engine, approvals, job manager, audit, capability discovery.
- **Device Companion:** Native Termux package/configuration that hosts Core and manages its own process lifecycle.
- **Provider adapters:** ChatGPT Apps SDK/MCP adapter and optional adapters for other AI clients. They translate identity, protocol, and result presentation—not device policy.
- **Remote relay (optional):** routes authenticated requests over a device-initiated outbound channel. It cannot grant device permissions.
- **Workload adapters:** Ternux, filesystem, build tools, GPU workloads, and independently maintained MCP services such as Blender GPU MCP.

## 5. Environment model

- `native`: Native Termux host; required baseline.
- `guest:<name>`: a named Ternux-managed guest such as Debian PRoot; optional.
- No implicit `auto` target for mutating commands. Resolve the target before execution and show it to the user.

Ternux exclusively manages guests, desktops, displays, GPU configuration, and managed services.

## 6. Capability families

1. Status and capability discovery.
2. Native Termux userland filesystem access under the selected permission profile.
3. Native shell command execution with bounded output and time.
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
- **Full Access:** after a local owner-only grant, the Native Termux shell receives the same user-level permissions as the Termux app across its accessible userland. It is not root and does not bypass Android's app sandbox. This is a broad grant, not per-command approval; do not expose it to untrusted remote clients.
- **Emergency Lock:** reject new mutations and remote execution; allow minimal status/recovery.

Every call is checked by device-side policy regardless of mode, client, or relay authentication.

## 8. Functional requirements

- FR-01: provider-neutral Core with versioned capability registry.
- FR-02: MCP server transport for compatible clients; local stdio is a development/test transport, not the product's sole goal.
- FR-03: ChatGPT Apps SDK/MCP adapter and documented setup for supported ChatGPT surfaces.
- FR-04: read-only Native Termux and Ternux capability discovery.
- FR-05: explicit environment targeting; structured argv execution and an owner-enabled Native Termux shell mode.
- FR-06: Safe mode uses workspace-scoped filesystem access; Native Full Access follows the Termux app UID's accessible userland while retaining Android sandbox boundaries.
- FR-07: Bridge-owned jobs, bounded output, timeout, cancellation, and artifact handoff.
- FR-08: plan/approval/verification for package installation and other high-impact actions.
- FR-09: audit events with secret redaction.
- FR-10: optional remote pairing/relay using device-initiated outbound connections.
- FR-11: provider-independent Core and independently versioned adapters.
- FR-12: capability claims linked to runtime evidence and hardware/software qualification.
- FR-13: production-ready app metadata, privacy disclosures, authentication, and submission materials.
- FR-14: published-listing installation and end-to-end validation on the owner's ChatGPT account, with web and Android Go tested separately.

## 9. Non-functional requirements

Fail closed on unknown schemas; use structured arguments; enforce path confinement, quotas, timeouts, and concurrency limits; distinguish denied/unsupported/unavailable/failed; preserve user-owned configuration; keep local-only mode useful; never silently install, restart, reboot, start/stop guests, or change display/service state.

## 10. Product acceptance

**Core acceptance:** local MCP interoperability, security, policy, environment isolation, and job tests validate the provider-neutral foundation. These tests alone do not satisfy ChatGPT product acceptance.

**Release acceptance:** the app passes production/security/privacy checks, is submitted through the current OpenAI process, and receives an approval decision. Submission or approval must never be claimed prematurely.

**Primary owner acceptance:** after publication, install/connect the Termux Bridge listing from the Plugins Directory using the owner's ChatGPT account. Verify device pairing, read-only status, scoped file read, approved command execution, approvals, job lifecycle, and artifact return. Repeat separately on ChatGPT web and Android Go, recording actual availability. A web-only pass is not mobile success.

**Interim acceptance:** an API-powered OpenAI agent may demonstrate the same device workflow, but must be reported separately and must not be described as direct ChatGPT app integration.

No phase is complete until evidence is recorded. Native Full Access is opt-in and is never enabled by a remote tool call.