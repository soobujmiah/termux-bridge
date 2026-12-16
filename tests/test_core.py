import unittest
from unittest.mock import patch

from termux_bridge.core import BridgeCore, CoreError
from termux_bridge.policy import PolicyContext


class CoreApiTests(unittest.TestCase):
    def test_only_read_only_tools_are_advertised(self):
        tools = BridgeCore().list_tools()
        self.assertEqual([item["name"] for item in tools], ["bridge.inspect", "bridge.policy.preview"])
        self.assertTrue(all("inputSchema" in item for item in tools))

    @patch("termux_bridge.core.discover")
    def test_inspect_returns_discovery_report(self, discover):
        discover.return_value.to_dict.return_value = {"api_version": "0.1"}
        result = BridgeCore().call_tool("bridge.inspect")
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["api_version"], "0.1")

    def test_inspect_rejects_extra_arguments(self):
        with self.assertRaises(CoreError) as caught:
            BridgeCore().call_tool("bridge.inspect", {"path": "/tmp"})
        self.assertEqual(caught.exception.code, "invalid_arguments")

    def test_policy_preview_is_not_execution(self):
        result = BridgeCore().call_tool(
            "bridge.policy.preview",
            {"operation": "reboot", "environment": "native"},
        )
        self.assertFalse(result["data"]["allowed"])
        self.assertTrue(result["data"]["requires_approval"])
        self.assertFalse(result["data"]["executed"])

    def test_policy_preview_rejects_unknown_fields(self):
        with self.assertRaises(CoreError):
            BridgeCore().call_tool(
                "bridge.policy.preview",
                {"operation": "inspect", "environment": "native", "force": True},
            )

    def test_policy_preview_rejects_unknown_operation(self):
        with self.assertRaises(CoreError) as caught:
            BridgeCore().call_tool(
                "bridge.policy.preview",
                {"operation": "shell", "environment": "native"},
            )
        self.assertEqual(caught.exception.code, "unsupported_operation")

    def test_unknown_tool_is_structured_error(self):
        with self.assertRaises(CoreError) as caught:
            BridgeCore().call_tool("bridge.shell", {})
        self.assertEqual(caught.exception.code, "tool_not_found")

    def test_policy_context_is_explicitly_injected(self):
        core = BridgeCore(policy_context=PolicyContext(allowed_environments=("debian",)))
        result = core.call_tool(
            "bridge.policy.preview",
            {"operation": "inspect", "environment": "native"},
        )
        self.assertFalse(result["data"]["allowed"])


if __name__ == "__main__":
    unittest.main()
