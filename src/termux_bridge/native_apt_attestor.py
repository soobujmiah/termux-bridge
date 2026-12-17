"""Read-only verifier for cached APT InRelease signatures."""
from __future__ import annotations

import datetime as dt
import hashlib
import os
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence

_FINGERPRINT = re.compile(r"^[0-9A-Fa-f]{40,64}$")
_VALID_SIG = re.compile(r"^\[GNUPG:\] VALIDSIG ([0-9A-Fa-f]{40,64}) ", re.MULTILINE)
_VALID_UNTIL = re.compile(r"(?m)^Valid-Until:\s*(.+?)\s*$")
_DATE = re.compile(r"(?m)^Date:\s*(.+?)\s*$")


@dataclass(frozen=True)
class SignatureAttestation:
    status: str
    release_file: str
    release_sha256: str | None
    signer_fingerprint: str | None
    release_date: str | None
    valid_until: str | None
    verified_at: int
    blockers: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["blockers"] = list(self.blockers)
        return result


def _run_gpgv(argv: Sequence[str], *, timeout: float = 10.0) -> subprocess.CompletedProcess[str]:
    """Run the Termux-owned verifier without trusting a caller-controlled PATH."""
    prefix = Path("/data/data/com.termux/files/usr")
    executable = prefix / "bin" / "gpgv"
    if not argv or argv[0] != "gpgv":
        raise ValueError("gpgv_command_invalid")
    if executable.is_symlink() or not executable.is_file() or not os.access(executable, os.X_OK):
        raise FileNotFoundError("native_termux_gpgv_unavailable")
    return subprocess.run(
        [str(executable), *list(argv[1:])],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, check=False,
        env={
            "PATH": f"{prefix}/bin:/system/bin:/system/xbin",
            "PREFIX": str(prefix),
            "LANG": "C",
            "LC_ALL": "C",
        },
        cwd="/",
    )


def _parse_release_time(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        parsed = dt.datetime.strptime(value, "%a, %d %b %Y %H:%M:%S %Z")
    except ValueError:
        return None
    return parsed.replace(tzinfo=dt.timezone.utc)


def verify_inrelease_signature(
    release_file: str | os.PathLike[str],
    *,
    keyrings: Sequence[str | os.PathLike[str]],
    allowed_fingerprints: Sequence[str],
    run: Callable[..., subprocess.CompletedProcess[str]] = _run_gpgv,
    clock: Callable[[], float] = time.time,
    max_age_seconds: int = 7 * 24 * 3600,
) -> SignatureAttestation:
    """Verify one cached InRelease against pinned local signing fingerprints."""
    release = Path(release_file)
    blockers: list[str] = []
    release_sha256 = None
    if release.is_symlink() or not release.is_file():
        blockers.append("inrelease_file_missing_or_symlink")
    if not isinstance(keyrings, (list, tuple)) or not keyrings:
        blockers.append("trusted_apt_keyring_missing")
    ring_paths: list[str] = []
    for item in keyrings:
        path = Path(item)
        if path.is_symlink() or not path.is_file():
            blockers.append("trusted_apt_keyring_missing_or_symlink")
            continue
        ring_paths.append(str(path))
    pins = {value.upper() for value in allowed_fingerprints
            if isinstance(value, str) and _FINGERPRINT.fullmatch(value)}
    if not pins or len(pins) != len(allowed_fingerprints):
        blockers.append("trusted_signing_fingerprint_not_pinned")
    if max_age_seconds <= 0:
        raise ValueError("max_age_seconds_must_be_positive")

    stdout = ""
    if not blockers:
        try:
            before = hashlib.sha256(release.read_bytes()).hexdigest()
            argv = ["gpgv", "--status-fd", "1"]
            for ring in ring_paths:
                argv.extend(["--keyring", ring])
            argv.append(str(release))
            result = run(argv, timeout=10.0)
            stdout = result.stdout or ""
            if result.returncode != 0:
                blockers.append("inrelease_signature_verification_failed")
            else:
                after = hashlib.sha256(release.read_bytes()).hexdigest()
                if before != after:
                    blockers.append("inrelease_changed_during_verification")
                else:
                    release_sha256 = after
        except (OSError, subprocess.TimeoutExpired):
            blockers.append("gpgv_unavailable_or_timed_out")

    match = _VALID_SIG.search(stdout)
    fingerprint = match.group(1).upper() if match else None
    if not fingerprint:
        blockers.append("valid_signature_fingerprint_missing")
    elif fingerprint not in pins:
        blockers.append("signing_fingerprint_not_allowlisted")

    text = ""
    if release_sha256:
        try:
            text = release.read_text(encoding="utf-8", errors="strict")
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != release_sha256:
                blockers.append("inrelease_changed_after_signature_verification")
                text = ""
        except (OSError, UnicodeError):
            blockers.append("inrelease_content_unreadable")
    date_match = _DATE.search(text)
    until_match = _VALID_UNTIL.search(text)
    release_date = date_match.group(1) if date_match else None
    valid_until = until_match.group(1) if until_match else None
    parsed_date = _parse_release_time(release_date)
    parsed_until = _parse_release_time(valid_until)
    now = dt.datetime.fromtimestamp(clock(), tz=dt.timezone.utc)
    if parsed_date is None:
        blockers.append("release_date_missing_or_invalid")
    elif parsed_date > now + dt.timedelta(minutes=5):
        blockers.append("release_date_in_future")
    elif now - parsed_date > dt.timedelta(seconds=max_age_seconds):
        blockers.append("release_metadata_stale")
    if valid_until:
        if parsed_until is None:
            blockers.append("release_valid_until_invalid")
        elif now >= parsed_until:
            blockers.append("release_metadata_expired")

    unique = tuple(sorted(set(blockers)))
    return SignatureAttestation(
        status="verified" if not unique else "blocked",
        release_file=str(release),
        release_sha256=release_sha256,
        signer_fingerprint=fingerprint,
        release_date=release_date,
        valid_until=valid_until,
        verified_at=int(clock()),
        blockers=unique,
    )
