"""Non-executing operation previews for APT and external installer scripts."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from typing import Callable, Sequence
from urllib.parse import urlsplit

_PACKAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+_.:-]{0,127}$")
_OPERATIONS = {"install": "install", "remove": "remove", "purge": "purge"}


@dataclass(frozen=True)
class AptOperationPreview:
    operation: str
    packages: tuple[str, ...]
    command: tuple[str, ...]
    status: str
    approval_eligible: bool
    simulation_output: str
    blockers: tuple[str, ...]
    plan_digest: str

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["packages"] = list(self.packages)
        result["command"] = list(self.command)
        result["blockers"] = list(self.blockers)
        return result


def preview_apt_operation(operation: str, packages: Sequence[str], *,
                          run: Callable[..., object]) -> AptOperationPreview:
    """Run apt-get simulation only. It never invokes pkg or a mutating command."""
    if operation not in _OPERATIONS:
        raise ValueError("unsupported_apt_operation")
    if not isinstance(packages, (list, tuple)) or not packages:
        raise ValueError("at_least_one_package_required")
    names = []
    for name in packages:
        if not isinstance(name, str) or not _PACKAGE.fullmatch(name):
            raise ValueError("invalid_package_identifier")
        if name not in names:
            names.append(name)
    argv = ["apt-get", "-s", "--no-install-recommends", operation, *names]
    result = run(argv, timeout=20.0)
    output = getattr(result, "stdout", "") or ""
    blockers = []
    if getattr(result, "returncode", 1) != 0:
        blockers.append("apt_operation_simulation_failed")
    if operation in {"remove", "purge"} and re.search(r"(?m)^Remv\s+", output) is None:
        blockers.append("removal_set_not_observed")
    if operation == "purge":
        blockers.append("purge_removes_package_configuration")
    blockers.append("cryptographic_repository_provenance_not_attested")
    body = {"operation": operation, "packages": names, "command": argv,
            "status": "preview_only_blocked", "approval_eligible": False,
            "simulation_output": output, "blockers": sorted(set(blockers))}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return AptOperationPreview(operation, tuple(names), tuple(argv), body["status"],
                               False, output, tuple(body["blockers"]), digest)


def plan_external_installer(url: str, *, expected_sha256: str | None = None,
                            expected_signer: str | None = None) -> dict[str, object]:
    """Describe a remote script as untrusted input; never fetch or execute it."""
    parsed = urlsplit(url) if isinstance(url, str) else None
    if parsed is None or parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("installer_url_must_be_https_without_userinfo")
    if parsed.fragment:
        raise ValueError("installer_url_fragment_not_allowed")
    if expected_sha256 is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("expected_sha256_must_be_64_hex_characters")
    if expected_signer is not None and not re.fullmatch(r"[0-9A-Fa-f]{40,64}", expected_signer):
        raise ValueError("expected_signer_must_be_a_fingerprint")
    body = {
        "method": "download_inspect_verify_review",
        "url": url,
        "transport": "https",
        "expected_sha256": expected_sha256.lower() if expected_sha256 else None,
        "expected_signer": expected_signer.upper() if expected_signer else None,
        "trust_status": "pinned_checksum" if expected_sha256 else "unverified",
        "execution": "disabled",
        "approval_eligible": False,
        "blockers": ["remote_script_content_not_fetched_or_inspected",
                     "installer_execution_not_implemented",
                     "owner_approval_ui_not_implemented"],
        "forbidden_shortcuts": ["curl_pipe_shell", "wget_pipe_shell"],
    }
    body["plan_digest"] = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return body
