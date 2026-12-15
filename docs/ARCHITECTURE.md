# System Architecture

**Status:** Proposed; interfaces become normative only after approval and tests.

## Topology

AI client -> provider plugin -> optional authenticated relay -> outbound device channel -> Bridge Core -> policy engine -> capability adapter -> Native Termux or Ternux-managed guest.

Local clients may use MCP stdio directly without a relay.

## Trust boundaries

1. AI client: model-generated arguments are untrusted.
2. Provider/relay: authentication and routing do not grant device permission.
3. Bridge: validates schemas, identity, pairing, policy, scopes, quotas, and job ownership.
4. Environment: Native Termux and each guest have separate paths, package managers, and command contexts.
5. Android: Bridge has only the existing Termux app permissions; it cannot bypass Android sandboxing.

## Core modules

- transport: local MCP stdio and optional remote adapter.
- auth: identity, pairing, token lifecycle, client identity.
- policy: permission modes, per-tool rules, path scopes, approvals, emergency lock.
- registry: versioned capability and tool manifests.
- environment: Native Termux and Ternux guest adapters.
- jobs: queue, process ownership, timeout, output limits, cancellation.
- audit: structured security events with secret redaction.
- plugins: adapters to independently maintained MCP services.
- relay: optional outbound connection and request routing.

## Execution lifecycle

1. Receive request with request ID and protocol version.
2. Validate tool and JSON schema.
3. Resolve paired client and target environment.
4. Resolve paths and capabilities within approved roots.
5. Evaluate policy and approval requirements.
6. Deny, request approval, or construct a bounded execution plan.
7. On authorization, create a Bridge-owned job and execute with argument-vector invocation.
8. Capture bounded output, exit code, timing, and environment identity.
9. Persist audit event and return structured result.
10. Release only resources created and owned by the job.

## Environment adapters

### Native Termux
Use the actual Termux prefix and package ecosystem. Do not assume conventional Linux FHS or root.

### Ternux guest
Use documented public interfaces only. Initial discovery candidates:
- tx --version
- tx manager capabilities --json
- tx manager guests --json
- tx manager displays --json
- tx manager status --json where supported

Validate schema_version before consuming fields. Guest commands use the documented tx distro exec NAME -- COMMAND form. Do not infer hidden commands.

## Display and GPU

Ternux owns desktop/display lifecycle. Bridge may inspect or request documented capabilities but must not kill or restart displays it does not own. A Bridge-created headless display needs an owner token, PID tracking, cleanup policy, and crash recovery. Existing Blender GPU MCP remains an application adapter, not the generic Bridge runtime.

## Remote design

Device initiates an outbound authenticated channel. No inbound public listener by default. Requests carry device/client identity, request ID, expiry, nonce, and tool payload. Device independently rechecks authorization. Relay compromise must not broaden permissions.

## Failure behavior

Unknown schema fails closed. Missing environment is reported, not installed or started implicitly. Timeout terminates only owned processes. Client disconnect behavior follows explicit policy. Relay failure does not disable local stdio. Audit failure blocks mutations unless a safe fallback is explicitly approved.
