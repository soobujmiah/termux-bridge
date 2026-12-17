"""Optional MCP stdio adapter over the provider-neutral Bridge Core."""
from __future__ import annotations

from typing import Any, Callable

from .core import BridgeCore, CoreError
from .local_config import default_config_path, load_policy_context
from .native_terminal import NativeTerminalExecutor
from .job_executor import NativeJobExecutor
from .jobs import JobStore
from .sessions import NativeSessionManager


def create_server(*, core: BridgeCore | None = None,
                  server_factory: Callable[..., Any] | None = None) -> Any:
    """Create an MCP server; factory injection keeps core tests SDK-independent."""
    if server_factory is None:
        try:
            from mcp.server.mcpserver import MCPServer
        except ImportError as exc:
            raise RuntimeError(
                "MCP support is optional. Install with: "
                "python -m pip install 'termux-bridge[mcp]'"
            ) from exc
        server_factory = MCPServer

    bridge = core or BridgeCore()
    server = server_factory("Termux Bridge")

    @server.tool()
    def bridge_inspect() -> dict[str, Any]:
        """Read-only discovery of Native Termux and documented Ternux capabilities."""
        return bridge.call_tool("bridge.inspect")

    @server.tool()
    def bridge_dependency_plan(packages: list[str], environment: str = "native") -> dict[str, Any]:
        """Preview a Native Termux dependency plan without installing anything."""
        try:
            return bridge.call_tool("bridge.dependency.plan", {
                "packages": packages, "environment": environment,
            })
        except CoreError as exc:
            return {
                "ok": False,
                "error": {"code": exc.code, "message": exc.message},
                "executed": False,
            }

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


    job_tool_names = {"bridge.job.submit", "bridge.job.get", "bridge.job.list", "bridge.job.logs", "bridge.job.cancel"}
    if job_tool_names <= {tool["name"] for tool in bridge.list_tools()}:
        @server.tool()
        def bridge_job_submit(command: str, environment: str = "native", cwd: str | None = None, timeout_seconds: float = 900.0) -> dict[str, Any]:
            args: dict[str, Any] = {"command": command, "environment": environment, "timeout_seconds": timeout_seconds}
            if cwd is not None:
                args["cwd"] = cwd
            try:
                return bridge.call_tool("bridge.job.submit", args)
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_job_get(job_id: str) -> dict[str, Any]:
            try:
                return bridge.call_tool("bridge.job.get", {"job_id": job_id})
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_job_list(limit: int = 50) -> dict[str, Any]:
            try:
                return bridge.call_tool("bridge.job.list", {"limit": limit})
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_job_logs(job_id: str, limit: int = 100) -> dict[str, Any]:
            try:
                return bridge.call_tool("bridge.job.logs", {"job_id": job_id, "limit": limit})
            except CoreError as exc:
                return {"ok": False, "error": {"code": exc.code, "message": exc.message}}

        @server.tool()
        def bridge_job_cancel(job_id: str) -> dict[str, Any]:
            try:
                return bridge.call_tool("bridge.job.cancel", {"job_id": job_id})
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
    jobs = None
    if context.native_full_access_enabled and terminal is not None:
        jobs = NativeJobExecutor(JobStore(default_config_path().parent / "jobs.sqlite3"), terminal)
    core = BridgeCore(
        policy_context=context,
        terminal_executor=terminal,
        session_manager=sessions,
        job_executor=jobs,
    )
    server = create_server(core=core)
    # MCP stdio owns stdout. Do not print diagnostics from this process.
    try:
        server.run(transport="stdio")
    finally:
        if jobs is not None:
            jobs.close()
        if sessions is not None:
            sessions.close_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
