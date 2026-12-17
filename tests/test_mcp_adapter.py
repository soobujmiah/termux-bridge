import tempfile
import unittest

from termux_bridge.core import BridgeCore
from termux_bridge.mcp_server import create_server
from termux_bridge.native_terminal import NativeTerminalExecutor
from termux_bridge.policy import PermissionMode, PolicyContext
from termux_bridge.sessions import NativeSessionManager


class FakeServer:
    def __init__(self, name):
        self.name = name
        self.tools = {}

    def tool(self):
        def register(function):
            self.tools[function.__name__] = function
            return function
        return register


class McpAdapterTests(unittest.TestCase):
    def test_adapter_exposes_only_read_only_core_tools_by_default(self):
        server = create_server(server_factory=FakeServer)
        self.assertEqual(server.name, "Termux Bridge")
        self.assertEqual(set(server.tools), {"bridge_inspect", "bridge_dependency_plan", "bridge_policy_preview"})

    def test_policy_preview_never_executes(self):
        server = create_server(core=BridgeCore(), server_factory=FakeServer)
        result = server.tools["bridge_policy_preview"](operation="reboot", environment="native")
        self.assertFalse(result["data"]["allowed"])
        self.assertFalse(result["data"]["executed"])

    def test_unknown_operation_returns_structured_error(self):
        server = create_server(server_factory=FakeServer)
        result = server.tools["bridge_policy_preview"](operation="arbitrary_shell", environment="native")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "unsupported_operation")
        self.assertFalse(result["executed"])


    def test_session_tools_are_registered_only_with_local_owner_grant(self):
        context = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        with tempfile.TemporaryDirectory() as directory:
            core = BridgeCore(
                policy_context=context,
                terminal_executor=NativeTerminalExecutor(enabled=True, default_cwd=directory),
                session_manager=NativeSessionManager(
                    enabled=True, shell_path="/bin/sh", default_cwd=directory
                ),
            )
            server = create_server(core=core, server_factory=FakeServer)
            self.assertIn("bridge_terminal_session_start", server.tools)
            started = server.tools["bridge_terminal_session_start"](cwd=directory)
            sid = started["data"]["session_id"]
            try:
                self.assertIn("bridge_terminal_session_write", server.tools)
                self.assertIn("bridge_terminal_session_read", server.tools)
                self.assertIn("bridge_terminal_session_close", server.tools)
                self.assertIn("bridge_terminal_session_list", server.tools)
                sent = server.tools["bridge_terminal_session_write"](
                    session_id=sid, data="printf 'adapter-session-ok'\\n"
                )
                self.assertTrue(sent["ok"])
                output = ""
                for _ in range(15):
                    result = server.tools["bridge_terminal_session_read"](
                        session_id=sid, wait_seconds=0.1
                    )
                    output += result["data"]["output"]
                    if "adapter-session-ok" in output:
                        break
                self.assertIn("adapter-session-ok", output)
            finally:
                server.tools["bridge_terminal_session_close"](session_id=sid)

    def test_terminal_tool_is_registered_only_with_local_owner_grant(self):
        context = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        with tempfile.TemporaryDirectory() as directory:
            core = BridgeCore(
                policy_context=context,
                terminal_executor=NativeTerminalExecutor(enabled=True, default_cwd=directory),
            )
            server = create_server(core=core, server_factory=FakeServer)
            self.assertIn("bridge_terminal_execute", server.tools)
            result = server.tools["bridge_terminal_execute"](
                command="printf 'mcp-terminal-ok'",
                environment="native",
                cwd=directory,
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["stdout"], "mcp-terminal-ok")
        self.assertTrue(result["data"]["executed"])


if __name__ == "__main__":
    unittest.main()
