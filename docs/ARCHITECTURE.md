# System Architecture

**Decision:** ChatGPT-first product experience; provider-neutral execution core.
**Status:** Proposed architecture. No component is implemented unless separately evidenced.

## 1. Logical topology

```
ChatGPT (primary supported surface)       Other compatible AI clients
                 |                                  |
       ChatGPT provider adapter             Provider adapter
                 ________________  _______________/
                                  /
                         MCP / adapter boundary
                                  |
                    Optional hosted relay / tunnel
                                  |
                  Device-initiated authenticated channel
                                  |
                 Termux Bridge Companion (Native Termux)
                                  |
           Identity context -> Policy -> Approval -> Job engine
                                  |
                   Provider-neutral capability registry
                                  |
        +-------------------------+--------------------------+
        |                         |                          |
 Native Termux adapter     Ternux adapter             Workload adapters
        |                         |                          |
 local tools/builds        optional PRoot guest        GPU/GUI/Blender
```

ChatGPT-first describes the product and UX priority. It does not mean the Core is coupled to ChatGPT-specific execution logic.

## 2. Layers and ownership

### AI client layer
ChatGPT is the primary target. Other clients may use the same capability contracts through adapters. Model-generated arguments and retrieved content are untrusted.

### Provider adapter layer
Implements supported protocol, authentication handshake, tool metadata, and provider-specific result formatting. It must not execute shell commands or independently authorize device operations.

### Connectivity layer
Local stdio for development and compatible local clients; remote MCP endpoint or supported secure tunnel for remote products; optional relay for device reachability. The Android device initiates outbound connections. No public listener on the phone by default.

### Device Core
- auth context: paired client/device identity, token lifecycle, revocation;
- policy: capability, permission profile, environment, risk, approval, quota;
- local owner configuration: Safe by default; Full Access can be enabled only from the device CLI;
- Native terminal: bounded shell command execution under the Termux app UID, exposed only after local Full Access opt-in;
- registry: versioned capabilities and schemas;
- jobs: queue, process ownership, timeout, bounded output, artifact lifecycle;
- audit: structured events and secret redaction;
- adapters: Native Termux, Ternux, and application workloads.

### Execution layer
Native Termux is the required host/control plane. Debian PRoot is optional. Ternux remains the sole owner of guest, desktop, display, GPU configuration, and managed service lifecycle.

## 3. Trust boundaries

1. AI model/client: untrusted tool arguments and context.
2. Provider adapter: authenticated caller identity, but no device authority.
3. Relay/tunnel: routing and transport security, but no permission authority.
4. Bridge Core: authoritative policy and approval enforcement.
5. Environment adapters: explicit separation between Native Termux and each named guest.
6. Android: existing Termux app sandbox only; no root or sandbox bypass.

A valid relay token never implies permission to read a path or execute a command.

## 4. Request lifecycle

1. Receive request, protocol version, caller identity, request ID, expiry and nonce.
2. Validate tool name and input schema.
3. Resolve pairing, permission profile, environment and applicable filesystem scope.
4. Resolve capability from the registry and current runtime evidence.
5. Evaluate device-side policy and approval requirements.
6. Return denial/approval request or prepare a bounded execution plan.
7. After authorization, create a Bridge-owned job and invoke a structured adapter.
8. Capture bounded output, exit status, environment, timing, and artifact references.
9. Persist redacted audit event.
10. Return structured result to provider adapter and client.
11. Release only resources created and owned by the job.

## 5. Environment adapters

### Native Termux
Use actual Termux prefix and package ecosystem; do not assume conventional Linux FHS or root. This is the first stable execution target. Safe mode confines file tools to workspaces. Locally enabled Full Access exposes the Termux user's shell and accessible userland filesystem. This is a broad trust grant, not a sandbox within Termux; arbitrary shell commands can modify/delete user-accessible data or run package and process commands. It must remain disabled by default and must not be exposed remotely until production authentication and authorization are complete.

### Ternux
Use documented public commands and JSON interfaces only. Candidate read-only discovery:
- `tx --version`
- `tx manager capabilities --json`
- `tx manager guests --json`
- `tx manager displays --json`
- `tx manager status --json` where supported

Validate `schema_version`. Guest commands use documented `tx distro exec NAME -- COMMAND`. Never duplicate Ternux lifecycle or guess hidden interfaces.

### Workload adapters
Specialized services (e.g. Blender GPU MCP) remain independent adapters. Bridge can register and broker them through policy, but must not copy their domain-specific implementation into Core.

## 6. Remote connectivity

Device Companion establishes an outbound encrypted, authenticated session to a relay or supported tunnel. Requests are bound to paired client identity, expiry, nonce, and request ID. Device-side policy is re-evaluated for every call. Relay compromise must not expand permissions.

No direct inbound public Android listener. Local-only operation remains available if relay is unavailable.

## 7. Capability truth and compute claims

Capabilities are dynamic, environment-specific, and evidence-backed. Do not advertise GPU acceleration merely because a GPU exists; require a verified driver/backend and successful representative workload. Native Termux and Debian guest may expose different GPU paths. GUI availability is distinct from GPU acceleration.

## 8. Failure behavior

Unknown protocol/schema fails closed. Missing environment is reported, not started or installed implicitly. Timeouts terminate only owned processes. Client disconnect behavior follows explicit job policy. Relay failure does not disable local mode. Audit failure blocks mutations unless an owner-approved safe fallback exists.
