# Safe Execution Policy Engine

**Status:** Implemented as a pure decision layer; not connected to a command executor.

The Phase 1 policy engine is fail-closed. It evaluates a typed operation, an explicit environment, a permission mode and configured workspace roots. It does not execute commands, open files, install packages, or change device state.

## Current decisions

- `inspect` is read-only and allowed only for an explicitly allowed environment.
- `read` and `list` require a path inside a configured workspace.
- Workspace paths are canonicalized; traversal, symlink escapes and Android shared-storage roots are rejected.
- `write`, `delete`, package installation, network exposure, service restart and reboot are denied and marked as requiring explicit owner approval.
- General-purpose command execution is not implemented and is denied.
- Emergency Lock denies every operation.
- Full Access does not bypass workspace boundaries or approval gates.

## Important boundary

A policy decision is not an approval workflow. The current engine deliberately cannot accept a caller-supplied boolean or string as proof of approval. A future trusted approval component must verify an exact action, target, environment, scope and expiry, then produce an auditable approval reference before a separately reviewed executor can act.

No remote MCP endpoint, relay, general shell, filesystem writer, package installer, or device mutation is enabled by this module.
