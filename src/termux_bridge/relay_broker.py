"""In-memory relay broker primitives; transport and authentication remain external."""
from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from typing import Any, Callable

from .relay import RelayProtocolError, RelayRequest, _validate_json_value, decode_request

DEFAULT_LEASE_SECONDS = 45
MAX_LEASE_SECONDS = 300
MAX_PENDING_PER_DEVICE = 32
MAX_COMPLETED_RESPONSES = 128
MAX_RESPONSE_BYTES = 1_048_576
MAX_SEEN_REQUEST_IDS = 10_000
MAX_REGISTERED_DEVICES = 128
MAX_PENDING_TOTAL = 2_048
MAX_CLIENTS_PER_DEVICE = 64
_ALLOWED_SCOPES = frozenset({"bridge.inspect", "bridge.policy.preview"})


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
    """Bounded in-memory router; it does not authenticate network peers.

    DeviceIdentity must be constructed only after cryptographic proof has been
    verified by the transport. owner_approved must originate from a trusted
    local-owner action, never from an untrusted HTTP/MCP request parameter.
    """

    def __init__(self, *, clock: Callable[[], float] = time.time,
                 max_pending_per_device: int = MAX_PENDING_PER_DEVICE,
                 max_registered_devices: int = MAX_REGISTERED_DEVICES,
                 max_pending_total: int = MAX_PENDING_TOTAL,
                 lease_seconds: int = DEFAULT_LEASE_SECONDS):
        if not 1 <= max_pending_per_device <= 1024:
            raise ValueError("invalid_queue_capacity")
        if not 1 <= max_registered_devices <= MAX_REGISTERED_DEVICES:
            raise ValueError("invalid_device_capacity")
        if not 1 <= max_pending_total <= MAX_PENDING_TOTAL:
            raise ValueError("invalid_total_queue_capacity")
        if not 1 <= lease_seconds <= MAX_LEASE_SECONDS:
            raise ValueError("invalid_lease_duration")
        self._clock = clock
        self._max_pending = max_pending_per_device
        self._max_devices = max_registered_devices
        self._max_pending_total = max_pending_total
        self._lease_seconds = lease_seconds
        self._lock = threading.RLock()
        self._devices: dict[str, _DeviceState] = {}
        self._pending: dict[str, _Pending] = {}
        self._responses: dict[str, dict[str, Any]] = {}
        self._response_owners: dict[str, str] = {}
        self._seen_request_ids: OrderedDict[str, int] = OrderedDict()

    def register_device(self, identity: DeviceIdentity, *, owner_approved: bool) -> DeviceLease:
        self._validate_identity(identity)
        if owner_approved is not True:
            raise RelayBrokerError("owner_approval_required")
        device_id = identity.device_id
        with self._lock:
            if device_id not in self._devices and len(self._devices) >= self._max_devices:
                raise RelayBrokerError("device_capacity_exceeded")
            self._drop_device_locked(device_id, "device_reregistered")
            lease = DeviceLease(device_id, secrets.token_urlsafe(24),
                                int(self._clock()) + self._lease_seconds)
            self._devices[device_id] = _DeviceState(lease=lease)
            return lease

    def heartbeat(self, identity: DeviceIdentity, lease_id: str) -> DeviceLease:
        with self._lock:
            state = self._active_state_locked(identity)
            self._check_lease(state, lease_id)
            renewed = DeviceLease(state.lease.device_id, state.lease.lease_id,
                                  int(self._clock()) + self._lease_seconds)
            state.lease = renewed
            return renewed

    def grant_client(self, device_id: str, client_id: str, scopes: set[str], *,
                     owner_approved: bool) -> None:
        if owner_approved is not True:
            raise RelayBrokerError("owner_approval_required")
        if not isinstance(client_id, str) or not client_id or len(client_id) > 128:
            raise RelayBrokerError("invalid_client_grant")
        if not isinstance(scopes, set) or not scopes or not scopes <= _ALLOWED_SCOPES:
            raise RelayBrokerError("unsupported_scope")
        with self._lock:
            state = self._active_state_locked(DeviceIdentity(device_id, True))
            if client_id not in state.authorized_clients and len(state.authorized_clients) >= MAX_CLIENTS_PER_DEVICE:
                raise RelayBrokerError("client_capacity_exceeded")
            state.authorized_clients[client_id] = frozenset(scopes)

    def revoke_client(self, device_id: str, client_id: str, *, owner_approved: bool) -> None:
        if owner_approved is not True:
            raise RelayBrokerError("owner_approval_required")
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
                    self._store_response_locked(request_id, client_id,
                                                {"ok": False, "error": "client_revoked"})

    def enqueue(self, request: RelayRequest, *, authenticated_client_id: str) -> str:
        if not isinstance(request, RelayRequest):
            raise RelayBrokerError("invalid_request")
        if request.client_id != authenticated_client_id:
            raise RelayBrokerError("client_identity_mismatch")
        if (not isinstance(request.device_id, str) or not request.device_id
                or len(request.device_id) > 128
                or not isinstance(request.client_id, str) or not request.client_id
                or len(request.client_id) > 128
                or not isinstance(request.request_id, str)
                or not isinstance(request.tool, str) or request.tool not in _ALLOWED_SCOPES
                or not isinstance(request.scope, str) or request.scope != request.tool):
            raise RelayBrokerError("invalid_request_identity_or_scope")
        try:
            validated_request = decode_request(
                request.encode(), expected_device_id=request.device_id, clock=self._clock
            )
        except RelayProtocolError as exc:
            raise RelayBrokerError("invalid_request_envelope") from exc
        with self._lock:
            state = self._active_state_locked(DeviceIdentity(request.device_id, True))
            scopes = state.authorized_clients.get(authenticated_client_id, frozenset())
            if request.scope not in scopes:
                raise RelayBrokerError("client_scope_not_granted")
            now = int(self._clock())
            for old_id, expiry in list(self._seen_request_ids.items()):
                if expiry <= now:
                    self._seen_request_ids.pop(old_id, None)
            if validated_request.expires_at <= now:
                raise RelayBrokerError("request_expired")
            if validated_request.request_id in self._seen_request_ids:
                raise RelayBrokerError("duplicate_request_id")
            if len(self._seen_request_ids) >= MAX_SEEN_REQUEST_IDS:
                raise RelayBrokerError("request_replay_cache_full")
            if len(self._pending) >= self._max_pending_total:
                raise RelayBrokerError("global_queue_full")
            pending_for_device = sum(
                item.request.device_id == validated_request.device_id for item in self._pending.values()
            )
            if pending_for_device >= self._max_pending:
                raise RelayBrokerError("device_queue_full")
            if validated_request.request_id in self._pending or validated_request.request_id in self._responses:
                raise RelayBrokerError("duplicate_request_id")
            self._pending[validated_request.request_id] = _Pending(validated_request, now)
            self._seen_request_ids[validated_request.request_id] = validated_request.expires_at
            state.queue.append(validated_request.request_id)
            return validated_request.request_id

    def next_request(self, identity: DeviceIdentity, lease_id: str) -> RelayRequest | None:
        with self._lock:
            state = self._active_state_locked(identity)
            self._check_lease(state, lease_id)
            while state.queue:
                request_id = state.queue.popleft()
                pending = self._pending.get(request_id)
                if pending is None:
                    continue
                if pending.request.expires_at <= int(self._clock()):
                    self._pending.pop(request_id, None)
                    self._store_response_locked(request_id, pending.request.client_id,
                                                {"ok": False, "error": "request_expired"})
                    continue
                return pending.request
            return None

    def complete(self, identity: DeviceIdentity, lease_id: str, request_id: str,
                 response: dict[str, Any]) -> None:
        if not isinstance(request_id, str) or not request_id or len(request_id) > 256:
            raise RelayBrokerError("invalid_request_id")
        if not isinstance(response, dict):
            raise RelayBrokerError("response_must_be_object")
        try:
            _validate_json_value(response)
            import json
            encoded_response = json.dumps(
                response, separators=(",", ":"), ensure_ascii=True, allow_nan=False
            ).encode("utf-8")
            if len(encoded_response) > MAX_RESPONSE_BYTES:
                raise RelayBrokerError("response_too_large")
            response_copy = json.loads(encoded_response.decode("utf-8"))
        except (RelayProtocolError, TypeError, ValueError) as exc:
            if isinstance(exc, RelayBrokerError):
                raise
            raise RelayBrokerError("invalid_response") from exc
        with self._lock:
            state = self._active_state_locked(identity)
            self._check_lease(state, lease_id)
            pending = self._pending.get(request_id)
            if pending is None or pending.request.device_id != identity.device_id:
                raise RelayBrokerError("unknown_pending_request")
            if pending.request.expires_at <= int(self._clock()):
                self._pending.pop(request_id, None)
                self._store_response_locked(request_id, pending.request.client_id,
                                            {"ok": False, "error": "request_expired"})
                raise RelayBrokerError("request_expired")
            self._pending.pop(request_id, None)
            self._store_response_locked(request_id, pending.request.client_id, response_copy)

    def take_response(self, request_id: str, *, authenticated_client_id: str) -> dict[str, Any] | None:
        if (not isinstance(request_id, str) or not request_id or len(request_id) > 256
                or not isinstance(authenticated_client_id, str) or not authenticated_client_id):
            raise RelayBrokerError("invalid_response_lookup")
        with self._lock:
            owner = self._response_owners.get(request_id)
            if owner is not None and owner != authenticated_client_id:
                raise RelayBrokerError("client_identity_mismatch")
            pending = self._pending.get(request_id)
            if pending is not None and pending.request.client_id != authenticated_client_id:
                raise RelayBrokerError("client_identity_mismatch")
            result = self._responses.pop(request_id, None)
            self._response_owners.pop(request_id, None)
            return result

    def unregister_device(self, identity: DeviceIdentity, lease_id: str) -> None:
        with self._lock:
            state = self._active_state_locked(identity)
            self._check_lease(state, lease_id)
            self._drop_device_locked(identity.device_id, "device_disconnected")

    def _validate_identity(self, identity: DeviceIdentity) -> None:
        if (not isinstance(identity, DeviceIdentity) or identity.proof_verified is not True
                or not isinstance(identity.device_id, str) or not identity.device_id
                or len(identity.device_id) > 128):
            raise RelayBrokerError("device_identity_not_verified")

    def _active_state_locked(self, identity: DeviceIdentity) -> _DeviceState:
        self._validate_identity(identity)
        state = self._devices.get(identity.device_id)
        if state is None:
            raise RelayBrokerError("device_not_connected")
        if state.lease.expires_at <= int(self._clock()):
            self._drop_device_locked(identity.device_id, "device_lease_expired")
            raise RelayBrokerError("device_lease_expired")
        return state

    @staticmethod
    def _check_lease(state: _DeviceState, lease_id: str) -> None:
        if not isinstance(lease_id, str) or not secrets.compare_digest(state.lease.lease_id, lease_id):
            raise RelayBrokerError("invalid_lease")

    def _store_response_locked(self, request_id: str, client_id: str,
                               response: dict[str, Any]) -> None:
        self._responses[request_id] = response
        self._response_owners[request_id] = client_id
        self._trim_responses_locked()

    def _drop_device_locked(self, device_id: str, reason: str) -> None:
        self._devices.pop(device_id, None)
        # Include in-flight requests already dequeued by the device, not only
        # requests still waiting in the queue.
        for request_id, pending in list(self._pending.items()):
            if pending.request.device_id == device_id:
                self._pending.pop(request_id, None)
                self._store_response_locked(
                    request_id, pending.request.client_id, {"ok": False, "error": reason}
                )

    def _trim_responses_locked(self) -> None:
        while len(self._responses) > MAX_COMPLETED_RESPONSES:
            oldest = next(iter(self._responses))
            self._responses.pop(oldest, None)
            self._response_owners.pop(oldest, None)
