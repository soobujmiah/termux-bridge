import os
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from termux_bridge.runner import ReadOnlyCommandRunner


class RunnerTests(unittest.TestCase):
    def test_rejects_empty_argv(self):
        with self.assertRaises(ValueError):
            ReadOnlyCommandRunner().run([])

    def test_rejects_nul_in_argv(self):
        with self.assertRaises(ValueError):
            ReadOnlyCommandRunner().run(("echo", "bad\x00arg"))

    def test_streams_and_caps_stdout_and_stderr(self):
        code = "import sys; sys.stdout.write('A' * 200000); sys.stderr.write('B' * 200000)"
        result = ReadOnlyCommandRunner(output_limit_bytes=128).run((sys.executable, "-c", code))
        self.assertEqual(result.status, "ok")
        self.assertEqual(len(result.stdout.encode("utf-8")), 128)
        self.assertEqual(len(result.stderr.encode("utf-8")), 128)
        self.assertTrue(result.stdout_truncated)
        self.assertTrue(result.stderr_truncated)

    def test_timeout_kills_direct_child(self):
        result = ReadOnlyCommandRunner(timeout_seconds=0.1).run(
            (sys.executable, "-c", "import time; time.sleep(5)")
        )
        self.assertEqual(result.status, "timeout")
        self.assertEqual(result.error, "probe_timeout")
        self.assertIsNotNone(result.returncode)

    @unittest.skipUnless(os.name == "posix", "process-group cleanup is POSIX-specific")
    def test_parent_exit_does_not_leave_descendant_holding_pipes(self):
        child = "import time; time.sleep(5)"
        parent = (
            "import subprocess, sys; "
            f"subprocess.Popen([sys.executable, '-c', {child!r}])"
        )
        started = time.monotonic()
        result = ReadOnlyCommandRunner(timeout_seconds=2).run((sys.executable, "-c", parent))
        elapsed = time.monotonic() - started
        self.assertEqual(result.status, "ok")
        self.assertLess(elapsed, 1.0)

    def test_missing_executable_is_nonfatal(self):
        result = ReadOnlyCommandRunner().run(("termux-bridge-command-that-does-not-exist",))
        self.assertEqual(result.status, "unavailable")

    def test_does_not_use_shell(self):
        with patch("termux_bridge.runner.subprocess.Popen", side_effect=FileNotFoundError) as popen:
            ReadOnlyCommandRunner().run(("tool", "argument"))
        self.assertFalse(popen.call_args.kwargs["shell"])
        self.assertIn("start_new_session", popen.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
