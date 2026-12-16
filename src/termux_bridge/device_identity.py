"""Android Keystore-backed device identity via the official Termux:API CLI."""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass

from .runner import _BoundedPipeReader, _kill_process_group
from typing import Any


_ALIAS_RE = re.compile(r"^[A-Za-z0-9._-]{1,96}$")
_HEX_RE = re.compile(r"^[0-9a-fA-F]{1,64}$")


class TermuxKeystoreError(RuntimeError):
    """A bounded Termux:API keystore operation failed."""


@dataclass(frozen=True)
class DeviceKeyStatus:
    available: bool
    alias: str
    algorithm: str | None = None
    key_size: int | None = None
    inside_secure_hardware: bool | None = None
    user_authentication_required: bool | None = None
    public_jwk: dict[str, str] | None = None


class TermuxKeystore:
    """Use termux-keystore without exporting the private key from AndroidKeyStore.

    The supported device identity is P-256 ECDSA / SHA-256. A detailed key
    listing exposes whether Android reports the key as inside secure hardware.
    That property is evidence to record, not a promise of StrongBox specifically.
    """

    def __init__(
        self,
        *,
        executable: str | None = None,
        alias: str = "termux-bridge-device-v1",
        timeout_seconds: float = 10.0,
        max_output_bytes: int = 16_384,
    ) -> None:
        if not _ALIAS_RE.fullmatch(alias):
            raise ValueError("invalid keystore alias")
        if timeout_seconds <= 0 or max_output_bytes < 256:
            raise ValueError("invalid keystore limits")
        selected = executable or shutil.which("termux-keystore")
        if not selected:
            raise TermuxKeystoreError("termux_keystore_unavailable")
        self.executable = selected
        self.alias = alias
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

    def _run(self, args: list[str], *, input_data: bytes | None = None,
             timeout: float | None = None) -> bytes:
        try:
            process = subprocess.Popen(
                [self.executable, *args],
                stdin=subprocess.PIPE if input_data is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
                env=None,
                start_new_session=(os.name == "posix"),
            )
        except OSError as exc:
            raise TermuxKeystoreError("termux_keystore_execution_failed") from exc
        assert process.stdout is not None and process.stderr is not None
        stdout_reader = _BoundedPipeReader(process.stdout, self.max_output_bytes)
        stderr_reader = _BoundedPipeReader(process.stderr, self.max_output_bytes)
        stdout_reader.start()
        stderr_reader.start()
        writer = None
        if input_data is not None:
            def send_input() -> None:
                try:
                    assert process.stdin is not None
                    process.stdin.write(input_data)
                    process.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
                finally:
                    try:
                        if process.stdin is not None:
                            process.stdin.close()
                    except OSError:
                        pass
            writer = threading.Thread(target=send_input, daemon=True)
            writer.start()
        try:
            returncode = process.wait(
                timeout=self.timeout_seconds if timeout is None else timeout
            )
        except subprocess.TimeoutExpired as exc:
            _kill_process_group(process)
            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass
            if writer is not None:
                writer.join(timeout=1.0)
            stdout_reader.join(timeout=1.0)
            stderr_reader.join(timeout=1.0)
            raise TermuxKeystoreError("termux_keystore_timeout") from exc
        if writer is not None:
            writer.join(timeout=0.5)
        stdout_reader.join(timeout=0.05)
        stderr_reader.join(timeout=0.05)
        if stdout_reader.is_alive() or stderr_reader.is_alive():
            _kill_process_group(process)
            stdout_reader.join(timeout=1.0)
            stderr_reader.join(timeout=1.0)
        if (stdout_reader.is_alive() or stderr_reader.is_alive()
                or stdout_reader.truncated or stderr_reader.truncated):
            raise TermuxKeystoreError("termux_keystore_output_limit_exceeded")
        if stdout_reader.read_error or stderr_reader.read_error:
            raise TermuxKeystoreError("termux_keystore_output_read_failed")
        if returncode != 0:
            raise TermuxKeystoreError("termux_keystore_operation_failed")
        return bytes(stdout_reader.data)

    @staticmethod
    def _public_jwk(entry: dict[str, Any]) -> dict[str, str]:
        if entry.get("algorithm") != "EC" or entry.get("size") != 256:
            raise TermuxKeystoreError("device_key_must_be_p256_ecdsa")
        x_hex, y_hex = entry.get("x"), entry.get("y")
        if not isinstance(x_hex, str) or not _HEX_RE.fullmatch(x_hex):
            raise TermuxKeystoreError("device_key_public_x_invalid")
        if not isinstance(y_hex, str) or not _HEX_RE.fullmatch(y_hex):
            raise TermuxKeystoreError("device_key_public_y_invalid")
        x = int(x_hex, 16).to_bytes(32, "big")
        y = int(y_hex, 16).to_bytes(32, "big")
        return {
            "kty": "EC",
            "crv": "P-256",
            "x": base64.urlsafe_b64encode(x).rstrip(b"=").decode("ascii"),
            "y": base64.urlsafe_b64encode(y).rstrip(b"=").decode("ascii"),
            "alg": "ES256",
            "use": "sig",
        }

    def status(self) -> DeviceKeyStatus:
        raw = self._run(["list", "-d"])
        try:
            entries = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TermuxKeystoreError("termux_keystore_list_invalid_json") from exc
        if not isinstance(entries, list):
            raise TermuxKeystoreError("termux_keystore_list_invalid_shape")
        matches = [
            item for item in entries
            if isinstance(item, dict) and item.get("alias") == self.alias
        ]
        if not matches:
            return DeviceKeyStatus(False, self.alias)
        if len(matches) != 1:
            raise TermuxKeystoreError("device_key_alias_not_unique")
        entry = matches[0]
        if type(entry.get("inside_secure_hardware")) is not bool:
            raise TermuxKeystoreError("device_key_hardware_status_missing")
        auth = entry.get("user_authentication")
        auth_required = auth.get("required") if isinstance(auth, dict) else None
        if type(auth_required) is not bool:
            raise TermuxKeystoreError("device_key_authentication_metadata_missing")
        return DeviceKeyStatus(
            True,
            self.alias,
            str(entry.get("algorithm")),
            int(entry.get("size")) if isinstance(entry.get("size"), int) else None,
            entry["inside_secure_hardware"],
            auth_required,
            self._public_jwk(entry),
        )

    def generate(self) -> DeviceKeyStatus:
        if self.status().available:
            raise TermuxKeystoreError("device_key_already_exists")
        self._run(
            ["generate", self.alias, "-a", "EC", "-s", "256"],
            timeout=max(self.timeout_seconds, 30.0),
        )
        status = self.status()
        if not status.available:
            raise TermuxKeystoreError("device_key_generation_not_confirmed")
        return status

    def sign(self, payload: bytes, *, require_secure_hardware: bool = True) -> bytes:
        if not isinstance(payload, bytes) or not payload or len(payload) > 65_536:
            raise ValueError("signing payload must be 1..65536 bytes")
        status = self.status()
        if not status.available:
            raise TermuxKeystoreError("device_key_not_initialized")
        if status.algorithm != "EC" or status.key_size != 256:
            raise TermuxKeystoreError("device_key_algorithm_mismatch")
        if require_secure_hardware and status.inside_secure_hardware is not True:
            raise TermuxKeystoreError("device_key_not_hardware_backed")
        signature = self._run(
            ["sign", self.alias, "SHA256withECDSA"],
            input_data=payload,
        )
        if not signature or len(signature) > 128:
            raise TermuxKeystoreError("device_signature_invalid")
        return signature
