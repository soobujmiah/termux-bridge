"""Durable relay queue and device registry used by the internal ASGI service."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .relay import create_request
from .crypto import verify_es256_jwk
from .replay_ledger import _validate_private_path

_ID_RE = re.compile(r"^[A-Za-z0-9._:|@+-]{1,128}$")
_SCOPE_TOOLS = {
    "bridge.inspect": "bridge.inspect",
    "bridge.policy.preview": "bridge.policy.preview",
    "bridge.dependency.plan": "bridge.dependency.plan",
    "bridge.terminal.execute": "bridge.terminal.execute",
    "bridge.terminal.session.start": "bridge.terminal.session.start",
    "bridge.terminal.session.write": "bridge.terminal.session.write",
    "bridge.terminal.session.read": "bridge.terminal.session.read",
    "bridge.terminal.session.close": "bridge.terminal.session.close",
    "bridge.terminal.session.list": "bridge.terminal.session.list",
}


class RelayStoreError(RuntimeError):
    """Relay persistence or authorization failure."""


class RelayQueue:
    def __init__(
        self,
        path: str | Path,
        *,
        signature_verifier: Callable[[dict[str, str], bytes, bytes], bool] = verify_es256_jwk,
        clock: Callable[[], float] = time.time,
        max_pending_per_device: int = 64,
        max_result_bytes: int = 262144,
        retention_seconds: int = 3600,
    ):
        self.path = Path(path)
        if not self.path.is_absolute():
            raise ValueError("relay_database_path_must_be_absolute")
        if max_pending_per_device < 1 or max_result_bytes < 1024 or retention_seconds < 60:
            raise ValueError("relay_queue_limits_invalid")
        _validate_private_path(self.path)
        self.signature_verifier = signature_verifier
        self.clock = clock
        self.max_pending_per_device = max_pending_per_device
        self.max_result_bytes = max_result_bytes
        self.retention_seconds = retention_seconds
        self._lock = threading.RLock()
        try:
            self.db = sqlite3.connect(
                str(self.path), timeout=5, isolation_level=None, check_same_thread=False
            )
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS devices(
                    device_id TEXT PRIMARY KEY,
                    public_jwk TEXT NOT NULL,
                    active INTEGER NOT NULL,
                    created_at INTEGER NOT NULL,
                    last_seen INTEGER
                );
                CREATE TABLE IF NOT EXISTS client_scopes(
                    client_id TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    active INTEGER NOT NULL,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY(client_id,scope)
                );
                CREATE TABLE IF NOT EXISTS client_devices(
                    client_id TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    active INTEGER NOT NULL,
                    created_at INTEGER NOT NULL,
                    PRIMARY KEY(client_id,device_id)
                );
                CREATE TABLE IF NOT EXISTS device_nonces(
                    device_id TEXT NOT NULL,
                    nonce TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    PRIMARY KEY(device_id,nonce)
                );
                CREATE TABLE IF NOT EXISTS relay_requests(
                    request_id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL,
                    client_id TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    envelope TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                      ('queued','delivered','completed','rejected','expired','interrupted')),
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    delivered_at INTEGER,
                    result TEXT
                );
                CREATE INDEX IF NOT EXISTS relay_queue_idx
                  ON relay_requests(device_id,status,created_at);
                CREATE TABLE IF NOT EXISTS rate_events(
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    occurred_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS rate_events_idx
                  ON rate_events(actor,action,occurred_at);
            """)
            # Older databases omitted the interrupted terminal state even
            # though the response protocol already allowed it. Rebuild the
            # constrained table transactionally while preserving all rows.
            schema_row = self.db.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='relay_requests'"
            ).fetchone()
            if schema_row is not None and "'interrupted'" not in (schema_row[0] or ""):
                self.db.execute("BEGIN IMMEDIATE")
                try:
                    self.db.execute("ALTER TABLE relay_requests RENAME TO relay_requests_legacy")
                    self.db.execute("""
                        CREATE TABLE relay_requests(
                            request_id TEXT PRIMARY KEY,
                            device_id TEXT NOT NULL,
                            client_id TEXT NOT NULL,
                            scope TEXT NOT NULL,
                            envelope TEXT NOT NULL,
                            status TEXT NOT NULL CHECK(status IN
                              ('queued','delivered','completed','rejected','expired','interrupted')),
                            created_at INTEGER NOT NULL,
                            expires_at INTEGER NOT NULL,
                            delivered_at INTEGER,
                            result TEXT
                        )
                    """)
                    self.db.execute("""
                        INSERT INTO relay_requests(
                            request_id,device_id,client_id,scope,envelope,status,
                            created_at,expires_at,delivered_at,result
                        )
                        SELECT request_id,device_id,client_id,scope,envelope,status,
                               created_at,expires_at,delivered_at,result
                        FROM relay_requests_legacy
                    """)
                    self.db.execute("DROP TABLE relay_requests_legacy")
                    self.db.execute(
                        "CREATE INDEX relay_queue_idx ON relay_requests(device_id,status,created_at)"
                    )
                    self.db.execute("COMMIT")
                except Exception:
                    self.db.execute("ROLLBACK")
                    raise
            self.db.execute("PRAGMA foreign_keys=ON")
            self.path.chmod(0o600)
        except sqlite3.Error as exc:
            raise RelayStoreError("relay_database_open_failed") from exc

    @staticmethod
    def validate_device(device_id: str, public_jwk: dict[str, str]) -> None:
        if not isinstance(device_id, str) or not _ID_RE.fullmatch(device_id):
            raise ValueError("device_id_invalid")
        if not isinstance(public_jwk, dict) or set(public_jwk) != {
            "kty", "crv", "x", "y", "alg", "use"
        }:
            raise ValueError("public_jwk_invalid")
        if (public_jwk.get("kty") != "EC" or public_jwk.get("crv") != "P-256"
                or public_jwk.get("alg") != "ES256" or public_jwk.get("use") != "sig"):
            raise ValueError("public_jwk_algorithm_invalid")
        if (not isinstance(public_jwk.get("x"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", public_jwk["x"])
                or not isinstance(public_jwk.get("y"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", public_jwk["y"])):
            raise ValueError("public_jwk_coordinates_invalid")
        try:
            x = base64.urlsafe_b64decode(public_jwk["x"] + "=" * (-len(public_jwk["x"]) % 4))
            y = base64.urlsafe_b64decode(public_jwk["y"] + "=" * (-len(public_jwk["y"]) % 4))
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError("public_jwk_coordinates_invalid") from exc
        if len(x) != 32 or len(y) != 32:
            raise ValueError("public_jwk_coordinates_invalid")
        canonical = json.dumps(public_jwk, sort_keys=True, separators=(",", ":")).encode()
        expected_id = hashlib.sha256(canonical).hexdigest()
        if device_id != expected_id:
            raise ValueError("device_id_must_match_public_key_fingerprint")

    def register_device(self, device_id: str, public_jwk: dict[str, str]) -> None:
        self.validate_device(device_id, public_jwk)
        encoded = json.dumps(public_jwk, sort_keys=True, separators=(",", ":"))
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                existing = self.db.execute(
                    "SELECT public_jwk FROM devices WHERE device_id=?", (device_id,)
                ).fetchone()
                if existing is not None and existing[0] != encoded:
                    raise RelayStoreError("device_id_key_conflict")
                self.db.execute(
                    """INSERT INTO devices(device_id,public_jwk,active,created_at)
                       VALUES(?,?,1,?)
                       ON CONFLICT(device_id) DO UPDATE SET active=1""",
                    (device_id, encoded, int(self.clock())),
                )
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def revoke_device(self, device_id: str) -> bool:
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                cur = self.db.execute(
                    "UPDATE devices SET active=0 WHERE device_id=? AND active=1",
                    (device_id,),
                )
                if cur.rowcount:
                    self.db.execute(
                        "UPDATE client_devices SET active=0 WHERE device_id=?",
                        (device_id,),
                    )
                    self.db.execute(
                        """UPDATE relay_requests SET status='rejected'
                           WHERE device_id=? AND status IN ('queued','delivered')""",
                        (device_id,),
                    )
                self.db.execute("COMMIT")
                return cur.rowcount == 1
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def grant_client(self, client_id: str, scopes: list[str], *, device_id: str) -> None:
        if not isinstance(client_id, str) or not _ID_RE.fullmatch(client_id):
            raise ValueError("client_id_invalid")
        if not isinstance(scopes, list) or not scopes:
            raise ValueError("client_scopes_required")
        if any(scope not in _SCOPE_TOOLS for scope in scopes):
            raise ValueError("client_scope_invalid")
        now = int(self.clock())
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._device_key(device_id)
                self.db.execute(
                    "UPDATE client_scopes SET active=0 WHERE client_id=?",
                    (client_id,),
                )
                self.db.execute(
                    "UPDATE client_devices SET active=0 WHERE client_id=?",
                    (client_id,),
                )
                self.db.execute(
                    """INSERT INTO client_devices(client_id,device_id,active,created_at)
                       VALUES(?,?,1,?)
                       ON CONFLICT(client_id,device_id) DO UPDATE SET
                         active=1,created_at=excluded.created_at""",
                    (client_id, device_id, now),
                )
                self.db.execute(
                    """UPDATE relay_requests SET status='rejected'
                       WHERE client_id=? AND device_id<>?
                         AND status IN ('queued','delivered')""",
                    (client_id, device_id),
                )
                for scope in sorted(set(scopes)):
                    self.db.execute(
                        """INSERT INTO client_scopes(client_id,scope,active,created_at)
                           VALUES(?,?,1,?)
                           ON CONFLICT(client_id,scope) DO UPDATE SET
                             active=1,created_at=excluded.created_at""",
                        (client_id, scope, now),
                    )
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def revoke_client(self, client_id: str) -> bool:
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                cur = self.db.execute(
                    "UPDATE client_scopes SET active=0 WHERE client_id=? AND active=1",
                    (client_id,),
                )
                if cur.rowcount:
                    self.db.execute(
                        "UPDATE client_devices SET active=0 WHERE client_id=?",
                        (client_id,),
                    )
                    self.db.execute(
                        """UPDATE relay_requests SET status='rejected'
                           WHERE client_id=? AND status IN ('queued','delivered')""",
                        (client_id,),
                    )
                self.db.execute("COMMIT")
                return cur.rowcount > 0
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def _device_key(self, device_id: str) -> dict[str, str]:
        row = self.db.execute(
            "SELECT public_jwk FROM devices WHERE device_id=? AND active=1",
            (device_id,),
        ).fetchone()
        if row is None:
            raise RelayStoreError("device_not_registered_or_revoked")
        return json.loads(row[0])

    def _accept_nonce(self, device_id: str, nonce: str, now: int) -> None:
        if not isinstance(nonce, str) or not nonce or len(nonce) > 128:
            raise RelayStoreError("device_nonce_invalid")
        self.db.execute("DELETE FROM device_nonces WHERE expires_at < ?", (now,))
        try:
            self.db.execute(
                "INSERT INTO device_nonces(device_id,nonce,expires_at) VALUES(?,?,?)",
                (device_id, nonce, now + 300),
            )
        except sqlite3.IntegrityError as exc:
            raise RelayStoreError("device_nonce_replayed") from exc

    def authenticate_device(self, device_id: str, body: dict[str, Any],
                            purpose: str) -> dict[str, str]:
        if not isinstance(body, dict) or not isinstance(body.get("signature"), str):
            raise RelayStoreError("device_proof_invalid")
        jwk = self._device_key(device_id)
        signature = body["signature"]
        import base64
        try:
            signature_bytes = base64.b64decode(signature, validate=True)
        except (ValueError, TypeError) as exc:
            raise RelayStoreError("device_signature_encoding_invalid") from exc
        signed = {key: value for key, value in body.items() if key != "signature"}
        message = purpose.encode("ascii") + b"\n" + json.dumps(
            signed, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")
        if not self.signature_verifier(jwk, message, signature_bytes):
            raise RelayStoreError("device_signature_invalid")
        now = int(self.clock())
        issued_at = body.get("issued_at")
        if type(issued_at) is not int or abs(now - issued_at) > 30:
            raise RelayStoreError("device_proof_expired")
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._rate_limit(device_id, "device_proof", limit=120)
                self._accept_nonce(device_id, body.get("nonce"), now)
                self.db.execute(
                    "UPDATE devices SET last_seen=? WHERE device_id=?",
                    (now, device_id),
                )
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
        return jwk

    def _rate_limit(self, actor: str, action: str, *, limit: int,
                    window_seconds: int = 60) -> None:
        now = int(self.clock())
        self.db.execute(
            "DELETE FROM rate_events WHERE occurred_at < ?",
            (now - window_seconds,),
        )
        count = self.db.execute(
            "SELECT COUNT(*) FROM rate_events WHERE actor=? AND action=? AND occurred_at>=?",
            (actor, action, now - window_seconds),
        ).fetchone()[0]
        if count >= limit:
            raise RelayStoreError("rate_limit_exceeded")
        self.db.execute(
            "INSERT INTO rate_events(actor,action,occurred_at) VALUES(?,?,?)",
            (actor, action, now),
        )

    def _prune_locked(self, now: int) -> None:
        self.db.execute(
            """DELETE FROM relay_requests
               WHERE (status IN ('completed','rejected','expired','interrupted')
                      AND created_at < ?)
                  OR (status IN ('queued','delivered') AND expires_at < ?)""",
            (now - self.retention_seconds, now - self.retention_seconds),
        )
        self.db.execute("DELETE FROM device_nonces WHERE expires_at < ?", (now,))

    def enqueue(self, *, device_id: str, client_id: str, tool: str,
                arguments: dict[str, Any], ttl_seconds: int = 60) -> dict[str, Any]:
        if tool not in _SCOPE_TOOLS:
            raise ValueError("tool_not_supported")
        scope = _SCOPE_TOOLS[tool]
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._prune_locked(int(self.clock()))
                self._rate_limit(client_id, "gateway_enqueue", limit=60)
                self._device_key(device_id)
                allowed = self.db.execute(
                    """SELECT 1 FROM client_scopes s
                       JOIN client_devices d ON d.client_id=s.client_id
                       WHERE s.client_id=? AND s.scope=? AND s.active=1
                         AND d.device_id=? AND d.active=1""",
                    (client_id, scope, device_id),
                ).fetchone()
                if not allowed:
                    raise RelayStoreError("gateway_client_scope_or_device_not_granted")
                pending = self.db.execute(
                    """SELECT COUNT(*) FROM relay_requests
                       WHERE device_id=? AND status IN ('queued','delivered') AND expires_at>?""",
                    (device_id, int(self.clock())),
                ).fetchone()[0]
                if pending >= self.max_pending_per_device:
                    raise RelayStoreError("device_queue_capacity_exceeded")
                request = create_request(
                    device_id=device_id, client_id=client_id, scope=scope,
                    tool=tool, arguments=arguments, ttl_seconds=ttl_seconds,
                    clock=self.clock,
                )
                encoded = request.encode().decode("utf-8")
                self.db.execute(
                    """INSERT INTO relay_requests(
                        request_id,device_id,client_id,scope,envelope,status,created_at,expires_at
                    ) VALUES(?,?,?,?,?,'queued',?,?)""",
                    (request.request_id, device_id, client_id, scope, encoded,
                     int(self.clock()), request.expires_at),
                )
                self.db.execute("COMMIT")
                return request.to_dict()
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def poll(self, device_id: str, body: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(body, dict) or set(body) != {
            "device_id", "issued_at", "nonce", "key_alias", "signature"
        }:
            raise RelayStoreError("poll_proof_fields_invalid")
        if body.get("device_id") != device_id:
            raise RelayStoreError("wrong_device")
        self.authenticate_device(device_id, body, "TERMUX-BRIDGE-POLL/1")
        now = int(self.clock())
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute(
                    "UPDATE relay_requests SET status='expired' WHERE device_id=? AND status IN ('queued','delivered') AND expires_at<=?",
                    (device_id, now),
                )
                row = self.db.execute(
                    """SELECT request_id,envelope FROM relay_requests
                       WHERE device_id=? AND status='queued' AND expires_at>?
                       ORDER BY created_at LIMIT 1""",
                    (device_id, now),
                ).fetchone()
                if row is None:
                    self.db.execute("COMMIT")
                    return {"request": None}
                self.db.execute(
                    "UPDATE relay_requests SET status='delivered',delivered_at=? WHERE request_id=? AND status='queued'",
                    (now, row[0]),
                )
                self.db.execute("COMMIT")
                return {"request": json.loads(row[1])}
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def accept_response(self, device_id: str, body: dict[str, Any]) -> dict[str, bool]:
        if body.get("device_id") != device_id:
            raise RelayStoreError("wrong_device")
        self.authenticate_device(device_id, body, "TERMUX-BRIDGE-RESPONSE/1")
        required = {
            "protocol", "device_id", "client_id", "request_id", "issued_at",
            "nonce", "status", "result", "signature",
        }
        if set(body) != required or body.get("protocol") != "termux-bridge-response/1":
            raise RelayStoreError("response_fields_invalid")
        if body["status"] not in {"completed", "rejected", "interrupted"}:
            raise RelayStoreError("response_status_invalid")
        encoded = json.dumps(
            body["result"], sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        )
        if len(encoded.encode("utf-8")) > self.max_result_bytes:
            raise RelayStoreError("response_result_too_large")
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                row = self.db.execute(
                    """SELECT client_id,status,expires_at FROM relay_requests
                       WHERE request_id=? AND device_id=?""",
                    (body["request_id"], device_id),
                ).fetchone()
                if (row is None or row[0] != body["client_id"] or row[1] != "delivered"
                        or row[2] <= int(self.clock())):
                    raise RelayStoreError("response_request_mismatch")
                self.db.execute(
                    """UPDATE relay_requests SET status=?,result=?
                       WHERE request_id=? AND status='delivered'""",
                    (body["status"], encoded, body["request_id"]),
                )
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
        return {"accepted": True}

    def list_devices_for_client(self, client_id: str) -> list[str]:
        if not isinstance(client_id, str) or not _ID_RE.fullmatch(client_id):
            return []
        with self._lock:
            rows = self.db.execute(
                """SELECT d.device_id FROM client_devices d
                   JOIN devices v ON v.device_id=d.device_id
                   WHERE d.client_id=? AND d.active=1 AND v.active=1
                   ORDER BY d.created_at""",
                (client_id,),
            ).fetchall()
        return [row[0] for row in rows]

    def get_request(self, request_id: str) -> dict[str, Any] | None:
        with self._lock:
            now = int(self.clock())
            self._prune_locked(now)
            self.db.execute(
                """UPDATE relay_requests SET status='expired'
                   WHERE request_id=? AND status IN ('queued','delivered') AND expires_at<=?""",
                (request_id, now),
            )
            row = self.db.execute(
                "SELECT device_id,client_id,status,result,expires_at FROM relay_requests WHERE request_id=?",
                (request_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "device_id": row[0], "client_id": row[1], "status": row[2],
            "result": json.loads(row[3]) if row[3] is not None else None,
            "expires_at": row[4],
        }

    def close(self) -> None:
        with self._lock:
            self.db.close()
