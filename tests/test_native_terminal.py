import tempfile
import unittest
from unittest.mock import patch

from termux_bridge.native_terminal import NativeTerminalExecutor, _child_environment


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

    def test_child_environment_excludes_unapproved_variables(self):
        with patch.dict("os.environ", {
            "PATH": "/usr/bin:/bin",
            "HOME": "/tmp",
            "PREFIX": "/tmp/termux-prefix",
            "TERM": "xterm-256color",
            "API_TOKEN": "must-not-leak",
            "PYTHONPATH": "/tmp/injected",
            "LD_PRELOAD": "/tmp/injected.so",
            "BASH_ENV": "/tmp/attacker.sh",
        }, clear=True):
            child_env = _child_environment("/bin/bash")
        self.assertEqual(child_env["PATH"], "/usr/bin:/bin")
        self.assertEqual(child_env["HOME"], "/tmp")
        self.assertEqual(child_env["SHELL"], "/bin/bash")
        for key in ("API_TOKEN", "PYTHONPATH", "LD_PRELOAD", "BASH_ENV"):
            self.assertNotIn(key, child_env)


if __name__ == "__main__":
    unittest.main()
