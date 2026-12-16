"""In-memory relay broker primitives; transport and authentication remain external."""
from __future__ import annotations

import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from .relay import RelayProtocolError, RelayRequest, _validate_json_value

DEFAULT_LEASE_SECONDS = 45
MAX_LEASE_SECONDS = 300
MAX_PENDING_PER_DEVICE = 32
MAX_COMPLETED_RESPONSES = 128


class RelayBrokerError(RuntimeError):
    """Raised when a relay broker operation cannot safely proceed."""


@dataclass(frozen=True)
class DeviceIdentity:
    """Identity assertion created only by a verified transport authenticator."""
    device_id: str
    proof_verified: bool


@dataclass(frozen=True)
class DeviceLease:
    device_id: str
    lease_id: str
    expires_at: int


@dataclass
class _DeviceState:
    lease: DeviceLease
    queue: deque[str] = field(default_factory=deque)
    authorized_clients: dict[str, frozenset[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class _Pending:
    request: RelayRequest
    enqueued_at: int


class RelayBroker:
    """Bounded, in-memory request router. It does not authenticate network peers.

    Callers MUST construct DeviceIdentity only after verifying the device's
    cryptographic proof and MUST pass an authenticated client identity from
    the gateway. owner_approved is a trusted local-owner decision, not a
    caller-controlled HTTP field.
    """

    def __init__(self, *, clock: Callable[[], float] = time.time,
                 max_pending_per_device: int = MAX_PENDING_PER_DEVICE,
                 lease_seconds: int = DEFAULT_LEASE_SECONDS):
        if not 1 <= max_pending_per_device <= 1024:
            raise ValueError("invalid_queue_capacity")
        if not 1 <= lease_seconds <= MAX_LEASE_SECONDS:
            raise ValueError("invalid_lease_duration")
        self._clock = clock
        self._max_pending = max_pending_per_device
        self._lease_seconds = lease_seconds
        self._lock = threading.RLock()
        self._devices: dict[str, _DeviceState] = {}
        self._pending: dict[str, _Pending] = {}
        self._responses: dict[str, dict[str, Any]] = {}

    def register_device(self, identity: DeviceIdentity, *, owner_approved: bool) -> DeviceLease:
        if not isinstance(identity, DeviceIdentity) or not identity.proof_verified:
            raise RelayBrokerError("device_identity_not_verified")
        if not owner_approved:
            raise RelayBrokerError("owner_approval_required")
        device_id = identity.device_id
        if not isinstance(device_id, str) or not device_id or len(device_id) > 128:
            raise RelayBrokerError("invalid_device_id")
        with self._lock:
            self._drop_device_locked(device_id, "device_reregistered")
            lease = DeviceLease(device_id, secrets.token_urlsafe(24),
                                int(self._clock()) + self._lease_seconds)
            self._devices[device_id] = _DeviceState(lease=lease)
            return lease

    def heartbeat(self, identity: DeviceIdentity, lease_id: str) -> DeviceLease:
        with self._lock:
            state = self._active_state_locked(identity)
            if not secrets.compare_digest(state.lease.lease_id, lease_id):
                raise RelayBrokerError("invalid_lease")
            renewed = DeviceLease(state.lease.device_id, state.lease.lease_id,
                                  int(self._clock()) + self._lease_seconds)
            state.lease = renewed
            return renewed

    def grant_client(self, device_id: str, client_id: str, scopes: set[str], *,
                     owner_approved: bool) -> None:
        if not owner_approved:
            raise RelayBrokerError("owner_approval_required")
        if not client_id or len(client_id) > 128 or not scopes:
            raise RelayBrokerError("invalid_client_grant")
        allowed = {"bridge.inspect", "bridge.policy.preview"}
        if not scopes <= allowed:
            raise RelayBrokerError("unsupported_scope")
        with self._lock:
            state = self._active_state_locked(DeviceIdentity(device_id, True))
            state.authorized_clients[client_id] = frozenset(scopes)

    def revoke_client(self, device_id: str, client_id: str) -> None:
        with self._lock:
            state = self._devices.get(device_id)
            if state is None:
                return
            state.authorized_clients.pop(client_id, None)
            for request_id, pending in list(self._pending.items()):
                if pending.request.device_id == device_id and pending.request.client_id == client_id:
                    self._pending.pop(request_id, None)
                    try:
                        state.queue.remove(request_id)
                    except ValueError:
                        pass
                    self._responses[request_id] = {"ok": False, "error": "client_revoked"}

    def enqueue(self, request: RelayRequest, *, authenticated_client_id: str) -> str:
        if not isinstance(request, RelayRequest):
            raise RelayBrokerError("invalid_request")
        if request.client_id != authenticated_client_id:
            raise RelayBrokerError("client_identity_mismatch")
        with self._lock:
            state = self._active_state_locked(DeviceIdentity(request.device_id, True))
            scopes = state.authorized_clients.get(authenticated_client_id, frozenset())
            if request.scope not in scopes:
                raise RelayBrokerError("client_scope_not_granted")
            if request.expires_at <= int(self._clock()):
                raise RelayBrokerError("request_expired")
            if len(state.queue) >= self._max_pending:
                raise RelayBrokerError("device_queue_full")
            if request.request_id in self._pending or request.request_id in self._responses:
                raise RelayBrokerError("duplicate_request_id")
            self._pending[request.request_id] = _Pending(request, int(self._clock()))
            state.queue.append(request.request_id)
            return request.request_id

    def next_request(self, identity: DeviceIdentity, lease_id: str) -> RelayRequest | None:
        with self._lock:
            state = self._active_state_locked(identity)
            if not secrets.compare_digest(state.lease.lease_id, lease_id):
                raise RelayBrokerError("invalid_lease")
            while state.queue:
                request_id = state.queue.popleft()
                pending = self._pending.get(request_id)
                if pending is None:
                    continue
                if pending.request.expires_at <= int(self._clock()):
                    self._pending.pop(request_id, None)
                    self._responses[request_id] = {"ok": False, "error": "request_expired"}
                    continue
                return pending.request
            return None

    def complete(self, identity: DeviceIdentity, lease_id: str, request_id: str,
                 response: dict[str, Any]) -> None:
        if not isinstance(response, dict):
            raise RelayBrokerError("response_must_be_object")
        try:
            _validate_json_value(response)
        except RelayProtocolError as exc:
            raise RelayBrokerError("invalid_response") from exc
        with self._lock:
            state = self._active_state_locked(identity)
            if not secrets.compare_digest(state.lease.lease_id, lease_id):
                raise RelayBrokerError("invalid_lease")
            pending = self._pending.get(request_id)
            if pending is None or pending.request.device_id != identity.device_id:
                raise RelayBrokerError("unknown_pending_request")
            if pending.request.expires_at <= int(self._clock()):
                self._pending.pop(request_id, None)
                self._responses[request_id] = {"ok": False, "error": "request_expired"}
                raise RelayBrokerError("request_expired")
            self._pending.pop(request_id, None)
            self._responses[request_id] = response
            self._trim_responses_locked()

    def take_response(self, request_id: str, *, authenticated_client_id: str) -> dict[str, Any] | None:
        with self._lock:
            pending = self._pending.get(request_id)
            if pending is not None and pending.request.client_id != authenticated_client_id:
                raise RelayBrokerError("client_identity_mismatch")
            # Completed responses retain their original client binding separately
            # until consumed, preventing cross-client response disclosure.
            owner = self._response_owners.get(request_id)
            if owner is not None and owner != authenticated_client_id:
                raise RelayBrokerError("client_identity_mismatch")
            result = self._responses.pop(request_id, None)
            self._response_owners.pop(request_id, None)
            return result

    def unregister_device(self, identity: DeviceIdentity, lease_id: str) -> None:
        with self._lock:
            state = self._active_state_locked(identity)
            if not secrets.compare_digest(state.lease.lease_id, lease_id):
                raise RelayBrokerError("invalid_lease")
            self._drop_device_locked(identity.device_id, "device_disconnected")

    def _active_state_locked(self, identity: DeviceIdentity) -> _DeviceState:
        if not isinstance(identity, DeviceIdentity) or not identity.proof_verified:
            raise RelayBrokerError("device_identity_not_verified")
        state = self._devices.get(identity.device_id)
        if state is None:
            raise RelayBrokerError("device_not_connected")
        if state.lease.expires_at <= int(self._clock()):
            self._drop_device_locked(identity.device_id, "device_lease_expired")
            raise RelayBrokerError("device_lease_expired")
        return state

    def _drop_device_locked(self, device_id: str, reason: str) -> None:
        state = self._devices.pop(device_id, None)
        if state is None:
            return
        for request_id in list(state.queue):
            pending = self._pending.pop(request_id, None)
            if pending is not None:
                self._responses[request_id] = {"ok": False, "error": reason}
                self._response_owners[request_id] = pending.request.client_id
        self._trim_responses_locked()

    def _trim_responses_locked(self) -> None:
        while len(self._responses) > MAX_COMPLETED_RESPONSES:
            oldest = next(iter(self._responses))
            self._responses.pop(oldest, None)
            self._response_owners.pop(oldest, None)

    _response_owners: dict[str, str] = {}
