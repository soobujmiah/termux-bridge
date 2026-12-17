"""Read-only Native Termux and host capability discovery."""
from __future__ import annotations

import os
import platform
import shutil
import sys
from typing import Any

from .models import Capability, CapabilityStatus, Environment
from .runner import ReadOnlyCommandRunner


TOOLS = ("python", "git", "node", "npm", "clang", "cmake", "make", "pkg", "termux-info")
LIFECYCLE_TOOLS = (
    "termux-wake-lock",
    "termux-wake-unlock",
    "termux-services",
    "termux-boot",
)
GUI_TOOLS = (
    "termux-x11",
    "Xwayland",
    "xwayland",
    "startxfce4",
    "xfce4-session",
    "virgl_test_server_android",
)


def inspect_gui_display(*, environ: dict[str, str] | None = None) -> Capability:
    """Report GUI/display evidence without starting or probing a display server.

    An installed GUI stack and an active display session are separate facts.
    Environment variables indicate configuration only; they do not prove that
    the display endpoint is healthy or reachable.
    """
    env = os.environ if environ is None else environ
    tools = {name: shutil.which(name) for name in GUI_TOOLS}
    installed = {name: path for name, path in tools.items() if path}
    display_configured = bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))

    if display_configured:
        status = CapabilityStatus.UNVERIFIED
        state = "display_configured_health_unverified"
        evidence = (
            "A display endpoint is configured in the process environment. "
            "This does not prove that the server is running or healthy."
        )
    elif installed:
        status = CapabilityStatus.DEGRADED
        state = "installed_inactive"
        evidence = (
            "GUI/display-related executables are present on PATH, but no "
            "display endpoint is configured for this process."
        )
    else:
        status = CapabilityStatus.UNVERIFIED
        state = "not_observed"
        evidence = (
            "No known GUI executable or display environment variable was "
            "observed. This is not proof that an external Termux:X11 app, "
            "Ternux-managed display, or other GUI path is absent."
        )

    return Capability(
        capability_id="native.gui_display",
        environment="native",
        status=status,
        evidence=evidence,
        details={
            "state": state,
            "detected_tools": installed,
            "display_configured": display_configured,
            "health_verified": False,
            "lifecycle_mutated": False,
        },
    )


def inspect_android_lifecycle(*, runner: ReadOnlyCommandRunner | None = None) -> Capability:
    """Inspect Android/Termux background-lifecycle affordances without mutation.

    Wake Lock executables are evidence that the feature is installed, not that
    a lock is currently held. Battery-optimization exemption and OEM process
    policy are intentionally left unknown: this CLI probe cannot establish
    either safely or reliably.
    """
    tools = {name: shutil.which(name) for name in LIFECYCLE_TOOLS}
    installed = {name: path for name, path in tools.items() if path}
    properties: dict[str, str | None] = {
        "android_release": None,
        "android_sdk": None,
        "manufacturer": None,
        "model": None,
    }
    getprop = shutil.which("getprop")
    probe = runner or ReadOnlyCommandRunner(timeout_seconds=2.0, output_limit_bytes=4096)
    if getprop:
        for key, prop in (
            ("android_release", "ro.build.version.release"),
            ("android_sdk", "ro.build.version.sdk"),
            ("manufacturer", "ro.product.manufacturer"),
            ("model", "ro.product.model"),
        ):
            result = probe.run((getprop, prop))
            if result.status == "ok":
                value = result.stdout.strip()
                properties[key] = value[:128] if value else None

    wake_lock_available = bool(installed.get("termux-wake-lock") and installed.get("termux-wake-unlock"))
    return Capability(
        capability_id="native.android_background",
        environment="native",
        status=CapabilityStatus.AVAILABLE if wake_lock_available else CapabilityStatus.UNVERIFIED,
        evidence=(
            "Termux Wake Lock acquire/release commands are present. Their current "
            "state is not inspected and no lock was acquired."
            if wake_lock_available else
            "Wake Lock support was not fully observed. No lifecycle command was executed."
        ),
        details={
            "state": "wake_lock_commands_available" if wake_lock_available else "wake_lock_not_observed",
            "android": properties,
            "detected_tools": installed,
            "wake_lock": {
                "available": wake_lock_available,
                "state": "unknown",
                "acquired_by_discovery": False,
            },
            "battery_optimization_exemption": "unknown",
            "oem_background_policy": "unknown",
            "floating_window_guidance": "optional_user_managed_workaround",
            "auto_start_support": "not_verified",
            "lifecycle_mutated": False,
            "limitations": [
                "Wake Lock does not prevent force-stop, reboot, or every OEM background-kill policy.",
                "Executable presence does not prove that a Wake Lock is currently held.",
                "Floating-window behavior is device- and user-dependent.",
            ],
        },
    )


def inspect_native() -> tuple[Environment, list[Capability], dict[str, Any]]:
    prefix = os.environ.get("PREFIX", "")
    termux_home = os.environ.get("HOME", "")
    is_termux = bool(prefix.endswith("/com.termux/files/usr") or os.environ.get("TERMUX_VERSION"))
    tools = {name: shutil.which(name) for name in TOOLS}
    lifecycle_tools = {name: shutil.which(name) for name in LIFECYCLE_TOOLS}
    details: dict[str, Any] = {
        "is_termux": is_termux,
        "prefix": prefix or None,
        "home": termux_home or None,
        "os": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "tools": tools,
        "lifecycle_tools": lifecycle_tools,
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
        inspect_gui_display(),
        inspect_android_lifecycle(),
    ]
    return env, capabilities, details
