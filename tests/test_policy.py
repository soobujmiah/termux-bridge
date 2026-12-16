import tempfile
import unittest
from pathlib import Path

from termux_bridge.policy import (
    Operation,
    PermissionMode,
    PolicyContext,
    PolicyEngine,
    PolicyRequest,
)


class PolicyEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = PolicyEngine()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "workspace"
        self.root.mkdir()
        self.context = PolicyContext(
            mode=PermissionMode.SAFE,
            workspace_roots=(str(self.root),),
            allowed_environments=("native", "debian"),
        )

    def tearDown(self):
        self.temp.cleanup()

    def decide(self, operation, path=None, environment="native", context=None):
        return self.engine.evaluate(
            context or self.context,
            PolicyRequest(operation, environment, str(path) if path is not None else None),
        )

    def test_read_only_inspection_is_allowed(self):
        self.assertTrue(self.decide(Operation.INSPECT).allowed)

    def test_read_and_list_are_confined_to_approved_workspace(self):
        target = self.root / "notes.txt"
        for operation in (Operation.READ, Operation.LIST):
            result = self.decide(operation, target)
            self.assertTrue(result.allowed)
            self.assertEqual(result.canonical_path, str(target.resolve()))

    def test_path_is_required_for_workspace_operations(self):
        self.assertEqual(self.decide(Operation.READ).reason, "workspace_path_required")

    def test_path_traversal_is_denied(self):
        target = str(self.root / ".." / "outside.txt")
        result = self.decide(Operation.READ, target)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason, "path_outside_approved_workspace")

    def test_symlink_escape_is_denied(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        link = self.root / "escape"
        link.symlink_to(outside, target_is_directory=True)
        result = self.decide(Operation.READ, link / "secret.txt")
        self.assertFalse(result.allowed)

    def test_shared_storage_is_denied_even_if_configured_as_workspace(self):
        context = PolicyContext(
            workspace_roots=("/sdcard",),
            allowed_environments=("native",),
        )
        result = self.decide(Operation.READ, "/sdcard/private.txt", context=context)
        self.assertFalse(result.allowed)

    def test_environment_must_be_explicitly_allowed(self):
        result = self.decide(Operation.INSPECT, environment="android-root")
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason, "environment_not_explicitly_allowed")

    def test_mutations_always_require_approval_and_remain_denied(self):
        operations = (
            Operation.WRITE, Operation.DELETE, Operation.PACKAGE_INSTALL,
            Operation.NETWORK_EXPOSE, Operation.SERVICE_RESTART, Operation.REBOOT,
        )
        for operation in operations:
            result = self.decide(operation, self.root / "file")
            self.assertFalse(result.allowed)
            self.assertTrue(result.requires_approval)

    def test_general_execution_is_not_available(self):
        result = self.decide(Operation.EXECUTE)
        self.assertFalse(result.allowed)
        self.assertFalse(result.requires_approval)

    def test_emergency_lock_denies_even_inspection(self):
        locked = PolicyContext(
            mode=PermissionMode.EMERGENCY_LOCK,
            workspace_roots=(str(self.root),),
            allowed_environments=("native", "debian"),
        )
        self.assertEqual(self.decide(Operation.INSPECT, context=locked).reason, "emergency_lock")

    def test_full_access_does_not_bypass_workspace_or_approval(self):
        full = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            workspace_roots=(str(self.root),),
            allowed_environments=("native", "debian"),
        )
        self.assertFalse(self.decide(Operation.READ, "/tmp/not-approved", context=full).allowed)
        self.assertTrue(self.decide(Operation.WRITE, self.root / "file", context=full).requires_approval)


if __name__ == "__main__":
    unittest.main()
