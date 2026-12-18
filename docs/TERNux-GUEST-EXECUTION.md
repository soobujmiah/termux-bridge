# Ternux guest execution adapter

## Status

The adapter in `src/termux_bridge/guest_execution.py` is an isolated,
fail-closed execution primitive. It is **not registered in BridgeCore and is
not exposed as an MCP tool**. Existing Native Termux terminal permissions do
not grant Ternux guest execution.

The adapter requires all of the following for every invocation:

1. A successful, fresh `tx manager capabilities` probe containing the exact
   feature identifier `feature.guest_execution.no_shared_storage`.
2. A valid guest name and an argv array. Shell command strings and shell
   interpolation are not accepted by the adapter API.
3. A local approval ID consumed exactly once by an injected
   `OneTimeApprovalConsumer`. The approval binding includes the device ID,
   guest name, exact argv tuple, and a SHA-256 digest of that canonical
   operation identity.
4. The exact Ternux invocation:
   `tx distro exec NAME --no-shared-storage -- COMMAND [ARG ...]`.

The command runner uses `shell=False`, starts an isolated POSIX process group,
bounds stdout/stderr retention, and kills the process group on timeout or
inherited-pipe cleanup. The adapter caps execution time at 120 seconds.

## Approval backend requirement

The default approval consumer always denies. A production implementation
must provide an Android-local owner confirmation flow and durable storage
whose `consume_once` operation is atomic, device-bound, short-lived, and
single-use. It must reject expired, replayed, revoked, mismatched, or
cross-device approvals. Remote OAuth scopes, client grants, Native Full Access,
or a caller-supplied approval ID are not owner approval.

The repository already contains an immutable SQLite ApprovalStore and an
OwnerApprovalAuthority abstraction. This adapter now includes an
ApprovalStoreConsumer that consumes the exact device/guest/argv digest under
the `ternux-guest` / `execute` scope. A trusted local confirmation callback
must still issue the approval; the repository does not yet have the production
Android-local approval UI that supplies that callback. Tamper-evident audit
persistence is also not yet wired. Therefore the adapter must remain
unconnected and execution must remain unavailable until those prerequisites
are implemented and reviewed.

## Non-goals and safety boundary

- No direct `proot` or `proot-distro` invocation.
- No automatic shared-storage or SD-card access.
- No package installation, guest lifecycle changes, service restart, or reboot.
- No persistent interactive guest session.
- No remote approval issuance.
- No claim that argv-only execution is a sandbox: an approved guest command
  retains the permissions of the Ternux-managed guest environment.
