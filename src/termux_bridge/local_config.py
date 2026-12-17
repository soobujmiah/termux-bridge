"""Secure, device-local permission configuration for Termux Bridge."""
from __future__ import annotations

import json
import os
import stat
import uuid
from pathlib import Path
from typing import Any

from .policy import PermissionMode, PolicyContext


_CONFIG_VERSION = 1
_MAX_CONFIG_BYTES = 16_384


def default_config_path() -> Path:
    prefix = os.environ.get("PREFIX")
    if prefix:
        return Path(prefix) / "etc" / "termux-bridge" / "config.json"
    return Path.home() / ".config" / "termux-bridge" / "config.json"


def _check_private_directory(directory: Path) -> None:
    info = directory.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PermissionError("config_directory_must_be_a_real_directory")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise PermissionError("config_directory_owner_mismatch")
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise PermissionError("config_directory_permissions_must_be_0700")


def _prepare_private_directory(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = directory.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PermissionError("config_directory_must_be_a_real_directory")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise PermissionError("config_directory_owner_mismatch")
    os.chmod(directory, 0o700)
    _check_private_directory(directory)


def _read_config(path: Path) -> dict[str, Any] | None:
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise PermissionError("config_file_cannot_be_opened_safely") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise PermissionError("config_file_must_be_regular")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise PermissionError("config_file_owner_mismatch")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise PermissionError("config_file_permissions_must_be_0600")
        if info.st_size > _MAX_CONFIG_BYTES:
            raise ValueError("config_file_too_large")
        chunks = []
        remaining = _MAX_CONFIG_BYTES + 1
        while remaining:
            chunk = os.read(fd, min(4096, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        if len(raw) > _MAX_CONFIG_BYTES:
            raise ValueError("config_file_too_large")
    finally:
        os.close(fd)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("config_file_is_not_valid_json") from exc
    if not isinstance(payload, dict):
        raise ValueError("config_root_must_be_an_object")
    return payload


def load_policy_context(config_path: str | Path | None = None) -> PolicyContext:
    path = Path(config_path) if config_path is not None else default_config_path()
    if path.is_symlink():
        raise PermissionError("config_file_must_not_be_a_symlink")
    if not path.exists():
        return PolicyContext()
    _check_private_directory(path.parent)
    payload = _read_config(path)
    if payload is None:
        return PolicyContext()
    if set(payload) != {
        "schema_version", "permission_mode", "native_full_access_enabled",
        "allowed_environments",
    }:
        raise ValueError("config_fields_do_not_match_schema")
    if payload["schema_version"] != _CONFIG_VERSION:
        raise ValueError("unsupported_config_schema_version")
    try:
        mode = PermissionMode(payload["permission_mode"])
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid_permission_mode") from exc
    enabled = payload["native_full_access_enabled"]
    environments = payload["allowed_environments"]
    if type(enabled) is not bool:
        raise ValueError("native_full_access_enabled_must_be_boolean")
    if not isinstance(environments, list) or not environments or any(
        not isinstance(item, str) or item != "native" for item in environments
    ):
        raise ValueError("only_native_environment_is_currently_supported")
    if enabled and mode != PermissionMode.FULL_ACCESS:
        raise ValueError("native_full_access_requires_full_access_mode")
    if mode == PermissionMode.FULL_ACCESS and not enabled:
        raise ValueError("full_access_mode_requires_local_terminal_grant")
    return PolicyContext(
        mode=mode,
        allowed_environments=tuple(environments),
        native_full_access_enabled=enabled,
    )


def save_native_full_access(
    enabled: bool,
    config_path: str | Path | None = None,
) -> Path:
    if type(enabled) is not bool:
        raise ValueError("enabled must be a boolean")
    path = Path(config_path) if config_path is not None else default_config_path()
    _prepare_private_directory(path.parent)

    if path.exists() or path.is_symlink():
        _read_config(path)  # validates ownership, file type, and restrictive mode

    payload = {
        "schema_version": _CONFIG_VERSION,
        "permission_mode": PermissionMode.FULL_ACCESS.value if enabled else PermissionMode.SAFE.value,
        "native_full_access_enabled": enabled,
        "allowed_environments": ["native"],
    }
    encoded = (json.dumps(payload, sort_keys=True, indent=2) + "\n").encode("utf-8")
    temp_path = path.parent / f".config-{uuid.uuid4().hex}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(temp_path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=True) as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
        os.chmod(path, 0o600)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass
    return path
