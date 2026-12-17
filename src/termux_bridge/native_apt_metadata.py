"""Read-only Native Termux APT metadata resolver.

Uses only apt-config dump, apt-cache policy, and apt-get simulation. It never
refreshes indexes, downloads archives, invokes pkg install, or changes packages.
Because the APT cache does not expose portable cryptographic provenance to this
process, results remain approval-ineligible until signed index evidence is bound
to every package in the complete dependency solution.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence


_PACKAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+_.:-]{0,127}$")
_POLICY_CANDIDATE = re.compile(r"^\\s*Candidate:\\s*(\\S+)", re.MULTILINE)
_POLICY_ORIGIN = re.compile(r"^\\s*\\d+\\s+(https?://\\S+)", re.MULTILINE)
_INST = re.compile(r"^Inst\\s+(\\S+)\\s+\\((\\S+)(?:\\s+([^)]*))?\\)", re.MULTILINE)
_SIZE = r"([0-9][0-9,]*(?:\\.[0-9]+)?)\\s*(B|kB|MB|GB|KiB|MiB|GiB)"
_NEED_GET = re.compile(r"Need to get\\s+" + _SIZE + r"\\s+of archives?\\.", re.IGNORECASE)
_AFTER = re.compile(r"After this operation,\\s+" + _SIZE + r"\\s+of additional disk space will be used\\.", re.IGNORECASE)


def _bytes(match: re.Match[str] | None) -> int | None:
    if match is None:
        return None
    amount = float(match.group(1).replace(",", ""))
    unit = match.group(2).lower()
    multiplier = {"b": 1, "kb": 1000, "mb": 1000**2, "gb": 1000**3, "kib": 1024, "mib": 1024**2, "gib": 1024**3}[unit]
    return int(amount * multiplier)


_CONFIG_TRUE = re.compile(r'^\\s*(?:Acquire::AllowInsecureRepositories|Acquire::AllowDowngradeToInsecureRepositories|APT::Get::AllowUnauthenticated)\\s+"?(?:true|1)"?\\s*;', re.IGNORECASE)


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str = ""


@dataclass(frozen=True)
class ResolvedPackage:
    name: str
    version: str
    origin: str


@dataclass(frozen=True)
class NativeMetadataResult:
    metadata_status: str
    source_status: str
    version_status: str
    dependency_status: str
    packages: tuple[str, ...]
    resolved_packages: tuple[ResolvedPackage, ...]
    source_origins: tuple[str, ...]
    download_bytes: int | None
    additional_disk_bytes: int | None
    available_disk_bytes: int | None
    metadata_age_seconds: int | None
    approval_eligible: bool
    blockers: tuple[str, ...]
    plan_digest: str

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["packages"] = list(self.packages)
        result["resolved_packages"] = [asdict(item) for item in self.resolved_packages]
        result["source_origins"] = list(self.source_origins)
        result["blockers"] = list(self.blockers)
        return result


def _native_command_environment() -> dict[str, str]:
    """Build a minimal Termux command environment; do not inherit loader/APT overrides."""
    prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    if not os.path.isabs(prefix) or ":" in prefix or "\\x00" in prefix:
        raise RuntimeError("unsafe_native_termux_prefix")
    return {
        "PATH": f"{prefix}/bin:/system/bin:/system/xbin",
        "PREFIX": prefix,
        "TERMUX_VERSION": os.environ.get("TERMUX_VERSION", ""),
        "LANG": "C",
        "LC_ALL": "C",
    }


def _run(argv: Sequence[str], *, timeout: float = 12.0) -> CommandResult:
    if not argv or not isinstance(argv[0], str) or "/" in argv[0]:
        raise ValueError("apt_metadata_command_must_be_a_bare_executable")
    try:
        result = subprocess.run(
            list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False, env=_native_command_environment(), cwd="/",
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("apt_metadata_command_unavailable_or_timed_out") from exc
    return CommandResult(result.returncode, result.stdout, result.stderr)


def _parse_policy(text: str, requested: Sequence[str]) -> tuple[list[ResolvedPackage], list[str], list[str]]:
    resolved: list[ResolvedPackage] = []
    origins: set[str] = set()
    missing: list[str] = []
    blocks = re.split(r"(?m)^(?=[A-Za-z0-9][A-Za-z0-9+_.:-]*:\\s*$)", text)
    by_name: dict[str, str] = {}
    for block in blocks:
        first = re.match(r"(?m)^([A-Za-z0-9][A-Za-z0-9+_.:-]*):\\s*$", block)
        if first:
            by_name[first.group(1)] = block
    for name in requested:
        block = by_name.get(name, "")
        candidate_match = _POLICY_CANDIDATE.search(block)
        if not candidate_match or candidate_match.group(1) == "(none)":
            missing.append(name)
            continue
        version = candidate_match.group(1)
        version_pos = block.find(version)
        tail = block[version_pos:] if version_pos >= 0 else ""
        origin_match = _POLICY_ORIGIN.search(tail)
        if not origin_match:
            missing.append(name)
            continue
        origin = origin_match.group(1)
        origins.add(origin)
        resolved.append(ResolvedPackage(name, version, origin))
    return resolved, sorted(origins), missing


def _metadata_age(lists_dir: Path, now: float) -> int | None:
    if not lists_dir.is_dir() or lists_dir.is_symlink():
        return None
    files = []
    try:
        for path in lists_dir.iterdir():
            if path.is_file() and not path.is_symlink() and (
                path.name.endswith("_InRelease") or path.name.endswith("_Release")
            ):
                files.append(path.stat().st_mtime)
    except OSError:
        return None
    if not files:
        return None
    newest = max(files)
    if newest > now + 300:
        return None
    return max(0, int(now - newest))


def resolve_native_apt_metadata(
    packages: Sequence[str],
    *,
    prefix: str,
    run: Callable[..., CommandResult] = _run,
    lists_dir: str | os.PathLike[str] = "/var/lib/apt/lists",
    clock: Callable[[], float] = time.time,
    disk_usage: Callable[[str], object] = shutil.disk_usage,
) -> NativeMetadataResult:
    """Resolve candidates and simulated dependency/storage data without mutation."""
    if not isinstance(packages, (list, tuple)) or not packages:
        raise ValueError("at_least_one_package_required")
    names: list[str] = []
    for name in packages:
        if not isinstance(name, str) or not _PACKAGE.fullmatch(name):
            raise ValueError("invalid_package_identifier")
        if name not in names:
            names.append(name)
    if not isinstance(prefix, str) or not os.path.isabs(prefix):
        raise ValueError("native_prefix_must_be_absolute")

    blockers: list[str] = []
    effective_lists_dir = Path(lists_dir)
    if str(lists_dir) == "/var/lib/apt/lists":
        effective_lists_dir = Path(prefix) / "var" / "lib" / "apt" / "lists"
    age = _metadata_age(effective_lists_dir, clock())
    if age is None:
        blockers.append("signed_release_metadata_not_observed")
    elif age > 7 * 24 * 3600:
        blockers.append("apt_metadata_stale")

    config = run(["apt-config", "dump"])
    if config.returncode != 0:
        blockers.append("apt_secure_configuration_unavailable")
        config_text = ""
    else:
        config_text = config.stdout
        if _CONFIG_TRUE.search(config_text):
            blockers.append("apt_insecure_repository_option_enabled")
        if "Acquire::AllowInsecureRepositories" not in config_text:
            blockers.append("apt_secure_policy_not_explicit")

    policy = run(["apt-cache", "policy", *names])
    if policy.returncode != 0:
        blockers.append("apt_cache_policy_failed")
        resolved, origins, missing = [], [], list(names)
    else:
        resolved, origins, missing = _parse_policy(policy.stdout, names)
        if missing:
            blockers.append("candidate_or_repository_origin_unresolved")

    simulation = run([
        "apt-get", "-s", "--no-install-recommends",
        "-o", "APT::Get::Assume-Yes=false",
        "install", *names,
    ])
    if simulation.returncode != 0:
        blockers.append("apt_dependency_simulation_failed")
        installed: list[ResolvedPackage] = []
        download_bytes = additional_bytes = None
    else:
        installed = [
            ResolvedPackage(match.group(1), match.group(2), (match.group(3) or "").strip())
            for match in _INST.finditer(simulation.stdout)
        ]
        get_match = _NEED_GET.search(simulation.stdout)
        after_match = _AFTER.search(simulation.stdout)
        download_bytes = _bytes(get_match)
        additional_bytes = _bytes(after_match)
        if not installed:
            blockers.append("dependency_solution_not_observed")
        if download_bytes is None or additional_bytes is None:
            blockers.append("storage_or_download_estimate_unavailable")

    try:
        free_bytes = int(disk_usage(prefix).free)
    except (OSError, AttributeError, TypeError, ValueError):
        free_bytes = None
        blockers.append("available_storage_unavailable")
    if free_bytes is not None and additional_bytes is not None and free_bytes < additional_bytes:
        blockers.append("insufficient_available_storage")

    blockers.append("cryptographic_repository_provenance_not_attested")
    body = {
        "schema_version": "1.0.0",
        "environment": "native",
        "manager": "termux-apt",
        "packages": names,
        "metadata_status": "resolved_with_blockers",
        "source_status": "apt_origin_observed_not_cryptographically_attested",
        "version_status": "candidate_versions_observed" if len(resolved) == len(names) else "unresolved",
        "dependency_status": "simulation_observed" if installed else "unresolved",
        "resolved_packages": [asdict(item) for item in resolved],
        "dependency_solution": [asdict(item) for item in installed],
        "source_origins": origins,
        "download_bytes": download_bytes,
        "additional_disk_bytes": additional_bytes,
        "available_disk_bytes": free_bytes,
        "metadata_age_seconds": age,
        "approval_eligible": False,
        "blockers": sorted(set(blockers)),
    }
    digest = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return NativeMetadataResult(
        metadata_status=body["metadata_status"],
        source_status=body["source_status"],
        version_status=body["version_status"],
        dependency_status=body["dependency_status"],
        packages=tuple(names),
        resolved_packages=tuple(resolved),
        source_origins=tuple(origins),
        download_bytes=download_bytes,
        additional_disk_bytes=additional_bytes,
        available_disk_bytes=free_bytes,
        metadata_age_seconds=age,
        approval_eligible=False,
        blockers=tuple(body["blockers"]),
        plan_digest=digest,
    )
