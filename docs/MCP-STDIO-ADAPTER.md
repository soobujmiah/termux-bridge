# MCP stdio adapter

**Status:** Initial local stdio adapter implemented. It is not the remote ChatGPT app transport.

The adapter maps the provider-neutral Core API to two MCP tools:

- `bridge_inspect`: read-only Native Termux and documented Ternux discovery.
- `bridge_policy_preview`: evaluates a policy request and always reports `executed: false`.

No general shell, file read/write, package installation, network listener, guest lifecycle, display lifecycle, service restart, or reboot tool is exposed.

## Install and run

Install the optional integration extra in the active Python environment:

```sh
python -m pip install '.[mcp]'
python -m termux_bridge serve-mcp
```

The MCP stdio transport owns stdout. Bridge diagnostics must go to stderr; ordinary prints on stdout would corrupt the protocol stream.

## SDK and compatibility decision

OpenAI's current Plugins MCP server guide uses the official Python MCP SDK pinned to `mcp==1.30.0` and documents Streamable HTTP for hosted ChatGPT integrations. Bridge pins that SDK version in an optional extra for this first adapter. This is a deliberate compatibility baseline, not a claim that stdio connects directly to ChatGPT.

The local stdio adapter is for a local MCP host/process boundary. The eventual ChatGPT app requires a separately secured Streamable HTTP endpoint and device-initiated outbound relay/tunnel. The device must not expose a public listener. Before upgrading the SDK, verify the current OpenAI Plugins MCP guide, SDK migration notes, protocol negotiation, and the actual ChatGPT host behavior.

## Validation boundary

Adapter tests use an injected fake server factory, so the Core test suite does not need to import or download the optional SDK. A separate integration test with the pinned SDK and MCP Inspector is still required. No device validation has been performed.
