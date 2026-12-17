import unittest
from unittest.mock import patch

from termux_bridge.models import CapabilityStatus
from termux_bridge.native import inspect_android_lifecycle


class _Runner:
    def __init__(self):
        self.calls = []

    def run(self, argv):
        self.calls.append(tuple(argv))
        values = {
            "ro.build.version.release": "16",
            "ro.build.version.sdk": "36",
            "ro.product.manufacturer": "Xiaomi",
            "ro.product.model": "Example",
        }
        return type("Result", (), {
            "status": "ok", "stdout": values[argv[1]], "stderr": ""
        })()


class AndroidLifecycleDiscoveryTests(unittest.TestCase):
    @patch("termux_bridge.native.shutil.which")
    def test_detects_wake_lock_commands_without_acquiring_lock(self, which):
        found = {
            "termux-wake-lock": "/usr/bin/termux-wake-lock",
            "termux-wake-unlock": "/usr/bin/termux-wake-unlock",
            "getprop": "/usr/bin/getprop",
        }
        which.side_effect = lambda name: found.get(name)
        runner = _Runner()
        capability = inspect_android_lifecycle(runner=runner)
        self.assertEqual(capability.status, CapabilityStatus.AVAILABLE)
        self.assertTrue(capability.details["wake_lock"]["available"])
        self.assertEqual(capability.details["wake_lock"]["state"], "unknown")
        self.assertFalse(capability.details["wake_lock"]["acquired_by_discovery"])
        self.assertFalse(capability.details["lifecycle_mutated"])
        self.assertEqual(capability.details["android"]["android_sdk"], "36")
        self.assertEqual(len(runner.calls), 4)

    @patch("termux_bridge.native.shutil.which", return_value=None)
    def test_missing_tools_remain_unverified_not_unavailable(self, _which):
        capability = inspect_android_lifecycle(runner=_Runner())
        self.assertEqual(capability.status, CapabilityStatus.UNVERIFIED)
        self.assertEqual(capability.details["state"], "wake_lock_not_observed")
        self.assertEqual(capability.details["battery_optimization_exemption"], "unknown")
        self.assertEqual(capability.details["oem_background_policy"], "unknown")
        self.assertFalse(capability.details["lifecycle_mutated"])


if __name__ == "__main__":
    unittest.main()
