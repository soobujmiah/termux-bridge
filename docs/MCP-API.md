# MCP Interface and Provider Adapter Contract

**Status:** Local stdio adapter, Native tracked-job tools, conservative job restart reconciliation, and read-only Native dependency-plan preview are implemented. The remote Streamable HTTP gateway and device relay expose read-only dependency-plan preview through an explicit owner-issued client scope. Production ChatGPT acceptance, trusted approval, package installation, and Ternux guest execution remain incomplete.

### Dependency plan preview

`bridge.dependency.plan` accepts an explicit Native Termux target and a bounded list of package identifiers. It performs read-only detection of the Native Termux `pkg` executable and returns a deterministic plan digest. It never invokes `pkg`, refreshes repositories, downloads metadata, or installs packages. Until trusted repository metadata, candidate versions, transitive dependencies, and storage estimates are available, the plan is `preview_only_blocked` with `approval_eligible=false`. Guest targets are rejected until a documented Ternux execution adapter exists.

## Design rule

MCP is the primary interoperability boundary, not the whole product. The device Core owns capabilities, policy, approvals, jobs, dependency plans, and audit. Provider adapters expose those capabilities in the form supported by each AI surface. ChatGPT is the primary product target; other MCP clients are secondary interoperability targets.

## Implemented transport profile

- **Local stdio:** implemented through the optional official Python MCP SDK extra. Exposes read-only inspection, policy preview, and dependency-plan preview, plus conditional terminal/session/job tools when locally enabled. Suitable for local MCP host/Inspector testing, not a direct connection from the ChatGPT Android app.
- **Remote Streamable HTTP:** exposes authenticated inspection, policy preview, and dependency-plan preview; production ChatGPT acceptance remains pending.
- **Device-initiated relay/tunnel:** required to reach the Android process without opening a public listener on the phone; end-to-end production acceptance remains pending.
- **Secure tunnel:** may be used only where the provider officially supports it and after identity/policy boundaries are verified.

Never expose a raw device shell or unauthenticated listener.

## Tool surface and status

| Tool | Purpose | State |
|---|---|---|
| bridge_inspect | Read-only Native Termux/Ternux discovery | Implemented |
| bridge_policy_preview | Preview a fail-closed policy decision | Implemented |
| bridge_status | Version, mode, pairing and health | Planned |
| bridge_capabilities | Evidence-backed capability list | Planned |
| environment_list | Detected Native and Ternux-managed environments | Planned |
| workspace_list | List configured workspace roots | Planned |
| filesystem_read | Read inside approved roots | Planned |
| filesystem_write | Write inside approved roots | Approval-gated, not implemented |
| bridge_terminal_execute | Run a bounded Native shell command | Implemented only under device-local Full Access |
| bridge_job_submit | Start a tracked Native shell job | Implemented only under device-local Full Access |
| bridge_job_get / bridge_job_list | Inspect job state and recent jobs | Implemented |
| bridge_job_logs | Retrieve bounded job output | Implemented; output is not yet redacted |
| bridge_job_cancel | Cancel a Bridge-owned job process group | Implemented, best-effort |
| dependency_discover | Discover package managers, installed tools and versions | Planned |
| bridge.dependency.plan | Preview a Native Termux package plan with deterministic digest | Implemented through local stdio and authenticated remote relay; explicit local client grant required; blocked from approval/execution |
| dependency_approve | Approve an exact immutable installation plan | Planned |
| dependency_install | Execute the approved plan as a tracked job | Not implemented |
| job_wait | Wait for completion with streaming notifications | Planned |
| artifact_list / artifact_get | Retrieve Bridge-produced artifacts | Planned |
| audit_recent | Read redacted audit events | Planned |

Tool names are a design inventory, not a claim that all tools are registered in the current server.

## Intelligent dependency workflow

A request such as “install Blender and create a scene” or “build this Rust project” must be handled as a task workflow, not as an unreviewed shell command.

1. **Discover:** inspect available environments, package managers, installed versions and relevant workload capabilities.
2. **Resolve:** determine the software requirements and whether Native Termux or a named Ternux-managed guest is compatible. Never silently choose or switch the target.
3. **Plan:** produce a structured plan with exact target environment, package source, package/version, dependency list, download and installed-size estimates when available, disk-space check, privilege level, side effects, and verification steps.
4. **Approve:** request owner approval for that exact plan. A plan change invalidates the previous approval.
5. **Execute:** use the target environment's supported package manager. Native package operations and guest package operations must remain distinct. Do not bypass Ternux's documented guest execution interface.
6. **Track:** represent installation as a durable job with an opaque ID, state, timestamps, progress where measurable, bounded logs, exit status, and cancellation semantics.
7. **Verify:** check package status, executable path, version, and a safe smoke test. Package-manager success alone is insufficient.
8. **Resume:** continue the original task only after successful verification. If installation fails, return the failure and a safe recovery proposal; do not repeatedly retry or mutate automatically.

Expected job states include queued, awaiting_approval, running, waiting_for_dependency, verifying, succeeded, failed, cancelled, timed_out, and interrupted. Progress must be labelled as measured or estimated; do not fabricate percentages.

## Package-manager and environment policy

- Native packages are managed through the supported Native Termux package interface.
- Guest packages are managed inside an explicitly selected guest through a documented Ternux execution interface.
- Do not install a desktop application in Native merely because its name exists in a package catalogue; evaluate architecture, ABI, display access, GUI requirements and runtime compatibility.
- For a GUI workload, verify a usable display path or propose a supported headless alternative.
- Unknown package sources, untrusted install scripts, unsupported package managers, and commands with unclear side effects fail closed.
- No root escalation, silent guest start, service restart, display mutation, reboot, or shared-storage scan.
- Large installations require a fresh disk-space check and explicit disclosure of expected resource use.

## Command contract

A command request includes explicit environment, non-empty argv array, optional cwd inside an approved workspace, bounded timeout, bounded output limit, and a short purpose. Shell mode is a separate high-risk capability and must not be smuggled into structured argv execution.

## Job and artifact model

Each job has an opaque ID, owner client, environment, action type, timestamps, state, exit status, bounded output, approval reference, and artifact references. Clients may inspect/cancel only their own jobs unless owner policy explicitly grants administration.

The current implementation includes SQLite-backed owner-scoped job records and a Native-only executor exposed through MCP when device-local Full Access is enabled. It starts bounded-timeout shell jobs, stores bounded stdout/stderr logs, returns status and exit information, and supports best-effort cancellation of the job-owned process group. On Bridge startup, a single-instance OS lock protects reconciliation of stale `running` records into the terminal `interrupted` state. This state explicitly means the Bridge lost process ownership; the old child may still be running, and Bridge neither resumes nor kills it. The lock remains held until all workers have exited. Recovery diagnostics obey the same log quota. Logs are bounded and common credential patterns are heuristically redacted before persistence; the patterns are not exhaustive. Measured progress, package-manager metadata resolution, approved package-manager plans, and parent-task resumption remain unimplemented. A device-local immutable approval store/authority primitive is present but is not exposed through MCP; the current dependency preview is not eligible for approval.

Cancellation is best-effort and must target only Bridge-owned processes. Package managers may have unsafe interruption points; cancellation must report whether the process was stopped and whether package state may need repair.

Artifacts must be created inside Bridge-managed output roots, have size/type limits, and be retrievable through supported client surfaces. Never return guessed local file paths as downloadable links.

## Provider adapter requirements

- Preserve caller identity and request correlation.
- Map provider confirmation UX to Bridge approvals without weakening device policy.
- Expose accurate side-effect descriptions and risk levels.
- Handle streaming, timeouts, cancellation, and large outputs within provider limits.
- Never cache or broaden device permissions in provider-specific code.
- Keep API-agent integration clearly separate from ordinary ChatGPT app integration.

## Errors and versioning

Return structured statuses: denied, approval_required, unsupported, unavailable, invalid_argument, timeout, execution_failed, quota_exceeded, stale_capability, incompatible_environment, insufficient_storage, dependency_failed, and verification_failed. Every response includes API version. Unknown major versions fail closed.
