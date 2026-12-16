import unittest
from unittest.mock import patch

from termux_bridge.runner import ReadOnlyCommandRunner


class RunnerTests(unittest.TestCase):
    def test_rejects_empty_argv(self):
        with self.assertRaises(ValueError):
            ReadOnlyCommandRunner().run([])

    def test_uses_no_shell_and_bounded_timeout(self):
        with patch("termux_bridge.runner.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "abcdef"
            run.return_value.stderr = ""
            result = ReadOnlyCommandRunner(timeout_seconds=1, output_limit_bytes=4).run(("echo", "ok"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.stdout, "abcd")
        kwargs = run.call_args.kwargs
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["timeout"], 1)
        self.assertIsNotNone(kwargs["stdin"])

    def test_subprocess_output_uses_lossy_utf8_decoding(self):
        with patch("termux_bridge.runner.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "valid � replacement"
            run.return_value.stderr = ""
            ReadOnlyCommandRunner().run(("tool",))
        self.assertEqual(run.call_args.kwargs["encoding"], "utf-8")
        self.assertEqual(run.call_args.kwargs["errors"], "replace")

    def test_missing_executable_is_nonfatal(self):
        with patch("termux_bridge.runner.subprocess.run", side_effect=FileNotFoundError):
            result = ReadOnlyCommandRunner().run(("not-a-real-command",))
        self.assertEqual(result.status, "unavailable")


if __name__ == "__main__":
    unittest.main()
