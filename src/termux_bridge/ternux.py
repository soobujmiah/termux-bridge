"""Read-only adapter for documented Ternux discovery commands."""
from __future__ import annotations

import json
import shutil
from typing import Any

from .models import Capability, CapabilityStatus, Environment, ProbeResult
from .runner import ReadOnlyCommandRunner

JSON_PROBES = (
    ("capabilities", ("manager", "capabilities")),
    ("guests", ("manager", "guests")),
    ("displays", ("manager", "displays")),
)
VERSION_ARGV = ("tx", "--version")


def _parse_json_payload(stdout: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        value = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return None, "invalid_json"
    if not isinstance(value, dict):
        return None, "json_root_not_object"
    schema_version = value.get("schema_version")
    if isinstance(schema_version, bool) or not isinstance(schema_version, (str, int)):
        return None, "schema_version_missing"
    return value, None


class TernuxAdapter:
    """Queries only documented read-only Ternux status/capability commands."""

    def __init__(self, runner: ReadOnlyCommandRunner | None = None):
        self.runner = runner or ReadOnlyCommandRunner()

    def inspect(self) -> tuple[Environment, list[Capability], list[ProbeResult], list[str]]:
        tx_path = shutil.which("tx")
        if not tx_path:
            return (
                Environment("ternux", "ternux", "not_detected"),
                [Capability("ternux.integration", "native", CapabilityStatus.UNAVAILABLE,
                            "The documented tx executable was not found on PATH.")],
                [],
                [],
            )

        probes: list[ProbeResult] = []
        warnings: list[str] = []
        version_result = self.runner.run(VERSION_ARGV)
        probes.append(ProbeResult(VERSION_ARGV, version_result.status, version_result.returncode,
                                  version_result.stdout, version_result.stderr, version_result.error))
        version = version_result.stdout.strip()[:256] if version_result.status == "ok" else None

        capabilities: list[Capability] = [
            Capability("ternux.cli", "native",
                       CapabilityStatus.AVAILABLE if version else CapabilityStatus.DEGRADED,
                       "Read-only tx --version probe.",
                       {"version": version}),
        ]
        environment_details: dict[str, Any] = {"executable": tx_path, "version": version, "schemas": {}}

        for name, suffix in JSON_PROBES:
            argv = ("tx", *suffix, "--json")
            result = self.runner.run(argv)
            probes.append(ProbeResult(argv, result.status, result.returncode,
                                      result.stdout, result.stderr, result.error))
            if result.status != "ok":
                warnings.append(f"ternux_{name}_probe_{result.status}")
                # A failed display-state query does not prove that the GUI stack
                # is absent: the display may simply be stopped or not reportable.
                status = CapabilityStatus.UNVERIFIED if name == "displays" else CapabilityStatus.UNAVAILABLE
                details = {"error": result.error, "returncode": result.returncode}
                if name == "displays":
                    details.update({
                        "state": "not_reported_or_inactive",
                        "health_verified": False,
                        "lifecycle_mutated": False,
                    })
                capabilities.append(Capability(
                    f"ternux.{name}", "native", status,
                    (
                        "The read-only display query did not report state. "
                        "This does not establish that the Ternux GUI/display stack is absent."
                        if name == "displays"
                        else f"Read-only probe did not succeed: {result.status}."
                    ),
                    details,
                ))
                continue
            payload, parse_error = _parse_json_payload(result.stdout)
            if parse_error:
                warnings.append(f"ternux_{name}_{parse_error}")
                capabilities.append(Capability(
                    f"ternux.{name}", "native", CapabilityStatus.UNVERIFIED,
                    "Command returned data, but its JSON contract could not be validated.",
                    {"validation_error": parse_error},
                ))
                continue
            schema_version = str(payload["schema_version"])
            environment_details["schemas"][name] = schema_version
            capabilities.append(Capability(
                f"ternux.{name}", "native", CapabilityStatus.UNVERIFIED,
                "JSON object and schema_version detected; compatibility is not yet qualified.",
                {"schema_version": schema_version},
            ))

        env_status = "detected" if version else "degraded"
        return Environment("ternux", "ternux", env_status, environment_details), capabilities, probes, warnings
