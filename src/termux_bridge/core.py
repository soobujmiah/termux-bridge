"""Provider-neutral Core API with an opt-in Native Termux terminal capability."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from typing import Any

from .discovery import discover
from .dependency_planner import build_dependency_plan, detect_native_package_manager
from .native_apt_metadata import resolve_native_apt_metadata
from .job_executor import NativeJobExecutor
from .jobs import JobNotFound
from .native_terminal import NativeTerminalExecutor
from .sessions import NativeSessionManager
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


_DEPENDENCY_PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "packages": {"type": "array", "items": {"type": "string", "minLength": 1, "maxLength": 128}, "minItems": 1, "maxItems": 64},
        "environment": {"type": "string", "enum": ["native"]},
    },
    "required": ["packages", "environment"],
    "additionalProperties": False,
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
_JOB_SCHEMAS = {
 "bridge.job.submit":{"type":"object","properties":{"command":{"type":"string","minLength":1,"maxLength":32768},"environment":{"type":"string","enum":["native"]},"cwd":{"type":"string","minLength":1},"timeout_seconds":{"type":"number","minimum":0.1,"maximum":3600}},"required":["command"],"additionalProperties":False},
 "bridge.job.get":{"type":"object","properties":{"job_id":{"type":"string","minLength":1,"maxLength":128}},"required":["job_id"],"additionalProperties":False},
 "bridge.job.list":{"type":"object","properties":{"limit":{"type":"integer","minimum":1,"maximum":200}},"additionalProperties":False},
 "bridge.job.logs":{"type":"object","properties":{"job_id":{"type":"string","minLength":1,"maxLength":128},"limit":{"type":"integer","minimum":1,"maximum":500}},"required":["job_id"],"additionalProperties":False},
 "bridge.job.cancel":{"type":"object","properties":{"job_id":{"type":"string","minLength":1,"maxLength":128}},"required":["job_id"],"additionalProperties":False},
}


_SESSION_SCHEMAS = {
    "bridge.terminal.session.start": {
        "type": "object", "properties": {"cwd": {"type": "string", "minLength": 1}},
        "additionalProperties": False,
    },
    "bridge.terminal.session.write": {
        "type": "object", "properties": {
            "session_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "data": {"type": "string", "minLength": 1, "maxLength": 32768},
        }, "required": ["session_id", "data"], "additionalProperties": False,
    },
    "bridge.terminal.session.read": {
        "type": "object", "properties": {
            "session_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "wait_seconds": {"type": "number", "minimum": 0, "maximum": 15},
            "max_bytes": {"type": "integer", "minimum": 1, "maximum": 65536},
        }, "required": ["session_id"], "additionalProperties": False,
    },
    "bridge.terminal.session.close": {
        "type": "object", "properties": {
            "session_id": {"type": "string", "minLength": 1, "maxLength": 128},
        }, "required": ["session_id"], "additionalProperties": False,
    },
    "bridge.terminal.session.list": {
        "type": "object", "properties": {}, "additionalProperties": False,
    },
}


class BridgeCore:
    """Provider-neutral API; terminal is advertised only under a local owner grant."""

    def __init__(
        self,
        *,
        policy_context: PolicyContext | None = None,
        policy_engine: PolicyEngine | None = None,
        terminal_executor: NativeTerminalExecutor | None = None,
        session_manager: NativeSessionManager | None = None,
        job_executor: NativeJobExecutor | None = None,
    ):
        self.policy_context = policy_context or PolicyContext()
        self.policy_engine = policy_engine or PolicyEngine()
        self.terminal_executor = terminal_executor
        self.session_manager = session_manager
        self.job_executor = job_executor
        self._terminal_enabled = (
            terminal_executor is not None
            and terminal_executor.enabled is True
            and self.policy_context.mode == PermissionMode.FULL_ACCESS
            and self.policy_context.native_full_access_enabled is True
            and "native" in self.policy_context.allowed_environments
        )
        self._sessions_enabled = (
            self._terminal_enabled
            and session_manager is not None
            and session_manager.enabled is True
        )

    def list_tools(self) -> list[dict[str, Any]]:
        tools = [
            ToolSpec(
                "bridge.inspect",
                "Read-only discovery of Native Termux and documented Ternux capabilities. Does not change device state.",
                _INSPECT_SCHEMA,
            ).to_dict(),
            ToolSpec(
                "bridge.dependency.plan",
                "Read-only Native Termux package-manager detection and dependency install-plan preview. Never installs packages; unresolved source/version/dependency/storage data blocks approval.",
                _DEPENDENCY_PLAN_SCHEMA,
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
            if self._sessions_enabled:
                descriptions = {
                    "bridge.terminal.session.start": "Start a persistent interactive Native Termux shell session.",
                    "bridge.terminal.session.write": "Send text or commands to an existing persistent shell session.",
                    "bridge.terminal.session.read": "Read bounded output from an existing persistent shell session.",
                    "bridge.terminal.session.close": "Terminate and close an existing Bridge-owned shell session.",
                    "bridge.terminal.session.list": "List active Bridge-owned persistent shell sessions.",
                }
                tools.extend(
                    ToolSpec(name, descriptions[name], schema).to_dict()
                    for name, schema in _SESSION_SCHEMAS.items()
                )
        if self._terminal_enabled and self.job_executor is not None:
            descriptions = {
                "bridge.job.submit": "Start a tracked long-running Native Termux command.",
                "bridge.job.get": "Get the durable status of an owner-scoped job.",
                "bridge.job.list": "List recent owner-scoped jobs.",
                "bridge.job.logs": "Read bounded stdout/stderr logs for a job.",
                "bridge.job.cancel": "Request cancellation of a running Bridge-owned job.",
            }
            tools.extend(ToolSpec(name, descriptions[name], _JOB_SCHEMAS[name]).to_dict()
                         for name in _JOB_SCHEMAS)
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = {} if arguments is None else arguments
        if not isinstance(args, dict):
            raise CoreError("invalid_arguments", "Tool arguments must be an object.")

        if name == "bridge.inspect":
            if args:
                raise CoreError("invalid_arguments", "bridge.inspect accepts no arguments.")
            return {"ok": True, "data": discover().to_dict()}

        if name == "bridge.dependency.plan":
            if set(args) != {"packages", "environment"}:
                raise CoreError("invalid_arguments", "Expected packages and an explicit Native environment.")
            if args.get("environment") != "native":
                raise CoreError("invalid_arguments", "Dependency planning currently supports Native Termux only.")
            if not isinstance(args.get("packages"), list):
                raise CoreError("invalid_arguments", "packages must be an array of package identifiers.")
            try:
                evidence = detect_native_package_manager()
                plan = build_dependency_plan(
                    args["packages"], environment=args["environment"], evidence=evidence
                )
                data = plan.to_dict()
                prefix = os.environ.get("PREFIX", "")
                if prefix and os.environ.get("TERMUX_VERSION"):
                    try:
                        metadata = resolve_native_apt_metadata(args["packages"], prefix=prefix)
                        data["metadata_resolution"] = metadata.to_dict()
                    except (RuntimeError, OSError, ValueError) as exc:
                        data["metadata_resolution"] = {
                            "metadata_status": "unavailable",
                            "source_status": "unverified",
                            "version_status": "unresolved",
                            "dependency_status": "unresolved",
                            "approval_eligible": False,
                            "blockers": ["metadata_resolver_unavailable"],
                            "detail": str(exc)[:256],
                        }
                else:
                    data["metadata_resolution"] = {
                        "metadata_status": "not_run",
                        "source_status": "unverified",
                        "approval_eligible": False,
                        "blockers": ["native_termux_environment_not_confirmed"],
                    }
                digest_payload = dict(data)
                digest_payload.pop("plan_digest", None)
                canonical = json.dumps(
                    digest_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                )
                data["plan_digest"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                return {"ok": True, "data": data, "executed": False}
            except (TypeError, ValueError) as exc:
                raise CoreError("dependency_plan_unavailable", str(exc)) from exc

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

        if name.startswith("bridge.job."):
            if not self._terminal_enabled or self.job_executor is None:
                raise CoreError("jobs_disabled", "Tracked jobs require the local Native Full Access grant and job executor.")
            operation = name.rsplit(".", 1)[-1]
            allowed = {"submit":{"command","environment","cwd","timeout_seconds"},
                       "get":{"job_id"},"list":{"limit"},"logs":{"job_id","limit"},
                       "cancel":{"job_id"}}
            if operation not in allowed or set(args) - allowed[operation]:
                raise CoreError("invalid_arguments", "Invalid job arguments.")
            try:
                if operation == "submit":
                    if args.get("environment", "native") != "native":
                        raise CoreError("environment_not_allowed", "Tracked jobs currently support Native Termux only.")
                    effective_cwd = args.get("cwd") or self.terminal_executor.default_cwd
                    execute_decision = self.policy_engine.evaluate(
                        self.policy_context, PolicyRequest(Operation.EXECUTE, "native")
                    )
                    if not execute_decision.allowed:
                        raise CoreError("permission_denied", execute_decision.reason)
                    cwd_decision = self.policy_engine.evaluate(
                        self.policy_context, PolicyRequest(Operation.READ, "native", effective_cwd)
                    )
                    if not cwd_decision.allowed:
                        raise CoreError("working_directory_denied", cwd_decision.reason)
                    result = self.job_executor.submit(args.get("command"), cwd=effective_cwd,
                                                      timeout_seconds=args.get("timeout_seconds", 900.0))
                elif operation == "get":
                    result = self.job_executor.get(args.get("job_id"))
                elif operation == "list":
                    result = {"jobs": self.job_executor.list(args.get("limit", 50))}
                elif operation == "logs":
                    result = {"job_id": args.get("job_id"),
                              "logs": self.job_executor.logs(args.get("job_id"), args.get("limit", 100))}
                else:
                    result = self.job_executor.cancel(args.get("job_id"))
                return {"ok": True, "data": result}
            except JobNotFound as exc:
                raise CoreError("job_not_found", "The requested job does not exist.") from exc
            except (ValueError, PermissionError, RuntimeError, OSError) as exc:
                raise CoreError("job_request_rejected", str(exc)) from exc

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

        if name.startswith("bridge.terminal.session."):
            if not self._sessions_enabled or self.session_manager is None:
                raise CoreError("sessions_disabled", "Persistent terminal sessions are not enabled by device-local owner configuration.")
            operation = name.rsplit(".", 1)[-1]
            schemas = {
                "start": {"cwd"},
                "write": {"session_id", "data"},
                "read": {"session_id", "wait_seconds", "max_bytes"},
                "close": {"session_id"},
                "list": set(),
            }
            if operation not in schemas or set(args) - schemas[operation]:
                raise CoreError("invalid_arguments", "Invalid persistent session arguments.")
            if operation == "start":
                cwd = args.get("cwd")
                if cwd is not None and not isinstance(cwd, str):
                    raise CoreError("invalid_arguments", "cwd must be a string.")
                effective_cwd = cwd or self.session_manager.default_cwd
                decision = self.policy_engine.evaluate(
                    self.policy_context, PolicyRequest(Operation.READ, "native", effective_cwd)
                )
                if not decision.allowed:
                    raise CoreError("working_directory_denied", decision.reason)
                try:
                    result = self.session_manager.start(cwd=effective_cwd)
                except (ValueError, PermissionError, RuntimeError, OSError) as exc:
                    raise CoreError("session_start_failed", str(exc)) from exc
                return {"ok": True, "data": {
                    "session_id": result.session_id, "status": result.status,
                    "cwd": result.cwd, "shell": result.shell, "pid": result.pid,
                }}
            if operation == "list":
                if args:
                    raise CoreError("invalid_arguments", "list accepts no arguments.")
                sessions = self.session_manager.list_sessions()
                return {"ok": True, "data": {"sessions": [
                    {"session_id": s.session_id, "status": s.status, "cwd": s.cwd,
                     "shell": s.shell, "pid": s.pid, "exit_code": s.exit_code}
                    for s in sessions
                ]}}
            sid = args.get("session_id")
            if not isinstance(sid, str) or not sid or len(sid) > 128:
                raise CoreError("invalid_arguments", "session_id must be a non-empty string.")
            try:
                if operation == "write":
                    data = args.get("data")
                    if not isinstance(data, str):
                        raise CoreError("invalid_arguments", "data must be text.")
                    result = self.session_manager.write(sid, data)
                    return {"ok": True, "data": {
                        "session_id": result.session_id, "status": result.status,
                        "cwd": result.cwd, "pid": result.pid,
                    }}
                if operation == "read":
                    wait = args.get("wait_seconds", 0.0)
                    max_bytes = args.get("max_bytes")
                    if not isinstance(wait, (int, float)) or isinstance(wait, bool):
                        raise CoreError("invalid_arguments", "wait_seconds must be numeric.")
                    if max_bytes is not None and (not isinstance(max_bytes, int) or isinstance(max_bytes, bool)):
                        raise CoreError("invalid_arguments", "max_bytes must be an integer.")
                    result = self.session_manager.read(sid, wait_seconds=float(wait), max_bytes=max_bytes)
                    return {"ok": True, "data": {
                        "session_id": result.session_id, "output": result.output,
                        "output_truncated": result.output_truncated, "status": result.status,
                        "exit_code": result.exit_code,
                    }}
                if operation == "close":
                    result = self.session_manager.close(sid)
                    return {"ok": True, "data": {
                        "session_id": result.session_id, "status": result.status,
                        "pid": result.pid, "exit_code": result.exit_code,
                    }}
            except KeyError as exc:
                raise CoreError("session_not_found", "The requested session does not exist or has exited.") from exc
            except (ValueError, PermissionError, RuntimeError, OSError) as exc:
                raise CoreError("session_request_rejected", str(exc)) from exc

        raise CoreError("tool_not_found", "Unknown Bridge tool.")
