"""Bounded persistent PTY sessions for Native Termux.

Sessions are process-local and disappear when the Bridge process exits. They are
available only behind the device-local Native Full Access grant.
"""
from __future__ import annotations

import errno
import fcntl
import os
import pty
import select
import secrets
import shutil
import signal
import subprocess
import threading
import time
import termios
from dataclasses import dataclass, field
from pathlib import Path

from .native_terminal import _child_environment


@dataclass
class _Session:
    session_id: str
    process: subprocess.Popen[bytes]
    master_fd: int
    cwd: str
    shell: str
    created_at: float
    last_activity: float
    read_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    write_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


@dataclass(frozen=True)
class SessionResult:
    session_id: str
    status: str
    cwd: str
    shell: str
    pid: int | None
    exit_code: int | None = None


@dataclass(frozen=True)
class SessionOutput:
    session_id: str
    output: str
    output_truncated: bool
    status: str
    exit_code: int | None



def _attach_controlling_terminal() -> None:
    """Attach the already-mapped PTY slave as the child's controlling terminal."""
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)


class NativeSessionManager:
    """Own interactive shells and bound their count, input, output and lifetime."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        shell_path: str | None = None,
        default_cwd: str | None = None,
        max_sessions: int = 4,
        max_input_bytes: int = 32_768,
        max_read_bytes: int = 65_536,
        max_wait_seconds: float = 15.0,
        max_write_wait_seconds: float = 2.0,
        idle_timeout_seconds: float = 3600.0,
    ) -> None:
        if max_sessions < 1 or max_input_bytes < 1 or max_read_bytes < 1:
            raise ValueError("session limits must be positive")
        if max_wait_seconds <= 0 or max_write_wait_seconds <= 0 or idle_timeout_seconds <= 0:
            raise ValueError("session time limits must be positive")
        requested = shell_path or os.environ.get("SHELL") or shutil.which("bash") or shutil.which("sh")
        resolved = shutil.which(requested) if not Path(requested).is_absolute() else requested
        if not resolved:
            raise ValueError("no usable shell executable was found")
        self.shell_path = str(Path(resolved))
        self.enabled = enabled is True
        self.default_cwd = str(Path(default_cwd or os.environ.get("HOME") or Path.home()).resolve())
        self.max_sessions = max_sessions
        self.max_input_bytes = max_input_bytes
        self.max_read_bytes = max_read_bytes
        self.max_wait_seconds = max_wait_seconds
        self.max_write_wait_seconds = max_write_wait_seconds
        self.idle_timeout_seconds = idle_timeout_seconds
        self._sessions: dict[str, _Session] = {}
        self._lock = threading.RLock()
        self._close_all_lock = threading.Lock()
        self._closing_all = False

    def _require_enabled(self) -> None:
        if not self.enabled:
            raise PermissionError("native_full_terminal_disabled")

    @staticmethod
    def _canonical_cwd(cwd: str) -> str:
        path = Path(cwd)
        if not path.is_absolute() or ".." in path.parts:
            raise ValueError("cwd must be an absolute canonical path")
        try:
            path = path.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("cwd does not exist or cannot be resolved") from exc
        if not path.is_dir():
            raise ValueError("cwd must be a directory")
        return str(path)

    def _remove_dead_locked(self) -> list[_Session]:
        """Detach idle sessions while holding the manager lock; dispose them later."""
        now = time.monotonic()
        expired: list[_Session] = []
        for sid, session in list(self._sessions.items()):
            if now - session.last_activity > self.idle_timeout_seconds:
                if self._sessions.get(sid) is session:
                    self._sessions.pop(sid, None)
                    expired.append(session)
        return expired

    def _expire_idle_sessions(self) -> None:
        with self._lock:
            expired = self._remove_dead_locked()
        for session in expired:
            self._dispose_session(session, terminate=True)

    @staticmethod
    def _dispose_session_io_locked(session: _Session, *, terminate: bool) -> None:
        """Dispose a detached session while its read and write locks are held."""
        if terminate and session.process.poll() is None:
            try:
                os.killpg(session.process.pid, signal.SIGTERM)
                session.process.wait(timeout=0.5)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(session.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    session.process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    pass
        try:
            os.close(session.master_fd)
        except OSError:
            pass

    def _dispose_session(self, session: _Session, *, terminate: bool) -> None:
        # Reads and writes use separate locks, so a waiting read never blocks
        # input. Detach from the manager before waiting for these locks.
        with session.read_lock:
            with session.write_lock:
                self._dispose_session_io_locked(session, terminate=terminate)

    def start(self, *, cwd: str | None = None) -> SessionResult:
        self._require_enabled()
        working_dir = self._canonical_cwd(cwd or self.default_cwd)
        self._expire_idle_sessions()
        with self._lock:
            if self._closing_all:
                raise RuntimeError("session_manager_closing")
            if len(self._sessions) >= self.max_sessions:
                raise RuntimeError("session_capacity_exceeded")
            master_fd, slave_fd = pty.openpty()
            try:
                shell_name = Path(self.shell_path).name
                args = [self.shell_path, "-i"] if shell_name in {"bash", "zsh"} else [self.shell_path, "-i"]
                process = subprocess.Popen(
                    args,
                    shell=False,
                    cwd=working_dir,
                    stdin=slave_fd,
                    stdout=slave_fd,
                    stderr=slave_fd,
                    close_fds=True,
                    env=_child_environment(self.shell_path),
                    start_new_session=True,
                    preexec_fn=_attach_controlling_terminal,
                )
            except Exception:
                os.close(master_fd)
                os.close(slave_fd)
                raise
            finally:
                try:
                    os.close(slave_fd)
                except OSError:
                    pass
            os.set_blocking(master_fd, False)
            sid = secrets.token_urlsafe(18)
            now = time.monotonic()
            self._sessions[sid] = _Session(
                sid, process, master_fd, working_dir, self.shell_path, now, now
            )
            return SessionResult(sid, "running", working_dir, self.shell_path, process.pid)

    def write(self, session_id: str, data: str) -> SessionResult:
        self._require_enabled()
        if not isinstance(data, str) or not data or "\x00" in data:
            raise ValueError("session input must be non-empty text without NUL bytes")
        payload = data.encode("utf-8")
        if len(payload) > self.max_input_bytes:
            raise ValueError("session input exceeds configured byte limit")
        self._expire_idle_sessions()
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise KeyError("session_not_found")

        missing = False
        result: SessionResult | None = None
        with session.write_lock:
            with self._lock:
                if self._sessions.get(session_id) is not session:
                    raise KeyError("session_not_found")
                session.last_activity = time.monotonic()
            if session.process.poll() is not None:
                with self._lock:
                    if self._sessions.get(session_id) is session:
                        self._sessions.pop(session_id, None)
                missing = True
            else:
                try:
                    view = memoryview(payload)
                    write_deadline = time.monotonic() + self.max_write_wait_seconds
                    while view:
                        try:
                            written = os.write(session.master_fd, view)
                            if written <= 0:
                                raise OSError(errno.EIO, "PTY write made no progress")
                            view = view[written:]
                        except InterruptedError:
                            continue
                        except BlockingIOError:
                            remaining = write_deadline - time.monotonic()
                            if remaining <= 0:
                                raise TimeoutError("session_write_backpressure_timeout")
                            try:
                                _, writable, _ = select.select(
                                    [], [session.master_fd], [], remaining
                                )
                            except InterruptedError:
                                continue
                            if not writable:
                                raise TimeoutError("session_write_backpressure_timeout")
                except OSError as exc:
                    if exc.errno in {errno.EIO, errno.EBADF}:
                        with self._lock:
                            if self._sessions.get(session_id) is session:
                                self._sessions.pop(session_id, None)
                        missing = True
                    else:
                        raise
                if not missing:
                    session.last_activity = time.monotonic()
                    result = SessionResult(
                        session_id, "running", session.cwd, session.shell,
                        session.process.pid, session.process.poll()
                    )
        if missing:
            self._dispose_session(session, terminate=False)
            raise KeyError("session_not_found")
        assert result is not None
        return result

    def read(self, session_id: str, *, wait_seconds: float = 0.0,
             max_bytes: int | None = None) -> SessionOutput:
        self._require_enabled()
        if not isinstance(wait_seconds, (int, float)) or isinstance(wait_seconds, bool):
            raise ValueError("wait_seconds must be numeric")
        if wait_seconds < 0 or wait_seconds > self.max_wait_seconds:
            raise ValueError("wait_seconds exceeds configured limit")
        limit = self.max_read_bytes if max_bytes is None else max_bytes
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1 or limit > self.max_read_bytes:
            raise ValueError("max_bytes exceeds configured limit")
        deadline = time.monotonic() + float(wait_seconds)
        chunks: list[bytes] = []
        total = 0
        truncated = False
        self._expire_idle_sessions()
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise KeyError("session_not_found")

        exited = False
        exit_code: int | None = None
        with session.read_lock:
            with self._lock:
                if self._sessions.get(session_id) is not session:
                    raise KeyError("session_not_found")
                session.last_activity = time.monotonic()
            while total < limit:
                remaining = max(0.0, deadline - time.monotonic())
                readable, _, _ = select.select([session.master_fd], [], [], remaining)
                if not readable:
                    break
                try:
                    chunk = os.read(session.master_fd, min(8192, limit - total))
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        break
                    raise
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                session.last_activity = time.monotonic()
                if time.monotonic() >= deadline:
                    break
            session.last_activity = time.monotonic()
            # If more bytes are immediately available, report truncation without
            # draining them; the next read call can retrieve the remaining output.
            if total >= limit:
                ready, _, _ = select.select([session.master_fd], [], [], 0)
                truncated = bool(ready)
            exit_code = session.process.poll()
            status = "running" if exit_code is None else "exited"
            exited = status == "exited"
            if exited:
                with self._lock:
                    if self._sessions.get(session_id) is session:
                        self._sessions.pop(session_id, None)
        if exited:
            self._dispose_session(session, terminate=False)
        return SessionOutput(
            session_id,
            b"".join(chunks).decode("utf-8", errors="replace"),
            truncated,
            status,
            exit_code,
        )

    def close(self, session_id: str) -> SessionResult:
        self._require_enabled()
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session is None:
            raise KeyError("session_not_found")
        result = SessionResult(
            session_id, "closed", session.cwd, session.shell,
            session.process.pid, session.process.poll()
        )
        self._dispose_session(session, terminate=True)
        return result

    def list_sessions(self) -> list[SessionResult]:
        self._require_enabled()
        self._expire_idle_sessions()
        with self._lock:
            return [
                SessionResult(
                    s.session_id, "running" if s.process.poll() is None else "exited",
                    s.cwd, s.shell, s.process.pid, s.process.poll()
                )
                for s in self._sessions.values()
            ]

    def close_all(self) -> None:
        with self._close_all_lock:
            with self._lock:
                self._closing_all = True
                sessions = list(self._sessions.values())
                self._sessions.clear()
            try:
                for session in sessions:
                    self._dispose_session(session, terminate=True)
            finally:
                with self._lock:
                    self._closing_all = False
