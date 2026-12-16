"""Small subprocess boundary: argv only, bounded time/output, no shell."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    status: str
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str | None = None


class ReadOnlyCommandRunner:
    """Runs caller-supplied argv without shell interpretation.

    This initial class is used only by fixed read-only discovery probes.
    It is not exposed as a remote tool or general-purpose shell.
    """

    def __init__(self, *, timeout_seconds: float = 3.0, output_limit_bytes: int = 16_384):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if output_limit_bytes <= 0:
            raise ValueError("output_limit_bytes must be positive")
        self.timeout_seconds = timeout_seconds
        self.output_limit_bytes = output_limit_bytes

    def _limit(self, value: str) -> str:
        raw = value.encode("utf-8", errors="replace")[: self.output_limit_bytes]
        return raw.decode("utf-8", errors="ignore")

    def run(self, argv: tuple[str, ...] | list[str]) -> CommandResult:
        args = tuple(argv)
        if not args or any(not isinstance(part, str) or not part for part in args):
            raise ValueError("argv must be a non-empty sequence of non-empty strings")
        try:
            completed = subprocess.run(
                args,
                shell=False,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
                stdin=subprocess.DEVNULL,
                env=None,
            )
            stdout = self._limit(completed.stdout)
            stderr = self._limit(completed.stderr)
            status = "ok" if completed.returncode == 0 else "failed"
            return CommandResult(args, status, completed.returncode, stdout, stderr)
        except FileNotFoundError:
            return CommandResult(args, "unavailable", error="executable_not_found")
        except subprocess.TimeoutExpired:
            return CommandResult(args, "timeout", error="probe_timeout")
        except OSError as exc:
            return CommandResult(args, "error", error=type(exc).__name__)
