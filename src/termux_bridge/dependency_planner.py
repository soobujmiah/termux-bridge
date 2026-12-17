"""Read-only dependency planning primitives.

This module never invokes a package manager or changes an environment. It only
recognizes the Native Termux pkg executable and produces a deterministic plan
that remains blocked until repository/source metadata can be verified.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from dataclasses import asdict, dataclass
from typing import Callable, Mapping


_PACKAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+_.:-]{0,127}$")


@dataclass(frozen=True)
class PackageManagerEvidence:
    manager: str
    executable: str
    environment: str
    detection: str


@dataclass(frozen=True)
class DependencyPlan:
    schema_version: str
    plan_digest: str
    environment: str
    manager: str
    manager_executable: str
    packages: tuple[str, ...]
    source: str
    source_status: str
    version_status: str
    dependency_status: str
    storage_estimate_bytes: int | None
    side_effects: tuple[str, ...]
    approval_eligible: bool
    status: str

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["packages"] = list(self.packages)
        result["side_effects"] = list(self.side_effects)
        return result


def detect_native_package_manager(
    environ: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> PackageManagerEvidence | None:
    """Recognize only a pkg executable rooted in the Native Termux prefix."""
    env = os.environ if environ is None else environ
    prefix = env.get("PREFIX", "")
    termux_version = env.get("TERMUX_VERSION")
    if not prefix or (not termux_version and "/com.termux/" not in prefix):
        return None
    expected = os.path.realpath(os.path.join(prefix, "bin", "pkg"))
    found = which("pkg")
    if not found or os.path.realpath(found) != expected:
        return None
    return PackageManagerEvidence(
        manager="termux-pkg",
        executable=expected,
        environment="native",
        detection="native_termux_prefix_and_executable_match",
    )


def build_dependency_plan(
    packages: list[str] | tuple[str, ...],
    *,
    environment: str,
    evidence: PackageManagerEvidence | None,
) -> DependencyPlan:
    """Build a stable, non-executable preview; unknown source data blocks approval."""
    if environment != "native":
        raise ValueError("only explicitly selected Native Termux planning is supported")
    if not isinstance(packages, (list, tuple)) or not packages:
        raise ValueError("at least one package is required")
    normalized: list[str] = []
    for package in packages:
        if not isinstance(package, str) or not _PACKAGE_NAME.fullmatch(package):
            raise ValueError("package names must be simple repository package identifiers")
        if package not in normalized:
            normalized.append(package)
    if evidence is None or evidence.environment != "native" or evidence.manager != "termux-pkg":
        raise ValueError("native_termux_package_manager_unavailable")
    if not os.path.isabs(evidence.executable):
        raise ValueError("package manager executable must be an absolute path")

    # Source, candidate versions, transitive dependencies and disk requirements
    # are deliberately unknown until a trusted metadata adapter is implemented.
    body = {
        "schema_version": "1.0.0",
        "environment": "native",
        "manager": evidence.manager,
        "manager_executable": evidence.executable,
        "packages": normalized,
        "source": "configured Termux repositories (not inspected)",
        "source_status": "unverified",
        "version_status": "unresolved",
        "dependency_status": "unresolved",
        "storage_estimate_bytes": None,
        "side_effects": [
            "downloads package archives",
            "installs requested packages and transitive dependencies",
            "may run package maintainer scripts",
            "may consume additional storage beyond the requested packages",
        ],
        "approval_eligible": False,
        "status": "preview_only_blocked",
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return DependencyPlan(
        schema_version=body["schema_version"],
        plan_digest=digest,
        environment="native",
        manager=evidence.manager,
        manager_executable=evidence.executable,
        packages=tuple(normalized),
        source=body["source"],
        source_status=body["source_status"],
        version_status=body["version_status"],
        dependency_status=body["dependency_status"],
        storage_estimate_bytes=None,
        side_effects=tuple(body["side_effects"]),
        approval_eligible=False,
        status="preview_only_blocked",
    )
