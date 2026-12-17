"""Read-only adapter for the documented Ternux v3 manager contract."""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
from typing import Any

from .models import Capability, CapabilityStatus, Environment, ProbeResult
from .runner import ReadOnlyCommandRunner


JSON_PROBES = (
    ("status", ("manager", "status"), "1.0.0"),
    ("guests", ("manager", "guests"), "1.0.0"),
    ("displays", ("manager", "displays"), "1.3.0"),
)
CAPABILITIES_ARGV = ("tx", "manager", "capabilities")
BOOT_STATUS_ARGV = ("tx", "manager", "boot", "status")
VERSION_ARGV = ("tx", "--version")


def _parse_json_payload(stdout: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        value = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return None, "invalid_json"
    if not isinstance(value, dict):
        return None, "json_root_not_object"
    schema_version = value.get("schema_version")
    if not isinstance(schema_version, str):
        return None, "schema_version_missing"
    return value, None


def _valid_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _valid_name(value: Any) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value))


def _integer(value: Any, minimum: int, maximum: int | None = None) -> bool:
    return type(value) is int and value >= minimum and (maximum is None or value <= maximum)


def _validate_payload(name: str, payload: dict[str, Any], expected: str) -> str | None:
    if payload.get("schema_version") != expected:
        return "unsupported_schema_version"
    if payload.get("command") != f"manager.{name}":
        return "command_identity_mismatch"
    if not _valid_timestamp(payload.get("timestamp")):
        return "timestamp_missing_or_invalid"

    if name == "status":
        if payload.get("status") != "available":
            return "manager_status_not_available"
        if payload.get("runtime") != "termux":
            return "manager_runtime_mismatch"
        if payload.get("management_mode") != "direct-cli":
            return "manager_mode_unsupported"
        available = payload.get("guest_manager_available")
        count = payload.get("installed_guest_count")
        if not isinstance(available, bool):
            return "guest_manager_availability_missing"
        if available and not _integer(count, 0):
            return "installed_guest_count_invalid"
        if not available and count is not None:
            return "installed_guest_count_must_be_null"
        running = payload.get("running_desktops")
        if not isinstance(running, list) or any(not _valid_name(item) for item in running):
            return "running_desktops_invalid"
        if len(set(running)) != len(running):
            return "running_desktops_duplicated"

    elif name == "guests":
        if payload.get("status") != "ok":
            return "guest_inventory_status_invalid"
        guests = payload.get("guests")
        count = payload.get("count")
        if not isinstance(guests, list) or not _integer(count, 0) or count != len(guests):
            return "guest_inventory_count_mismatch"
        for guest in guests:
            if not isinstance(guest, dict) or not _valid_name(guest.get("name")):
                return "guest_entry_invalid"
            if guest.get("state") != "installed":
                return "guest_state_invalid"
            desktop = guest.get("desktop_profile")
            display = guest.get("display")
            qualification = guest.get("qualification")
            if not isinstance(desktop, bool):
                return "guest_desktop_profile_invalid"
            if display is not None and not _integer(display, 0, 99):
                return "guest_display_invalid"
            if qualification not in {"device-qualified", "not-device-qualified", "no-desktop-profile"}:
                return "guest_qualification_invalid"
            if desktop and (not _integer(display, 0, 99) or qualification == "no-desktop-profile"):
                return "guest_desktop_fields_inconsistent"
            if not desktop and (display is not None or qualification != "no-desktop-profile"):
                return "guest_non_desktop_fields_inconsistent"

    elif name == "displays":
        if payload.get("status") != "ok":
            return "display_inventory_status_invalid"
        if payload.get("native_display") != 0 or type(payload.get("native_display")) is not int:
            return "native_display_invalid"
        for field in ("native_socket_present", "native_lock_present",
                      "native_server_running", "native_occupied"):
            if not isinstance(payload.get(field), bool):
                return f"{field}_invalid"
        guests = payload.get("guests")
        count = payload.get("count")
        if not isinstance(guests, list) or not _integer(count, 0) or count != len(guests):
            return "display_inventory_count_mismatch"
        lifecycle_values = {
            "unregistered", "STOPPED", "STARTING", "READY", "STOPPING",
            "FAILED", "RECOVERING", "invalid",
        }
        owner_kinds = {
            "active-guest-assignment", "reserved-native-slot", "unidentified", "unoccupied",
        }
        actions = {"initialize", "keep", "move"}
        blockers_allowed = {
            "active-session", "other-active-session", "target-conflict",
            "invalid-registry", "registry-mismatch", "lifecycle-not-stopped",
        }
        for guest in guests:
            if not isinstance(guest, dict) or not _valid_name(guest.get("name")):
                return "display_guest_entry_invalid"
            current = guest.get("current_display")
            registry = guest.get("registry_display")
            if current is not None and not _integer(current, 0, 99):
                return "current_display_invalid"
            if not _integer(guest.get("target_display"), 1, 99):
                return "target_display_invalid"
            if registry is not None and not _integer(registry, 0, 99):
                return "registry_display_invalid"
            if guest.get("registry_lifecycle") not in lifecycle_values:
                return "registry_lifecycle_invalid"
            for field in ("running", "target_socket_present", "target_lock_present",
                          "target_server_running", "target_conflict", "migration_required"):
                if not isinstance(guest.get(field), bool):
                    return f"{field}_invalid"
            owner = guest.get("target_owner")
            if owner is not None and not _valid_name(owner):
                return "target_owner_invalid"
            if guest.get("target_owner_kind") not in owner_kinds:
                return "target_owner_kind_invalid"
            if guest.get("migration_action") not in actions:
                return "migration_action_invalid"
            blockers = guest.get("migration_blockers")
            if (not isinstance(blockers, list)
                    or any(item not in blockers_allowed for item in blockers)
                    or len(set(blockers)) != len(blockers)):
                return "migration_blockers_invalid"

        preview = payload.get("migration_preview")
        if not isinstance(preview, dict):
            return "migration_preview_missing"
        if preview.get("status") != "preview-only":
            return "migration_preview_status_invalid"
        if preview.get("executor_implemented") is not True:
            return "migration_preview_executor_flag_invalid"
        if not isinstance(preview.get("ready_to_execute"), bool):
            return "migration_preview_readiness_invalid"
        if not isinstance(preview.get("plan_id"), str) or not re.fullmatch(
            r"sha256:[a-f0-9]{64}", preview["plan_id"]
        ):
            return "migration_preview_plan_id_invalid"

    return None

class TernuxAdapter:
    """Queries only documented read-only Ternux v3 manager interfaces."""

    def __init__(self, runner: ReadOnlyCommandRunner | None = None):
        self.runner = runner or ReadOnlyCommandRunner()

    def inspect(self) -> tuple[Environment, list[Capability], list[ProbeResult], list[str]]:
        tx_path = shutil.which("tx")
        if not tx_path:
            return (
                Environment("ternux", "ternux", "not_detected"),
                [Capability("ternux.integration", "native", CapabilityStatus.UNAVAILABLE,
                            "The documented tx executable was not found on PATH.")],
                [], [],
            )

        probes: list[ProbeResult] = []
        warnings: list[str] = []
        version_result = self.runner.run(VERSION_ARGV)
        probes.append(ProbeResult(VERSION_ARGV, version_result.status, version_result.returncode,
                                  version_result.stdout, version_result.stderr, version_result.error))
        version_text = version_result.stdout.strip()[:256] if version_result.status == "ok" else None
        version_match = re.search(r"v?(\d+)\.(\d+)\.(\d+)", version_text or "")
        version = ".".join(version_match.groups()) if version_match else None

        capabilities: list[Capability] = [
            Capability("ternux.cli", "native",
                       CapabilityStatus.AVAILABLE if version else CapabilityStatus.DEGRADED,
                       "Read-only tx --version probe.",
                       {"version": version, "version_text": version_text}),
        ]
        environment_details: dict[str, Any] = {
            "executable": tx_path, "version": version, "schemas": {}, "snapshots": {}
        }

        for name, suffix, expected_schema in JSON_PROBES:
            argv = ("tx", *suffix, "--json")
            result = self.runner.run(argv)
            probes.append(ProbeResult(argv, result.status, result.returncode,
                                      result.stdout, result.stderr, result.error))
            if result.status != "ok":
                warnings.append(f"ternux_{name}_probe_{result.status}")
                state = "not_reported_or_inactive" if name == "displays" else "not_reported"
                capabilities.append(Capability(
                    f"ternux.{name}", "native", CapabilityStatus.UNVERIFIED,
                    f"Read-only {name} snapshot did not succeed; no absence is inferred.",
                    {"state": state, "error": result.error, "returncode": result.returncode,
                     "health_verified": False, "lifecycle_mutated": False},
                ))
                continue

            payload, parse_error = _parse_json_payload(result.stdout)
            validation_error = parse_error or _validate_payload(name, payload, expected_schema)
            if validation_error:
                warnings.append(f"ternux_{name}_{validation_error}")
                capabilities.append(Capability(
                    f"ternux.{name}", "native", CapabilityStatus.UNVERIFIED,
                    "Snapshot was returned but did not satisfy the supported public schema contract.",
                    {"validation_error": validation_error,
                     "reported_schema_version": str(payload.get("schema_version")) if payload else None,
                     "expected_schema_version": expected_schema,
                     "lifecycle_mutated": False},
                ))
                continue

            environment_details["schemas"][name] = expected_schema
            # Preserve the read-only public snapshot for higher-level capability
            # interpretation and contract tests; never infer lifecycle actions.
            environment_details["snapshots"][name] = payload
            if name == "status":
                details = {
                    "schema_version": expected_schema,
                    "management_mode": payload.get("management_mode"),
                    "guest_manager_available": payload["guest_manager_available"],
                    "installed_guest_count": payload["installed_guest_count"],
                    "running_desktops": payload["running_desktops"],
                    "lifecycle_mutated": False,
                }
                evidence = "Validated Ternux manager.status JSON schema 1.0.0."
            elif name == "guests":
                details = {
                    "schema_version": expected_schema,
                    "count": payload["count"],
                    "guests": payload["guests"],
                    "lifecycle_mutated": False,
                }
                evidence = "Validated Ternux manager.guests JSON schema 1.0.0."
            else:
                details = {
                    "schema_version": expected_schema,
                    "native_display": payload.get("native_display"),
                    "native_server_running": payload.get("native_server_running"),
                    "native_socket_present": payload.get("native_socket_present"),
                    "count": payload["count"],
                    "guests": payload["guests"],
                    "migration_preview_status": (payload.get("migration_preview") or {}).get("status"),
                    "migration_ready_to_execute": (payload.get("migration_preview") or {}).get("ready_to_execute"),
                    "health_verified": False,
                    "lifecycle_mutated": False,
                }
                evidence = "Validated Ternux manager.displays JSON schema 1.3.0; snapshot is not a GUI health test."
            capabilities.append(Capability(
                f"ternux.{name}", "native", CapabilityStatus.AVAILABLE,
                evidence, details,
            ))

        # The installed v3 help documents this as a human-readable operation
        # registry, not a JSON endpoint. Do not append an undocumented --json.
        result = self.runner.run(CAPABILITIES_ARGV)
        probes.append(ProbeResult(CAPABILITIES_ARGV, result.status, result.returncode,
                                  result.stdout, result.stderr, result.error))
        no_shared_storage_supported = False
        feature_names: list[str] = []
        if result.status == "ok":
            operation_names = sorted(set(re.findall(
                r"(?m)^\s*(manager\.[a-z][a-z0-9_.-]*)\s*(?:│|$)",
                result.stdout,
            )))
            # Ternux exposes execution-safety feature identifiers alongside
            # its human-readable manager operation registry. Unknown features
            # are ignored; only this exact public identifier is trusted.
            feature_names = sorted(set(re.findall(
                r"(?m)^\s*(feature\.[a-z][a-z0-9_.-]*)\s*(?:│|$)",
                result.stdout,
            )))
            no_shared_storage_supported = (
                "feature.guest_execution.no_shared_storage" in feature_names
            )
            required_read_only = {
                "manager.status", "manager.guests", "manager.displays", "manager.capabilities"
            }
            missing_operations = sorted(required_read_only - set(operation_names))
            operations_ok = not missing_operations
            if missing_operations:
                warnings.append("ternux_manager_required_read_only_operations_missing")
            capabilities.append(Capability(
                "ternux.manager_operations", "native",
                CapabilityStatus.AVAILABLE if operations_ok else CapabilityStatus.UNVERIFIED,
                ("Observed the required read-only Ternux manager operations."
                 if operations_ok else
                 "The manager operation registry is incomplete; the supported contract is unverified."),
                {"operations": operation_names, "missing_required_operations": missing_operations,
                 "features": feature_names,
                 "lifecycle_mutated": False},
            ))
        else:
            warnings.append(f"ternux_capabilities_probe_{result.status}")
            capabilities.append(Capability(
                "ternux.manager_operations", "native", CapabilityStatus.UNVERIFIED,
                "Read-only manager operation registry could not be read.",
                {"error": result.error, "returncode": result.returncode,
                 "features": [], "lifecycle_mutated": False},
            ))

        storage_contract_status = (
            CapabilityStatus.AVAILABLE if no_shared_storage_supported
            else CapabilityStatus.UNAVAILABLE if result.status == "ok"
            else CapabilityStatus.UNVERIFIED
        )
        capabilities.append(Capability(
            "ternux.guest_execution_storage_isolation", "native",
            storage_contract_status,
            ("Ternux explicitly advertises a per-command mode that skips /sdcard "
             "and all scoped storage-allowlist binds."
             if no_shared_storage_supported else
             "Ternux has not advertised the required no-shared-storage execution feature."
             if result.status == "ok" else
             "The Ternux capability registry could not be read; storage isolation support is unknown."),
            {
                "feature_id": "feature.guest_execution.no_shared_storage",
                "supported": no_shared_storage_supported,
                "argv_option": "--no-shared-storage" if no_shared_storage_supported else None,
                "skips_default_sdcard_bind": no_shared_storage_supported,
                "skips_scoped_storage_grants": no_shared_storage_supported,
                "lifecycle_mutated": False,
            },
        ))

        # Read-only status for the Ternux manager service only; this does not
        # establish Android companion-app installation or other boot scripts.
        boot_result = self.runner.run(BOOT_STATUS_ARGV)
        probes.append(ProbeResult(BOOT_STATUS_ARGV, boot_result.status, boot_result.returncode,
                                  boot_result.stdout, boot_result.stderr, boot_result.error))
        boot_match = (re.search(r"\bautostart\s+is\s+(enabled|disabled)\b",
                                boot_result.stdout, re.IGNORECASE)
                      if boot_result.status == "ok" else None)
        if boot_match:
            autostart_state = boot_match.group(1).lower()
            capabilities.append(Capability(
                "ternux.manager_autostart", "native", CapabilityStatus.AVAILABLE,
                "Read-only tx manager boot status result; scoped to Ternux manager service autostart.",
                {"state": autostart_state, "enabled": autostart_state == "enabled",
                 "scope": "ternux_manager_service", "lifecycle_mutated": False},
            ))
        else:
            reason = boot_result.status if boot_result.status != "ok" else "unrecognized_output"
            warnings.append(f"ternux_boot_status_probe_{reason}")
            capabilities.append(Capability(
                "ternux.manager_autostart", "native", CapabilityStatus.UNVERIFIED,
                "Ternux manager autostart state could not be established; no state is inferred.",
                {"state": "unknown", "scope": "ternux_manager_service",
                 "error": boot_result.error, "returncode": boot_result.returncode,
                 "lifecycle_mutated": False},
            ))

        status_payload = environment_details["snapshots"].get("status")
        guests_payload = environment_details["snapshots"].get("guests")
        operations_capability = next(
            (item for item in capabilities if item.capability_id == "ternux.manager_operations"),
            None,
        )
        base_status = CapabilityStatus.UNVERIFIED
        base_evidence = "The mandatory Ternux computing base could not be fully established."
        installed_count = None
        guest_names: list[str] = []
        base_blockers: list[str] = []
        if isinstance(status_payload, dict) and isinstance(guests_payload, dict):
            installed_count = status_payload.get("installed_guest_count")
            guest_names = [
                item["name"] for item in guests_payload.get("guests", [])
                if isinstance(item, dict) and isinstance(item.get("name"), str)
            ]
            if status_payload.get("guest_manager_available") is not True:
                base_status = CapabilityStatus.DEGRADED
                base_blockers.append("guest_manager_unavailable")
            elif not isinstance(installed_count, int) or installed_count < 1:
                base_status = CapabilityStatus.DEGRADED
                base_blockers.append("no_installed_guest_observed")
            elif installed_count != len(guest_names):
                base_status = CapabilityStatus.UNVERIFIED
                base_blockers.append("guest_inventory_count_mismatch")
            elif operations_capability is None or operations_capability.status != CapabilityStatus.AVAILABLE:
                base_status = CapabilityStatus.UNVERIFIED
                base_blockers.append("required_manager_operations_unverified")
            else:
                base_status = CapabilityStatus.AVAILABLE
                base_evidence = (
                    "Ternux manager, required read-only operations, and at least one installed guest are observed. "
                    "This does not prove the full required toolset or device qualification."
                )
        else:
            base_blockers.append("validated_status_and_guest_snapshots_required")

        capabilities.append(Capability(
            "ternux.base_foundation", "native", base_status, base_evidence,
            {
                "required_by_product": True,
                "manager_ready": isinstance(status_payload, dict),
                "guest_manager_available": (
                    status_payload.get("guest_manager_available")
                    if isinstance(status_payload, dict) else None
                ),
                "installed_guest_count": installed_count,
                "observed_guest_names": guest_names,
                "full_base_profile_verified": False,
                "required_toolset_status": "unverified",
                "guest_execution_supported": False,
                "shared_storage_isolation_supported": no_shared_storage_supported,
                "blockers": base_blockers,
                "lifecycle_mutated": False,
            },
        ))
        guest_execution_reason = (
            "bridge_execution_adapter_not_implemented"
            if no_shared_storage_supported else
            "shared_storage_default_deny_contract_missing"
        )
        guest_execution_evidence = (
            "Ternux's no-shared-storage contract is available, but Bridge guest command execution "
            "remains disabled until a separate owner-approved execution adapter is implemented."
            if no_shared_storage_supported else
            "Guest command execution is withheld because Ternux has not advertised a public "
            "no-shared-storage execution option; the current tx distro exec path mounts /sdcard when available."
        )
        capabilities.append(Capability(
            "ternux.guest_execution", "native", CapabilityStatus.UNAVAILABLE,
            guest_execution_evidence,
            {
                "execution_supported": False,
                "reason": guest_execution_reason,
                "storage_isolation_supported": no_shared_storage_supported,
                "required_upstream_contract": "tx distro exec with explicit no-shared-storage mode",
                "required_bridge_work": "owner-approved argv-based guest execution adapter",
                "lifecycle_mutated": False,
            },
        ))

        env_status = "detected" if version else "degraded"
        return Environment("ternux", "ternux", env_status, environment_details), capabilities, probes, warnings
