"""Durable, owner-scoped job records for long-running Bridge workflows.

This module stores job metadata and bounded logs. It deliberately does not
spawn processes, install packages, resume tasks, or mutate environments.
Execution and recovery are separate orchestration responsibilities.
"""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
import time
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from .audit import redact_text


class JobState(StrEnum):
    QUEUED = "queued"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    WAITING_FOR_DEPENDENCY = "waiting_for_dependency"
    VERIFYING = "verifying"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    INTERRUPTED = "interrupted"


_TERMINAL = {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED, JobState.TIMED_OUT, JobState.INTERRUPTED}
_TRANSITIONS = {
    JobState.QUEUED: {JobState.AWAITING_APPROVAL, JobState.RUNNING, JobState.CANCELLED, JobState.FAILED},
    JobState.AWAITING_APPROVAL: {JobState.QUEUED, JobState.CANCELLED, JobState.FAILED},
    JobState.RUNNING: {JobState.WAITING_FOR_DEPENDENCY, JobState.VERIFYING, JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED, JobState.TIMED_OUT, JobState.INTERRUPTED},
    JobState.WAITING_FOR_DEPENDENCY: {JobState.QUEUED, JobState.FAILED, JobState.CANCELLED, JobState.TIMED_OUT},
    JobState.VERIFYING: {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED, JobState.TIMED_OUT},
    JobState.SUCCEEDED: set(),
    JobState.FAILED: set(),
    JobState.CANCELLED: set(),
    JobState.TIMED_OUT: set(),
    JobState.INTERRUPTED: set(),
}


class JobError(Exception):
    """Base error for durable job operations."""


class JobNotFound(JobError):
    pass


class InvalidJobTransition(JobError):
    pass


@dataclass(frozen=True)
class JobRecord:
    job_id: str
    owner_id: str
    environment: str
    action: str
    state: str
    created_at: float
    updated_at: float
    approval_ref: str | None
    parent_job_id: str | None
    progress: float | None
    progress_kind: str | None
    exit_code: int | None
    result_json: str | None
    error_code: str | None

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        if result["result_json"] is not None:
            try:
                result["result"] = json.loads(result["result_json"])
            except json.JSONDecodeError:
                result["result"] = None
        result.pop("result_json")
        return result


class JobStore:
    """SQLite-backed job metadata with explicit owner scoping and bounded logs."""

    def __init__(self, database_path: str | os.PathLike[str], *,
                 max_log_bytes_per_job: int = 262_144):
        if max_log_bytes_per_job < 1:
            raise ValueError("max_log_bytes_per_job must be positive")
        self.database_path = Path(database_path).expanduser()
        self.max_log_bytes_per_job = max_log_bytes_per_job
        # Create missing directories privately, but never chmod an existing
        # caller-owned parent directory as a side effect of opening the store.
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path), timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    action TEXT NOT NULL,
                    state TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    approval_ref TEXT,
                    parent_job_id TEXT REFERENCES jobs(job_id),
                    progress REAL,
                    progress_kind TEXT,
                    exit_code INTEGER,
                    result_json TEXT,
                    error_code TEXT
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS jobs_owner_created
                ON jobs(owner_id, created_at DESC)
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS job_logs (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
                    created_at REAL NOT NULL,
                    stream TEXT NOT NULL,
                    content TEXT NOT NULL,
                    byte_length INTEGER NOT NULL
                )
            """)
        try:
            os.chmod(self.database_path, 0o600)
        except OSError:
            pass

    @staticmethod
    def _record(row: sqlite3.Row) -> JobRecord:
        return JobRecord(**dict(row))

    def create(self, *, owner_id: str, environment: str, action: str,
               state: JobState = JobState.QUEUED,
               approval_ref: str | None = None,
               parent_job_id: str | None = None) -> JobRecord:
        for name, value in (("owner_id", owner_id), ("environment", environment), ("action", action)):
            if not isinstance(value, str) or not value.strip() or len(value) > 256:
                raise ValueError(f"{name} must be non-empty text up to 256 characters")
        if not isinstance(state, JobState):
            raise ValueError("state must be a JobState")
        if approval_ref is not None and (not isinstance(approval_ref, str) or not approval_ref.strip()):
            raise ValueError("approval_ref must be non-empty text when provided")
        now = time.time()
        job_id = secrets.token_urlsafe(18)
        with self._connect() as db:
            if parent_job_id is not None:
                parent = db.execute(
                    "SELECT job_id FROM jobs WHERE job_id=? AND owner_id=?",
                    (parent_job_id, owner_id),
                ).fetchone()
                if parent is None:
                    raise JobNotFound("parent_job_not_found")
            db.execute("""
                INSERT INTO jobs (
                    job_id, owner_id, environment, action, state, created_at,
                    updated_at, approval_ref, parent_job_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (job_id, owner_id, environment, action, state.value, now, now,
                  approval_ref, parent_job_id))
            row = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return self._record(row)

    def get(self, job_id: str, *, owner_id: str) -> JobRecord:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM jobs WHERE job_id=? AND owner_id=?",
                (job_id, owner_id),
            ).fetchone()
        if row is None:
            raise JobNotFound("job_not_found")
        return self._record(row)

    def list(self, *, owner_id: str, limit: int = 50) -> list[JobRecord]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM jobs WHERE owner_id=? ORDER BY created_at DESC LIMIT ?",
                (owner_id, limit),
            ).fetchall()
        return [self._record(row) for row in rows]

    def transition(self, job_id: str, *, owner_id: str, state: JobState,
                   approval_ref: str | None = None, progress: float | None = None,
                   progress_kind: str | None = None, exit_code: int | None = None,
                   result: Any = None, error_code: str | None = None) -> JobRecord:
        if not isinstance(state, JobState):
            raise ValueError("state must be a JobState")
        if progress is not None and (isinstance(progress, bool) or not isinstance(progress, (int, float)) or not 0 <= progress <= 100):
            raise ValueError("progress must be between 0 and 100")
        if progress is not None and progress_kind not in {"measured", "estimated"}:
            raise ValueError("progress_kind must be measured or estimated")
        if progress is None and progress_kind is not None:
            raise ValueError("progress_kind requires progress")
        if result is not None:
            try:
                result_json = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
            except (TypeError, ValueError) as exc:
                raise ValueError("result must be JSON-serializable") from exc
            if len(result_json.encode("utf-8")) > 65_536:
                raise ValueError("result exceeds 65536 UTF-8 bytes")
        else:
            result_json = None

        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM jobs WHERE job_id=? AND owner_id=?",
                (job_id, owner_id),
            ).fetchone()
            if row is None:
                raise JobNotFound("job_not_found")
            current = JobState(row["state"])
            if state not in _TRANSITIONS[current]:
                raise InvalidJobTransition(f"{current.value}_to_{state.value}_not_allowed")
            # Approval is immutable once attached to a job; a changed plan needs a new job.
            existing_approval = row["approval_ref"]
            if existing_approval is not None and approval_ref not in (None, existing_approval):
                raise InvalidJobTransition("approval_reference_is_immutable")
            if state == JobState.RUNNING and existing_approval is not None and approval_ref != existing_approval:
                raise InvalidJobTransition("approved_job_requires_matching_approval_reference")
            db.execute("""
                UPDATE jobs SET state=?, updated_at=?, approval_ref=COALESCE(approval_ref, ?),
                    progress=COALESCE(?, progress), progress_kind=COALESCE(?, progress_kind),
                    exit_code=COALESCE(?, exit_code), result_json=COALESCE(?, result_json),
                    error_code=COALESCE(?, error_code)
                WHERE job_id=? AND owner_id=?
            """, (state.value, time.time(), approval_ref, progress, progress_kind,
                  exit_code, result_json, error_code, job_id, owner_id))
            updated = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return self._record(updated)


    def reconcile_interrupted_jobs(self, *, owner_id: str) -> list[str]:
        """Mark jobs left RUNNING by a previous Bridge process as interrupted.

        This does not claim that the child process stopped. The old process
        group may have survived the Bridge process and requires owner review.
        Call only while holding the executor's single-instance lock.
        """
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT job_id FROM jobs WHERE owner_id=? AND state=?",
                (owner_id, JobState.RUNNING.value),
            ).fetchall()
            job_ids = [row["job_id"] for row in rows]
            for job_id in job_ids:
                db.execute(
                    "UPDATE jobs SET state=?, updated_at=?, error_code=? "
                    "WHERE job_id=? AND owner_id=? AND state=?",
                    (JobState.INTERRUPTED.value, now, "bridge_restarted_process_state_unknown",
                     job_id, owner_id, JobState.RUNNING.value),
                )
        # Use the ordinary bounded append path after the state transaction.
        # Recovery diagnostics must obey the same per-job log quota as output.
        message = (
            "Bridge restarted before this job was finalized. Its previous "
            "process may still be running; Bridge did not resume or terminate it."
        )
        for job_id in job_ids:
            self.append_log(job_id, owner_id=owner_id, stream="system", content=message)
        return job_ids

    def append_log(self, job_id: str, *, owner_id: str, stream: str, content: str) -> int:
        if stream not in {"stdout", "stderr", "system"}:
            raise ValueError("stream must be stdout, stderr, or system")
        if not isinstance(content, str):
            raise ValueError("content must be text")
        # Redact common inline credentials before calculating quotas or persisting logs.
        content = redact_text(content)
        encoded = content.encode("utf-8")
        if not encoded:
            return 0
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            exists = db.execute(
                "SELECT 1 FROM jobs WHERE job_id=? AND owner_id=?",
                (job_id, owner_id),
            ).fetchone()
            if exists is None:
                raise JobNotFound("job_not_found")
            current = db.execute(
                "SELECT COALESCE(SUM(byte_length), 0) AS total FROM job_logs WHERE job_id=?",
                (job_id,),
            ).fetchone()["total"]
            remaining = max(0, self.max_log_bytes_per_job - current)
            stored = encoded[:remaining]
            if not stored:
                return 0
            text = stored.decode("utf-8", errors="ignore")
            db.execute(
                "INSERT INTO job_logs(job_id, created_at, stream, content, byte_length) VALUES (?, ?, ?, ?, ?)",
                (job_id, time.time(), stream, text, len(stored)),
            )
            return len(stored)

    def logs(self, job_id: str, *, owner_id: str, limit: int = 100) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        with self._connect() as db:
            exists = db.execute(
                "SELECT 1 FROM jobs WHERE job_id=? AND owner_id=?",
                (job_id, owner_id),
            ).fetchone()
            if exists is None:
                raise JobNotFound("job_not_found")
            rows = db.execute(
                "SELECT created_at, stream, content, byte_length FROM job_logs "
                "WHERE job_id=? ORDER BY sequence DESC LIMIT ?",
                (job_id, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]
