"""Read-only verification of cached APT index bytes against a signed Release payload.

The caller must first successfully verify the corresponding InRelease signature
with native_apt_attestor.verify_inrelease_signature. This module never fetches,
extracts, decompresses, or mutates repository metadata.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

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
    index_file: str
    release_path: str
    expected_sha256: str | None
    actual_sha256: str | None
    expected_size: int | None
    actual_size: int | None
    signer_fingerprint: str | None
    release_sha256: str | None
    blockers: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["blockers"] = list(self.blockers)
        return result


def _release_payload(data: str) -> str | None:
    match = _CLEAR_SIGNED.search(data)
    if not match:
        return None
    # OpenPGP cleartext signature dash-escapes lines beginning with "- ".
    return re.sub(r"(?m)^- ", "", match.group("payload"))


def verify_release_index_hash(
    release_file: str | os.PathLike[str],
    index_file: str | os.PathLike[str],
    *,
    release_path: str,
    keyrings: tuple[str | os.PathLike[str], ...] | list[str | os.PathLike[str]],
    allowed_fingerprints: tuple[str, ...] | list[str],
    run=None,
    clock=None,
) -> IndexHashAttestation:
    """Compare one exact repository-relative index path with Release SHA256."""
    release = Path(release_file)
    index = Path(index_file)
    blockers: list[str] = []
    expected_hash = actual_hash = None
    expected_size = actual_size = None

    if release.is_symlink() or not release.is_file():
        blockers.append("inrelease_file_missing_or_symlink")
    if index.is_symlink() or not index.is_file():
        blockers.append("packages_index_missing_or_symlink")
    if not isinstance(release_path, str) or not release_path or release_path.startswith("/") or ".." in Path(release_path).parts:
        blockers.append("release_index_path_invalid")

    signature = None
    if not blockers:
        kwargs = {"keyrings": keyrings, "allowed_fingerprints": allowed_fingerprints}
        if run is not None:
            kwargs["run"] = run
        if clock is not None:
            kwargs["clock"] = clock
        signature = verify_inrelease_signature(release, **kwargs)
        blockers.extend(signature.blockers)
        if signature.status != "verified":
            blockers.append("inrelease_signature_not_verified")

    payload = None
    if signature is not None and signature.status == "verified":
        try:
            # Parse only the exact bytes whose digest was checked by the
            # signature verifier. Re-reading the path as text without this
            # comparison would permit a file swap between signature and
            # Release-hash parsing (TOCTOU).
            release_bytes = release.read_bytes()
            observed_release_sha256 = hashlib.sha256(release_bytes).hexdigest()
            if observed_release_sha256 != signature.release_sha256:
                blockers.append("inrelease_changed_after_signature_verification")
            else:
                payload = _release_payload(release_bytes.decode("utf-8", errors="strict"))
        except (OSError, UnicodeError):
            blockers.append("inrelease_content_unreadable")
        if payload is None and not any(
            item in blockers for item in (
                "inrelease_content_unreadable",
                "inrelease_changed_after_signature_verification",
            )
        ):
            blockers.append("inrelease_cleartext_payload_invalid")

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

    if not any(item in blockers for item in (
        "packages_index_missing_or_symlink", "inrelease_file_missing_or_symlink",
        "inrelease_content_unreadable",
    )):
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
        index_file=str(index),
        release_path=release_path,
        expected_sha256=expected_hash,
        actual_sha256=actual_hash,
        expected_size=expected_size,
        actual_size=actual_size,
        signer_fingerprint=signature.signer_fingerprint if signature else None,
        release_sha256=signature.release_sha256 if signature else None,
        blockers=tuple(sorted(set(blockers))),
    )
