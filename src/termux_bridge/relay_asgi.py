"""Minimal ASGI relay API. ChatGPT OAuth/MCP gateway is a separate trusted service."""
from __future__ import annotations

import hmac
import json
import re
from typing import Any, Callable

from .relay_store import RelayQueue, RelayStoreError

_MAX_BODY = 1_048_576
_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class RelayAsgiApp:
    def __init__(self, store: RelayQueue, *, admin_token: str,
                 gateway_token: str, allow_http_loopback: bool = False):
        if not isinstance(admin_token, str) or len(admin_token) < 32:
            raise ValueError("admin_token_must_be_at_least_32_characters")
        if not isinstance(gateway_token, str) or len(gateway_token) < 32:
            raise ValueError("gateway_token_must_be_at_least_32_characters")
        self.store = store
        self.admin_token = admin_token
        self.gateway_token = gateway_token
        self.allow_http_loopback = allow_http_loopback

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return
        if scope.get("scheme") != "https":
            client = scope.get("client") or ("", 0)
            if not (
                self.allow_http_loopback
                and client[0] in {"127.0.0.1", "::1", "localhost"}
            ):
                await self._respond(send, 400, {"error": "https_required"})
                return
        method = scope.get("method", "GET").upper()
        path = scope.get("path", "")
        headers = {
            key.decode("latin1").lower(): value.decode("latin1")
            for key, value in scope.get("headers", [])
        }
        try:
            if method == "POST":
                body = await self._read_json(receive, headers)
            else:
                body = None
            if path == "/health" and method == "GET":
                await self._respond(send, 200, {"status": "ok"})
                return
            if path == "/v1/admin/devices" and method == "POST":
                self._require_token(headers, self.admin_token)
                if set(body) != {"device_id", "public_jwk"}:
                    raise ValueError("admin_device_fields_invalid")
                self.store.register_device(body["device_id"], body["public_jwk"])
                await self._respond(send, 201, {"registered": True})
                return
            if path == "/v1/admin/clients" and method == "POST":
                self._require_token(headers, self.admin_token)
                if set(body) != {"client_id", "device_id", "scopes"}:
                    raise ValueError("admin_client_fields_invalid")
                self.store.grant_client(
                    body["client_id"], body["scopes"], device_id=body["device_id"]
                )
                await self._respond(send, 201, {"granted": True})
                return
            parts = [part for part in path.split("/") if part]
            if len(parts) == 5 and parts[:3] == ["v1", "admin", "devices"] and parts[4] == "revoke" and method == "POST":
                self._require_token(headers, self.admin_token)
                changed = self.store.revoke_device(parts[3])
                await self._respond(send, 200, {"revoked": changed})
                return
            if len(parts) == 5 and parts[:3] == ["v1", "admin", "clients"] and parts[4] == "revoke" and method == "POST":
                self._require_token(headers, self.admin_token)
                changed = self.store.revoke_client(parts[3])
                await self._respond(send, 200, {"revoked": changed})
                return
            if path == "/v1/gateway/requests" and method == "POST":
                self._require_token(headers, self.gateway_token)
                if set(body) - {"device_id", "client_id", "tool", "arguments", "ttl_seconds"}:
                    raise ValueError("gateway_request_fields_invalid")
                if not {"device_id", "client_id", "tool"} <= set(body):
                    raise ValueError("gateway_request_fields_missing")
                envelope = self.store.enqueue(
                    device_id=body["device_id"],
                    client_id=body["client_id"],
                    tool=body["tool"],
                    arguments=body.get("arguments", {}),
                    ttl_seconds=body.get("ttl_seconds", 60),
                )
                await self._respond(send, 202, {"request": envelope})
                return
            if len(parts) == 4 and parts[:3] == ["v1", "gateway", "requests"] and method == "GET":
                self._require_token(headers, self.gateway_token)
                result = self.store.get_request(parts[3])
                if result is None:
                    await self._respond(send, 404, {"error": "request_not_found"})
                else:
                    await self._respond(send, 200, result)
                return
            if len(parts) == 4 and parts[:2] == ["v1", "devices"] and parts[3] == "poll" and method == "POST":
                result = self.store.poll(parts[2], body)
                await self._respond(send, 200, result)
                return
            if len(parts) == 4 and parts[:2] == ["v1", "devices"] and parts[3] == "responses" and method == "POST":
                result = self.store.accept_response(parts[2], body)
                await self._respond(send, 200, result)
                return
            await self._respond(send, 404, {"error": "not_found"})
        except PermissionError:
            await self._respond(send, 401, {"error": "unauthorized"})
        except RelayStoreError as exc:
            code = str(exc)
            status = 403 if any(word in code for word in ("revoked", "not_granted", "signature_invalid")) else 409
            await self._respond(send, status, {"error": code})
        except (ValueError, TypeError, KeyError):
            await self._respond(send, 400, {"error": "invalid_request"})
        except Exception:
            await self._respond(send, 500, {"error": "internal_error"})

    @staticmethod
    def _require_token(headers: dict[str, str], expected: str) -> None:
        value = headers.get("authorization", "")
        if not value.startswith("Bearer ") or not hmac.compare_digest(value[7:], expected):
            raise PermissionError("unauthorized")

    @staticmethod
    async def _read_json(receive, headers: dict[str, str]) -> dict[str, Any]:
        if headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("content_type_invalid")
        chunks = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                raise ValueError("client_disconnected")
            if message["type"] != "http.request":
                continue
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > _MAX_BODY:
                raise ValueError("request_body_too_large")
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        def no_duplicate_keys(pairs):
            value = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError("duplicate_json_key")
                value[key] = item
            return value

        def reject_constant(_value):
            raise ValueError("non_finite_json_number")
        data = json.loads(
            b"".join(chunks).decode("utf-8"),
            object_pairs_hook=no_duplicate_keys,
            parse_constant=reject_constant,
        )
        if not isinstance(data, dict):
            raise ValueError("json_object_required")
        return data

    @staticmethod
    async def _respond(send, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(
            payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        ).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(raw)).encode("ascii")),
                (b"cache-control", b"no-store"),
                (b"x-content-type-options", b"nosniff"),
            ],
        })
        await send({"type": "http.response.body", "body": raw})


def create_app(*, database_path: str,
               admin_token: str, gateway_token: str,
               signature_verifier: Callable[[dict[str, str], bytes, bytes], bool] | None = None,
               allow_http_loopback: bool = False) -> RelayAsgiApp:
    if signature_verifier is None:
        from .crypto import verify_es256_jwk
        signature_verifier = verify_es256_jwk
    store = RelayQueue(database_path, signature_verifier=signature_verifier)
    return RelayAsgiApp(
        store, admin_token=admin_token, gateway_token=gateway_token,
        allow_http_loopback=allow_http_loopback,
    )


def main() -> int:
    import os
    try:
        import uvicorn
    except ImportError as exc:
        raise RuntimeError(
            "Install relay server support: pip install 'termux-bridge[relay-server]'"
        ) from exc
    database = os.environ.get("TERMUX_BRIDGE_RELAY_DB")
    admin_token = os.environ.get("TERMUX_BRIDGE_ADMIN_TOKEN")
    gateway_token = os.environ.get("TERMUX_BRIDGE_GATEWAY_TOKEN")
    tls_key = os.environ.get("TERMUX_BRIDGE_TLS_KEY")
    tls_cert = os.environ.get("TERMUX_BRIDGE_TLS_CERT")
    if not database or not admin_token or not gateway_token:
        raise RuntimeError(
            "Set TERMUX_BRIDGE_RELAY_DB, TERMUX_BRIDGE_ADMIN_TOKEN, "
            "and TERMUX_BRIDGE_GATEWAY_TOKEN before starting the relay."
        )
    if not tls_key or not tls_cert:
        raise RuntimeError(
            "TLS is mandatory: set TERMUX_BRIDGE_TLS_KEY and TERMUX_BRIDGE_TLS_CERT."
        )
    app = create_app(
        database_path=database,
        admin_token=admin_token,
        gateway_token=gateway_token,
    )
    uvicorn.run(app, host=os.environ.get("TERMUX_BRIDGE_BIND", "127.0.0.1"),
                port=int(os.environ.get("TERMUX_BRIDGE_PORT", "8766")),
                ssl_keyfile=tls_key,
                ssl_certfile=tls_cert,
                log_level="warning", access_log=False)
    return 0
