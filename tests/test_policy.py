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
        self.assertEqual(self.decide(Operation.READ).reason, "absolute_path_required")

    def test_path_traversal_is_denied(self):
        target = str(self.root / ".." / "outside.txt")
        result = self.decide(Operation.READ, target)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason, "invalid_absolute_path")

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

    def test_mutations_require_approval_in_safe_mode(self):
        operations = (
            Operation.WRITE, Operation.DELETE, Operation.PACKAGE_INSTALL,
            Operation.NETWORK_EXPOSE, Operation.SERVICE_RESTART, Operation.REBOOT,
        )
        for operation in operations:
            result = self.decide(operation, self.root / "file")
            self.assertFalse(result.allowed)
            self.assertTrue(result.requires_approval)

    def test_general_execution_is_not_available_without_local_full_access_grant(self):
        result = self.decide(Operation.EXECUTE)
        self.assertFalse(result.allowed)
        self.assertFalse(result.requires_approval)

    def test_emergency_lock_denies_even_inspection(self):
        locked = PolicyContext(
            mode=PermissionMode.EMERGENCY_LOCK,
            workspace_roots=(str(self.root),),
            allowed_environments=("native", "debian"),
            native_full_access_enabled=True,
        )
        self.assertEqual(self.decide(Operation.INSPECT, context=locked).reason, "emergency_lock")
        self.assertFalse(self.decide(Operation.EXECUTE, context=locked).allowed)

    def test_full_access_mode_alone_does_not_expand_filesystem_or_execution(self):
        full = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            workspace_roots=(str(self.root),),
            allowed_environments=("native", "debian"),
        )
        self.assertFalse(self.decide(Operation.READ, "/tmp/not-approved", context=full).allowed)
        self.assertTrue(self.decide(Operation.WRITE, self.root / "file", context=full).requires_approval)
        self.assertFalse(self.decide(Operation.EXECUTE, context=full).allowed)

    def test_local_native_full_access_grant_allows_termux_userland_filesystem_and_shell(self):
        full = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        for operation in (Operation.READ, Operation.LIST, Operation.WRITE):
            result = self.decide(operation, "/tmp/bridge-file", context=full)
            self.assertTrue(result.allowed, result.reason)
            self.assertEqual(result.reason, "native_full_access_filesystem")
        execution = self.decide(Operation.EXECUTE, context=full)
        self.assertTrue(execution.allowed)
        self.assertEqual(execution.reason, "native_full_terminal_enabled")

    def test_native_full_access_does_not_grant_shared_storage(self):
        full = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        for operation in (Operation.READ, Operation.LIST, Operation.WRITE):
            result = self.decide(operation, "/sdcard/secret.txt", context=full)
            self.assertFalse(result.allowed)
            self.assertEqual(result.reason, "android_shared_storage_not_granted")

    def test_native_full_access_does_not_grant_other_environments(self):
        full = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native", "debian"),
            native_full_access_enabled=True,
        )
        result = self.decide(Operation.EXECUTE, environment="debian", context=full)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason, "native_full_terminal_not_enabled")

    def test_high_impact_structured_operations_still_require_approval(self):
        full = PolicyContext(
            mode=PermissionMode.FULL_ACCESS,
            allowed_environments=("native",),
            native_full_access_enabled=True,
        )
        for operation in (
            Operation.DELETE, Operation.PACKAGE_INSTALL, Operation.NETWORK_EXPOSE,
            Operation.SERVICE_RESTART, Operation.REBOOT,
        ):
            result = self.decide(operation, "/tmp/target", context=full)
            self.assertFalse(result.allowed)
            self.assertTrue(result.requires_approval)


if __name__ == "__main__":
    unittest.main()
