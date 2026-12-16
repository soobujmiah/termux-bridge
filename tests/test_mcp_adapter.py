import unittest

from termux_bridge.core import BridgeCore
from termux_bridge.mcp_server import create_server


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
    def test_adapter_exposes_only_read_only_core_tools(self):
        server = create_server(server_factory=FakeServer)
        self.assertEqual(server.name, "Termux Bridge")
        self.assertEqual(set(server.tools), {"bridge_inspect", "bridge_policy_preview"})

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


if __name__ == "__main__":
    unittest.main()
