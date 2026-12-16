"""Read-only Native Termux and host capability discovery."""
from __future__ import annotations

import os
import platform
import shutil
import sys
from typing import Any

from .models import Capability, CapabilityStatus, Environment


TOOLS = ("python", "git", "node", "npm", "clang", "cmake", "make", "pkg", "termux-info")


def inspect_native() -> tuple[Environment, list[Capability], dict[str, Any]]:
    prefix = os.environ.get("PREFIX", "")
    termux_home = os.environ.get("HOME", "")
    is_termux = bool(prefix.endswith("/com.termux/files/usr") or os.environ.get("TERMUX_VERSION"))
    tools = {name: shutil.which(name) for name in TOOLS}
    details: dict[str, Any] = {
        "is_termux": is_termux,
        "prefix": prefix or None,
        "home": termux_home or None,
        "os": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "tools": tools,
    }
    env = Environment(
        environment_id="native",
        kind="termux" if is_termux else "host",
        status="detected" if is_termux else "not_confirmed",
        details=details,
    )
    capabilities = [
        Capability(
            capability_id="native.process",
            environment="native",
            status=CapabilityStatus.AVAILABLE,
            evidence="Python runtime is executing inside the Bridge process.",
            details={"python": sys.version.split()[0]},
        ),
        Capability(
            capability_id="native.development_tools",
            environment="native",
            status=CapabilityStatus.AVAILABLE if any(tools.values()) else CapabilityStatus.UNAVAILABLE,
            evidence="Executable lookup via PATH; no directories were enumerated.",
            details={"tools": tools},
        ),
        Capability(
            capability_id="native.termux",
            environment="native",
            status=CapabilityStatus.AVAILABLE if is_termux else CapabilityStatus.UNVERIFIED,
            evidence="Termux environment variables only; no Android permission or shared-storage access.",
            details={"prefix_present": bool(prefix), "termux_version_present": bool(os.environ.get("TERMUX_VERSION"))},
        ),
    ]
    return env, capabilities, details
