import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from termux_bridge.termux_confirmation import TermuxDialogConfirmation


class TermuxDialogConfirmationTests(unittest.TestCase):
    def make_binary(self, directory):
        binary = Path(directory) / "termux-dialog"
        binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        binary.chmod(0o700)
        return binary

    def test_yes_requires_success_exit_and_exact_json_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = self.make_binary(directory)
            calls = []

            def runner(argv, **kwargs):
                calls.append((argv, kwargs))
                return subprocess.CompletedProcess(
                    argv, 0, '{"code":0,"text":"yes"}', "",
                )

            confirm = TermuxDialogConfirmation(binary=binary, runner=runner)
            prompt = {
                "owner_id": "owner-1",
                "device_id": "device-1",
                "environment": "ternux-guest",
                "operation": "execute",
                "plan": {"argv": ["printf", "%s", "বাংলা"]},
            }
            self.assertTrue(confirm(prompt))
            argv, kwargs = calls[0]
            self.assertEqual(argv[1], "confirm")
            self.assertIn("বাংলা", argv[-1])
            self.assertFalse(kwargs["shell"])
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(kwargs["timeout"], 180.0)

    def test_apostrophe_is_escaped_before_termux_shell_wrapper(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = self.make_binary(directory)
            calls = []

            def runner(argv, **kwargs):
                calls.append(argv)
                return subprocess.CompletedProcess(
                    argv, 0, '{"code":0,"text":"yes"}', "",
                )

            confirm = TermuxDialogConfirmation(binary=binary, runner=runner)
            self.assertTrue(confirm({"plan": {"argv": ["printf", "%s", "it's safe"]}}))
            message = calls[0][-1]
            self.assertNotIn("'", message)
            self.assertIn(r"\\u0027", message)

    def test_no_cancel_malformed_and_nonzero_exit_are_denied(self):
        responses = [
            subprocess.CompletedProcess([], 0, '{"code":0,"text":"no"}', ""),
            subprocess.CompletedProcess([], 0, '{"code":-1,"text":"yes"}', ""),
            subprocess.CompletedProcess([], 0, "not-json", ""),
            subprocess.CompletedProcess([], 1, '{"code":0,"text":"yes"}', ""),
        ]
        with tempfile.TemporaryDirectory() as directory:
            binary = self.make_binary(directory)
            for response in responses:
                confirm = TermuxDialogConfirmation(
                    binary=binary, runner=lambda *args, _r=response, **kwargs: _r,
                )
                self.assertFalse(confirm({"plan": {"argv": ["id"]}}))

    def test_missing_binary_and_oversized_prompt_are_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing-dialog"
            confirm = TermuxDialogConfirmation(binary=missing)
            self.assertFalse(confirm({"plan": {}}))
            binary = self.make_binary(directory)
            confirm = TermuxDialogConfirmation(binary=binary, max_prompt_chars=256)
            self.assertFalse(confirm({"plan": {"payload": "x" * 1000}}))

    def test_timeout_and_runner_errors_are_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = self.make_binary(directory)

            def timeout(*args, **kwargs):
                raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

            confirm = TermuxDialogConfirmation(binary=binary, runner=timeout)
            self.assertFalse(confirm({"plan": {"argv": ["id"]}}))


if __name__ == "__main__":
    unittest.main()
