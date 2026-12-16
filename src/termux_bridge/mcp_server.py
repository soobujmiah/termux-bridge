"""Optional MCP stdio adapter over the provider-neutral Bridge Core."""
from __future__ import annotations

from typing import Any, Callable

from .core import BridgeCore, CoreError
from .local_config import load_policy_context
from .native_terminal import NativeTerminalExecutor


def create_server(*, core: BridgeCore | None = None,
                  server_factory: Callable[..., Any] | None = None) -> Any:
    """Create an MCP server; factory injection keeps core tests SDK-independent."""
    if server_factory is None:
        try:
            from mcp.server.fastmcp import FastMCP
        except ImportError as exc:
            raise RuntimeError(
                "MCP support is optional. Install with: "
                "python -m pip install 'termux-bridge[mcp]'"
            ) from exc
        server_factory = FastMCP

    bridge = core or BridgeCore()
    server = server_factory("Termux Bridge")

    @server.tool()
    def bridge_inspect() -> dict[str, Any]:
        """Read-only discovery of Native Termux and documented Ternux capabilities."""
        return bridge.call_tool("bridge.inspect")

    @server.tool()
    def bridge_policy_preview(operation: str, environment: str,
                              target_path: str | None = None) -> dict[str, Any]:
        """Preview policy only; this tool never executes the requested operation."""
        arguments: dict[str, Any] = {
            "operation": operation,
            "environment": environment,
        }
        if target_path is not None:
            arguments["target_path"] = target_path
        try:
            return bridge.call_tool("bridge.policy.preview", arguments)
        except CoreError as exc:
            return {
                "ok": False,
                "error": {"code": exc.code, "message": exc.message},
                "executed": False,
            }

    if any(tool["name"] == "bridge.terminal.execute" for tool in bridge.list_tools()):
        @server.tool()
        def bridge_terminal_execute(
            command: str,
            environment: str = "native",
            cwd: str | None = None,
            timeout_seconds: float = 30.0,
        ) -> dict[str, Any]:
            """Run a bounded shell command under the owner's local full-terminal grant."""
            arguments: dict[str, Any] = {
                "command": command,
                "environment": environment,
                "timeout_seconds": timeout_seconds,
            }
            if cwd is not None:
                arguments["cwd"] = cwd
            try:
                return bridge.call_tool("bridge.terminal.execute", arguments)
            except CoreError as exc:
                return {
                    "ok": False,
                    "error": {"code": exc.code, "message": exc.message},
                    "executed": False,
                }

    return server


def main() -> int:
    context = load_policy_context()
    terminal = (
        NativeTerminalExecutor(enabled=True)
        if context.native_full_access_enabled
        else None
    )
    core = BridgeCore(policy_context=context, terminal_executor=terminal)
    server = create_server(core=core)
    # MCP stdio owns stdout. Do not print diagnostics from this process.
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
