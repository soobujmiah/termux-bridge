# Ternux Integration Contract

**Status:** Based on documented Ternux CLI interfaces known during planning. Revalidate against each target installed release before implementation.

## Ownership

Ternux exclusively owns PRoot guests, desktop profiles, display lifecycle, GPU configuration, and its managed services. Bridge is a client, not a replacement manager.

## Documented interfaces identified

- tx --version
- tx status
- tx distro list
- tx distro exec NAME -- COMMAND
- tx doctor gpu
- tx manager capabilities --json
- tx manager guests --json
- tx manager displays --json
- tx manager ssh --json
- tx manager status [--json]
- tx manager serve (documented read-only foreground local Unix-socket service)

Some commands mutate state, including service, guest, and SSH lifecycle commands. Bridge must not invoke mutating commands without explicit approval.

## Discovery sequence

Resolve host tx executable; read version; query documented capability and guest JSON; validate schema_version; query display/manager status only when needed. Record unavailable fields without guessing. Maintain tested fixtures for each supported Ternux version.

## Guest execution

Use the documented form: tx distro exec NAME -- COMMAND [ARG ...]. Do not assume guest companion CLI manages host lifecycle. Do not use guessed commands or private shell implementation details.

## SSH and network

Ternux's SSH manager owns its SSH lifecycle and configuration. Reuse documented status/enrollment/start interfaces only with user approval. Never independently rewrite sshd configuration or assume bare sshd is safely bound.

## Display and GPU

Query documented display state before work. A socket or stale session file is not proof of a healthy display. Never stop a display Bridge did not start and own. Do not duplicate Ternux GPU/desktop setup. Existing Blender GPU MCP remains a separate application adapter.

## Compatibility

Maintain a matrix of Bridge releases, tested Ternux versions, and schema versions. Unknown schemas fail closed. Missing public interfaces mean incompatibility; do not scrape internals.
