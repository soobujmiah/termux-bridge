"""In-memory client credentials and replay guard for the Bridge process.

Local security primitives only; not a pairing UX, durable store, remote
middleware, or approval mechanism. All credentials vanish when the process exits.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ClientCredential:
    client_id: str
    token: str


@dataclass(frozen=True)
class AuthenticatedClient:
    client_id: str
    scopes: tuple[str, ...]
    expires_at: int


@dataclass
class _CredentialRecord:
    token_digest: bytes
    scopes: tuple[str, ...]
    expires_at: int
    revoked: bool = False


class AuthenticationError(Exception):
    """Raised when a client credential or request nonce is invalid."""


class InMemoryCredentialStore:
    """Issue, verify, and revoke opaque bearer credentials in process memory."""

    def __init__(self, *, clock: Callable[[], float] = time.time,
                 token_factory: Callable[[], str] | None = None):
        self._clock = clock
        self._token_factory = token_factory or (lambda: secrets.token_urlsafe(32))
        self._records: dict[str, _CredentialRecord] = {}
        self._lock = threading.RLock()

    def issue(self, client_id: str, scopes: tuple[str, ...],
              ttl_seconds: int = 3600) -> ClientCredential:
        if not client_id or len(client_id) > 128:
            raise ValueError("client_id must contain 1 to 128 characters")
        if not scopes or any(not scope or len(scope) > 128 for scope in scopes):
            raise ValueError("at least one valid scope is required")
        if ttl_seconds < 1 or ttl_seconds > 86400:
            raise ValueError("ttl_seconds must be between 1 and 86400")
        token = self._token_factory()
        if not token or len(token) < 32:
            raise ValueError("token factory must return at least 32 characters")
        record = _CredentialRecord(
            hashlib.sha256(token.encode("utf-8")).digest(),
            tuple(sorted(set(scopes))),
            int(self._clock()) + ttl_seconds,
        )
        with self._lock:
            self._records[client_id] = record
        return ClientCredential(client_id, token)

    def verify(self, client_id: str, token: str,
               required_scope: str | None = None) -> AuthenticatedClient:
        if not isinstance(token, str):
            raise AuthenticationError("credential_invalid_or_expired")
        with self._lock:
            record = self._records.get(client_id)
            if record is None or record.revoked or int(self._clock()) >= record.expires_at:
                raise AuthenticationError("credential_invalid_or_expired")
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            if not hmac.compare_digest(record.token_digest, digest):
                raise AuthenticationError("credential_invalid_or_expired")
            if required_scope is not None and required_scope not in record.scopes:
                raise AuthenticationError("scope_not_granted")
            return AuthenticatedClient(client_id, record.scopes, record.expires_at)

    def revoke(self, client_id: str) -> bool:
        with self._lock:
            record = self._records.get(client_id)
            if record is None:
                return False
            record.revoked = True
            return True


class ReplayGuard:
    """Bounded, expiring nonce store. A nonce is single-use per client."""

    def __init__(self, *, clock: Callable[[], float] = time.time,
                 max_entries: int = 10000, ttl_seconds: int = 300):
        if max_entries < 1 or ttl_seconds < 1:
            raise ValueError("max_entries and ttl_seconds must be positive")
        self._clock = clock
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._seen: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()

    def accept(self, client_id: str, nonce: str) -> bool:
        if not client_id or not nonce or len(nonce) > 256:
            raise AuthenticationError("invalid_nonce")
        with self._lock:
            now = int(self._clock())
            self._seen = {
                key: expiry for key, expiry in self._seen.items() if expiry > now
            }
            key = (client_id, nonce)
            if key in self._seen:
                raise AuthenticationError("replayed_nonce")
            if len(self._seen) >= self._max_entries:
                raise AuthenticationError("replay_guard_capacity_exceeded")
            self._seen[key] = now + self._ttl_seconds
            return True
