"""Bounded subprocess boundary for fixed, read-only discovery probes."""
from __future__ import annotations

import subprocess
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    status: str
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str | None = None
    stdout_truncated: bool = False
    stderr_truncated: bool = False


class _BoundedPipeReader(threading.Thread):
    """Drain a pipe fully while retaining at most limit bytes."""

    def __init__(self, pipe, limit: int):
        super().__init__(daemon=True)
        self.pipe = pipe
        self.limit = limit
        self.data = bytearray()
        self.truncated = False
        self.read_error: OSError | None = None

    def run(self) -> None:
        try:
            while True:
                chunk = self.pipe.read(4096)
                if not chunk:
                    break
                remaining = self.limit - len(self.data)
                if remaining > 0:
                    self.data.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    self.truncated = True
        except OSError as exc:
            self.read_error = exc
        finally:
            try:
                self.pipe.close()
            except OSError:
                pass

    def text(self) -> str:
        return bytes(self.data).decode("utf-8", errors="replace")


class ReadOnlyCommandRunner:
    """Runs fixed read-only probes using argv, bounded time and bounded memory.

    This class is not exposed as a remote tool or general-purpose shell.
    """

    def __init__(self, *, timeout_seconds: float = 3.0, output_limit_bytes: int = 16_384):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if output_limit_bytes <= 0:
            raise ValueError("output_limit_bytes must be positive")
        self.timeout_seconds = timeout_seconds
        self.output_limit_bytes = output_limit_bytes

    def run(self, argv: tuple[str, ...] | list[str]) -> CommandResult:
        args = tuple(argv)
        if not args or any(not isinstance(part, str) or not part for part in args):
            raise ValueError("argv must be a non-empty sequence of non-empty strings")
        if any("\x00" in part for part in args):
            raise ValueError("argv entries must not contain NUL bytes")

        try:
            process = subprocess.Popen(
                args,
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                close_fds=True,
                env=None,
            )
        except FileNotFoundError:
            return CommandResult(args, "unavailable", error="executable_not_found")
        except OSError as exc:
            return CommandResult(args, "error", error=type(exc).__name__)

        assert process.stdout is not None
        assert process.stderr is not None
        stdout_reader = _BoundedPipeReader(process.stdout, self.output_limit_bytes)
        stderr_reader = _BoundedPipeReader(process.stderr, self.output_limit_bytes)
        stdout_reader.start()
        stderr_reader.start()

        try:
            returncode = process.wait(timeout=self.timeout_seconds)
            status = "ok" if returncode == 0 else "failed"
            error = None
        except subprocess.TimeoutExpired:
            process.kill()
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass
            returncode = process.returncode
            status = "timeout"
            error = "probe_timeout"

        # Readers drain both pipes concurrently. A bounded join prevents an
        # inherited descriptor in a child process from blocking this caller.
        stdout_reader.join(timeout=1.0)
        stderr_reader.join(timeout=1.0)

        return CommandResult(
            args,
            status,
            returncode,
            stdout_reader.text(),
            stderr_reader.text(),
            error,
            stdout_reader.truncated,
            stderr_reader.truncated,
        )
