import tempfile
import unittest
from pathlib import Path

from termux_bridge.grants import DurableClientGrantStore
from termux_bridge.relay_store import _SCOPE_TOOLS


class RemoteDependencyPlanTests(unittest.TestCase):
    def test_read_only_dependency_plan_is_an_explicit_local_client_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableClientGrantStore(Path(directory) / "grants.sqlite3")
            try:
                grant = store.grant("chatgpt-owner", ["bridge.dependency.plan"])
                self.assertEqual(grant.scopes, ("bridge.dependency.plan",))
                self.assertTrue(store.allows("chatgpt-owner", "bridge.dependency.plan"))
                self.assertFalse(store.allows("other-client", "bridge.dependency.plan"))
                self.assertTrue(store.revoke("chatgpt-owner"))
                self.assertFalse(store.allows("chatgpt-owner", "bridge.dependency.plan"))
            finally:
                store.close()

    def test_relay_maps_only_the_explicit_dependency_plan_tool_scope(self):
        self.assertEqual(
            _SCOPE_TOOLS["bridge.dependency.plan"], "bridge.dependency.plan"
        )
        self.assertNotIn("bridge.dependency.install", _SCOPE_TOOLS)
        self.assertNotIn("bridge.dependency.approve", _SCOPE_TOOLS)


if __name__ == "__main__":
    unittest.main()
