import tempfile
import unittest

from termux_bridge.native_terminal import NativeTerminalExecutor


class NativeTerminalExecutorTests(unittest.TestCase):
    def test_executor_is_disabled_by_default(self):
        executor = NativeTerminalExecutor()
        with self.assertRaises(PermissionError):
            executor.run("printf denied")

    def test_executes_shell_command_and_returns_output(self):
        with tempfile.TemporaryDirectory() as directory:
            executor = NativeTerminalExecutor(enabled=True, default_cwd=directory)
            result = executor.run("printf 'bridge-terminal-ok'")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "bridge-terminal-ok")
        self.assertEqual(result.cwd, directory)

    def test_supports_shell_composition_and_stderr(self):
        executor = NativeTerminalExecutor(enabled=True)
        result = executor.run("printf 'out'; printf 'err' >&2; test 2 -gt 1")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.stdout, "out")
        self.assertEqual(result.stderr, "err")

    def test_timeout_terminates_command(self):
        executor = NativeTerminalExecutor(enabled=True, max_timeout_seconds=2)
        result = executor.run("sleep 5", timeout_seconds=0.1)
        self.assertEqual(result.status, "timeout")
        self.assertEqual(result.error, "command_timeout")

    def test_output_is_bounded_and_truncation_is_reported(self):
        executor = NativeTerminalExecutor(enabled=True, output_limit_bytes=128)
        result = executor.run("python -c \"print('x' * 1000)\"")
        self.assertEqual(result.status, "ok")
        self.assertTrue(result.stdout_truncated)
        self.assertLessEqual(len(result.stdout.encode()), 128)

    def test_rejects_relative_or_missing_working_directory(self):
        executor = NativeTerminalExecutor(enabled=True)
        with self.assertRaises(ValueError):
            executor.run("true", cwd="relative/path")
        with self.assertRaises(ValueError):
            executor.run("true", cwd="/this/path/should/not/exist/termux-bridge")

    def test_rejects_invalid_timeout_and_empty_command(self):
        executor = NativeTerminalExecutor(enabled=True)
        for command in ("", "   ", "echo\x00bad"):
            with self.assertRaises(ValueError):
                executor.run(command)
        with self.assertRaises(ValueError):
            executor.run("true", timeout_seconds=121)


if __name__ == "__main__":
    unittest.main()
