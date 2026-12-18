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

The command runner uses `shell=False`, passes only a small environment allowlist
(`PATH`, `HOME`, `PREFIX`, `TMPDIR`, locale and terminal settings), starts an
isolated POSIX process group, bounds stdout/stderr retention, and kills the
process group on timeout or inherited-pipe cleanup. The adapter caps execution
time at 120 seconds.

## Approval backend requirement

The default approval consumer always denies. A production implementation
must provide an Android-local owner confirmation flow and durable storage
whose `consume_once` operation is atomic, device-bound, short-lived, and
single-use. It must reject expired, replayed, revoked, mismatched, or
cross-device approvals. Remote OAuth scopes, client grants, Native Full Access,
or a caller-supplied approval ID are not owner approval.

The repository contains an immutable SQLite ApprovalStore and an
OwnerApprovalAuthority abstraction. ApprovalStoreConsumer consumes the exact
device/guest/argv digest under the `ternux-guest` / `execute` scope. A trusted
local confirmation callback must still issue the approval. The
repository provides `TermuxDialogConfirmation`, which calls the native
`termux-dialog confirm` UI and accepts only a successful JSON
`code=0,text=yes` response. It rejects cancellation, malformed output,
missing binaries, timeout, and process errors. The callback is not invoked by
BridgeCore and has not yet been device-validated.

After installing the updated Bridge package on the phone, run this harmless
local smoke test to verify that the Android dialog appears and returns a
valid response:

```sh
termux-bridge approval-ui-test
```

It only displays a confirmation dialog. It does not issue an approval, run a
guest command, change settings, or access shared storage.

The adapter also requires an AuditRecorder. AuditStore provides a private
SQLite append-only journal, credential redaction, and a SHA-256 hash chain.
The adapter writes an authorization event before execution and a completion
event afterward; it refuses to start if the pre-execution write fails. If the
completion write fails after a command ran, the result reports
`audit_complete=false` and `audit_completion_write_failed`. The hash chain is
tamper-evident for modified/reordered interior records, not tamper-proof: a
local attacker able to replace the database or truncate its tail can rewrite
history. A protected external head anchor / Android Keystore integration is
still required for stronger rollback resistance.

Therefore the adapter remains unregistered and execution unavailable until
the Termux dialog is verified on the target Android device, protected audit-head
anchoring is implemented, and final security review is complete.

## Non-goals and safety boundary

- No direct `proot` or `proot-distro` invocation.
- No automatic shared-storage or SD-card access.
- No package installation, guest lifecycle changes, service restart, or reboot.
- No persistent interactive guest session.
- No remote approval issuance.
- No claim that argv-only execution is a sandbox: an approved guest command
  retains the permissions of the Ternux-managed guest environment.
