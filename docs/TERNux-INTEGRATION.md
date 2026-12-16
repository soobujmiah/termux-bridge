# Ternux Integration Contract

**Status:** Based on documented Ternux interfaces known during planning. Revalidate against the installed release before implementation.

## Ownership boundary

Native Termux is Bridge's host/control plane. Ternux exclusively owns optional PRoot guests, desktop profiles, display lifecycle, GPU configuration, and Ternux-managed services. Bridge is an integration client, not a parallel manager.

## Read-only discovery candidates

- `tx --version`
- `tx status`
- `tx distro list`
- `tx doctor gpu`
- `tx manager capabilities --json`
- `tx manager guests --json`
- `tx manager displays --json`
- `tx manager ssh --json`
- `tx manager status --json` where supported

Validate `schema_version` and maintain fixtures for tested releases. Commands with lifecycle effects must be treated as mutating even if their names look administrative.

## Guest execution

Use documented form: `tx distro exec NAME -- COMMAND [ARG ...]`. Environment identity must be explicit. Do not silently start a stopped guest or install PRoot.

## SSH and connectivity

Ternux's SSH manager owns SSH lifecycle and configuration. Do not independently rewrite sshd configuration or assume a bare sshd is safely bound. Prefer the Bridge's own outbound authenticated device channel for remote relay architecture; use Ternux SSH only as a separately approved, documented capability if a real requirement exists.

## Display and GPU

Query display state before work. A stale session record or open socket does not prove a healthy display. Never stop a display Bridge did not start and own. Do not duplicate Ternux GPU/desktop setup. Existing Blender GPU MCP remains an application-specific adapter that may be registered through Bridge policy.

## Compatibility

Maintain a matrix of Bridge version, tested Ternux version, and schema versions. Unknown schemas fail closed. Missing public interfaces mean unsupported integration; do not scrape internals or infer hidden commands.
