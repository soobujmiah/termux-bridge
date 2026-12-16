"""Durable device-side replay ledger for future authenticated relay requests."""
from __future__ import annotations

import os
import re
import sqlite3
import stat
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


_ID_RE = re.compile(r"^[A-Za-z0-9._:|@+-]{1,128}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SCHEMA_VERSION = 1


class ReplayLedgerError(RuntimeError):
    """Replay ledger could not safely accept or update a request."""


class ReplayLedgerFull(ReplayLedgerError):
    """Ledger reached its hard record cap; fail closed."""


@dataclass(frozen=True)
class ReplayRecord:
    request_id: str
    client_id: str
    device_id: str
    status: str
    issued_at: int
    expires_at: int
    payload_sha256: str
    response_sha256: str | None


def default_replay_ledger_path() -> Path:
    prefix = os.environ.get("PREFIX")
    if prefix:
        return Path(prefix) / "var" / "lib" / "termux-bridge" / "replay.sqlite3"
    return Path.home() / ".local" / "state" / "termux-bridge" / "replay.sqlite3"


def _validate_private_path(path: Path) -> None:
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("replay_ledger_path_must_be_absolute_and_canonical")
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    for component in reversed((parent, *parent.parents)):
        info = component.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise PermissionError("replay_ledger_path_contains_symlink")
    info = parent.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise PermissionError("replay_ledger_directory_must_be_real")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise PermissionError("replay_ledger_directory_owner_mismatch")
    os.chmod(parent, 0o700)
    info = parent.lstat()
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise PermissionError("replay_ledger_directory_must_be_0700")

    if path.is_symlink():
        raise PermissionError("replay_ledger_must_not_be_symlink")
    if path.exists():
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise PermissionError("replay_ledger_must_be_regular_file")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise PermissionError("replay_ledger_owner_mismatch")
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise PermissionError("replay_ledger_permissions_must_be_0600")
    else:
        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags, 0o600)
        os.close(fd)


class DurableReplayLedger:
    """SQLite-backed at-most-once request claim ledger.

    Payloads and secrets are never stored. An accepted claim is durable before
    dispatch. A crash after claim but before completion intentionally blocks
    replay; callers must mark it interrupted and request a fresh operation.
    """

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        max_records: int = 100_000,
        retention_seconds: int = 30 * 24 * 60 * 60,
        max_lifetime_seconds: int = 120,
        max_clock_skew_seconds: int = 60,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if max_records < 1 or retention_seconds < 1:
            raise ValueError("ledger limits must be positive")
        if max_lifetime_seconds < 1 or max_clock_skew_seconds < 0:
            raise ValueError("request time limits are invalid")
        self.path = Path(path) if path is not None else default_replay_ledger_path()
        if not self.path.is_absolute():
            raise ValueError("replay ledger path must be absolute")
        _validate_private_path(self.path)
        self.max_records = max_records
        self.retention_seconds = retention_seconds
        self.max_lifetime_seconds = max_lifetime_seconds
        self.max_clock_skew_seconds = max_clock_skew_seconds
        self._clock = clock
        self._lock = threading.RLock()
        try:
            self._db = sqlite3.connect(
                str(self.path), timeout=5.0, isolation_level=None,
                check_same_thread=False,
            )
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA busy_timeout=5000")
            self._db.execute(
                """CREATE TABLE IF NOT EXISTS replay_records (
                    request_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                        ('accepted','completed','interrupted','rejected')),
                    issued_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    response_sha256 TEXT,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                )"""
            )
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS replay_expiry_idx "
                "ON replay_records(status, expires_at)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS replay_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            row = self._db.execute(
                "SELECT value FROM replay_meta WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                self._db.execute(
                    "INSERT INTO replay_meta(key,value) VALUES('schema_version',?)",
                    (str(_SCHEMA_VERSION),),
                )
            elif row[0] != str(_SCHEMA_VERSION):
                raise ReplayLedgerError("replay_ledger_schema_unsupported")
            os.chmod(self.path, 0o600)
        except (OSError, sqlite3.Error) as exc:
            raise ReplayLedgerError("replay_ledger_open_failed") from exc

    def _validate_request(
        self, request_id: str, client_id: str, device_id: str,
        issued_at: int, expires_at: int, payload_sha256: str,
    ) -> None:
        if not isinstance(request_id, str) or not _ID_RE.fullmatch(request_id):
            raise ValueError("request_id_invalid")
        if not isinstance(client_id, str) or not _ID_RE.fullmatch(client_id):
            raise ValueError("client_id_invalid")
        if not isinstance(device_id, str) or not _ID_RE.fullmatch(device_id):
            raise ValueError("device_id_invalid")
        if type(issued_at) is not int or type(expires_at) is not int:
            raise ValueError("request_timestamps_invalid")
        if expires_at <= issued_at or expires_at - issued_at > self.max_lifetime_seconds:
            raise ValueError("request_lifetime_invalid")
        now = int(self._clock())
        if issued_at > now + self.max_clock_skew_seconds:
            raise ValueError("request_issued_in_future")
        if expires_at < now - self.max_clock_skew_seconds:
            raise ValueError("request_expired")
        if not isinstance(payload_sha256, str) or not _SHA256_RE.fullmatch(payload_sha256):
            raise ValueError("payload_digest_invalid")

    def _prune_locked(self, now: int) -> int:
        cutoff = now - self.retention_seconds
        cursor = self._db.execute(
            """DELETE FROM replay_records
               WHERE status IN ('completed','interrupted','rejected')
                 AND expires_at < ?""",
            (cutoff,),
        )
        return max(cursor.rowcount, 0)

    def claim(
        self,
        request_id: str,
        client_id: str,
        device_id: str,
        issued_at: int,
        expires_at: int,
        payload_sha256: str,
    ) -> bool:
        self._validate_request(
            request_id, client_id, device_id, issued_at, expires_at, payload_sha256
        )
        now = int(self._clock())
        with self._lock:
            try:
                self._db.execute("BEGIN IMMEDIATE")
                self._prune_locked(now)
                count = self._db.execute(
                    "SELECT COUNT(*) FROM replay_records"
                ).fetchone()[0]
                if count >= self.max_records:
                    self._db.execute("ROLLBACK")
                    raise ReplayLedgerFull("replay_ledger_capacity_exceeded")
                try:
                    self._db.execute(
                        """INSERT INTO replay_records(
                            request_id,client_id,device_id,status,issued_at,
                            expires_at,payload_sha256,response_sha256,created_at,updated_at
                        ) VALUES(?,?,?,'accepted',?,?,?,NULL,?,?)""",
                        (
                            request_id, client_id, device_id, issued_at,
                            expires_at, payload_sha256, now, now,
                        ),
                    )
                except sqlite3.IntegrityError:
                    self._db.execute("ROLLBACK")
                    return False
                self._db.execute("COMMIT")
                return True
            except ReplayLedgerFull:
                raise
            except sqlite3.Error as exc:
                try:
                    self._db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise ReplayLedgerError("replay_ledger_claim_failed") from exc

    def complete(self, request_id: str, response_sha256: str) -> bool:
        if not isinstance(response_sha256, str) or not _SHA256_RE.fullmatch(response_sha256):
            raise ValueError("response_digest_invalid")
        return self._transition(request_id, "completed", response_sha256)

    def mark_interrupted(self, request_id: str) -> bool:
        return self._transition(request_id, "interrupted", None)

    def reject(self, request_id: str) -> bool:
        return self._transition(request_id, "rejected", None)

    def _transition(self, request_id: str, status: str,
                    response_sha256: str | None) -> bool:
        if not isinstance(request_id, str) or not _ID_RE.fullmatch(request_id):
            raise ValueError("request_id_invalid")
        with self._lock:
            try:
                cursor = self._db.execute(
                    """UPDATE replay_records
                       SET status=?, response_sha256=?, updated_at=?
                       WHERE request_id=? AND status='accepted'""",
                    (status, response_sha256, int(self._clock()), request_id),
                )
                return cursor.rowcount == 1
            except sqlite3.Error as exc:
                raise ReplayLedgerError("replay_ledger_update_failed") from exc

    def get(self, request_id: str) -> ReplayRecord | None:
        if not isinstance(request_id, str) or not _ID_RE.fullmatch(request_id):
            raise ValueError("request_id_invalid")
        with self._lock:
            row = self._db.execute(
                """SELECT request_id,client_id,device_id,status,issued_at,
                          expires_at,payload_sha256,response_sha256
                   FROM replay_records WHERE request_id=?""",
                (request_id,),
            ).fetchone()
        if row is None:
            return None
        return ReplayRecord(*row)

    def count(self) -> int:
        with self._lock:
            return int(self._db.execute(
                "SELECT COUNT(*) FROM replay_records"
            ).fetchone()[0])

    def prune(self) -> int:
        with self._lock:
            try:
                self._db.execute("BEGIN IMMEDIATE")
                removed = self._prune_locked(int(self._clock()))
                self._db.execute("COMMIT")
                return removed
            except sqlite3.Error as exc:
                try:
                    self._db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise ReplayLedgerError("replay_ledger_prune_failed") from exc

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self) -> "DurableReplayLedger":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
