import select
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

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
                manager.write(session.session_id, "export BRIDGE_SESSION_TEST=alive\n")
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

    def test_waiting_read_does_not_block_write_to_same_session(self):
        manager = self.make_manager(max_wait_seconds=1)
        session = manager.start()
        select_waiting = threading.Event()
        real_select = select.select

        def observed_select(*args):
            select_waiting.set()
            return real_select(*args)

        read_result = []
        reader = threading.Thread(
            target=lambda: read_result.append(manager.read(session.session_id, wait_seconds=0.8))
        )
        try:
            with patch("termux_bridge.sessions.select.select", side_effect=observed_select):
                reader.start()
                self.assertTrue(select_waiting.wait(timeout=1))
                started = time.monotonic()
                manager.write(session.session_id, "printf 'same-session-wakeup\\n'\n")
            elapsed = time.monotonic() - started
            reader.join(timeout=1.2)
            self.assertFalse(reader.is_alive(), "read did not wake after same-session input")
            self.assertLess(elapsed, 0.6, "write waited behind the blocking read")
            self.assertIn("same-session-wakeup", "".join(item.output for item in read_result))
        finally:
            manager.close_all()
            reader.join(timeout=1)

    def test_waiting_read_does_not_block_unrelated_session_write_or_close(self):
        manager = self.make_manager(max_wait_seconds=1)
        waiting = manager.start()
        other = manager.start()
        select_waiting = threading.Event()
        real_select = select.select

        def observed_select(*args):
            select_waiting.set()
            return real_select(*args)

        reader = threading.Thread(
            target=lambda: manager.read(waiting.session_id, wait_seconds=0.8)
        )
        try:
            with patch("termux_bridge.sessions.select.select", side_effect=observed_select):
                reader.start()
                self.assertTrue(select_waiting.wait(timeout=1))
                started = time.monotonic()
                manager.write(other.session_id, "printf 'other-session-wakeup\\n'\n")
            self.assertLess(time.monotonic() - started, 0.6)
            started = time.monotonic()
            manager.close(other.session_id)
            self.assertLess(time.monotonic() - started, 0.6)
            reader.join(timeout=1.2)
            self.assertFalse(reader.is_alive())
        finally:
            manager.close_all()
            reader.join(timeout=1)

    def test_missing_session_is_rejected(self):
        manager = self.make_manager()
        with self.assertRaises(KeyError):
            manager.read("missing-session")

    def test_write_backpressure_is_bounded(self):
        manager = self.make_manager(max_write_wait_seconds=0.01)
        session = manager.start()
        try:
            with patch("termux_bridge.sessions.os.write", side_effect=BlockingIOError):
                with patch("termux_bridge.sessions.select.select", return_value=([], [], [])):
                    with self.assertRaisesRegex(TimeoutError, "session_write_backpressure_timeout"):
                        manager.write(session.session_id, "x" * 4096)
        finally:
            manager.close_all()


if __name__ == "__main__":
    unittest.main()
