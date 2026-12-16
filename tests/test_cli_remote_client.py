import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from termux_bridge.cli import main


class RemoteClientCliTests(unittest.TestCase):
    def test_grant_requires_exact_local_confirmation(self):
        with tempfile.TemporaryDirectory() as prefix, \
             patch.dict("os.environ", {"PREFIX": prefix}), \
             patch("builtins.input", return_value="wrong"):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main([
                    "remote-client", "grant", "--client-id", "chatgpt-app",
                    "--scope", "bridge.inspect",
                ])
        self.assertEqual(code, 1)
        with patch.dict("os.environ", {"PREFIX": prefix}):
            from termux_bridge.grants import DurableClientGrantStore
            with DurableClientGrantStore() as store:
                self.assertFalse(store.allows("chatgpt-app", "bridge.inspect"))

    def test_grant_and_revoke_are_local_owner_actions(self):
        with tempfile.TemporaryDirectory() as prefix, \
             patch.dict("os.environ", {"PREFIX": prefix}), \
             patch("builtins.input", return_value="GRANT REMOTE CLIENT chatgpt-app"):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main([
                    "remote-client", "grant", "--client-id", "chatgpt-app",
                    "--scope", "bridge.inspect", "--scope", "bridge.policy.preview",
                ])
        self.assertEqual(code, 0)
        self.assertEqual(set(json.loads(output.getvalue())["scopes"]), {
            "bridge.inspect", "bridge.policy.preview"
        })
        with patch.dict("os.environ", {"PREFIX": prefix}):
            from termux_bridge.grants import DurableClientGrantStore
            with DurableClientGrantStore() as store:
                self.assertTrue(store.allows("chatgpt-app", "bridge.inspect"))
                self.assertTrue(store.revoke("chatgpt-app"))
                self.assertFalse(store.allows("chatgpt-app", "bridge.inspect"))

    def test_unsupported_scope_is_rejected(self):
        with tempfile.TemporaryDirectory() as prefix, \
             patch.dict("os.environ", {"PREFIX": prefix}):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main([
                    "remote-client", "grant", "--client-id", "chatgpt-app",
                    "--scope", "bridge.admin",
                ])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
