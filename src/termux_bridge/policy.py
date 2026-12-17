"""Fail-closed device-side policy decisions; this module never executes operations."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class PermissionMode(StrEnum):
    SAFE = "safe"
    AUTO = "auto"
    FULL_ACCESS = "full_access"
    EMERGENCY_LOCK = "emergency_lock"


class Operation(StrEnum):
    INSPECT = "inspect"
    READ = "read"
    LIST = "list"
    EXECUTE = "execute"
    WRITE = "write"
    DELETE = "delete"
    PACKAGE_INSTALL = "package_install"
    NETWORK_EXPOSE = "network_expose"
    SERVICE_RESTART = "service_restart"
    REBOOT = "reboot"


@dataclass(frozen=True)
class PolicyContext:
    mode: PermissionMode = PermissionMode.SAFE
    workspace_roots: tuple[str, ...] = ()
    allowed_environments: tuple[str, ...] = ("native",)
    # This flag must come from device-local owner configuration, never tool input.
    native_full_access_enabled: bool = False


@dataclass(frozen=True)
class PolicyRequest:
    operation: Operation
    environment: str
    target_path: str | None = None


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    reason: str
    canonical_path: str | None = None


# Android shared/public storage is outside the default native-userland grant.
_PROTECTED_ROOTS = tuple(Path(value) for value in (
    "/sdcard",
    "/storage",
    "/mnt/media_rw",
    "/data/media",
))


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _canonical_path(raw_path: str) -> Path | None:
    candidate = Path(raw_path)
    if not candidate.is_absolute() or ".." in candidate.parts:
        return None
    try:
        return candidate.resolve(strict=False)
    except (OSError, RuntimeError):
        return None


def _is_protected(path: Path) -> bool:
    return any(_is_within(path, root.resolve(strict=False)) for root in _PROTECTED_ROOTS)


def _workspace_path(raw_path: str, roots: tuple[str, ...]) -> Path | None:
    path = _canonical_path(raw_path)
    if path is None or _is_protected(path):
        return None
    for raw_root in roots:
        root = _canonical_path(raw_root)
        if root is not None and not _is_protected(root) and _is_within(path, root):
            return path
    return None


def _native_full_access(context: PolicyContext, environment: str) -> bool:
    return (
        context.mode == PermissionMode.FULL_ACCESS
        and context.native_full_access_enabled is True
        and environment == "native"
    )


class PolicyEngine:
    """Evaluate an operation against owner-selected mode and environment.

    The native full-access flag is a local owner grant. It is deliberately not
    accepted as part of any tool schema. A shell grant is broad: shell commands
    can perform any operation available to the Termux app UID, so this profile
    must not be exposed to an untrusted remote client without a real approval
    and authentication layer.
    """

    def evaluate(self, context: PolicyContext, request: PolicyRequest) -> PolicyDecision:
        if context.mode == PermissionMode.EMERGENCY_LOCK:
            return PolicyDecision(False, False, "emergency_lock")

        if not request.environment or request.environment not in context.allowed_environments:
            return PolicyDecision(False, False, "environment_not_explicitly_allowed")

        full_native = _native_full_access(context, request.environment)

        if request.operation == Operation.INSPECT:
            return PolicyDecision(True, False, "read_only_inspection_allowed")

        if request.operation in (Operation.READ, Operation.LIST, Operation.WRITE):
            if request.target_path is None:
                return PolicyDecision(False, False, "absolute_path_required")
            path = _canonical_path(request.target_path)
            if path is None:
                return PolicyDecision(False, False, "invalid_absolute_path")
            if _is_protected(path):
                return PolicyDecision(False, False, "android_shared_storage_not_granted")
            if full_native:
                return PolicyDecision(
                    True, False, "native_full_access_filesystem", str(path)
                )
            if request.operation == Operation.WRITE:
                return PolicyDecision(False, True, "explicit_owner_approval_required")
            workspace_path = _workspace_path(request.target_path, context.workspace_roots)
            if workspace_path is None:
                return PolicyDecision(False, False, "path_outside_approved_workspace")
            return PolicyDecision(
                True, False, "read_only_workspace_access", str(workspace_path)
            )

        if request.operation == Operation.EXECUTE:
            if full_native:
                return PolicyDecision(True, False, "native_full_terminal_enabled")
            return PolicyDecision(False, False, "native_full_terminal_not_enabled")

        if request.operation in (
            Operation.DELETE,
            Operation.PACKAGE_INSTALL,
            Operation.NETWORK_EXPOSE,
            Operation.SERVICE_RESTART,
            Operation.REBOOT,
        ):
            return PolicyDecision(False, True, "explicit_owner_approval_required")

        return PolicyDecision(False, False, "operation_not_supported")
