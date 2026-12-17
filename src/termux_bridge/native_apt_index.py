"""Read-only verification of cached APT index bytes against a verified InRelease.

This module performs the signature verification itself. Callers cannot satisfy
the trust gate by passing a Boolean claiming that verification happened.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence
import subprocess
import time

from .native_apt_attestor import verify_inrelease_signature

_CLEAR_SIGNED = re.compile(
    r"\A-----BEGIN PGP SIGNED MESSAGE-----\r?\n"
    r"(?:[^\r\n]*\r?\n)*?\r?\n"
    r"(?P<payload>.*?)"
    r"\r?\n-----BEGIN PGP SIGNATURE-----",
    re.DOTALL,
)
_SHA256_HEADER = re.compile(r"(?m)^SHA256:\s*$")
_HASH_ROW = re.compile(r"(?m)^\s*([0-9A-Fa-f]{64})\s+([0-9]+)\s+([^\r\n]+?)\s*$")


@dataclass(frozen=True)
class IndexHashAttestation:
    status: str
    release_file: str
    release_sha256: str | None
    index_file: str
    release_path: str
    expected_sha256: str | None
    actual_sha256: str | None
    expected_size: int | None
    actual_size: int | None
    signer_fingerprint: str | None
    blockers: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["blockers"] = list(self.blockers)
        return result


def _release_payload(data: str) -> str | None:
    match = _CLEAR_SIGNED.search(data)
    if not match:
        return None
    return re.sub(r"(?m)^- ", "", match.group("payload"))


def verify_release_index_hash(
    release_file: str | os.PathLike[str],
    index_file: str | os.PathLike[str],
    *,
    release_path: str,
    keyrings: Sequence[str | os.PathLike[str]],
    allowed_fingerprints: Sequence[str],
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    clock: Callable[[], float] = time.time,
    max_age_seconds: int = 7 * 24 * 3600,
) -> IndexHashAttestation:
    """Verify signature and compare one exact repository-relative index path."""
    release = Path(release_file)
    index = Path(index_file)
    blockers: list[str] = []
    expected_hash = actual_hash = release_hash = None
    expected_size = actual_size = None
    signer = None

    if not isinstance(release_path, str) or not release_path or release_path.startswith("/") or "\\" in release_path or ".." in Path(release_path).parts:
        blockers.append("release_index_path_invalid")
    if index.is_symlink() or not index.is_file():
        blockers.append("packages_index_missing_or_symlink")

    signature_kwargs = {
        "keyrings": keyrings,
        "allowed_fingerprints": allowed_fingerprints,
        "clock": clock,
        "max_age_seconds": max_age_seconds,
    }
    if run is not None:
        signature_kwargs["run"] = run
    signature = verify_inrelease_signature(release, **signature_kwargs)
    release_hash = signature.release_sha256
    signer = signature.signer_fingerprint
    blockers.extend(signature.blockers)
    if signature.status != "verified" or not release_hash:
        blockers.append("inrelease_signature_not_verified")

    payload = None
    if release_hash:
        try:
            raw_release = release.read_bytes()
            if hashlib.sha256(raw_release).hexdigest() != release_hash:
                blockers.append("inrelease_changed_after_signature_verification")
            else:
                payload = _release_payload(raw_release.decode("utf-8", errors="strict"))
        except (OSError, UnicodeError):
            blockers.append("inrelease_content_unreadable")

    rows: dict[str, tuple[str, int]] = {}
    if payload is not None:
        sections = list(_SHA256_HEADER.finditer(payload))
        if len(sections) != 1:
            blockers.append("release_sha256_section_missing_or_ambiguous")
        else:
            section = payload[sections[0].end():]
            for match in _HASH_ROW.finditer(section):
                path = match.group(3).strip()
                value = (match.group(1).lower(), int(match.group(2)))
                if path in rows:
                    blockers.append("release_sha256_path_ambiguous")
                rows[path] = value
    if release_path not in rows:
        blockers.append("release_sha256_entry_missing")
    else:
        expected_hash, expected_size = rows[release_path]

    if index.is_file() and not index.is_symlink():
        try:
            content = index.read_bytes()
            actual_size = len(content)
            actual_hash = hashlib.sha256(content).hexdigest()
        except OSError:
            blockers.append("packages_index_unreadable")
    if expected_size is not None and actual_size is not None and expected_size != actual_size:
        blockers.append("packages_index_size_mismatch")
    if expected_hash is not None and actual_hash is not None and expected_hash != actual_hash:
        blockers.append("packages_index_sha256_mismatch")

    unique = tuple(sorted(set(blockers)))
    return IndexHashAttestation(
        status="verified" if not unique else "blocked",
        release_file=str(release),
        release_sha256=release_hash,
        index_file=str(index),
        release_path=release_path,
        expected_sha256=expected_hash,
        actual_sha256=actual_hash,
        expected_size=expected_size,
        actual_size=actual_size,
        signer_fingerprint=signer,
        blockers=unique,
    )
