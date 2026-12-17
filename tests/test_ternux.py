import unittest
from unittest.mock import patch

from termux_bridge.ternux import TernuxAdapter, _parse_json_payload
from termux_bridge.runner import CommandResult


class FakeRunner:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def run(self, argv):
        self.calls.append(tuple(argv))
        return self.results.pop(0)


class TernuxTests(unittest.TestCase):
    def test_schema_version_is_required(self):
        self.assertEqual(_parse_json_payload('{"schema_version":"1"}')[1], None)
        self.assertEqual(_parse_json_payload('{"items":[]}')[1], "schema_version_missing")
        self.assertEqual(_parse_json_payload('[]')[1], "json_root_not_object")
        self.assertEqual(_parse_json_payload('not json')[1], "invalid_json")
        self.assertEqual(_parse_json_payload('{"schema_version":true}')[1], "schema_version_missing")

    @patch("termux_bridge.ternux.shutil.which", return_value=None)
    def test_missing_tx_is_not_an_error(self, _which):
        env, caps, probes, warnings = TernuxAdapter(FakeRunner([])).inspect()
        self.assertEqual(env.status, "not_detected")
        self.assertEqual(caps[0].status.value, "unavailable")
        self.assertEqual(probes, [])
        self.assertEqual(warnings, [])

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_only_documented_read_only_commands_are_called(self, _which):
        results = [
            CommandResult(("tx", "--version"), "ok", 0, "Ternux 3.x"),
            CommandResult(("tx", "manager", "capabilities", "--json"), "ok", 0, '{"schema_version":"1"}'),
            CommandResult(("tx", "manager", "guests", "--json"), "ok", 0, '{"schema_version":"1"}'),
            CommandResult(("tx", "manager", "displays", "--json"), "ok", 0, '{"schema_version":"1"}'),
        ]
        runner = FakeRunner(results)
        env, caps, probes, warnings = TernuxAdapter(runner).inspect()
        self.assertEqual(env.status, "detected")
        self.assertEqual(len(probes), 4)
        self.assertEqual(len(runner.calls), 4)
        self.assertTrue(all("--json" in call or call == ("tx", "--version") for call in runner.calls))
        self.assertEqual(warnings, [])
        self.assertTrue(all(cap.status.value == "unverified" for cap in caps[1:]))

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_invalid_schema_is_unverified_not_available(self, _which):
        results = [
            CommandResult(("tx", "--version"), "ok", 0, "Ternux 3.x"),
            CommandResult(("tx", "manager", "capabilities", "--json"), "ok", 0, "[]"),
            CommandResult(("tx", "manager", "guests", "--json"), "ok", 0, '{"schema_version":"1"}'),
            CommandResult(("tx", "manager", "displays", "--json"), "ok", 0, '{"schema_version":"1"}'),
        ]
        env, caps, probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        self.assertIn("ternux_capabilities_json_root_not_object", warnings)
        self.assertEqual(caps[1].status.value, "unverified")

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_failed_display_probe_is_unverified_not_unavailable(self, _which):
        results = [
            CommandResult(("tx", "--version"), "ok", 0, "Ternux 3.x"),
            CommandResult(("tx", "manager", "capabilities", "--json"), "ok", 0, '{"schema_version":"1"}'),
            CommandResult(("tx", "manager", "guests", "--json"), "ok", 0, '{"schema_version":"1"}'),
            CommandResult(("tx", "manager", "displays", "--json"), "failed", 1, "", "display inactive"),
        ]
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        display = next(cap for cap in caps if cap.capability_id == "ternux.displays")
        self.assertEqual(display.status.value, "unverified")
        self.assertEqual(display.details["state"], "not_reported_or_inactive")
        self.assertFalse(display.details["health_verified"])
        self.assertIn("ternux_displays_probe_failed", warnings)


if __name__ == "__main__":
    unittest.main()
