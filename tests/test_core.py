import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from termux_bridge.core import BridgeCore, CoreError
from termux_bridge.native_terminal import NativeTerminalExecutor
from termux_bridge.job_executor import NativeJobExecutor
from termux_bridge.jobs import JobStore
from termux_bridge.policy import PermissionMode, PolicyContext
from termux_bridge.sessions import NativeSessionManager


class CoreApiTests(unittest.TestCase):
    def test_only_read_only_tools_are_advertised_by_default(self):
        tools = BridgeCore().list_tools()
        self.assertEqual([item["name"] for item in tools], ["bridge.inspect", "bridge.dependency.plan", "bridge.policy.preview"])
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

    def test_dependency_plan_is_read_only_and_blocks_unverified_sources(self):
        from termux_bridge.dependency_planner import PackageManagerEvidence
        evidence = PackageManagerEvidence(
            "termux-pkg", "/data/data/com.termux/files/usr/bin/pkg", "native", "test"
        )
        with patch("termux_bridge.core.detect_native_package_manager", return_value=evidence):
            result = BridgeCore().call_tool("bridge.dependency.plan", {
                "packages": ["git", "python"], "environment": "native",
            })
        self.assertTrue(result["ok"])
        self.assertFalse(result["executed"])
        self.assertFalse(result["data"]["approval_eligible"])
        self.assertEqual(result["data"]["source_status"], "unverified")
        self.assertEqual(result["data"]["status"], "preview_only_blocked")

    def test_dependency_plan_does_not_assume_guest_execution(self):
        with self.assertRaises(CoreError) as caught:
            BridgeCore().call_tool("bridge.dependency.plan", {
                "packages": ["git"], "environment": "debian",
            })
        self.assertEqual(caught.exception.code, "invalid_arguments")

    def test_dependency_plan_fails_closed_without_native_package_manager(self):
        with patch("termux_bridge.core.detect_native_package_manager", return_value=None):
            with self.assertRaises(CoreError) as caught:
                BridgeCore().call_tool("bridge.dependency.plan", {
                    "packages": ["git"], "environment": "native",
                })
        self.assertEqual(caught.exception.code, "dependency_plan_unavailable")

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

    def test_terminal_tool_is_not_advertised_without_local_owner_grant(self):
        context = PolicyContext(mode=PermissionMode.FULL_ACCESS, allowed_environments=("native",))
        core = BridgeCore(
            policy_context=context,
            terminal_executor=NativeTerminalExecutor(enabled=True),
        )
        self.assertNotIn("bridge.terminal.execute", {item["name"] for item in core.list_tools()})
        with self.assertRaises(CoreError) as caught:
            core.call_tool("bridge.terminal.execute", {"command": "echo no"})
        self.assertEqual(caught.exception.code, "terminal_disabled")

    def test_owner_enabled_native_terminal_executes_and_returns_bounded_result(self):
        with tempfile.TemporaryDirectory() as directory:
            context = PolicyContext(
                mode=PermissionMode.FULL_ACCESS,
                allowed_environments=("native",),
                native_full_access_enabled=True,
            )
            core = BridgeCore(
                policy_context=context,
                terminal_executor=NativeTerminalExecutor(enabled=True, default_cwd=directory),
            )
            names = {item["name"] for item in core.list_tools()}
            self.assertIn("bridge.terminal.execute", names)
            result = core.call_tool(
                "bridge.terminal.execute",
                {"command": "printf 'core-terminal-ok'", "cwd": directory},
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["stdout"], "core-terminal-ok")
        self.assertEqual(result["data"]["status"], "ok")
        self.assertTrue(result["data"]["executed"])


    def test_persistent_sessions_are_only_advertised_after_local_grant(self):
        context = PolicyContext(mode=PermissionMode.FULL_ACCESS, allowed_environments=("native",))
        core = BridgeCore(
            policy_context=context,
            terminal_executor=NativeTerminalExecutor(enabled=True),
            session_manager=NativeSessionManager(enabled=True, shell_path="/bin/sh"),
        )
        self.assertFalse(any(name.startswith("bridge.terminal.session.") for name in
                             (item["name"] for item in core.list_tools())))

    def test_persistent_session_round_trip_through_core(self):
        with tempfile.TemporaryDirectory() as directory:
            context = PolicyContext(
                mode=PermissionMode.FULL_ACCESS,
                allowed_environments=("native",),
                native_full_access_enabled=True,
            )
            sessions = NativeSessionManager(enabled=True, shell_path="/bin/sh", default_cwd=directory)
            core = BridgeCore(
                policy_context=context,
                terminal_executor=NativeTerminalExecutor(enabled=True, default_cwd=directory),
                session_manager=sessions,
            )
            try:
                started = core.call_tool("bridge.terminal.session.start", {"cwd": directory})
                sid = started["data"]["session_id"]
                names = {item["name"] for item in core.list_tools()}
                self.assertIn("bridge.terminal.session.write", names)
                core.call_tool("bridge.terminal.session.write", {
                    "session_id": sid, "data": "export CORE_SESSION_TEST=ok\\nprintf '%s\\n' \"$CORE_SESSION_TEST\"\\n"
                })
                output = ""
                for _ in range(15):
                    read = core.call_tool("bridge.terminal.session.read", {
                        "session_id": sid, "wait_seconds": 0.1
                    })
                    output += read["data"]["output"]
                    if "ok" in output:
                        break
                self.assertIn("ok", output)
                listed = core.call_tool("bridge.terminal.session.list")
                self.assertEqual(len(listed["data"]["sessions"]), 1)
                closed = core.call_tool("bridge.terminal.session.close", {"session_id": sid})
                self.assertEqual(closed["data"]["status"], "closed")
            finally:
                sessions.close_all()

    def test_terminal_rejects_shared_storage_working_directory(self):
        context = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        core = BridgeCore(
            policy_context=context,
            terminal_executor=NativeTerminalExecutor(enabled=True),
        )
        with self.assertRaises(CoreError) as caught:
            core.call_tool(
                "bridge.terminal.execute",
                {"command": "pwd", "cwd": "/sdcard"},
            )
        self.assertEqual(caught.exception.code, "working_directory_denied")

    def test_terminal_timeout_limit_is_validated_before_execution(self):
        context = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        core = BridgeCore(
            policy_context=context,
            terminal_executor=NativeTerminalExecutor(enabled=True),
        )
        with self.assertRaises(CoreError) as caught:
            core.call_tool(
                "bridge.terminal.execute",
                {"command": "sleep 1", "timeout_seconds": 121},
            )
        self.assertEqual(caught.exception.code, "invalid_arguments")

    def test_tracked_jobs_are_gated_and_workspace_policy_is_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            context = PolicyContext(
                mode=PermissionMode.FULL_ACCESS,
                allowed_environments=("native",),
                native_full_access_enabled=True,
            )
            terminal = NativeTerminalExecutor(enabled=True, default_cwd=directory)
            jobs = NativeJobExecutor(JobStore(Path(directory) / "jobs.sqlite3"), terminal)
            core = BridgeCore(policy_context=context, terminal_executor=terminal, job_executor=jobs)
            try:
                names = {item["name"] for item in core.list_tools()}
                self.assertIn("bridge.job.submit", names)
                with self.assertRaises(CoreError) as caught:
                    core.call_tool("bridge.job.submit", {
                        "command": "pwd", "cwd": "/sdcard"
                    })
                self.assertEqual(caught.exception.code, "working_directory_denied")
                with self.assertRaises(CoreError) as caught:
                    core.call_tool("bridge.job.submit", {
                        "command": "pwd", "environment": "debian"
                    })
                self.assertEqual(caught.exception.code, "environment_not_allowed")
            finally:
                jobs.close()


if __name__ == "__main__":
    unittest.main()
