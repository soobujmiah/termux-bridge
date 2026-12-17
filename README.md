# Termux Bridge

**ChatGPT-first local computing for Android.**  
**A user-controlled computer, orchestrated through AI.**

Termux Bridge is an Android-side computing gateway that lets ChatGPT and other compatible AI clients plan, request, monitor, and verify real work on the user's device. The phone performs the computation; the AI client provides reasoning and orchestration; Bridge provides the permission, execution, job-management, and audit boundary.

The goal is not merely to expose a terminal. It is to make a capable local computing environment usable through conversation: software development, education, research, automation, document and media workflows, builds, tests, and other workloads supported by the installed tools and hardware.

> **The device computes. The AI coordinates. The owner stays in control.**

## Why it exists

A capable computer is more than a shell. Real work needs runtimes, compilers, libraries, creative applications, project files, storage, graphics paths, and time-consuming installations. A conversational computing gateway must understand those dependencies and manage the complete task lifecycle—not just execute one command and return text.

Termux Bridge aims to make that workflow coherent:

1. Understand the requested task and its software/toolchain requirements.
2. Inspect the available Native Termux and Ternux-managed environments.
3. Decide where a workload is compatible and appropriate to run.
4. Explain missing dependencies, target environment, disk use, download size, privilege needs, and side effects.
5. Ask the owner for approval before installation or other meaningful mutations.
6. Execute approved work as tracked jobs, including long-running installs and builds.
7. Monitor progress, preserve logs, detect completion/failure, and verify installed versions and outputs.
8. Continue the original task only after its prerequisites are verified.
9. Return useful results, logs, and artifacts to the AI client.

## Product vision

Make Android + Termux + Ternux a practical personal local-computing platform that can be operated through natural language—without pretending that every desktop workload or hardware feature is supported.

The product should serve professional, educational, development, research, and creative workflows within the real limits of the device, Android sandbox, available storage, supported software, and verified acceleration paths.

## Mission

- Turn conversational intent into safe, observable local computing workflows.
- Reuse the owner's existing Ternux computing environment as the mandatory foundation.
- Make missing tools installable through a reusable, permissioned dependency system.
- Keep the owner in control of environments, files, privileges, installations, and lifecycle actions.
- Build a provider-neutral core while prioritizing the ChatGPT experience.
- Report evidence and limitations honestly instead of advertising unverified capabilities.

## Core principles

1. **ChatGPT-first, provider-neutral core:** optimize the user experience for ChatGPT while keeping execution policy and capabilities independent of any one AI provider.
2. **Ternux is the computing foundation:** the current supported Ternux installation—including its existing Debian/desktop and professional/educational toolset—is required for Bridge local-computing use. Bridge does not ask Ternux to create a smaller Bridge-specific base.
3. **Adapt to Ternux evolution:** integrate through documented public interfaces, runtime capability discovery, and isolated versioned adapters. Do not couple Bridge to Ternux internal paths or duplicate its implementation.
4. **Native + managed guest computing:** Native Termux and Ternux-managed guests are distinct execution targets. Select the target explicitly for each task.
5. **Dependency intelligence:** missing software triggers a compatibility and installation plan, not a blind command. Native packages use Native package management; guest packages use the selected guest's package manager through Ternux-supported execution.
6. **Approval before mutation:** package installation, high-resource workloads, destructive writes, network exposure, and lifecycle changes require explicit owner authorization.
7. **Tracked work:** long-running installs, builds, renders, and other workloads need job IDs, progress, logs, cancellation policy, completion detection, and post-run verification.
8. **Evidence-based capability claims:** installed is not the same as healthy; GPU presence is not verified acceleration; a detected executable is not proof that a workload succeeds.
9. **Privacy and least privilege:** no root by default, no implicit shared-storage/SD scan, no public phone listener, and no silent access expansion.
10. **Resource-aware computing:** check disk, memory, CPU, thermal and execution limits where measurable; communicate estimates and uncertainty before large operations.

## What conversational computing should look like

### Example: create a Blender scene

User: “Use Blender to create this scene.”

Bridge should:
- inspect whether Blender is available and identify Native/guest compatibility;
- determine whether a GUI, display, GPU backend, or headless rendering path is actually needed;
- recommend an execution target with reasons;
- show install size, disk requirement, dependencies, and side effects if Blender is missing;
- ask permission;
- install through the selected environment's supported package route;
- track the install job until it exits;
- verify Blender's version and a safe capability probe;
- proceed with the scene task and return the output.

### Example: a Rust project

If Rust is missing, Bridge should identify the intended target environment, explain the toolchain installation plan and footprint, ask approval, track installation, verify rustc/cargo, then continue the build or test job.

These are intended workflows, not claims that every installer, application, GUI, or device backend is already implemented.

## Architecture

```text
ChatGPT / compatible AI clients
             |
     Provider adapter (MCP)
             |
 Optional authenticated relay / tunnel
             |
 Device-initiated secure connection
             |
 Termux Bridge Core — Native Termux
             |
 Identity → Policy → Approval → Job Manager → Audit
             |
 Capability Registry + Dependency Planner
             |
      Environment Adapter Layer
          /             \
 Native Termux       Ternux Adapter
 package/runtime     documented public API
                         |
                 Ternux-managed guest(s)
          \             /
           Workload adapters
     build / test / render / media / AI
```

**Ownership boundaries**

- **Termux Bridge:** AI-facing tools, policy, approval UX, dependency planning, job tracking, capability evidence, audit, and provider adapters.
- **Ternux:** its installation, environment management, guest lifecycle, desktop/display, GPU configuration, and Ternux-managed services.
- **Native Termux:** Android host environment and native package/runtime layer.
- **AI provider:** task reasoning and orchestration; it does not bypass device-side policy.

## Computing environments

| Environment | Role | Selection |
|---|---|---|
| Native Termux | Android host, native CLI tools, device-local Bridge Core | Required |
| Current Ternux base | Main local computing foundation and preinstalled toolset | Required |
| Ternux-managed Debian/other guest | Isolated Linux workloads and guest-specific packages | Available according to installed Ternux configuration |
| Additional guests/toolchains | Specialized or isolated workflows | Optional, owner-approved |
| GPU/GUI workloads | Rendering, graphics, and compute where qualified | Capability- and workload-dependent |
| NPU/HTP/QNN | Future device/backend acceleration | Experimental until qualified |

Bridge must never silently switch a mutating command between Native and guest environments.

## Intelligent dependency and job lifecycle

A reusable dependency system should support arbitrary tools rather than a hard-coded Blender/Rust list.

- **Discover:** inspect installed tools, versions, package managers, environment identity, and verified capabilities.
- **Resolve:** map task requirements to compatible packages and execution targets.
- **Plan:** show package source, versions, dependencies, disk/download estimates, permissions, and side effects.
- **Approve:** obtain explicit owner consent for the exact plan.
- **Execute:** delegate to the correct Native or Ternux-managed guest package manager.
- **Track:** expose queued/running/waiting/completed/failed/cancelled states, progress where available, bounded logs, and timestamps.
- **Verify:** check exit status, installed version, executable path, and task-specific smoke test.
- **Resume:** continue the waiting task only after successful verification; otherwise explain the failure and propose a safe next step.

A declined plan must not mutate the environment. Unknown package sources or unsupported installation routes must fail closed.

## Security and privacy

- Safe mode is the default.
- Native Full Access is a separate local owner grant, not root and not an Android sandbox bypass.
- No automatic su, sudo, root escalation, or permission bypass.
- No implicit shared-storage or SD-card scanning.
- No public listener on the Android device by default.
- No silent package installation, guest startup, service restart, display mutation, or reboot.
- Every remote request is subject to device-side identity, policy, and authorization.
- Treat model arguments, repository content, command output, and remote payloads as untrusted data.
- Bound command time, output, concurrency, storage, and job resources.

See [Security model](docs/SECURITY.md) and [Privacy baseline](docs/PRIVACY.md).

## ChatGPT integration and release direction

ChatGPT is the primary intended operator. The product requires a supported provider integration and secure device connectivity; a local MCP stdio test alone is not a ChatGPT-to-phone connection.

Private custom MCP availability and mobile support depend on current ChatGPT plan, workspace, and client surface. The project must validate the actual supported Apps SDK / MCP release route and test the published integration on the owner's account. Do not claim Android app compatibility before a real end-to-end test.

See [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md), [Plugin distribution](docs/PLUGIN-DISTRIBUTION.md), and [remote connectivity plan](docs/REMOTE-CONNECTIVITY-IMPLEMENTATION-PLAN.md).

## Current implementation status

The merged `main` branch contains Native Termux bounded command execution, persistent PTY sessions, SQLite-backed tracked jobs with conservative restart reconciliation, local MCP stdio, read-only Native dependency-plan preview, policy primitives, device identity integration, a device-initiated relay, and an OAuth-protected MCP gateway. Main CI run #544 passed the Python 3.11–3.14 matrix and MCP SDK stdio integration. CI results are not equivalent to real Android, Ternux guest, or production acceptance.

**Not yet implemented or accepted as production-ready:** trusted package metadata and complete dependency resolution, immutable owner approval and package installation, Ternux guest command execution, post-install verification and parent-task resumption, resource quotas/checkpointing, end-to-end ChatGPT-to-device production connectivity, production pairing/authorization review, comprehensive artifact handoff, and independent security review.

No claim is made that Blender, Rust, arbitrary GUI applications, GPU acceleration, NPU acceleration, or all software installation routes are currently supported. Each capability must be detected and verified on the target environment.

## Roadmap

The next engineering priorities are:

1. Stable Ternux adapter and compatibility contract.
2. Runtime environment/capability discovery across Native and Ternux.
3. Generic dependency resolver and approval-based installation plans.
4. Durable job lifecycle for installs, builds, tests, and renders.
5. Post-install verification and task resumption.
6. Filesystem/workspace and artifact handoff.
7. Secure device connectivity and provider integration.
8. End-to-end ChatGPT acceptance, release review, and owner-account testing.

See [Roadmap](docs/ROADMAP.md) for phase status and evidence.

## Documentation

- [Product specification](docs/PRODUCT-SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Compute capabilities and evidence](docs/COMPUTE-CAPABILITIES.md)
- [Ternux integration contract](docs/TERNux-INTEGRATION.md)
- [Ternux-first installation model](docs/TERNux-MODULAR-INSTALLATION.md)
- [Installation and deployment](docs/INSTALLATION.md)
- [MCP API](docs/MCP-API.md)
- [Security model](docs/SECURITY.md)
- [Privacy baseline](docs/PRIVACY.md)
- [Testing and acceptance](docs/TESTING.md)
- [ChatGPT integration reality](docs/CHATGPT-INTEGRATION-REALITY.md)
- [Remote connectivity implementation plan](docs/REMOTE-CONNECTIVITY-IMPLEMENTATION-PLAN.md)
- [Plugin distribution and release](docs/PLUGIN-DISTRIBUTION.md)
- [Roadmap](docs/ROADMAP.md)
- [Post-merge repository audit — 2026-12-17](docs/POST-MERGE-AUDIT-2026-12-17.md)
- [Historical implementation and readiness audit — 2026-12-17](docs/AUDIT-2026-12-17.md)
- [Contributing](CONTRIBUTING.md)

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), preserve the Native/Ternux ownership boundary, and include tests, security impact, exact evidence, and documentation for every behavior change.

## License

No license has been selected. Until a LICENSE file is added, do not assume redistribution or usage rights.
