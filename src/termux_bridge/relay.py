"""Bounded, validated relay request envelopes; no network transport is provided."""
from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass
from typing import Any, Callable

PROTOCOL_VERSION = "termux-bridge-relay/1"
MAX_FRAME_BYTES = 1_048_576
MAX_TTL_SECONDS = 120
_ALLOWED_TOOLS = {
    "bridge.inspect": "bridge.inspect",
    "bridge.policy.preview": "bridge.policy.preview",
    "bridge.terminal.execute": "bridge.terminal.execute",
    "bridge.terminal.session.start": "bridge.terminal.session.start",
    "bridge.terminal.session.write": "bridge.terminal.session.write",
    "bridge.terminal.session.read": "bridge.terminal.session.read",
    "bridge.terminal.session.close": "bridge.terminal.session.close",
    "bridge.terminal.session.list": "bridge.terminal.session.list",
}


class RelayProtocolError(ValueError):
    """Raised when a relay envelope is malformed, stale, or unsupported."""


def _validate_json_value(value: Any, *, depth: int = 0) -> None:
    if depth > 16:
        raise RelayProtocolError("arguments_too_deep")
    if value is None or isinstance(value, (str, bool)):
        if isinstance(value, str) and len(value) > 65536:
            raise RelayProtocolError("argument_string_too_large")
        return
    if isinstance(value, int):
        if value.bit_length() > 63:
            raise RelayProtocolError("argument_integer_out_of_range")
        return
    if isinstance(value, float):
        # Reject NaN and infinities; they are not interoperable JSON numbers.
        import math
        if not math.isfinite(value):
            raise RelayProtocolError("non_finite_number")
        return
    if isinstance(value, list):
        if len(value) > 1024:
            raise RelayProtocolError("argument_array_too_large")
        for item in value:
            _validate_json_value(item, depth=depth + 1)
        return
    if isinstance(value, dict):
        if len(value) > 1024 or any(not isinstance(k, str) for k in value):
            raise RelayProtocolError("invalid_argument_object")
        for key, item in value.items():
            if len(key) > 256:
                raise RelayProtocolError("argument_key_too_large")
            _validate_json_value(item, depth=depth + 1)
        return
    raise RelayProtocolError("unsupported_argument_type")


@dataclass(frozen=True)
class RelayRequest:
    request_id: str
    device_id: str
    issued_at: int
    expires_at: int
    client_id: str
    scope: str
    tool: str
    nonce: str
    arguments: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol": PROTOCOL_VERSION,
            "request_id": self.request_id,
            "device_id": self.device_id,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "client_id": self.client_id,
            "scope": self.scope,
            "tool": self.tool,
            "nonce": self.nonce,
            "arguments": self.arguments,
        }

    def encode(self, *, max_bytes: int = MAX_FRAME_BYTES) -> bytes:
        _validate_json_value(self.arguments)
        payload = json.dumps(
            self.to_dict(), sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        ).encode("utf-8")
        if len(payload) > max_bytes:
            raise RelayProtocolError("frame_too_large")
        return payload


def create_request(*, device_id: str, client_id: str, scope: str, tool: str,
                   arguments: dict[str, Any] | None = None,
                   ttl_seconds: int = 60,
                   clock: Callable[[], float] = time.time) -> RelayRequest:
    if not isinstance(tool, str) or not isinstance(scope, str):
        raise RelayProtocolError("tool_scope_mismatch")
    if tool not in _ALLOWED_TOOLS or _ALLOWED_TOOLS[tool] != scope:
        raise RelayProtocolError("tool_scope_mismatch")
    if (not isinstance(device_id, str) or not device_id or len(device_id) > 128
            or not isinstance(client_id, str) or not client_id or len(client_id) > 128):
        raise RelayProtocolError("invalid_identity")
    if type(ttl_seconds) is not int or ttl_seconds < 1 or ttl_seconds > MAX_TTL_SECONDS:
        raise RelayProtocolError("invalid_request_lifetime")
    args = {} if arguments is None else arguments
    if not isinstance(args, dict):
        raise RelayProtocolError("arguments_must_be_object")
    _validate_json_value(args)
    now = int(clock())
    return RelayRequest(
        request_id=secrets.token_urlsafe(18),
        device_id=device_id,
        issued_at=now,
        expires_at=now + ttl_seconds,
        client_id=client_id,
        scope=scope,
        tool=tool,
        nonce=secrets.token_urlsafe(24),
        arguments=args,
    )


def decode_request(payload: bytes, *, expected_device_id: str,
                   clock: Callable[[], float] = time.time,
                   max_bytes: int = MAX_FRAME_BYTES,
                   max_clock_skew_seconds: int = 30) -> RelayRequest:
    if not isinstance(payload, bytes) or len(payload) > max_bytes:
        raise RelayProtocolError("frame_too_large_or_invalid")
    def reject_duplicate_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise RelayProtocolError("duplicate_json_key")
            result[key] = value
        return result

    def reject_constant(_value):
        raise RelayProtocolError("non_finite_number")

    try:
        data = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RelayProtocolError("invalid_json") from exc
    if not isinstance(data, dict):
        raise RelayProtocolError("envelope_must_be_object")
    required = {
        "protocol", "request_id", "device_id", "issued_at", "expires_at",
        "client_id", "scope", "tool", "nonce", "arguments",
    }
    if set(data) != required:
        raise RelayProtocolError("invalid_envelope_fields")
    if data["protocol"] != PROTOCOL_VERSION:
        raise RelayProtocolError("unsupported_protocol")
    for key in ("request_id", "device_id", "client_id", "scope", "tool", "nonce"):
        value = data[key]
        if not isinstance(value, str) or not value or len(value) > 256:
            raise RelayProtocolError("invalid_" + key)
    if data["device_id"] != expected_device_id:
        raise RelayProtocolError("wrong_device")
    if data["tool"] not in _ALLOWED_TOOLS or _ALLOWED_TOOLS[data["tool"]] != data["scope"]:
        raise RelayProtocolError("tool_scope_mismatch")
    if (not isinstance(data["issued_at"], int) or isinstance(data["issued_at"], bool)
            or not isinstance(data["expires_at"], int) or isinstance(data["expires_at"], bool)):
        raise RelayProtocolError("invalid_timestamp")
    now = int(clock())
    if data["issued_at"] > now + max_clock_skew_seconds:
        raise RelayProtocolError("issued_in_future")
    if data["expires_at"] <= now or data["expires_at"] <= data["issued_at"]:
        raise RelayProtocolError("request_expired")
    if data["expires_at"] - data["issued_at"] > MAX_TTL_SECONDS:
        raise RelayProtocolError("request_lifetime_exceeded")
    if not isinstance(data["arguments"], dict):
        raise RelayProtocolError("arguments_must_be_object")
    _validate_json_value(data["arguments"])
    return RelayRequest(
        request_id=data["request_id"], device_id=data["device_id"],
        issued_at=data["issued_at"], expires_at=data["expires_at"],
        client_id=data["client_id"], scope=data["scope"], tool=data["tool"],
        nonce=data["nonce"], arguments=data["arguments"],
    )
