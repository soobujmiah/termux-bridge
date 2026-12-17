import unittest
from unittest.mock import patch

from termux_bridge.native import inspect_gui_display


class GuiDisplayDiscoveryTests(unittest.TestCase):
    @patch("termux_bridge.native.shutil.which")
    def test_installed_but_inactive_is_not_reported_unavailable(self, which):
        which.side_effect = lambda name: "/bin/" + name if name == "termux-x11" else None
        capability = inspect_gui_display(environ={})
        self.assertEqual(capability.status.value, "degraded")
        self.assertEqual(capability.details["state"], "installed_inactive")
        self.assertFalse(capability.details["health_verified"])
        self.assertFalse(capability.details["lifecycle_mutated"])

    @patch("termux_bridge.native.shutil.which", return_value=None)
    def test_configured_display_is_not_claimed_healthy(self, _which):
        capability = inspect_gui_display(environ={"DISPLAY": ":0"})
        self.assertEqual(capability.status.value, "unverified")
        self.assertEqual(capability.details["state"], "display_configured_health_unverified")
        self.assertFalse(capability.details["health_verified"])

    @patch("termux_bridge.native.shutil.which", return_value=None)
    def test_no_evidence_is_not_proof_of_absence(self, _which):
        capability = inspect_gui_display(environ={})
        self.assertEqual(capability.status.value, "unverified")
        self.assertEqual(capability.details["state"], "not_observed")


if __name__ == "__main__":
    unittest.main()
