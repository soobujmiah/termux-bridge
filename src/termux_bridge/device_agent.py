"""Device-initiated HTTPS polling agent for the Termux Bridge relay.

The gateway is trusted for routing and request integrity over validated HTTPS.
Every request is still checked against local durable client grants, the durable
replay ledger, and the current Bridge Core policy before dispatch.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from .core import BridgeCore, CoreError
from .device_identity import TermuxKeystore
from .grants import DurableClientGrantStore
from .relay import MAX_FRAME_BYTES, RelayProtocolError, decode_request
from .replay_ledger import DurableReplayLedger


_SESSION_START = "bridge.terminal.session.start"
_SESSION_LIST = "bridge.terminal.session.list"
_SESSION_CLOSE = "bridge.terminal.session.close"
_SESSION_OWNED_OPERATIONS = {
    "bridge.terminal.session.write",
    "bridge.terminal.session.read",
    _SESSION_CLOSE,
}


class DeviceAgentError(RuntimeError):
    """The device polling agent could not safely complete an operation."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class PollResult:
    status: str
    request_id: str | None = None
    tool: str | None = None
    detail: str | None = None


def _canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    ).encode("utf-8")


class HttpsRelayTransport:
    """Strict HTTPS JSON transport; redirects and oversized frames are rejected."""

    def __init__(self, base_url: str, *, timeout_seconds: float = 20.0,
                 max_response_bytes: int = MAX_FRAME_BYTES,
                 ssl_context: ssl.SSLContext | None = None):
        parsed = urllib.parse.urlsplit(base_url)
        if (
            parsed.scheme != "https" or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment
        ):
            raise ValueError("relay_url_must_be_https_origin")
        if timeout_seconds <= 0 or timeout_seconds > 30:
            raise ValueError("relay_timeout_must_be_between_0_and_30_seconds")
        if max_response_bytes < 1024 or max_response_bytes > MAX_FRAME_BYTES:
            raise ValueError("relay_response_limit_invalid")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_response_bytes = max_response_bytes
        self._opener = urllib.request.build_opener(
            _NoRedirect(), urllib.request.HTTPSHandler(
                context=ssl_context or ssl.create_default_context()
            )
        )

    def post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not path.startswith("/") or path.startswith("//") or ".." in path.split("/"):
            raise ValueError("relay_path_invalid")
        body = _canonical_json(payload)
        if len(body) > MAX_FRAME_BYTES:
            raise DeviceAgentError("relay_request_too_large")
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "termux-bridge-device-agent/0.1",
            },
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                if response.status != 200:
                    raise DeviceAgentError("relay_http_status_rejected")
                raw = response.read(self.max_response_bytes + 1)
        except urllib.error.HTTPError as exc:
            raise DeviceAgentError(f"relay_http_error_{exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise DeviceAgentError("relay_transport_unavailable") from exc
        if len(raw) > self.max_response_bytes:
            raise DeviceAgentError("relay_response_too_large")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DeviceAgentError("relay_response_invalid_json") from exc
        if not isinstance(result, dict):
            raise DeviceAgentError("relay_response_must_be_object")
        return result


class DevicePollingAgent:
    """One-device, outbound-only relay client. Does not open a local listener."""

    def __init__(
        self,
        *,
        device_id: str,
        core: BridgeCore,
        keystore: TermuxKeystore,
        grants: DurableClientGrantStore,
        replay_ledger: DurableReplayLedger,
        transport: HttpsRelayTransport,
        clock: Callable[[], float] = time.time,
    ):
        if not isinstance(device_id, str) or not device_id or len(device_id) > 128:
            raise ValueError("device_id_invalid")
        self.device_id = device_id
        self.core = core
        self.keystore = keystore
        self.grants = grants
        self.replay_ledger = replay_ledger
        self.transport = transport
        self._clock = clock
        # PTY sessions are process-local, so this ownership map has the same
        # lifetime as the sessions managed by this device-agent process.
        self._session_owners: dict[str, str] = {}
        self._session_lock = threading.RLock()

    def _dispatch_tool(self, client_id: str, tool: str,
                       arguments: dict[str, Any]) -> dict[str, Any]:
        """Enforce per-client ownership for remote persistent terminal sessions."""
        if tool == _SESSION_START:
            # Serialize start + ownership registration with list/read/close so a
            # newly created PTY can never be observed before its owner is bound.
            with self._session_lock:
                result = self.core.call_tool(tool, arguments)
                data = result.get("data") if isinstance(result, dict) else None
                session_id = data.get("session_id") if isinstance(data, dict) else None
                if (isinstance(result, dict) and result.get("ok") is True
                        and isinstance(session_id, str) and session_id):
                    self._session_owners[session_id] = client_id
                return result

        if tool in _SESSION_OWNED_OPERATIONS:
            session_id = arguments.get("session_id")
            if not isinstance(session_id, str) or not session_id:
                return {"ok": False, "error": {"code": "session_not_owned"}}
            with self._session_lock:
                if self._session_owners.get(session_id) != client_id:
                    return {"ok": False, "error": {"code": "session_not_owned"}}
                result = self.core.call_tool(tool, arguments)
                data = result.get("data") if isinstance(result, dict) else None
                session_ended = (
                    isinstance(result, dict) and result.get("ok") is True
                    and (
                        tool == _SESSION_CLOSE
                        or (
                            tool == "bridge.terminal.session.read"
                            and isinstance(data, dict)
                            and data.get("status") == "exited"
                        )
                    )
                )
                if session_ended:
                    self._session_owners.pop(session_id, None)
                return result

        if tool == _SESSION_LIST:
            result = self.core.call_tool(tool, arguments)
            if not isinstance(result, dict) or result.get("ok") is not True:
                return result
            data = result.get("data")
            sessions = data.get("sessions") if isinstance(data, dict) else None
            if not isinstance(sessions, list):
                return {"ok": False, "error": {"code": "session_list_invalid"}}
            live_ids = {
                item["session_id"] for item in sessions
                if isinstance(item, dict)
                and isinstance(item.get("session_id"), str)
                and item["session_id"]
            }
            with self._session_lock:
                # PTYs can exit naturally and are removed by the Core's session
                # manager. Prune stale ownership entries to avoid unbounded growth.
                self._session_owners = {
                    sid: owner for sid, owner in self._session_owners.items()
                    if sid in live_ids
                }
                visible = [
                    item for item in sessions
                    if isinstance(item, dict)
                    and isinstance(item.get("session_id"), str)
                    and self._session_owners.get(item["session_id"]) == client_id
                ]
            return {**result, "data": {**data, "sessions": visible}}

        return self.core.call_tool(tool, arguments)

    def _signed_proof(self, purpose: str, body: dict[str, Any]) -> str:
        message = purpose.encode("ascii") + b"\n" + _canonical_json(body)
        try:
            signature = self.keystore.sign(message, require_secure_hardware=True)
        except Exception as exc:
            raise DeviceAgentError("device_signature_unavailable") from exc
        return base64.b64encode(signature).decode("ascii")

    def poll_once(self) -> PollResult:
        now = int(self._clock())
        poll = {
            "device_id": self.device_id,
            "issued_at": now,
            "nonce": secrets.token_urlsafe(24),
            "key_alias": self.keystore.alias,
        }
        poll["signature"] = self._signed_proof("TERMUX-BRIDGE-POLL/1", poll)
        response = self.transport.post_json(
            f"/v1/devices/{urllib.parse.quote(self.device_id, safe='')}/poll",
            poll,
        )
        if set(response) != {"request"}:
            raise DeviceAgentError("relay_poll_response_fields_invalid")
        envelope = response["request"]
        if envelope is None:
            return PollResult("idle")
        if not isinstance(envelope, dict):
            raise DeviceAgentError("relay_request_envelope_invalid")
        raw = _canonical_json(envelope)
        try:
            request = decode_request(raw, expected_device_id=self.device_id, clock=self._clock)
        except RelayProtocolError as exc:
            raise DeviceAgentError("relay_request_rejected") from exc

        digest = hashlib.sha256(raw).hexdigest()
        try:
            first_seen = self.replay_ledger.claim(
                request.request_id, request.client_id, request.device_id,
                request.issued_at, request.expires_at, digest,
            )
        except Exception as exc:
            raise DeviceAgentError("durable_replay_check_failed") from exc
        if not first_seen:
            return PollResult("replay_rejected", request.request_id, request.tool)

        available = {item["name"] for item in self.core.list_tools()}
        if not self.grants.allows(request.client_id, request.scope):
            result = {"ok": False, "error": {"code": "client_scope_not_granted"}}
            status = "rejected"
        elif request.tool not in available:
            result = {"ok": False, "error": {"code": "device_capability_unavailable"}}
            status = "rejected"
        else:
            try:
                result = self._dispatch_tool(
                    request.client_id, request.tool, request.arguments
                )
                status = (
                    "rejected"
                    if isinstance(result, dict)
                    and isinstance(result.get("error"), dict)
                    and result["error"].get("code") == "session_not_owned"
                    else "completed"
                )
            except CoreError as exc:
                result = {"ok": False, "error": {"code": exc.code, "message": exc.message}}
                status = "completed"
            except Exception:
                result = {"ok": False, "error": {"code": "device_execution_failed"}}
                status = "interrupted"

        response_body = {
            "protocol": "termux-bridge-response/1",
            "device_id": self.device_id,
            "client_id": request.client_id,
            "request_id": request.request_id,
            "issued_at": int(self._clock()),
            "nonce": secrets.token_urlsafe(24),
            "status": status,
            "result": result,
        }
        response_body["signature"] = self._signed_proof(
            "TERMUX-BRIDGE-RESPONSE/1", response_body
        )
        try:
            delivery = self.transport.post_json(
                f"/v1/devices/{urllib.parse.quote(self.device_id, safe='')}/responses",
                response_body,
            )
            if delivery.get("accepted") is not True:
                raise DeviceAgentError("relay_did_not_acknowledge_result")
        except Exception as exc:
            self.replay_ledger.mark_interrupted(request.request_id)
            raise DeviceAgentError("result_delivery_failed_request_not_replayed") from exc

        response_digest = hashlib.sha256(_canonical_json(response_body)).hexdigest()
        if status == "rejected":
            self.replay_ledger.reject(request.request_id)
        elif status == "interrupted":
            self.replay_ledger.mark_interrupted(request.request_id)
        else:
            self.replay_ledger.complete(request.request_id, response_digest)
        return PollResult(status, request.request_id, request.tool)

    def run(self, *, interval_seconds: float = 15.0,
            stop_event: threading.Event | None = None,
            on_result: Callable[[PollResult], None] | None = None,
            on_error: Callable[[str], None] | None = None) -> None:
        if interval_seconds < 5 or interval_seconds > 60:
            raise ValueError("poll_interval_must_be_between_5_and_60_seconds")
        stop = stop_event or threading.Event()
        while not stop.is_set():
            started = self._clock()
            try:
                result = self.poll_once()
                if on_result is not None:
                    on_result(result)
            except DeviceAgentError as exc:
                # Only emit stable error codes; never log request payloads or terminal output.
                if on_error is not None:
                    on_error(str(exc))
            remaining = max(0.0, interval_seconds - (self._clock() - started))
            stop.wait(remaining)
