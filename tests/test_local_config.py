import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from termux_bridge.local_config import load_policy_context, save_native_full_access
from termux_bridge.policy import PermissionMode


class LocalConfigTests(unittest.TestCase):
    def test_missing_config_defaults_to_safe_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            context = load_policy_context(Path(directory) / "missing" / "config.json")
        self.assertEqual(context.mode, PermissionMode.SAFE)
        self.assertFalse(context.native_full_access_enabled)

    def test_owner_can_enable_and_disable_full_terminal_with_private_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-config" / "config.json"
            save_native_full_access(True, path)
            enabled = load_policy_context(path)
            self.assertEqual(enabled.mode, PermissionMode.FULL_ACCESS)
            self.assertTrue(enabled.native_full_access_enabled)
            self.assertEqual(enabled.allowed_environments, ("native",))
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)

            save_native_full_access(False, path)
            disabled = load_policy_context(path)
            self.assertEqual(disabled.mode, PermissionMode.SAFE)
            self.assertFalse(disabled.native_full_access_enabled)

    def test_rejects_symlink_config_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text("{}")
            os.chmod(target, 0o600)
            link = root / "config.json"
            link.symlink_to(target)
            with self.assertRaises(PermissionError):
                load_policy_context(link)

    def test_rejects_group_or_world_readable_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-config" / "config.json"
            save_native_full_access(True, path)
            os.chmod(path, 0o644)
            with self.assertRaises(PermissionError):
                load_policy_context(path)

    def test_rejects_unknown_or_inconsistent_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-config" / "config.json"
            path.parent.mkdir(mode=0o700)
            path.write_text(json.dumps({
                "schema_version": 1,
                "permission_mode": "full_access",
                "native_full_access_enabled": False,
                "allowed_environments": ["native"],
            }))
            os.chmod(path, 0o600)
            with self.assertRaises(ValueError):
                load_policy_context(path)

    def test_save_requires_boolean(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                save_native_full_access("yes", Path(directory) / "config.json")


if __name__ == "__main__":
    unittest.main()
