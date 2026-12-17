"""Orchestrates read-only environment discovery."""
from __future__ import annotations

import platform
from typing import Any

from . import API_VERSION, __version__
from .models import DiscoveryReport, ProbeResult
from .native import inspect_native
from .ternux import TernuxAdapter


def discover(*, ternux_adapter: TernuxAdapter | None = None) -> DiscoveryReport:
    native_env, native_caps, platform_details = inspect_native()
    ternux_env, ternux_caps, ternux_probes, warnings = (ternux_adapter or TernuxAdapter()).inspect()
    probes: list[ProbeResult] = list(ternux_probes)
    return DiscoveryReport(
        api_version=API_VERSION,
        bridge_version=__version__,
        platform={
            **platform_details,
            "platform_string": platform.platform(),
        },
        environments=[native_env, ternux_env],
        capabilities=[*native_caps, *ternux_caps],
        probes=probes,
        warnings=warnings,
    )
