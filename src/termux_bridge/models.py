"""Stable, JSON-serializable discovery models."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class CapabilityStatus(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNSUPPORTED = "unsupported"
    UNVERIFIED = "unverified"
    DEGRADED = "degraded"


@dataclass(frozen=True)
class ProbeResult:
    command: tuple[str, ...]
    status: str
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str | None = None


@dataclass(frozen=True)
class Capability:
    capability_id: str
    environment: str
    status: CapabilityStatus
    evidence: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Environment:
    environment_id: str
    kind: str
    status: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class DiscoveryReport:
    api_version: str
    bridge_version: str
    platform: dict[str, Any]
    environments: list[Environment]
    capabilities: list[Capability]
    probes: list[ProbeResult]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
