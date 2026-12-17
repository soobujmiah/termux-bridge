import asyncio
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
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
                    "HOME": str(Path.home()),
                },
            )
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()

                    listed = await session.list_tools()
                    names = {tool.name for tool in listed.tools}
                    self.assertEqual(
                        names,
                        {"bridge_inspect", "bridge_dependency_plan", "bridge_policy_preview"},
                    )

                    result = await session.call_tool(
                        "bridge_policy_preview",
                        arguments={"operation": "reboot", "environment": "native"},
                    )
                    self.assertFalse(result.is_error)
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


    def test_real_stdio_server_supports_persistent_sessions_after_local_grant(self):
        from termux_bridge.local_config import save_native_full_access

        async def exercise(prefix: Path, home: Path):
            config = prefix / "etc" / "termux-bridge" / "config.json"
            save_native_full_access(True, config)
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "termux_bridge", "serve-mcp"],
                env={
                    "PYTHONPATH": str(ROOT / "src"),
                    "PATH": os.environ.get("PATH", ""),
                    "PREFIX": str(prefix),
                    "HOME": str(home),
                    "SHELL": shutil.which("bash") or shutil.which("sh") or "/bin/sh",
                },
            )
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    names = {tool.name for tool in listed.tools}
                    self.assertIn("bridge_terminal_session_start", names)
                    self.assertIn("bridge_terminal_session_write", names)
                    self.assertIn("bridge_terminal_session_read", names)
                    self.assertIn("bridge_terminal_session_close", names)

                    started = await session.call_tool(
                        "bridge_terminal_session_start", arguments={"cwd": str(home)}
                    )
                    payload = json.loads(next(
                        item.text for item in started.content
                        if getattr(item, "type", None) == "text"
                    ))
                    self.assertTrue(payload["ok"])
                    sid = payload["data"]["session_id"]
                    try:
                        await session.call_tool(
                            "bridge_terminal_session_write",
                            arguments={"session_id": sid, "data": "export SDK_SESSION_TEST=active\\nprintf '%s\\n' \"$SDK_SESSION_TEST\"\\n"},
                        )
                        output = ""
                        for _ in range(15):
                            result = await session.call_tool(
                                "bridge_terminal_session_read",
                                arguments={"session_id": sid, "wait_seconds": 0.1},
                            )
                            block = next(
                                item.text for item in result.content
                                if getattr(item, "type", None) == "text"
                            )
                            output += json.loads(block)["data"]["output"]
                            if "active" in output:
                                break
                        self.assertIn("active", output)
                    finally:
                        await session.call_tool(
                            "bridge_terminal_session_close",
                            arguments={"session_id": sid},
                        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prefix = root / "prefix"
            home = root / "home"
            prefix.mkdir()
            home.mkdir()
            asyncio.run(exercise(prefix, home))

    def test_real_stdio_server_executes_command_only_after_local_full_access_grant(self):
        from termux_bridge.local_config import save_native_full_access

        async def exercise(prefix: Path, home: Path):
            config = prefix / "etc" / "termux-bridge" / "config.json"
            save_native_full_access(True, config)
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "termux_bridge", "serve-mcp"],
                env={
                    "PYTHONPATH": str(ROOT / "src"),
                    "PATH": os.environ.get("PATH", ""),
                    "PREFIX": str(prefix),
                    "HOME": str(home),
                    "SHELL": shutil.which("bash") or shutil.which("sh") or "/bin/sh",
                },
            )
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    names = {tool.name for tool in listed.tools}
                    self.assertIn("bridge_terminal_execute", names)

                    result = await session.call_tool(
                        "bridge_terminal_execute",
                        arguments={
                            "command": "printf 'mcp-full-access-ok'",
                            "environment": "native",
                            "cwd": str(home),
                        },
                    )
                    self.assertFalse(result.is_error)
                    text_blocks = [
                        item.text for item in result.content
                        if getattr(item, "type", None) == "text"
                    ]
                    self.assertTrue(text_blocks)
                    payload = json.loads(text_blocks[0])
                    self.assertTrue(payload["ok"])
                    self.assertEqual(payload["data"]["status"], "ok")
                    self.assertEqual(payload["data"]["stdout"], "mcp-full-access-ok")
                    self.assertTrue(payload["data"]["executed"])

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prefix = root / "prefix"
            home = root / "home"
            prefix.mkdir()
            home.mkdir()
            asyncio.run(exercise(prefix, home))


if __name__ == "__main__":
    unittest.main()
