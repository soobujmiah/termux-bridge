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
        if not isinstance(client_id, str) or not client_id or len(client_id) > 128:
            raise ValueError("client_id must contain 1 to 128 characters")
        if (not isinstance(scopes, (tuple, list)) or not scopes
                or any(not isinstance(scope, str) or not scope or len(scope) > 128
                       for scope in scopes)):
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
        if not isinstance(client_id, str) or not isinstance(token, str):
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
        if (not isinstance(client_id, str) or not client_id
                or not isinstance(nonce, str) or not nonce or len(nonce) > 256):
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


@dataclass(frozen=True)
class PairingCode:
    code: str
    expires_at: int


@dataclass
class _PairingRecord:
    code_digest: bytes
    expires_at: int
    scopes: tuple[str, ...]


class PairingCodeStore:
    """Owner-issued, short-lived, single-use pairing codes (in-memory only).

    Calling issue() is the owner-approval boundary and must only be reachable
    from a trusted local UI/CLI action. Never expose issue() as a remote tool.
    """

    def __init__(self, credentials: InMemoryCredentialStore, *,
                 clock: Callable[[], float] = time.time,
                 code_factory: Callable[[], str] | None = None,
                 max_pending: int = 32):
        if max_pending < 1:
            raise ValueError("max_pending must be positive")
        self._credentials = credentials
        self._clock = clock
        self._code_factory = code_factory or (lambda: secrets.token_urlsafe(32))
        self._max_pending = max_pending
        self._pending: dict[str, _PairingRecord] = {}
        self._lock = threading.Lock()

    def issue(self, scopes: tuple[str, ...], ttl_seconds: int = 120) -> PairingCode:
        if (not isinstance(scopes, (tuple, list)) or not scopes
                or any(not isinstance(scope, str) or not scope or len(scope) > 128
                       for scope in scopes)):
            raise ValueError("at least one valid scope is required")
        if ttl_seconds < 30 or ttl_seconds > 300:
            raise ValueError("pairing code lifetime must be between 30 and 300 seconds")
        code = self._code_factory()
        if not code or len(code) < 32:
            raise ValueError("code factory must return at least 32 characters")
        expires_at = int(self._clock()) + ttl_seconds
        digest = hashlib.sha256(code.encode("utf-8")).digest()
        with self._lock:
            now = int(self._clock())
            self._pending = {
                key: record for key, record in self._pending.items()
                if record.expires_at > now
            }
            if len(self._pending) >= self._max_pending:
                raise AuthenticationError("pairing_capacity_exceeded")
            if any(hmac.compare_digest(record.code_digest, digest)
                   for record in self._pending.values()):
                raise AuthenticationError("pairing_code_collision")
            self._pending[secrets.token_urlsafe(12)] = _PairingRecord(
                digest, expires_at, tuple(sorted(set(scopes)))
            )
        return PairingCode(code, expires_at)

    def consume(self, code: str, client_id: str,
                ttl_seconds: int = 3600) -> ClientCredential:
        if not isinstance(code, str) or not code or not isinstance(client_id, str):
            raise AuthenticationError("pairing_code_invalid_or_expired")
        # Validate all credential parameters before consuming the one-time code.
        if not client_id or len(client_id) > 128:
            raise AuthenticationError("pairing_client_invalid")
        if ttl_seconds < 1 or ttl_seconds > 86400:
            raise AuthenticationError("pairing_lifetime_invalid")
        digest = hashlib.sha256(code.encode("utf-8")).digest()
        with self._lock:
            now = int(self._clock())
            self._pending = {
                key: record for key, record in self._pending.items()
                if record.expires_at > now
            }
            matched_key = None
            matched_record = None
            for key, record in self._pending.items():
                if hmac.compare_digest(record.code_digest, digest):
                    matched_key, matched_record = key, record
                    break
            if matched_key is None or matched_record is None:
                raise AuthenticationError("pairing_code_invalid_or_expired")
            del self._pending[matched_key]
        # Consume before issuing credentials: a failed issuance cannot replay
        # the pairing code. The caller must request a fresh owner-approved code.
        return self._credentials.issue(client_id, matched_record.scopes, ttl_seconds)


def _request_mac_payload(client_id: str, method: str, path: str,
                         timestamp: int, nonce: str, body: bytes) -> bytes:
    import json

    if not client_id or len(client_id) > 128:
        raise ValueError("invalid client_id")
    if not method or len(method) > 16 or not method.isascii() or not method.isalpha():
        raise ValueError("invalid HTTP method")
    if not path.startswith("/") or len(path) > 2048 or "\\r" in path or "\\n" in path:
        raise ValueError("invalid request path")
    if not nonce or len(nonce) > 256:
        raise ValueError("invalid nonce")
    if not isinstance(body, bytes):
        raise TypeError("body must be bytes")
    document = {
        "client_id": client_id,
        "method": method.upper(),
        "path": path,
        "timestamp": int(timestamp),
        "nonce": nonce,
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }
    return json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")


def sign_request(token: str, client_id: str, method: str, path: str,
                 timestamp: int, nonce: str, body: bytes = b"") -> str:
    """Create an HMAC-SHA256 request proof; token remains a client-held secret."""
    if not isinstance(token, str) or len(token) < 32:
        raise ValueError("invalid signing credential")
    payload = _request_mac_payload(client_id, method, path, timestamp, nonce, body)
    return hmac.new(token.encode("utf-8"), payload, hashlib.sha256).hexdigest()


class RequestAuthenticator:
    """Authenticate scoped, timestamped, body-bound requests with replay rejection."""

    def __init__(self, credentials: InMemoryCredentialStore, replay_guard: ReplayGuard,
                 *, clock: Callable[[], float] = time.time,
                 max_clock_skew_seconds: int = 60,
                 max_body_bytes: int = 1_048_576):
        if max_clock_skew_seconds < 1 or max_body_bytes < 0:
            raise ValueError("invalid request-authentication limits")
        self._credentials = credentials
        self._replay_guard = replay_guard
        self._clock = clock
        self._max_clock_skew_seconds = max_clock_skew_seconds
        self._max_body_bytes = max_body_bytes

    def verify(self, client_id: str, token: str, required_scope: str,
               method: str, path: str, timestamp: int, nonce: str,
               body: bytes, signature: str) -> AuthenticatedClient:
        if not isinstance(body, bytes) or len(body) > self._max_body_bytes:
            raise AuthenticationError("request_body_limit_exceeded")
        try:
            timestamp = int(timestamp)
            payload = _request_mac_payload(client_id, method, path, timestamp, nonce, body)
        except (TypeError, ValueError, OverflowError) as exc:
            raise AuthenticationError("request_invalid") from exc
        now = int(self._clock())
        if abs(now - timestamp) > self._max_clock_skew_seconds:
            raise AuthenticationError("request_expired")
        if not isinstance(signature, str) or len(signature) != 64:
            raise AuthenticationError("request_signature_invalid")
        try:
            bytes.fromhex(signature)
        except ValueError as exc:
            raise AuthenticationError("request_signature_invalid") from exc
        authenticated = self._credentials.verify(client_id, token, required_scope)
        expected = hmac.new(
            token.encode("utf-8"), payload, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature.lower()):
            raise AuthenticationError("request_signature_invalid")
        self._replay_guard.accept(client_id, nonce)
        return authenticated
