# Provider-neutral Core API

**Status:** Initial in-process API and local MCP stdio adapter implemented. No remote ChatGPT endpoint or command execution exists.

`BridgeCore` exposes a stable provider-neutral facade:

- `bridge.inspect`: read-only Native Termux/Ternux discovery.
- `bridge.policy.preview`: evaluate a typed operation against an injected policy context.

The local MCP adapter maps these to `bridge_inspect` and `bridge_policy_preview`. The policy preview always returns `executed: false`. A positive policy decision is not an execution grant.

There is no general-purpose executor, filesystem writer, package installer, approval verifier, remote endpoint, or relay. The local adapter uses the official Python MCP SDK as an optional dependency and stdio transport; it does not make a direct connection from ChatGPT to the phone.

The hosted ChatGPT app will require a separately secured Streamable HTTP server and a device-initiated outbound relay/tunnel. Keep provider request objects out of the Core API.
