import asyncio
import json
import os
from pathlib import Path
import sys
import unittest

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    ClientSession = None
    StdioServerParameters = None
    stdio_client = None


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(ClientSession is None, "install termux-bridge[mcp] for SDK integration")
class McpSdkIntegrationTests(unittest.TestCase):
    def test_real_stdio_server_lists_tools_and_enforces_read_only_policy(self):
        async def exercise():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "termux_bridge", "serve-mcp"],
                env={
                    "PYTHONPATH": str(ROOT / "src"),
                    "PATH": os.environ.get("PATH", ""),
                },
            )
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()

                    listed = await session.list_tools()
                    names = {tool.name for tool in listed.tools}
                    self.assertEqual(
                        names,
                        {"bridge_inspect", "bridge_policy_preview"},
                    )

                    result = await session.call_tool(
                        "bridge_policy_preview",
                        arguments={"operation": "reboot", "environment": "native"},
                    )
                    self.assertFalse(result.isError)
                    text_blocks = [
                        item.text for item in result.content
                        if getattr(item, "type", None) == "text"
                    ]
                    self.assertTrue(text_blocks)
                    payload = json.loads(text_blocks[0])
                    self.assertTrue(payload["ok"])
                    self.assertFalse(payload["data"]["allowed"])
                    self.assertFalse(payload["data"]["executed"])

        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
