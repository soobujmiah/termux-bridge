"""Android-local owner confirmation through the Termux:API dialog UI."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Callable, Mapping


class TermuxDialogConfirmation:
    """Fail-closed confirmation callback backed by the native Termux dialog.

    This callback must only be invoked by a device-local approval workflow.
    It does not issue approvals itself; OwnerApprovalAuthority persists the
    approval only after this callback returns True.
    """

    def __init__(
        self,
        *,
        binary: str | os.PathLike[str] | None = None,
        runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
        timeout_seconds: float = 180.0,
        max_prompt_chars: int = 6000,
    ):
        prefix = os.environ.get("PREFIX", "")
        candidate = Path(binary) if binary is not None else Path(prefix) / "bin" / "termux-dialog"
        if not candidate.is_absolute():
            raise ValueError("termux_dialog_path_must_be_absolute")
        if not 1 <= timeout_seconds <= 300:
            raise ValueError("termux_dialog_timeout_invalid")
        if not 256 <= max_prompt_chars <= 12000:
            raise ValueError("termux_dialog_prompt_limit_invalid")
        self.binary = candidate
        self.runner = runner
        self.timeout_seconds = timeout_seconds
        self.max_prompt_chars = max_prompt_chars

    @staticmethod
    def _safe_environment() -> dict[str, str]:
        return {
            key: os.environ[key]
            for key in ("PATH", "HOME", "PREFIX", "TMPDIR", "LANG", "LC_ALL", "TERM")
            if key in os.environ
        }

    def __call__(self, prompt: Mapping[str, Any]) -> bool:
        try:
            if not self.binary.is_file() or not os.access(self.binary, os.X_OK):
                return False
            message = json.dumps(
                {
                    "owner_id": prompt.get("owner_id"),
                    "device_id": prompt.get("device_id"),
                    "environment": prompt.get("environment"),
                    "operation": prompt.get("operation"),
                    "plan": prompt.get("plan"),
                },
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
            )
            # termux-dialog is a shell wrapper; its -i value must not contain
            # a literal single quote that could break the wrapper's quoting.
            # JSON's \\u0027 escape preserves an unambiguous representation without a shell quote.
            message = message.replace("'", r"\u0027")
            if len(message) > self.max_prompt_chars:
                return False
            result = self.runner(
                [
                    str(self.binary),
                    "confirm",
                    "-t",
                    "Termux Bridge: approve command?",
                    "-i",
                    message,
                ],
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
                check=False,
                close_fds=True,
                env=self._safe_environment(),
            )
            if result.returncode != 0 or len(result.stdout or "") > 8192:
                return False
            response = json.loads(result.stdout)
            if not isinstance(response, dict):
                return False
            return response.get("code") == 0 and response.get("text") == "yes"
        except (OSError, subprocess.SubprocessError, ValueError, TypeError, json.JSONDecodeError):
            return False
