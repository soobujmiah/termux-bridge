"""Optional MCP stdio adapter over the provider-neutral Bridge Core."""
from __future__ import annotations

from typing import Any, Callable

from .core import BridgeCore, CoreError
from .local_config import load_policy_context
from .native_terminal import NativeTerminalExecutor
from .sessions import NativeSessionManager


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

    session_tools = {
        "bridge.terminal.session.start",
        "bridge.terminal.session.write",
        "bridge.terminal.session.read",
        "bridge.terminal.session.close",
        "bridge.terminal.session.list",
    }
    if session_tools <= {tool["name"] for tool in bridge.list_tools()}:
        @server.tool()
        def bridge_terminal_session_start(cwd: str | None = None) -> dict[str, Any]:
            """Start a persistent interactive Native Termux shell session."""
            args = {"cwd": cwd} if cwd is not None else {}
            try:
                return bridge.call_tool("bridge.terminal.session.start", args)
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_terminal_session_write(session_id: str, data: str) -> dict[str, Any]:
            """Send input to a persistent Native Termux shell session."""
            try:
                return bridge.call_tool(
                    "bridge.terminal.session.write",
                    {"session_id": session_id, "data": data},
                )
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_terminal_session_read(
            session_id: str, wait_seconds: float = 0.0, max_bytes: int = 65536
        ) -> dict[str, Any]:
            """Read bounded output from a persistent Native Termux shell session."""
            try:
                return bridge.call_tool(
                    "bridge.terminal.session.read",
                    {"session_id": session_id, "wait_seconds": wait_seconds, "max_bytes": max_bytes},
                )
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_terminal_session_close(session_id: str) -> dict[str, Any]:
            """Terminate a Bridge-owned persistent shell session."""
            try:
                return bridge.call_tool(
                    "bridge.terminal.session.close", {"session_id": session_id}
                )
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_terminal_session_list() -> dict[str, Any]:
            """List active Bridge-owned persistent shell sessions."""
            try:
                return bridge.call_tool("bridge.terminal.session.list")
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

    return server


def main() -> int:
    context = load_policy_context()
    terminal = (
        NativeTerminalExecutor(enabled=True)
        if context.native_full_access_enabled
        else None
    )
    sessions = (
        NativeSessionManager(enabled=True)
        if context.native_full_access_enabled
        else None
    )
    core = BridgeCore(
        policy_context=context,
        terminal_executor=terminal,
        session_manager=sessions,
    )
    server = create_server(core=core)
    # MCP stdio owns stdout. Do not print diagnostics from this process.
    try:
        server.run(transport="stdio")
    finally:
        if sessions is not None:
            sessions.close_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
