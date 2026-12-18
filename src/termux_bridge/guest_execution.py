"""Fail-closed, argv-only execution adapter for Ternux managed guests.

This module is intentionally not wired into BridgeCore yet. Production use
requires a device-local approval consumer with atomic one-time consumption.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from typing import Protocol, Sequence

from .approvals import ApprovalError, ApprovalStore
from .audit import AuditEvent
from .runner import ReadOnlyCommandRunner, _BoundedPipeReader, _kill_process_group

_FEATURE = "feature.guest_execution.no_shared_storage"
_GUEST_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_MAX_ARGV_ITEMS = 128
_MAX_ARG_LENGTH = 4096
_MAX_OUTPUT_BYTES = 256 * 1024


class GuestExecutionError(RuntimeError):
    """Stable, non-sensitive guest execution failure."""


@dataclass(frozen=True)
class ApprovalBinding:
    """Exact operation identity that a local owner approval must authorize."""

    device_id: str
    guest: str
    argv: tuple[str, ...]
    command_digest: str


class OneTimeApprovalConsumer(Protocol):
    """Must atomically consume an approval bound to this exact operation."""

    def consume_once(self, approval_id: str, binding: ApprovalBinding) -> bool: ...


class DenyAllApprovalConsumer:
    """Safe default: no command can run without a real local approval backend."""

    def consume_once(self, approval_id: str, binding: ApprovalBinding) -> bool:
        return False

class ApprovalStoreConsumer:
    """Adapts the existing immutable SQLite approval store to guest commands."""

    def __init__(self, store: ApprovalStore, *, owner_id: str):
        if not isinstance(owner_id, str) or not owner_id.strip():
            raise ValueError("approval_owner_id_invalid")
        self.store = store
        self.owner_id = owner_id

    def consume_once(self, approval_id: str, binding: ApprovalBinding) -> bool:
        try:
            self.store.consume(
                approval_id,
                owner_id=self.owner_id,
                device_id=binding.device_id,
                environment="ternux-guest",
                operation="execute",
                plan_digest=binding.command_digest,
                consumer="ternux-guest-execution",
            )
        except ApprovalError:
            return False
        return True


@dataclass(frozen=True)
class GuestCommandResult:
    status: str
    exit_code: int | None
    stdout: str
    stderr: str
    stdout_truncated: bool
    stderr_truncated: bool
    error: str | None = None
    audit_complete: bool = True


class AuditRecorder(Protocol):
    def append(self, event: AuditEvent) -> str: ...


class GuestCommandRunner:
    """Runs one command with argv, no shell, bounded output and process-group cleanup."""

    def __init__(self, *, max_output_bytes: int = _MAX_OUTPUT_BYTES):
        if not 1024 <= max_output_bytes <= _MAX_OUTPUT_BYTES:
            raise ValueError("guest_output_limit_invalid")
        self.max_output_bytes = max_output_bytes

    def run(self, argv: Sequence[str], *, timeout_seconds: float) -> GuestCommandResult:
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
            raise ValueError("guest_timeout_invalid")
        if not 0 < timeout_seconds <= 120:
            raise ValueError("guest_timeout_out_of_range")
        args = tuple(argv)
        if not args or any(not isinstance(item, str) or not item or chr(0) in item for item in args):
            raise ValueError("guest_argv_invalid")
        try:
            safe_environment = {
                key: os.environ[key]
                for key in ("PATH", "HOME", "PREFIX", "TMPDIR", "LANG", "LC_ALL", "TERM")
                if key in os.environ
            }
            process = subprocess.Popen(
                args, shell=False, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                close_fds=True, env=safe_environment,
                start_new_session=(os.name == "posix"),
            )
        except FileNotFoundError:
            return GuestCommandResult("unavailable", None, "", "", False, False, "tx_not_found")
        except OSError as exc:
            return GuestCommandResult("error", None, "", "", False, False, type(exc).__name__)

        assert process.stdout is not None and process.stderr is not None
        stdout = _BoundedPipeReader(process.stdout, self.max_output_bytes)
        stderr = _BoundedPipeReader(process.stderr, self.max_output_bytes)
        stdout.start()
        stderr.start()
        try:
            code = process.wait(timeout=timeout_seconds)
            status, error = ("ok" if code == 0 else "failed"), None
        except subprocess.TimeoutExpired:
            _kill_process_group(process)
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass
            code, status, error = process.returncode, "timeout", "command_timeout"

        stdout.join(timeout=0.1)
        stderr.join(timeout=0.1)
        if stdout.is_alive() or stderr.is_alive():
            _kill_process_group(process)
            stdout.join(timeout=1.0)
            stderr.join(timeout=1.0)
        return GuestCommandResult(
            status, code, stdout.text(), stderr.text(),
            stdout.truncated, stderr.truncated, error,
        )


class TernuxGuestExecutionAdapter:
    """Executes only explicitly approved commands with all shared storage denied.

    The adapter is deliberately separate from BridgeCore until the Android-local
    approval UI and durable audit integration are production-ready.
    """

    def __init__(
        self,
        *,
        device_id: str,
        approval_consumer: OneTimeApprovalConsumer | None = None,
        capability_runner: ReadOnlyCommandRunner | None = None,
        command_runner: GuestCommandRunner | None = None,
        audit_recorder: AuditRecorder | None = None,
        max_timeout_seconds: float = 120.0,
    ):
        if not isinstance(device_id, str) or not device_id or len(device_id) > 128:
            raise ValueError("device_id_invalid")
        if not 0 < max_timeout_seconds <= 120:
            raise ValueError("guest_timeout_limit_invalid")
        self.device_id = device_id
        self.approval_consumer = approval_consumer or DenyAllApprovalConsumer()
        self.capability_runner = capability_runner or ReadOnlyCommandRunner()
        self.command_runner = command_runner or GuestCommandRunner()
        self.audit_recorder = audit_recorder
        self.max_timeout_seconds = max_timeout_seconds

    def _feature_supported(self) -> bool:
        result = self.capability_runner.run(("tx", "manager", "capabilities"))
        if result.status != "ok" or result.stdout_truncated:
            return False
        return any(
            line.strip().split("│", 1)[0].strip() == _FEATURE
            for line in result.stdout.splitlines()
        )

    @staticmethod
    def _validate(guest: str, command_argv: Sequence[str], approval_id: str,
                  timeout_seconds: float, maximum: float) -> tuple[str, ...]:
        if not isinstance(guest, str) or not _GUEST_NAME.fullmatch(guest):
            raise GuestExecutionError("guest_name_invalid")
        if not isinstance(approval_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", approval_id):
            raise GuestExecutionError("approval_id_invalid")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
            raise GuestExecutionError("timeout_invalid")
        if not 0 < timeout_seconds <= maximum:
            raise GuestExecutionError("timeout_out_of_range")
        if isinstance(command_argv, (str, bytes)) or not isinstance(command_argv, Sequence):
            raise GuestExecutionError("argv_must_be_array")
        argv = tuple(command_argv)
        if not 1 <= len(argv) <= _MAX_ARGV_ITEMS:
            raise GuestExecutionError("argv_length_invalid")
        if any(
            not isinstance(item, str) or not item or len(item) > _MAX_ARG_LENGTH
            or chr(0) in item for item in argv
        ):
            raise GuestExecutionError("argv_item_invalid")
        return argv

    def execute(
        self, *, guest: str, command_argv: Sequence[str], approval_id: str,
        timeout_seconds: float = 30.0,
    ) -> GuestCommandResult:
        argv = self._validate(
            guest, command_argv, approval_id, timeout_seconds, self.max_timeout_seconds
        )
        if self.audit_recorder is None:
            raise GuestExecutionError("audit_backend_unavailable")
        if not self._feature_supported():
            raise GuestExecutionError("ternux_no_shared_storage_feature_unavailable")

        plan = {
            "approval_eligible": True,
            "device_id": self.device_id,
            "guest": guest,
            "argv": list(argv),
        }
        canonical = json.dumps(
            plan, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
        ).encode("utf-8")
        binding = ApprovalBinding(
            self.device_id, guest, argv, hashlib.sha256(canonical).hexdigest()
        )
        try:
            consumed = self.approval_consumer.consume_once(approval_id, binding)
        except Exception as exc:
            raise GuestExecutionError("approval_backend_unavailable") from exc
        if consumed is not True:
            raise GuestExecutionError("owner_approval_required")

        started = time.monotonic()
        approval_ref = hashlib.sha256(approval_id.encode("utf-8")).hexdigest()
        base_event = {
            "request_id": binding.command_digest,
            "client_id": "local-owner",
            "tool": "ternux.guest.execute",
            "environment": "ternux-guest",
            "policy_decision": "allow",
            "approval_ref": approval_ref,
        }
        try:
            self.audit_recorder.append(AuditEvent(
                **base_event, exit_status="authorized", duration_ms=0,
                metadata={"guest": guest, "command_digest": binding.command_digest},
            ))
        except Exception as exc:
            raise GuestExecutionError("audit_write_failed_before_execution") from exc

        command = (
            "tx", "distro", "exec", guest, "--no-shared-storage", "--", *argv
        )
        try:
            result = self.command_runner.run(command, timeout_seconds=float(timeout_seconds))
        except Exception as exc:
            try:
                self.audit_recorder.append(AuditEvent(
                    **base_event, exit_status="runner_error",
                    duration_ms=max(0, int((time.monotonic() - started) * 1000)),
                    metadata={
                        "guest": guest,
                        "command_digest": binding.command_digest,
                        "error_type": type(exc).__name__,
                    },
                ))
            except Exception as audit_exc:
                raise GuestExecutionError("execution_and_audit_failed") from audit_exc
            raise GuestExecutionError("guest_command_runner_failed") from exc
        try:
            self.audit_recorder.append(AuditEvent(
                **base_event, exit_status=result.status,
                duration_ms=max(0, int((time.monotonic() - started) * 1000)),
                metadata={
                    "guest": guest,
                    "command_digest": binding.command_digest,
                    "exit_code": result.exit_code,
                    "stdout_truncated": result.stdout_truncated,
                    "stderr_truncated": result.stderr_truncated,
                },
            ))
        except Exception:
            return GuestCommandResult(
                result.status, result.exit_code, result.stdout, result.stderr,
                result.stdout_truncated, result.stderr_truncated,
                "audit_completion_write_failed", False,
            )
        return result
