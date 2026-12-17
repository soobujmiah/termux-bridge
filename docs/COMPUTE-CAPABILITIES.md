# Compute Capabilities and Evidence Policy

**Status:** Capability contract; detected support must be reported dynamically.

## Dependency plan preview

The initial planner recognizes only a Native Termux `pkg` binary whose resolved path matches the active Termux `PREFIX`. When the Native Termux environment is confirmed, a read-only APT resolver inspects `apt-config dump`, `apt-cache policy`, and `apt-get -s --no-install-recommends install`. It observes candidate versions and repository origins, the simulated dependency solution, archive/download and additional disk size estimates, cached Release metadata age, and available storage. It does not refresh indexes, download archives, or install packages. A separate `native_apt_attestor` can verify an explicitly selected cached InRelease signature with `gpgv`, an explicit local keyring, and pinned signer fingerprints, and checks Release Date/Valid-Until freshness. It does not fetch keys or metadata. A new read-only index attestor now performs InRelease signature verification itself (using explicit local keyrings and pinned fingerprints), binds the verification to the exact InRelease SHA256, and checks an explicitly selected index file against the SHA256 and size entry in the clear-signed Release payload. A caller-supplied Boolean cannot bypass signature verification. Automatic mapping from every APT candidate origin and architecture/component to its exact cached InRelease and Packages index is still outstanding. Consequently every package plan remains `approval_eligible=false` and cannot be approved or executed. Guest planning is unavailable until the public Ternux execution contract is implemented and contract-tested.

## Capability principle

Termux Bridge exposes the compute the device can actually use—not every hardware feature the phone physically contains. Each capability is scoped to an environment and must include detection status, qualification evidence, limitations, and permission requirements.

## Capability families

| Family | Meaning | Evidence required |
|---|---|---|
| CPU execution | Native Termux command/process workloads | Architecture, runtime, bounded smoke test |
| Filesystem | Operations in approved workspace roots | Canonical path and confinement tests |
| Development | Git, language runtimes, build tools | Exact tool/version and successful test/build |
| Native package management | Termux `pkg` operations | Package source, plan, approval, verification |
| Guest execution | Optional Ternux-managed Debian/other guest | Ternux version/schema and explicit guest command test |
| GPU compute/render | Hardware-accelerated workload | Driver/backend, environment, representative workload result |
| GUI/display | Workload can access a healthy display | Display health and ownership; GUI success test |
| Artifact handoff | Return generated outputs to AI client | Size/type policy and end-to-end retrieval test |

## GUI/display state is not binary

A stopped or unreported X11/display server must not be interpreted as proof that the GUI stack is missing. Bridge must distinguish:

- **Available/configured but unverified:** a display endpoint is configured; this is not proof that the server is healthy or reachable.
- **Installed but inactive:** GUI/display-related components are detected, but no display endpoint is configured for the current process.
- **Not observed:** no known executable or endpoint was found. This is not proof that an external Termux:X11 application, a Ternux-managed GUI path, or another supported display route is absent.
- **Qualified/healthy:** only after an explicit, read-only health check or an owner-approved representative GUI workload succeeds.

Native Termux, Termux:X11, and Ternux-managed guest/display capabilities must be reported separately. A GUI path available through Ternux must not be discarded merely because the Native CLI process cannot currently see an active display endpoint. Discovery must not start, stop, attach to, or reconfigure a display session.

## Known device evidence (planning context, not a live Bridge report)

The project owner has previously validated an Android device with Snapdragon 8s Gen 4 / Adreno 825 and a Debian PRoot graphics path using Mesa Turnip/Zink. A Blender EEVEE Next test reportedly completed successfully in that guest. This is historical project context, not current runtime telemetry or a Bridge acceptance result.

Native Termux Vulkan tests have previously shown a software renderer (llvmpipe), while the Debian guest path showed Adreno 825 through Zink/Turnip. Do not collapse these into a generic "GPU supported" claim. Native and guest capabilities must be detected separately at runtime.

## Relay persistence and recovery

The relay queue persists `interrupted` device responses as a terminal request state. Existing databases created before this state was supported are migrated transactionally while preserving queued and completed records. Device replay claims that remain `accepted` after a process crash are retained through the replay window, then pruned after expiry plus retention; otherwise abandoned claims could permanently exhaust the bounded ledger. Recovery diagnostics share the same per-job byte quota as ordinary logs. The executor's single-instance lock remains held until every worker has exited, including workers that outlive the bounded shutdown join.

## Tracked long-running jobs

When the device-local Native Full Access grant is active, Bridge may expose tracked Native jobs. A job has a durable owner-scoped record, bounded stdout/stderr logs, a wall-clock timeout, process-group cancellation, and status/result retrieval. The first implementation executes only in Native Termux; guest jobs are not routed or started implicitly.

The SQLite record survives Bridge restarts, but process ownership is currently in-memory. On startup, stale running records are conservatively marked interrupted under a single-instance executor lock. A process restart does not resume or reattach to a command, and the previous child may still be running. Progress is not fabricated: until a workload reports measurable progress, the job exposes state and logs only. Jobs inherit the same powerful Termux user permissions as the locally enabled terminal, so tool registration remains behind the device-local Full Access grant and working-directory policy checks.

## Android background execution and Wake Lock

Background execution is best-effort and device-dependent. Native discovery may report the presence of `termux-wake-lock` and `termux-wake-unlock`, but executable presence does not prove that a Wake Lock is currently held. Discovery must never acquire or release a lock.

When supported, Bridge may offer an owner-approved, optional Wake Lock for a bounded long-running job and release only the lock it acquired after the job ends. It must not silently change Android battery settings, request unrelated permissions, configure auto-start, or start/stop services. Android Force Stop, reboot, and OEM-specific process killing can still terminate work.

Termux:Boot, Termux:API, and Termux:Styling are companion Android applications, not necessarily shell executables. Do not infer that these apps are absent from a failed `command -v termux-boot` or similar check. Use Android package inventory or a documented Ternux status interface when verification is needed; preserve owner-reported installation as reported evidence until independently checked. Ternux exposes a read-only `tx manager boot status` operation in the v3 manager registry; use that for the manager's own autostart state, not as proof that every companion app is installed.\n\nFloating-window use is an optional user-managed workaround, not a requirement or reliability guarantee. Explain it when relevant, without assuming every user understands or can use it. Report battery-optimization exemption and OEM background policy as unknown unless a trustworthy platform-specific source verifies them. A Wake Lock is not a substitute for durable job state, bounded logs, checkpoints, and safe recovery.

## Capability response

Each capability should report:
- stable capability ID and schema version;
- environment target (native or named guest);
- status: available, unavailable, unsupported, unverified, or degraded;
- a machine-readable state distinguishing installed/inactive from absent/unobserved;
- required permissions and approval level;
- detected implementation/driver/tool version where safe;
- evidence timestamp and test identifier;
- known limitations and resource bounds.

## Safety and honesty

A GPU device being present does not prove compute access. A renderer name alone does not prove a successful workload. A display socket or environment variable alone does not prove a healthy GUI session. Do not auto-start guests, displays, services, or install dependencies to make a capability appear available. Any lifecycle change requires explicit owner approval.

## Initial implementation order

1. Read-only Native Termux CPU/runtime/filesystem discovery.
2. Read-only Ternux and optional guest discovery.
3. Build/test toolchain discovery.
4. GUI/display presence, inactivity and health evidence without lifecycle mutation.
5. GPU/workload qualification only after an approved test plan.
