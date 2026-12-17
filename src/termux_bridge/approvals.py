"""Device-local, immutable, one-time owner approvals.

This module is deliberately not exposed through MCP. A trusted local UI must
supply the confirmation callback; remote tool arguments cannot mint approvals.
It stores approval evidence only and never executes the approved operation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping


_DIGEST = re.compile(r"^[0-9a-f]{64}$")


class ApprovalError(Exception):
    """Base error for approval operations."""


class ApprovalDenied(ApprovalError):
    pass


class ApprovalInvalid(ApprovalError):
    pass


class ApprovalExpired(ApprovalError):
    pass


class ApprovalAlreadyConsumed(ApprovalError):
    pass


@dataclass(frozen=True)
class ApprovalRecord:
    approval_id: str
    owner_id: str
    device_id: str
    environment: str
    operation: str
    plan_digest: str
    plan_json: str
    created_at: float
    expires_at: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "approval_id": self.approval_id,
            "owner_id": self.owner_id,
            "device_id": self.device_id,
            "environment": self.environment,
            "operation": self.operation,
            "plan_digest": self.plan_digest,
            "plan": json.loads(self.plan_json),
            "created_at": self.created_at,
            "expires_at": self.expires_at,
        }


class ApprovalStore:
    """Private SQLite store for immutable approval records and one-time use."""

    def __init__(self, database_path: str | os.PathLike[str], *,
                 clock: Callable[[], float] = time.time):
        self.database_path = Path(database_path).expanduser()
        self.clock = clock
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.database_path.parent.is_symlink() or self.database_path.is_symlink():
            raise PermissionError("approval_store_symlink_path_rejected")
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(str(self.database_path), timeout=5.0)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=5000")
        return db

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS approvals (
                    approval_id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    plan_digest TEXT NOT NULL,
                    plan_json TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS approval_uses (
                    approval_id TEXT PRIMARY KEY REFERENCES approvals(approval_id),
                    consumed_at REAL NOT NULL,
                    consumer TEXT NOT NULL
                )
            """)
            # Approval evidence is append-only. Consumption is recorded in a
            # separate table so the original owner-confirmed record never mutates.
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS approvals_no_update
                BEFORE UPDATE ON approvals BEGIN
                    SELECT RAISE(ABORT, 'approval_records_are_immutable');
                END
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS approvals_no_delete
                BEFORE DELETE ON approvals BEGIN
                    SELECT RAISE(ABORT, 'approval_records_are_immutable');
                END
            """)
        try:
            os.chmod(self.database_path, 0o600)
        except OSError:
            pass

    def _issue(self, *, owner_id: str, device_id: str, environment: str,
               operation: str, plan: Mapping[str, Any], ttl_seconds: int) -> ApprovalRecord:
        if not all(isinstance(x, str) and x.strip() and len(x) <= 256
                   for x in (owner_id, device_id, environment, operation)):
            raise ValueError("approval identity and scope fields must be non-empty bounded text")
        if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not 1 <= ttl_seconds <= 86400:
            raise ValueError("ttl_seconds must be between 1 and 86400")
        if not isinstance(plan, Mapping) or plan.get("approval_eligible") is not True:
            raise ApprovalInvalid("plan_not_eligible_for_approval")
        digest = plan.get("plan_digest")
        if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
            raise ApprovalInvalid("plan_digest_invalid")
        digest_payload = dict(plan)
        digest_payload.pop("plan_digest", None)
        digest_canonical = json.dumps(
            digest_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        calculated_digest = hashlib.sha256(digest_canonical.encode("utf-8")).hexdigest()
        if not secrets.compare_digest(digest, calculated_digest):
            raise ApprovalInvalid("plan_digest_payload_mismatch")
        canonical = json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        # Bind approval to the exact plan payload as well as its declared digest.
        plan_json = canonical
        now = self.clock()
        approval_id = secrets.token_urlsafe(24)
        with self._connect() as db:
            db.execute(
                """INSERT INTO approvals (
                    approval_id, owner_id, device_id, environment, operation,
                    plan_digest, plan_json, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (approval_id, owner_id, device_id, environment, operation,
                 digest, plan_json, now, now + ttl_seconds),
            )
        return ApprovalRecord(approval_id, owner_id, device_id, environment,
                              operation, digest, plan_json, now, now + ttl_seconds)

    def get(self, approval_id: str, *, owner_id: str) -> ApprovalRecord:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM approvals WHERE approval_id=? AND owner_id=?",
                (approval_id, owner_id),
            ).fetchone()
        if row is None:
            raise ApprovalInvalid("approval_not_found")
        return ApprovalRecord(**dict(row))

    def consume(self, approval_id: str, *, owner_id: str, device_id: str,
                environment: str, operation: str, plan_digest: str,
                consumer: str = "native-installer") -> ApprovalRecord:
        """Atomically consume once, only for the exact owner/device/plan/scope."""
        if not isinstance(plan_digest, str) or not _DIGEST.fullmatch(plan_digest):
            raise ApprovalInvalid("plan_digest_invalid")
        if not isinstance(consumer, str) or not consumer.strip() or len(consumer) > 128:
            raise ValueError("consumer must be non-empty bounded text")
        now = self.clock()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM approvals WHERE approval_id=? AND owner_id=?",
                (approval_id, owner_id),
            ).fetchone()
            if row is None:
                raise ApprovalInvalid("approval_not_found")
            record = ApprovalRecord(**dict(row))
            if record.device_id != device_id or record.environment != environment:
                raise ApprovalInvalid("approval_scope_mismatch")
            if record.operation != operation or record.plan_digest != plan_digest:
                raise ApprovalInvalid("approval_plan_or_operation_mismatch")
            if now >= record.expires_at:
                raise ApprovalExpired("approval_expired")
            try:
                db.execute(
                    "INSERT INTO approval_uses(approval_id, consumed_at, consumer) VALUES (?, ?, ?)",
                    (approval_id, now, consumer),
                )
            except sqlite3.IntegrityError as exc:
                raise ApprovalAlreadyConsumed("approval_already_consumed") from exc
        return record


class OwnerApprovalAuthority:
    """Approval issuer gated by an injected device-local owner confirmation UI."""

    def __init__(self, store: ApprovalStore, *, owner_id: str, device_id: str,
                 confirm_locally: Callable[[Mapping[str, Any]], bool]):
        if not callable(confirm_locally):
            raise ValueError("a trusted local confirmation callback is required")
        self._store = store
        self._owner_id = owner_id
        self._device_id = device_id
        self._confirm_locally = confirm_locally

    def issue(self, *, environment: str, operation: str,
              plan: Mapping[str, Any], ttl_seconds: int = 900) -> ApprovalRecord:
        if not isinstance(plan, Mapping) or plan.get("approval_eligible") is not True:
            raise ApprovalInvalid("plan_not_eligible_for_approval")
        # Display the complete plan, not just a model-authored summary.
        prompt = {
            "owner_id": self._owner_id,
            "device_id": self._device_id,
            "environment": environment,
            "operation": operation,
            "plan": json.loads(json.dumps(plan, sort_keys=True, ensure_ascii=False)),
        }
        if self._confirm_locally(prompt) is not True:
            raise ApprovalDenied("owner_did_not_confirm_locally")
        return self._store._issue(
            owner_id=self._owner_id, device_id=self._device_id,
            environment=environment, operation=operation, plan=plan,
            ttl_seconds=ttl_seconds,
        )
