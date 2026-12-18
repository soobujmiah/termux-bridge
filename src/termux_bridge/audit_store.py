"""Append-only SQLite audit journal with a verifiable SHA-256 hash chain."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Callable

from .audit import AuditEvent, redact_value

_GENESIS = "0" * 64


class AuditIntegrityError(RuntimeError):
    """Raised when the durable audit chain is malformed or has been altered."""


class AuditStore:
    """Private append-only audit journal; every record commits to its predecessor."""

    def __init__(self, database_path: str | os.PathLike[str]):
        self.database_path = Path(database_path).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.database_path.parent.is_symlink() or self.database_path.is_symlink():
            raise PermissionError("audit_store_symlink_path_rejected")
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(str(self.database_path), timeout=5.0)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE
                )
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                BEFORE UPDATE ON audit_events BEGIN
                    SELECT RAISE(ABORT, 'audit_events_are_append_only');
                END
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                BEFORE DELETE ON audit_events BEGIN
                    SELECT RAISE(ABORT, 'audit_events_are_append_only');
                END
            """)
        try:
            os.chmod(self.database_path, 0o600)
        except OSError:
            pass

    @staticmethod
    def _canonical(value: object) -> str:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        )

    def append(self, event: AuditEvent) -> str:
        payload = redact_value(event.to_dict())
        canonical = self._canonical(payload)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            previous_hash = previous["event_hash"] if previous else _GENESIS
            event_hash = hashlib.sha256(
                (previous_hash + "\n" + canonical).encode("utf-8")
            ).hexdigest()
            db.execute(
                "INSERT INTO audit_events(event_json, previous_hash, event_hash) VALUES (?, ?, ?)",
                (canonical, previous_hash, event_hash),
            )
        return event_hash

    def verify(self) -> bool:
        previous_hash = _GENESIS
        with self._connect() as db:
            rows = db.execute(
                "SELECT event_json, previous_hash, event_hash "
                "FROM audit_events ORDER BY sequence ASC"
            ).fetchall()
        for row in rows:
            if row["previous_hash"] != previous_hash:
                raise AuditIntegrityError("audit_chain_previous_hash_mismatch")
            try:
                parsed = json.loads(row["event_json"])
            except (TypeError, ValueError) as exc:
                raise AuditIntegrityError("audit_event_json_invalid") from exc
            canonical = self._canonical(parsed)
            if canonical != row["event_json"]:
                raise AuditIntegrityError("audit_event_canonical_form_invalid")
            expected = hashlib.sha256(
                (previous_hash + "\n" + canonical).encode("utf-8")
            ).hexdigest()
            if expected != row["event_hash"]:
                raise AuditIntegrityError("audit_event_hash_mismatch")
            previous_hash = expected
        return True

    def events(self) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT sequence, event_json, previous_hash, event_hash "
                "FROM audit_events ORDER BY sequence ASC"
            ).fetchall()
        return [
            {
                "sequence": row["sequence"],
                "event": json.loads(row["event_json"]),
                "previous_hash": row["previous_hash"],
                "event_hash": row["event_hash"],
            }
            for row in rows
        ]
