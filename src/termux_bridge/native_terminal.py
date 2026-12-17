"""Owner-enabled, bounded Native Termux shell command execution.

This is a non-interactive command runner. It does not create a network listener,
persistent PTY, or detached daemon.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .runner import _BoundedPipeReader, _kill_process_group


def _child_environment(shell_path: str) -> dict[str, str]:
    """Build a deliberately small child environment for owner-approved shells.

    Credentials and interpreter injection hooks from the Bridge process are not
    forwarded. Shell startup files may still configure the user's interactive
    Termux environment after the process starts.
    """
    allowed = ("PATH", "HOME", "PREFIX", "TMPDIR", "LANG", "LC_ALL", "TERM")
    child_env = {
        key: value
        for key in allowed
        if (value := os.environ.get(key)) is not None and "\\x00" not in value
    }
    child_env["SHELL"] = shell_path
    return child_env


@dataclass(frozen=True)
class TerminalResult:
    status: str
    exit_code: int | None
    stdout: str
    stderr: str
    stdout_truncated: bool
    stderr_truncated: bool
    cwd: str
    shell: str
    error: str | None = None


class NativeTerminalExecutor:
    """Run shell commands only when explicitly enabled by device-local config.

    The enabled flag must never be sourced from a remote tool argument. A grant
    gives the shell the same user-level filesystem and process permissions as
    the Termux app itself; it does not grant Android root or bypass the app
    sandbox. Shell text is intentionally interpreted by the user's shell.
    """

    def __init__(
        self,
        *,
        enabled: bool = False,
        shell_path: str | None = None,
        default_cwd: str | None = None,
        max_timeout_seconds: float = 120.0,
        output_limit_bytes: int = 65_536,
    ) -> None:
        if max_timeout_seconds <= 0 or output_limit_bytes <= 0:
            raise ValueError("terminal limits must be positive")
        requested_shell = shell_path or os.environ.get("SHELL") or shutil.which("bash") or shutil.which("sh")
        resolved_shell = shutil.which(requested_shell) if not Path(requested_shell).is_absolute() else requested_shell
        if not resolved_shell:
            raise ValueError("no usable shell executable was found")
        self.shell_path = str(Path(resolved_shell))
        self.enabled = enabled is True
        self.default_cwd = str(Path(default_cwd or os.environ.get("HOME") or Path.home()).resolve())
        self.max_timeout_seconds = max_timeout_seconds
        self.output_limit_bytes = output_limit_bytes

    def run(
        self,
        command: str,
        *,
        cwd: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> TerminalResult:
        if not self.enabled:
            raise PermissionError("native_full_terminal_disabled")
        if not isinstance(command, str) or not command.strip() or "\x00" in command:
            raise ValueError("command must be a non-empty shell string without NUL bytes")
        if len(command.encode("utf-8")) > 32_768:
            raise ValueError("command exceeds 32768 UTF-8 bytes")
        if not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool):
            raise ValueError("timeout_seconds must be numeric")
        if timeout_seconds <= 0 or timeout_seconds > self.max_timeout_seconds:
            raise ValueError("timeout_seconds is outside the configured limit")

        working_dir = Path(cwd or self.default_cwd)
        if not working_dir.is_absolute() or ".." in working_dir.parts:
            raise ValueError("cwd must be an absolute canonical path")
        try:
            working_dir = working_dir.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("cwd does not exist or cannot be resolved") from exc
        if not working_dir.is_dir():
            raise ValueError("cwd must be a directory")

        shell_name = Path(self.shell_path).name
        shell_args = ["-lc", command] if shell_name in {"bash", "zsh"} else ["-c", command]
        argv = [self.shell_path, *shell_args]
        try:
            process = subprocess.Popen(
                argv,
                shell=False,
                cwd=str(working_dir),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                close_fds=True,
                env=_child_environment(self.shell_path),
                start_new_session=(os.name == "posix"),
            )
        except OSError as exc:
            return TerminalResult(
                "error", None, "", "", False, False,
                str(working_dir), self.shell_path, type(exc).__name__,
            )

        assert process.stdout is not None
        assert process.stderr is not None
        stdout_reader = _BoundedPipeReader(process.stdout, self.output_limit_bytes)
        stderr_reader = _BoundedPipeReader(process.stderr, self.output_limit_bytes)
        stdout_reader.start()
        stderr_reader.start()

        try:
            exit_code = process.wait(timeout=float(timeout_seconds))
            status = "ok" if exit_code == 0 else "failed"
            error = None
        except subprocess.TimeoutExpired:
            _kill_process_group(process)
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass
            exit_code = process.returncode
            status = "timeout"
            error = "command_timeout"

        stdout_reader.join(timeout=0.05)
        stderr_reader.join(timeout=0.05)
        if stdout_reader.is_alive() or stderr_reader.is_alive():
            _kill_process_group(process)
            stdout_reader.join(timeout=1.0)
            stderr_reader.join(timeout=1.0)

        return TerminalResult(
            status,
            exit_code,
            stdout_reader.text(),
            stderr_reader.text(),
            stdout_reader.truncated,
            stderr_reader.truncated,
            str(working_dir),
            self.shell_path,
            error,
        )
