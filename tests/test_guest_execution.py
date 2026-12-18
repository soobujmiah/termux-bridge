import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from termux_bridge.approvals import ApprovalStore, OwnerApprovalAuthority

from termux_bridge.guest_execution import (
    ApprovalStoreConsumer,
    GuestCommandResult,
    GuestExecutionError,
    TernuxGuestExecutionAdapter,
)
from termux_bridge.runner import CommandResult


_FEATURE_LINE = (
    "feature.guest_execution.no_shared_storage │ "
    "Skips /sdcard and scoped storage grants"
)


class FakeCapabilityRunner:
    def __init__(self, status="ok", stdout=_FEATURE_LINE, truncated=False):
        self.status = status
        self.stdout = stdout
        self.stdout_truncated = truncated
        self.calls = []

    def run(self, argv):
        self.calls.append(tuple(argv))
        return CommandResult(tuple(argv), self.status, 0, self.stdout,
                             stdout_truncated=self.stdout_truncated)


class FakeApproval:
    def __init__(self, result=True):
        self.result = result
        self.calls = []

    def consume_once(self, approval_id, binding):
        self.calls.append((approval_id, binding))
        return self.result


class FakeCommandRunner:
    def __init__(self):
        self.calls = []

    def run(self, argv, *, timeout_seconds):
        self.calls.append((tuple(argv), timeout_seconds))
        return GuestCommandResult("ok", 0, "hello", "", False, False)


class GuestExecutionAdapterTests(unittest.TestCase):
    def make_adapter(self, *, approval=None, capabilities=None, command=None):
        return TernuxGuestExecutionAdapter(
            device_id="device-test-01",
            approval_consumer=approval,
            capability_runner=capabilities or FakeCapabilityRunner(),
            command_runner=command or FakeCommandRunner(),
        )

    def test_default_approval_consumer_denies_execution(self):
        command = FakeCommandRunner()
        adapter = self.make_adapter(command=command)
        with self.assertRaisesRegex(GuestExecutionError, "owner_approval_required"):
            adapter.execute(
                guest="debian", command_argv=["id"], approval_id="approval_1234567890"
            )
        self.assertEqual(command.calls, [])

    def test_missing_or_truncated_feature_fails_closed_before_approval(self):
        for runner in (
            FakeCapabilityRunner(stdout="manager.status │ Status"),
            FakeCapabilityRunner(stdout=_FEATURE_LINE, truncated=True),
            FakeCapabilityRunner(status="timeout"),
        ):
            approval = FakeApproval()
            command = FakeCommandRunner()
            adapter = self.make_adapter(
                approval=approval, capabilities=runner, command=command
            )
            with self.assertRaisesRegex(
                GuestExecutionError, "ternux_no_shared_storage_feature_unavailable"
            ):
                adapter.execute(
                    guest="debian", command_argv=["id"], approval_id="approval_1234567890"
                )
            self.assertEqual(approval.calls, [])
            self.assertEqual(command.calls, [])

    def test_approval_is_bound_to_exact_device_guest_and_argv(self):
        approval = FakeApproval()
        command = FakeCommandRunner()
        adapter = self.make_adapter(approval=approval, command=command)
        result = adapter.execute(
            guest="debian", command_argv=["printf", "%s", "hello"],
            approval_id="approval_1234567890", timeout_seconds=12,
        )
        self.assertEqual(result.stdout, "hello")
        self.assertEqual(len(approval.calls), 1)
        binding = approval.calls[0][1]
        self.assertEqual(binding.device_id, "device-test-01")
        self.assertEqual(binding.guest, "debian")
        self.assertEqual(binding.argv, ("printf", "%s", "hello"))
        self.assertEqual(len(binding.command_digest), 64)
        self.assertEqual(
            command.calls[0][0],
            ("tx", "distro", "exec", "debian", "--no-shared-storage", "--",
             "printf", "%s", "hello"),
        )
        self.assertEqual(command.calls[0][1], 12.0)

    def test_existing_durable_approval_store_consumes_exact_guest_plan_once(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ApprovalStore(Path(directory) / "approvals.sqlite3", clock=lambda: 1000)
            plan = {
                "approval_eligible": True,
                "device_id": "device-test-01",
                "guest": "debian",
                "argv": ["id"],
            }
            canonical = json.dumps(
                plan, ensure_ascii=True, separators=(",", ":"), sort_keys=True,
            ).encode("utf-8")
            plan["plan_digest"] = hashlib.sha256(canonical).hexdigest()
            authority = OwnerApprovalAuthority(
                store, owner_id="owner-a", device_id="device-test-01",
                confirm_locally=lambda prompt: True,
            )
            record = authority.issue(
                environment="ternux-guest", operation="execute", plan=plan,
            )
            command = FakeCommandRunner()
            adapter = self.make_adapter(
                approval=ApprovalStoreConsumer(store, owner_id="owner-a"),
                command=command,
            )
            first = adapter.execute(
                guest="debian", command_argv=["id"], approval_id=record.approval_id,
            )
            self.assertEqual(first.status, "ok")
            with self.assertRaisesRegex(GuestExecutionError, "owner_approval_required"):
                adapter.execute(
                    guest="debian", command_argv=["id"], approval_id=record.approval_id,
                )
            self.assertEqual(len(command.calls), 1)

    def test_approval_backend_failure_fails_closed(self):
        class BrokenApproval:
            def consume_once(self, approval_id, binding):
                raise OSError("storage unavailable")

        command = FakeCommandRunner()
        adapter = self.make_adapter(approval=BrokenApproval(), command=command)
        with self.assertRaisesRegex(GuestExecutionError, "approval_backend_unavailable"):
            adapter.execute(
                guest="debian", command_argv=["id"], approval_id="approval_1234567890"
            )
        self.assertEqual(command.calls, [])

    def test_invalid_guest_argv_and_approval_are_rejected(self):
        adapter = self.make_adapter(approval=FakeApproval())
        cases = [
            {"guest": "../debian", "command_argv": ["id"], "approval_id": "approval_1234567890"},
            {"guest": "debian", "command_argv": "id", "approval_id": "approval_1234567890"},
            {"guest": "debian", "command_argv": ["id", ""], "approval_id": "approval_1234567890"},
            {"guest": "debian", "command_argv": ["id"], "approval_id": "short"},
            {"guest": "debian", "command_argv": ["id"], "approval_id": "approval_1234567890",
             "timeout_seconds": 121},
        ]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(GuestExecutionError):
                    adapter.execute(**kwargs)


if __name__ == "__main__":
    unittest.main()
