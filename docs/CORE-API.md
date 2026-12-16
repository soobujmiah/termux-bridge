# Provider-neutral Core API

**Status:** Initial in-process API implemented. It is not yet an MCP transport and does not execute commands.

`BridgeCore` exposes a stable provider-neutral facade:

- `bridge.inspect`: read-only Native Termux/Ternux discovery.
- `bridge.policy.preview`: evaluate a typed operation against an injected policy context.

Tool descriptions and JSON input schemas are returned by `list_tools()`. Calls return structured success data or raise `CoreError` with a stable error code and message.

The policy preview always returns `executed: false`. A positive policy decision is not an execution grant; there is no general-purpose executor, filesystem writer, package installer, approval verifier, remote endpoint, or MCP server in this phase.

The next transport adapter should map these stable contracts to a maintained MCP SDK and test against the selected MCP protocol revision. Do not couple the Core API to ChatGPT-specific request objects.
