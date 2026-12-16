import unittest
from unittest.mock import patch

from termux_bridge.discovery import discover
from termux_bridge.models import Capability, CapabilityStatus, Environment


class FakeTernux:
    def inspect(self):
        return (
            Environment("ternux", "ternux", "not_detected"),
            [Capability("ternux.integration", "native", CapabilityStatus.UNAVAILABLE, "not installed")],
            [],
            [],
        )


class DiscoveryTests(unittest.TestCase):
    @patch("termux_bridge.discovery.inspect_native")
    def test_report_has_stable_top_level_contract(self, native):
        native.return_value = (
            Environment("native", "termux", "detected"),
            [Capability("native.process", "native", CapabilityStatus.AVAILABLE, "test")],
            {"machine": "aarch64"},
        )
        report = discover(ternux_adapter=FakeTernux()).to_dict()
        self.assertEqual(report["api_version"], "0.1")
        self.assertEqual(report["environments"][0]["environment_id"], "native")
        self.assertIn("capabilities", report)
        self.assertIn("probes", report)
        self.assertIn("warnings", report)


if __name__ == "__main__":
    unittest.main()
