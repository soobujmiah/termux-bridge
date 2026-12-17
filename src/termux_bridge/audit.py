"""Structured audit event helpers with conservative secret redaction."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping


_REDACTED = "[REDACTED]"
_SENSITIVE_KEY = re.compile(
    r"(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|authorization|credential)",
    re.IGNORECASE,
)
_ASSIGNMENT = re.compile(
    r"(?i)(\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|secret|client[_-]?secret)\b"
    r"\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_BEARER = re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]+=*")
_URL_CREDENTIALS = re.compile(r"(https?://)[^/@\s:]+:[^/@\s]+@")


def redact_text(value: str) -> str:
    """Redact common inline credentials without changing ordinary text."""
    value = _ASSIGNMENT.sub(lambda match: match.group(1) + _REDACTED, value)
    value = _BEARER.sub(lambda match: match.group(1) + _REDACTED, value)
    return _URL_CREDENTIALS.sub(lambda match: match.group(1) + _REDACTED + "@", value)


def redact_value(value: Any, *, key: str | None = None) -> Any:
    """Recursively redact mappings and sequences before audit serialization."""
    if key is not None and _SENSITIVE_KEY.search(key):
        return _REDACTED
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, Mapping):
        return {str(k): redact_value(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return redact_text(str(value))


@dataclass(frozen=True)
class AuditEvent:
    request_id: str
    client_id: str
    tool: str
    environment: str
    policy_decision: str
    exit_status: str
    duration_ms: int
    approval_ref: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready record with metadata and identifiers redacted."""
        return redact_value(asdict(self))
