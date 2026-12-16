import tempfile
import time
import unittest

from termux_bridge.sessions import NativeSessionManager


class NativeSessionManagerTests(unittest.TestCase):
    def make_manager(self, **kwargs):
        options = {
            "enabled": True, "shell_path": "/bin/sh",
            "default_cwd": tempfile.gettempdir(), "max_wait_seconds": 1,
        }
        options.update(kwargs)
        return NativeSessionManager(**options)

    def read_until(self, manager, sid, marker):
        output = ""
        deadline = time.monotonic() + 2
        while marker not in output and time.monotonic() < deadline:
            result = manager.read(sid, wait_seconds=0.1)
            output += result.output
            if result.status == "exited":
                break
        return output

    def test_disabled_manager_rejects_session_start(self):
        manager = NativeSessionManager(enabled=False, shell_path="/bin/sh")
        with self.assertRaises(PermissionError):
            manager.start()

    def test_persistent_shell_preserves_working_directory_and_variables(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = self.make_manager(default_cwd=directory)
            session = manager.start()
            try:
                manager.write(session.session_id, "cd /\nexport BRIDGE_SESSION_TEST=alive\n")
                manager.write(session.session_id, "printf 'cwd=%s value=%s\\n' \"$PWD\" \"$BRIDGE_SESSION_TEST\"\n")
                output = self.read_until(manager, session.session_id, "value=alive")
                self.assertIn(f"cwd={directory}", output)
                self.assertIn("value=alive", output)
            finally:
                manager.close_all()

    def test_session_capacity_is_bounded(self):
        manager = self.make_manager(max_sessions=1)
        first = manager.start()
        try:
            with self.assertRaisesRegex(RuntimeError, "session_capacity_exceeded"):
                manager.start()
        finally:
            manager.close(first.session_id)

    def test_input_and_read_limits_are_enforced(self):
        manager = self.make_manager(max_input_bytes=8, max_read_bytes=16)
        session = manager.start()
        try:
            with self.assertRaises(ValueError):
                manager.write(session.session_id, "x" * 9)
            with self.assertRaises(ValueError):
                manager.read(session.session_id, max_bytes=17)
        finally:
            manager.close_all()

    def test_close_terminates_session_and_removes_it(self):
        manager = self.make_manager()
        session = manager.start()
        result = manager.close(session.session_id)
        self.assertEqual(result.status, "closed")
        self.assertEqual(manager.list_sessions(), [])

    def test_missing_session_is_rejected(self):
        manager = self.make_manager()
        with self.assertRaises(KeyError):
            manager.read("missing-session")


if __name__ == "__main__":
    unittest.main()
