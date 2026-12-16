"""Provider-neutral Core API with an opt-in Native Termux terminal capability."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .discovery import discover
from .native_terminal import NativeTerminalExecutor
from .policy import (
    Operation,
    PermissionMode,
    PolicyContext,
    PolicyEngine,
    PolicyRequest,
)


class CoreError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


_INSPECT_SCHEMA = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}
_POLICY_SCHEMA = {
    "type": "object",
    "properties": {
        "operation": {"type": "string", "enum": [item.value for item in Operation]},
        "environment": {"type": "string", "minLength": 1},
        "target_path": {"type": "string", "minLength": 1},
    },
    "required": ["operation", "environment"],
    "additionalProperties": False,
}
_TERMINAL_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {"type": "string", "minLength": 1, "maxLength": 32768},
        "environment": {"type": "string", "enum": ["native"]},
        "cwd": {"type": "string", "minLength": 1},
        "timeout_seconds": {"type": "number", "minimum": 0.1, "maximum": 120},
    },
    "required": ["command"],
    "additionalProperties": False,
}


class BridgeCore:
    """Provider-neutral API; terminal is advertised only under a local owner grant."""

    def __init__(
        self,
        *,
        policy_context: PolicyContext | None = None,
        policy_engine: PolicyEngine | None = None,
        terminal_executor: NativeTerminalExecutor | None = None,
    ):
        self.policy_context = policy_context or PolicyContext()
        self.policy_engine = policy_engine or PolicyEngine()
        self.terminal_executor = terminal_executor
        self._terminal_enabled = (
            terminal_executor is not None
            and terminal_executor.enabled is True
            and self.policy_context.mode == PermissionMode.FULL_ACCESS
            and self.policy_context.native_full_access_enabled is True
            and "native" in self.policy_context.allowed_environments
        )

    def list_tools(self) -> list[dict[str, Any]]:
        tools = [
            ToolSpec(
                "bridge.inspect",
                "Read-only discovery of Native Termux and documented Ternux capabilities. Does not change device state.",
                _INSPECT_SCHEMA,
            ).to_dict(),
            ToolSpec(
                "bridge.policy.preview",
                "Preview a fail-closed policy decision. This does not execute the requested operation or grant approval.",
                _POLICY_SCHEMA,
            ).to_dict(),
        ]
        if self._terminal_enabled:
            tools.append(
                ToolSpec(
                    "bridge.terminal.execute",
                    "Run a bounded command in the owner's locally enabled Native Termux shell. This grants the shell the Termux app user's full accessible permissions; commands may change or delete data. No root or Android sandbox bypass is provided.",
                    _TERMINAL_SCHEMA,
                ).to_dict()
            )
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = {} if arguments is None else arguments
        if not isinstance(args, dict):
            raise CoreError("invalid_arguments", "Tool arguments must be an object.")

        if name == "bridge.inspect":
            if args:
                raise CoreError("invalid_arguments", "bridge.inspect accepts no arguments.")
            return {"ok": True, "data": discover().to_dict()}

        if name == "bridge.policy.preview":
            allowed = {"operation", "environment", "target_path"}
            if set(args) - allowed or not {"operation", "environment"} <= set(args):
                raise CoreError("invalid_arguments", "Expected operation and environment; target_path is optional.")
            if not isinstance(args["operation"], str) or not isinstance(args["environment"], str):
                raise CoreError("invalid_arguments", "operation and environment must be strings.")
            if "target_path" in args and not isinstance(args["target_path"], str):
                raise CoreError("invalid_arguments", "target_path must be a string.")
            try:
                operation = Operation(args["operation"])
            except ValueError as exc:
                raise CoreError("unsupported_operation", "The requested operation is not supported.") from exc
            decision = self.policy_engine.evaluate(
                self.policy_context,
                PolicyRequest(operation, args["environment"], args.get("target_path")),
            )
            return {
                "ok": True,
                "data": {
                    "allowed": decision.allowed,
                    "requires_approval": decision.requires_approval,
                    "reason": decision.reason,
                    "canonical_path": decision.canonical_path,
                    "executed": False,
                },
            }

        if name == "bridge.terminal.execute":
            if not self._terminal_enabled or self.terminal_executor is None:
                raise CoreError("terminal_disabled", "Native full terminal access is not enabled by device-local owner configuration.")
            allowed = {"command", "environment", "cwd", "timeout_seconds"}
            if set(args) - allowed:
                raise CoreError("invalid_arguments", "Unsupported terminal argument.")
            command = args.get("command")
            environment = args.get("environment", "native")
            cwd = args.get("cwd")
            timeout = args.get("timeout_seconds", 30.0)
            if not isinstance(command, str) or not command.strip():
                raise CoreError("invalid_arguments", "command must be a non-empty string.")
            if environment != "native":
                raise CoreError("environment_not_allowed", "This terminal tool currently supports Native Termux only.")
            if cwd is not None and not isinstance(cwd, str):
                raise CoreError("invalid_arguments", "cwd must be a string.")
            if not isinstance(timeout, (int, float)) or isinstance(timeout, bool):
                raise CoreError("invalid_arguments", "timeout_seconds must be numeric.")
            if timeout <= 0 or timeout > self.terminal_executor.max_timeout_seconds:
                raise CoreError("invalid_arguments", "timeout_seconds exceeds the configured execution limit.")

            decision = self.policy_engine.evaluate(
                self.policy_context, PolicyRequest(Operation.EXECUTE, "native")
            )
            if not decision.allowed:
                raise CoreError("permission_denied", decision.reason)

            effective_cwd = cwd or self.terminal_executor.default_cwd
            cwd_decision = self.policy_engine.evaluate(
                self.policy_context, PolicyRequest(Operation.READ, "native", effective_cwd)
            )
            if not cwd_decision.allowed:
                raise CoreError("working_directory_denied", cwd_decision.reason)

            try:
                result = self.terminal_executor.run(
                    command, cwd=effective_cwd, timeout_seconds=float(timeout)
                )
            except (ValueError, PermissionError) as exc:
                raise CoreError("terminal_request_rejected", str(exc)) from exc
            return {
                "ok": result.status in {"ok", "failed", "timeout"},
                "data": {
                    "status": result.status,
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "stdout_truncated": result.stdout_truncated,
                    "stderr_truncated": result.stderr_truncated,
                    "cwd": result.cwd,
                    "shell": result.shell,
                    "error": result.error,
                    "executed": True,
                },
            }

        raise CoreError("tool_not_found", "Unknown Bridge tool.")
