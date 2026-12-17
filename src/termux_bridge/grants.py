"""Durable owner-controlled client grants for the device relay agent."""
from __future__ import annotations

import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .replay_ledger import _validate_private_path, default_replay_ledger_path

_ID_RE = re.compile(r"^[A-Za-z0-9._:|@+-]{1,128}$")
_ALLOWED_SCOPES = {
    "bridge.inspect",
    "bridge.policy.preview",
    "bridge.dependency.plan",
    "bridge.terminal.execute",
    "bridge.terminal.session.start",
    "bridge.terminal.session.write",
    "bridge.terminal.session.read",
    "bridge.terminal.session.close",
    "bridge.terminal.session.list",
}


class GrantStoreError(RuntimeError):
    """Durable client-grant storage failed closed."""


@dataclass(frozen=True)
class ClientGrant:
    client_id: str
    scopes: tuple[str, ...]
    created_at: int
    revoked_at: int | None


class DurableClientGrantStore:
    """Local owner-issued client grants. There is intentionally no remote grant API."""

    def __init__(self, path: str | Path | None = None,
                 *, clock: Callable[[], float] = time.time):
        self.path = Path(path) if path is not None else default_replay_ledger_path()
        _validate_private_path(self.path)
        self._clock = clock
        self._lock = threading.RLock()
        try:
            self._db = sqlite3.connect(
                str(self.path), timeout=5.0, isolation_level=None,
                check_same_thread=False,
            )
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                """CREATE TABLE IF NOT EXISTS client_grants(
                    client_id TEXT PRIMARY KEY,
                    scopes TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )"""
            )
        except sqlite3.Error as exc:
            raise GrantStoreError("client_grant_store_open_failed") from exc

    @staticmethod
    def validate(client_id: str, scopes: tuple[str, ...] | list[str]) -> tuple[str, ...]:
        if not isinstance(client_id, str) or not _ID_RE.fullmatch(client_id):
            raise ValueError("client_id_invalid")
        if not isinstance(scopes, (tuple, list)) or not scopes:
            raise ValueError("at_least_one_scope_required")
        normalized = tuple(sorted(set(scopes)))
        if any(not isinstance(scope, str) or scope not in _ALLOWED_SCOPES for scope in normalized):
            raise ValueError("unsupported_client_scope")
        return normalized

    def grant(self, client_id: str, scopes: tuple[str, ...] | list[str]) -> ClientGrant:
        normalized = self.validate(client_id, scopes)
        encoded = "\n".join(normalized)
        now = int(self._clock())
        with self._lock:
            try:
                self._db.execute(
                    """INSERT INTO client_grants(client_id,scopes,created_at,revoked_at)
                       VALUES(?,?,?,NULL)
                       ON CONFLICT(client_id) DO UPDATE SET
                         scopes=excluded.scopes, created_at=excluded.created_at,
                         revoked_at=NULL""",
                    (client_id, encoded, now),
                )
            except sqlite3.Error as exc:
                raise GrantStoreError("client_grant_write_failed") from exc
        return ClientGrant(client_id, normalized, now, None)

    def revoke(self, client_id: str) -> bool:
        if not isinstance(client_id, str) or not _ID_RE.fullmatch(client_id):
            raise ValueError("client_id_invalid")
        with self._lock:
            try:
                cursor = self._db.execute(
                    "UPDATE client_grants SET revoked_at=? WHERE client_id=? AND revoked_at IS NULL",
                    (int(self._clock()), client_id),
                )
                return cursor.rowcount == 1
            except sqlite3.Error as exc:
                raise GrantStoreError("client_grant_revoke_failed") from exc

    def allows(self, client_id: str, scope: str) -> bool:
        if not isinstance(client_id, str) or not _ID_RE.fullmatch(client_id):
            return False
        with self._lock:
            row = self._db.execute(
                "SELECT scopes,revoked_at FROM client_grants WHERE client_id=?",
                (client_id,),
            ).fetchone()
        return bool(row and row[1] is None and scope in row[0].split("\n"))

    def list_grants(self) -> list[ClientGrant]:
        with self._lock:
            rows = self._db.execute(
                "SELECT client_id,scopes,created_at,revoked_at FROM client_grants ORDER BY client_id"
            ).fetchall()
        return [
            ClientGrant(row[0], tuple(row[1].split("\n")), row[2], row[3])
            for row in rows
        ]

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
