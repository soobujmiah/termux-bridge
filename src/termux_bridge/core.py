"""Provider-neutral, read-only Core API facade."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .discovery import discover
from .policy import Operation, PolicyContext, PolicyEngine, PolicyRequest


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


class BridgeCore:
    """Stable provider-neutral API; tools expose inspection and policy preview only."""

    def __init__(self, *, policy_context: PolicyContext | None = None,
                 policy_engine: PolicyEngine | None = None):
        self.policy_context = policy_context or PolicyContext()
        self.policy_engine = policy_engine or PolicyEngine()

    def list_tools(self) -> list[dict[str, Any]]:
        return [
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

        raise CoreError("tool_not_found", "Unknown Bridge tool.")
