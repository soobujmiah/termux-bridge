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


def _snapshot(name, schema="1.0.0", **extra):
    payload = {
        "schema_version": schema,
        "command": f"manager.{name}",
        "status": "available" if name == "status" else "ok",
        "timestamp": "2026-12-17T17:00:00Z",
    }
    if name == "status":
        payload.update({
            "runtime": "termux",
            "management_mode": "direct-cli",
            "guest_manager_available": True,
            "installed_guest_count": 1,
            "running_desktops": [],
            "version": "3.1.0",
        })
    elif name == "guests":
        payload.update({
            "count": 1,
            "guests": [{
                "name": "debian", "state": "installed",
                "desktop_profile": True, "display": 1,
                "qualification": "device-qualified",
            }],
        })
    elif name == "displays":
        payload.update({
            "native_display": 0,
            "native_socket_present": False,
            "native_lock_present": False,
            "native_server_running": False,
            "native_occupied": False,
            "count": 1,
            "guests": [{
                "name": "debian",
                "current_display": 1,
                "target_display": 1,
                "registry_display": 1,
                "registry_lifecycle": "STOPPED",
                "running": False,
                "target_socket_present": False,
                "target_lock_present": False,
                "target_server_running": False,
                "target_conflict": False,
                "migration_required": False,
                "target_owner": None,
                "target_owner_kind": "unoccupied",
                "migration_action": "keep",
                "migration_blockers": [],
            }],
            "migration_preview": {
                "status": "preview-only",
                "executor_implemented": True,
                "ready_to_execute": False,
                "plan_id": "sha256:" + "a" * 64,
            },
        })
    payload.update(extra)
    import json
    return json.dumps(payload)


def _results(*, display_status="ok", display_stdout=None, boot_status="ok",
             boot_stdout="[INFO] Manager service autostart is disabled.",
             capabilities_stdout=None):
    return [
        CommandResult(("tx", "--version"), "ok", 0, "ternux v3.1.0"),
        CommandResult(("tx", "manager", "status", "--json"), "ok", 0, _snapshot("status")),
        CommandResult(("tx", "manager", "guests", "--json"), "ok", 0, _snapshot("guests")),
        CommandResult(("tx", "manager", "displays", "--json"), display_status,
                      0 if display_status == "ok" else 1,
                      display_stdout if display_stdout is not None else _snapshot("displays", "1.3.0")),
        CommandResult(("tx", "manager", "capabilities"), "ok", 0,
                      capabilities_stdout or
                      "manager.adb  │ Read-only ADB diagnostic\n"
                      "manager.capabilities │ List operations\n"
                      "manager.displays │ Read-only displays\n"
                      "manager.guests │ Read-only guests\n"
                      "manager.status │ Read-only status\n"
                      "manager.start │ Start service"),
        CommandResult(("tx", "manager", "boot", "status"), boot_status,
                      0 if boot_status == "ok" else 1, boot_stdout),
    ]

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
    def test_validates_real_v3_read_only_contracts(self, _which):
        runner = FakeRunner(_results())
        env, caps, probes, warnings = TernuxAdapter(runner).inspect()
        self.assertEqual(env.status, "detected")
        self.assertEqual(env.details["version"], "3.1.0")
        self.assertEqual(env.details["schemas"], {
            "status": "1.0.0", "guests": "1.0.0", "displays": "1.3.0"
        })
        self.assertEqual(len(probes), 6)
        self.assertEqual(len(runner.calls), 6)
        self.assertEqual(runner.calls[-2], ("tx", "manager", "capabilities"))
        self.assertEqual(runner.calls[-1], ("tx", "manager", "boot", "status"))
        self.assertEqual(warnings, [])
        self.assertTrue(all(
            cap.status.value == "available" for cap in caps
            if cap.capability_id not in {
                "ternux.guest_execution", "ternux.guest_execution_storage_isolation"
            }
        ))
        base = next(cap for cap in caps if cap.capability_id == "ternux.base_foundation")
        self.assertEqual(base.status.value, "available")
        self.assertFalse(base.details["full_base_profile_verified"])
        self.assertEqual(base.details["required_toolset_status"], "unverified")
        storage = next(cap for cap in caps
                       if cap.capability_id == "ternux.guest_execution_storage_isolation")
        self.assertEqual(storage.status.value, "unavailable")
        self.assertFalse(storage.details["supported"])
        execution = next(cap for cap in caps if cap.capability_id == "ternux.guest_execution")
        self.assertEqual(execution.status.value, "unavailable")
        self.assertEqual(
            execution.details["reason"], "shared_storage_default_deny_contract_missing"
        )
        self.assertFalse(execution.details["storage_isolation_supported"])
        self.assertEqual(env.details["snapshots"]["guests"]["guests"][0]["name"], "debian")
        display = next(cap for cap in caps if cap.capability_id == "ternux.displays")
        self.assertFalse(display.details["health_verified"])
        self.assertFalse(display.details["lifecycle_mutated"])
        autostart = next(cap for cap in caps if cap.capability_id == "ternux.manager_autostart")
        self.assertEqual(autostart.details["state"], "disabled")
        self.assertEqual(autostart.details["scope"], "ternux_manager_service")
        self.assertFalse(autostart.details["lifecycle_mutated"])

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_no_shared_storage_feature_is_detected_but_execution_stays_disabled(self, _which):
        capabilities = (
            "manager.adb │ Read-only ADB diagnostic\n"
            "manager.capabilities │ List operations\n"
            "manager.displays │ Read-only displays\n"
            "manager.guests │ Read-only guests\n"
            "manager.status │ Read-only status\n"
            "manager.start │ Start service\n"
            "feature.guest_execution.no_shared_storage │ Explicitly skips /sdcard and scoped storage binds"
        )
        runner = FakeRunner(_results(capabilities_stdout=capabilities))
        _env, caps, probes, warnings = TernuxAdapter(runner).inspect()
        storage = next(cap for cap in caps
                       if cap.capability_id == "ternux.guest_execution_storage_isolation")
        self.assertEqual(storage.status.value, "available")
        self.assertTrue(storage.details["supported"])
        self.assertTrue(storage.details["skips_default_sdcard_bind"])
        self.assertTrue(storage.details["skips_scoped_storage_grants"])
        operations = next(cap for cap in caps if cap.capability_id == "ternux.manager_operations")
        self.assertIn("feature.guest_execution.no_shared_storage", operations.details["features"])
        execution = next(cap for cap in caps if cap.capability_id == "ternux.guest_execution")
        self.assertEqual(execution.status.value, "unavailable")
        self.assertEqual(execution.details["reason"], "bridge_execution_adapter_not_implemented")
        self.assertTrue(execution.details["storage_isolation_supported"])
        self.assertEqual(len(runner.calls), 6)
        self.assertEqual(warnings, [])
        self.assertTrue(all(call[0] == "tx" for call in runner.calls))

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_unknown_schema_is_unverified_not_available(self, _which):
        results = _results()
        results[2] = CommandResult(("tx", "manager", "guests", "--json"), "ok", 0,
                                   _snapshot("guests", schema="2.0.0"))
        env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        guests = next(cap for cap in caps if cap.capability_id == "ternux.guests")
        self.assertEqual(guests.status.value, "unverified")
        self.assertIn("ternux_guests_unsupported_schema_version", warnings)

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_empty_guest_manager_is_valid_but_mandatory_base_is_degraded(self, _which):
        results = _results()
        status = {
            "schema_version": "1.0.0", "command": "manager.status",
            "status": "available", "timestamp": "2026-12-17T17:00:00Z",
            "version": "3.1.0", "runtime": "termux", "management_mode": "direct-cli",
            "guest_manager_available": False, "installed_guest_count": None,
            "running_desktops": [],
        }
        guests = {
            "schema_version": "1.0.0", "command": "manager.guests",
            "status": "ok", "timestamp": "2026-12-17T17:00:00Z",
            "count": 0, "guests": [],
        }
        import json
        results[1] = CommandResult(("tx", "manager", "status", "--json"), "ok", 0, json.dumps(status))
        results[2] = CommandResult(("tx", "manager", "guests", "--json"), "ok", 0, json.dumps(guests))
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        status_cap = next(cap for cap in caps if cap.capability_id == "ternux.status")
        base = next(cap for cap in caps if cap.capability_id == "ternux.base_foundation")
        self.assertEqual(status_cap.status.value, "available")
        self.assertEqual(base.status.value, "degraded")
        self.assertIn("guest_manager_unavailable", base.details["blockers"])

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_status_and_guest_count_mismatch_does_not_claim_base(self, _which):
        results = _results()
        import json
        payload = json.loads(_snapshot("status"))
        payload["installed_guest_count"] = 2
        results[1] = CommandResult(("tx", "manager", "status", "--json"), "ok", 0, json.dumps(payload))
        _env, caps, _probes, _warnings = TernuxAdapter(FakeRunner(results)).inspect()
        base = next(cap for cap in caps if cap.capability_id == "ternux.base_foundation")
        self.assertEqual(base.status.value, "unverified")
        self.assertIn("guest_inventory_count_mismatch", base.details["blockers"])

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_invalid_guest_cross_fields_fail_schema_validation(self, _which):
        results = _results()
        import json
        payload = json.loads(_snapshot("guests"))
        payload["guests"][0]["desktop_profile"] = False
        results[2] = CommandResult(("tx", "manager", "guests", "--json"), "ok", 0, json.dumps(payload))
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        guests = next(cap for cap in caps if cap.capability_id == "ternux.guests")
        self.assertEqual(guests.status.value, "unverified")
        self.assertIn("ternux_guests_guest_non_desktop_fields_inconsistent", warnings)

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_incomplete_required_manager_operations_are_unverified(self, _which):
        results = _results(capabilities_stdout="manager.status │ Status\nmanager.start │ Start")
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        operations = next(cap for cap in caps if cap.capability_id == "ternux.manager_operations")
        base = next(cap for cap in caps if cap.capability_id == "ternux.base_foundation")
        self.assertEqual(operations.status.value, "unverified")
        self.assertEqual(base.status.value, "unverified")
        self.assertIn("ternux_manager_required_read_only_operations_missing", warnings)


    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_invalid_schema_is_unverified_not_available(self, _which):
        results = _results()
        results[1] = CommandResult(("tx", "manager", "status", "--json"), "ok", 0, "[]")
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        status = next(cap for cap in caps if cap.capability_id == "ternux.status")
        self.assertEqual(status.status.value, "unverified")
        self.assertIn("ternux_status_json_root_not_object", warnings)

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_failed_display_probe_is_unverified_not_unavailable(self, _which):
        results = _results(display_status="failed", display_stdout="")
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        display = next(cap for cap in caps if cap.capability_id == "ternux.displays")
        self.assertEqual(display.status.value, "unverified")
        self.assertEqual(display.details["state"], "not_reported_or_inactive")
        self.assertFalse(display.details["health_verified"])
        self.assertIn("ternux_displays_probe_failed", warnings)

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_manager_autostart_enabled_is_reported_without_mutation(self, _which):
        results = _results(boot_stdout="[INFO] Manager service autostart is enabled.")
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        autostart = next(cap for cap in caps if cap.capability_id == "ternux.manager_autostart")
        self.assertEqual(autostart.status.value, "available")
        self.assertTrue(autostart.details["enabled"])
        self.assertEqual(autostart.details["state"], "enabled")
        self.assertFalse(autostart.details["lifecycle_mutated"])
        self.assertEqual(warnings, [])

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_unrecognized_manager_autostart_output_remains_unknown(self, _which):
        results = _results(boot_stdout="Manager service state: unknown")
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        autostart = next(cap for cap in caps if cap.capability_id == "ternux.manager_autostart")
        self.assertEqual(autostart.status.value, "unverified")
        self.assertEqual(autostart.details["state"], "unknown")
        self.assertIn("ternux_boot_status_probe_unrecognized_output", warnings)

    @patch("termux_bridge.ternux.shutil.which", return_value="/usr/bin/tx")
    def test_failed_manager_autostart_probe_remains_unknown(self, _which):
        results = _results(boot_status="failed", boot_stdout="")
        _env, caps, _probes, warnings = TernuxAdapter(FakeRunner(results)).inspect()
        autostart = next(cap for cap in caps if cap.capability_id == "ternux.manager_autostart")
        self.assertEqual(autostart.status.value, "unverified")
        self.assertEqual(autostart.details["state"], "unknown")
        self.assertIn("ternux_boot_status_probe_failed", warnings)


if __name__ == "__main__":
    unittest.main()
