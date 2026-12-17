"""Tracked Native Termux jobs with durable metadata and bounded output logs.

Processes are owned by this Bridge process. Metadata survives restarts, but
running processes are never automatically resumed or reattached.
"""
from __future__ import annotations

import os
import fcntl
import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from .jobs import JobNotFound, JobState, JobStore
from .native_terminal import NativeTerminalExecutor, _child_environment


class JobExecutionError(Exception):
    pass


class NativeJobExecutor:
    def __init__(self, store: JobStore, terminal: NativeTerminalExecutor, *,
                 owner_id: str = "device-owner", max_timeout_seconds: float = 3600.0,
                 max_concurrent_jobs: int = 2):
        if max_timeout_seconds <= 0 or max_concurrent_jobs < 1:
            raise ValueError("job limits must be positive")
        if not terminal.enabled:
            raise PermissionError("native_full_terminal_disabled")
        self.store = store
        self.terminal = terminal
        self.owner_id = owner_id
        self._lock_fd: int | None = None
        lock_path = self.store.database_path.with_suffix(
            self.store.database_path.suffix + ".executor.lock"
        )
        self._lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(self._lock_fd)
            self._lock_fd = None
            raise RuntimeError("another Bridge job executor already owns this job store") from exc
        try:
            os.ftruncate(self._lock_fd, 0)
            os.write(self._lock_fd, str(os.getpid()).encode("ascii"))
            os.fsync(self._lock_fd)
            self.store.reconcile_interrupted_jobs(owner_id=self.owner_id)
        except Exception:
            fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
            os.close(self._lock_fd)
            self._lock_fd = None
            raise
        self.max_timeout_seconds = max_timeout_seconds
        self.max_concurrent_jobs = max_concurrent_jobs
        self._lock = threading.RLock()
        self._closing = False
        self._processes: dict[str, subprocess.Popen[bytes]] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._threads: dict[str, threading.Thread] = {}

    def submit(self, command: str, *, cwd: str | None = None,
               timeout_seconds: float = 900.0) -> dict[str, Any]:
        if not isinstance(command, str) or not command.strip() or "\x00" in command:
            raise ValueError("command must be non-empty shell text without NUL bytes")
        if len(command.encode("utf-8")) > 32_768:
            raise ValueError("command exceeds 32768 UTF-8 bytes")
        if not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool):
            raise ValueError("timeout_seconds must be numeric")
        if timeout_seconds <= 0 or timeout_seconds > self.max_timeout_seconds:
            raise ValueError("timeout_seconds exceeds configured job limit")
        working_dir = Path(cwd or self.terminal.default_cwd)
        if not working_dir.is_absolute() or ".." in working_dir.parts:
            raise ValueError("cwd must be an absolute canonical path")
        try:
            working_dir = working_dir.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("cwd does not exist or cannot be resolved") from exc
        if not working_dir.is_dir():
            raise ValueError("cwd must be a directory")

        with self._lock:
            active = sum(1 for t in self._threads.values() if t.is_alive())
            if active >= self.max_concurrent_jobs:
                raise RuntimeError("job_capacity_exceeded")
            job = self.store.create(owner_id=self.owner_id, environment="native", action="shell")
            self.store.transition(job.job_id, owner_id=self.owner_id, state=JobState.RUNNING)
            cancel_event = threading.Event()
            thread = threading.Thread(
                target=self._run, args=(job.job_id, command, str(working_dir),
                                        float(timeout_seconds), cancel_event),
                name=f"termux-bridge-job-{job.job_id[:8]}", daemon=True,
            )
            self._cancel[job.job_id] = cancel_event
            self._threads[job.job_id] = thread
            thread.start()
        return self.get(job.job_id)

    def _run(self, job_id: str, command: str, cwd: str, timeout: float,
             cancel_event: threading.Event) -> None:
        shell_name = Path(self.terminal.shell_path).name
        shell_args = ["-lc", command] if shell_name in {"bash", "zsh"} else ["-c", command]
        argv = [self.terminal.shell_path, *shell_args]
        try:
            process = subprocess.Popen(
                argv, shell=False, cwd=cwd, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                env=_child_environment(self.terminal.shell_path), start_new_session=(os.name == "posix"),
            )
        except OSError as exc:
            self.store.transition(job_id, owner_id=self.owner_id, state=JobState.FAILED,
                                  error_code=f"spawn_{type(exc).__name__}")
            with self._lock:
                self._cancel.pop(job_id, None)
                self._threads.pop(job_id, None)
                self._release_lock_if_idle_locked()
            return
        with self._lock:
            self._processes[job_id] = process

        def capture(pipe, stream: str) -> None:
            try:
                while True:
                    chunk = os.read(pipe.fileno(), 4096)
                    if not chunk:
                        break
                    self.store.append_log(job_id, owner_id=self.owner_id, stream=stream,
                                          content=chunk.decode("utf-8", errors="replace"))
            except (OSError, JobNotFound):
                pass
            finally:
                pipe.close()

        assert process.stdout is not None and process.stderr is not None
        readers = [
            threading.Thread(target=capture, args=(process.stdout, "stdout"), daemon=True),
            threading.Thread(target=capture, args=(process.stderr, "stderr"), daemon=True),
        ]
        for reader in readers:
            reader.start()

        deadline = time.monotonic() + timeout
        final_state = JobState.SUCCEEDED
        error_code = None
        while process.poll() is None:
            if cancel_event.is_set():
                final_state = JobState.CANCELLED
                self._terminate(process)
                break
            if time.monotonic() >= deadline:
                final_state = JobState.TIMED_OUT
                error_code = "job_timeout"
                self._terminate(process)
                break
            time.sleep(0.05)
        exit_code = process.wait()
        # A shell may exit while background children still hold inherited
        # pipes. They remain part of this job's process group and must not leak.
        self._terminate(process)
        for reader in readers:
            reader.join(timeout=2.0)
        if final_state == JobState.SUCCEEDED and exit_code != 0:
            final_state = JobState.FAILED
            error_code = "command_failed"
        try:
            self.store.transition(job_id, owner_id=self.owner_id, state=final_state,
                                  exit_code=exit_code, error_code=error_code,
                                  result={"cwd": cwd, "shell": self.terminal.shell_path})
        finally:
            with self._lock:
                self._processes.pop(job_id, None)
                self._cancel.pop(job_id, None)
                self._threads.pop(job_id, None)
                self._release_lock_if_idle_locked()

    def _release_lock_if_idle_locked(self) -> None:
        """Keep the store lock while any worker may still own a child process."""
        if not self._closing or self._threads or self._lock_fd is None:
            return
        fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
        os.close(self._lock_fd)
        self._lock_fd = None

    @staticmethod
    def _terminate(process: subprocess.Popen[bytes]) -> None:
        # The process group belongs to this job. Kill remaining descendants
        # even when the shell leader exits promptly after receiving SIGTERM.
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        elif process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                process.kill()
        try:
            process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def get(self, job_id: str) -> dict[str, Any]:
        return self.store.get(job_id, owner_id=self.owner_id).to_dict()

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        return [job.to_dict() for job in self.store.list(owner_id=self.owner_id, limit=limit)]

    def logs(self, job_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return self.store.logs(job_id, owner_id=self.owner_id, limit=limit)

    def cancel(self, job_id: str) -> dict[str, Any]:
        self.store.get(job_id, owner_id=self.owner_id)
        with self._lock:
            event = self._cancel.get(job_id)
            if event is None:
                return self.get(job_id)
            event.set()
        return self.get(job_id)

    def close(self) -> None:
        with self._lock:
            self._closing = True
            events = list(self._cancel.values())
            for event in events:
                event.set()
            threads = list(self._threads.values())
        for thread in threads:
            thread.join(timeout=3.0)
        with self._lock:
            # If a worker outlives the bounded join, it retains the process
            # ownership lock. Its finally block releases it after cleanup.
            self._release_lock_if_idle_locked()
