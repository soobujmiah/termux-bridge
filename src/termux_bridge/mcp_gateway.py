"""OAuth-protected ChatGPT-facing MCP gateway for the device relay.

The gateway is a resource server, not an authorization server. Configure an
external OAuth 2.1 provider that supports authorization-code + PKCE and the
ChatGPT client identification flow. No embedded password/login server is built.
"""
from __future__ import annotations

import asyncio
import os
import time
from typing import Any

from .crypto import verify_es256_jwk
from .oauth import OAuthResourceServer
from .relay_store import RelayQueue


class JwtTokenVerifier:
    """MCP SDK TokenVerifier adapter around the strict JWT resource verifier."""

    def __init__(self, verifier: OAuthResourceServer, resource_url: str):
        self.verifier = verifier
        self.resource_url = resource_url

    async def verify_token(self, token: str):
        try:
            from mcp.server.auth.provider import AccessToken
            principal = await asyncio.to_thread(
                self.verifier.verify, "Bearer " + token,
                required_scope="bridge.remote",
            )
        except Exception:
            return None
        return AccessToken(
            token=token,
            client_id=principal.subject,
            subject=principal.subject,
            scopes=list(principal.scopes),
            expires_at=principal.expires_at,
            resource=self.resource_url,
            claims={"iss": principal.issuer},
        )


def build_gateway(*, store: RelayQueue, issuer: str, audience: str,
                  jwks_uri: str, resource_url: str, hostname: str):
    try:
        from pydantic import AnyUrl
        from mcp.server.fastmcp import FastMCP
        from mcp.server.auth.settings import AuthSettings
        from mcp.server.auth.middleware.auth_context import get_access_token
        from mcp.server.transport_security import TransportSecuritySettings
    except ImportError as exc:
        raise RuntimeError(
            "Install MCP/OAuth gateway support: pip install 'termux-bridge[mcp,oauth]'"
        ) from exc

    verifier = OAuthResourceServer(
        issuer=issuer,
        audience=audience,
        jwks_uri=jwks_uri,
    )
    token_verifier = JwtTokenVerifier(verifier, resource_url)
    auth = AuthSettings(
        issuer_url=AnyUrl(issuer),
        resource_server_url=AnyUrl(resource_url),
        required_scopes=["bridge.remote"],
        validate_token_resource=False,
    )
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[hostname, hostname + ":443"],
        allowed_origins=["https://chatgpt.com", "https://chat.openai.com"],
    )
    mcp = FastMCP(
        "Termux Bridge",
        instructions=(
            "Remote execution gateway for a paired Native Termux device. "
            "Device-local policy and owner grants are authoritative. "
            "Do not infer that a tool is available unless the device reports it."
        ),
        host="0.0.0.0",
        port=int(os.environ.get("TERMUX_BRIDGE_MCP_PORT", "8787")),
        auth=auth,
        token_verifier=token_verifier,
        transport_security=security,
        json_response=True,
        stateless_http=True,
        max_request_body_size=262144,
    )

    def principal_id() -> str | None:
        token = get_access_token()
        if token is None:
            return None
        subject = getattr(token, "subject", None) or token.client_id
        return subject if isinstance(subject, str) and subject else None

    def authorized_client() -> str:
        client_id = principal_id()
        if client_id is None:
            raise RuntimeError("authenticated_resource_owner_required")
        return client_id

    async def submit_and_wait(client_id: str, device_id: str, tool: str,
                              arguments: dict[str, Any], wait_seconds: int = 75):
        envelope = await asyncio.to_thread(
            store.enqueue,
            device_id=device_id,
            client_id=client_id,
            tool=tool,
            arguments=arguments,
            ttl_seconds=110,
        )
        request_id = envelope["request_id"]
        deadline = time.monotonic() + min(max(wait_seconds, 0), 90)
        while time.monotonic() < deadline:
            record = await asyncio.to_thread(store.get_request, request_id)
            if record is None:
                return {"ok": False, "request_id": request_id, "status": "not_found"}
            if record["client_id"] != client_id:
                return {"ok": False, "request_id": request_id, "status": "not_found"}
            if record["status"] in {"completed", "rejected", "interrupted", "expired"}:
                return {
                    "ok": record["status"] == "completed",
                    "request_id": request_id,
                    "status": record["status"],
                    "result": record["result"],
                }
            await asyncio.sleep(0.75)
        return {
            "ok": False,
            "request_id": request_id,
            "status": "pending",
            "message": "The device has not returned a result yet. Use bridge_request_status to check this request.",
        }

    @mcp.tool()
    async def bridge_identity() -> dict[str, Any]:
        """Show the authenticated account's opaque Bridge client ID for local owner provisioning."""
        token = get_access_token()
        if token is None:
            return {"ok": False, "error": "authentication_required"}
        return {
            "client_id": authorized_client(),
            "issuer": (token.claims or {}).get("iss"),
            "scopes": list(token.scopes),
        }

    @mcp.tool()
    async def bridge_devices() -> dict[str, Any]:
        """List devices explicitly assigned to the authenticated account."""
        client_id = authorized_client()
        devices = await asyncio.to_thread(store.list_devices_for_client, client_id)
        return {"devices": devices}

    @mcp.tool()
    async def bridge_request_status(request_id: str) -> dict[str, Any]:
        """Check a previously submitted request without executing it again."""
        client_id = authorized_client()
        record = await asyncio.to_thread(store.get_request, request_id)
        if record is None or record["client_id"] != client_id:
            return {"ok": False, "status": "not_found"}
        return {
            "ok": record["status"] == "completed",
            "request_id": request_id,
            "status": record["status"],
            "result": record["result"],
        }

    @mcp.tool()
    async def bridge_inspect(device_id: str, wait_seconds: int = 75) -> dict[str, Any]:
        """Inspect the paired Native Termux device using a read-only probe."""
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.inspect", {}, wait_seconds
        )

    @mcp.tool()
    async def bridge_dependency_plan(
        device_id: str, packages: list[str], environment: str = "native",
        wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Preview a Native Termux package plan; this is read-only and never installs."""
        if environment != "native":
            return {
                "ok": False,
                "status": "unsupported",
                "error": "dependency_planning_supports_native_only",
                "executed": False,
            }
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.dependency.plan",
            {"packages": packages, "environment": environment}, wait_seconds,
        )

    @mcp.tool()
    async def bridge_policy_preview(
        device_id: str, operation: str, environment: str,
        target_path: str | None = None, wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Preview the device policy; this never executes the requested operation."""
        args = {"operation": operation, "environment": environment}
        if target_path is not None:
            args["target_path"] = target_path
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.policy.preview", args, wait_seconds
        )

    @mcp.tool()
    async def bridge_terminal_execute(
        device_id: str, command: str, cwd: str | None = None,
        timeout_seconds: float = 30.0, wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Run a bounded Native Termux command; requires both local device Full Access and owner client grants."""
        args: dict[str, Any] = {
            "command": command, "timeout_seconds": timeout_seconds,
        }
        if cwd is not None:
            args["cwd"] = cwd
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.terminal.execute", args, wait_seconds
        )

    @mcp.tool()
    async def bridge_terminal_session_start(
        device_id: str, cwd: str | None = None, wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Start a persistent interactive Native Termux shell session."""
        args = {"cwd": cwd} if cwd is not None else {}
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.terminal.session.start", args, wait_seconds
        )

    @mcp.tool()
    async def bridge_terminal_session_write(
        device_id: str, session_id: str, data: str, wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Write text or a command to an existing persistent shell session."""
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.terminal.session.write",
            {"session_id": session_id, "data": data}, wait_seconds,
        )

    @mcp.tool()
    async def bridge_terminal_session_read(
        device_id: str, session_id: str, wait_seconds: float = 0.0,
        max_bytes: int = 65536, request_wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Read bounded output from a persistent shell session."""
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.terminal.session.read",
            {"session_id": session_id, "wait_seconds": wait_seconds, "max_bytes": max_bytes},
            request_wait_seconds,
        )

    @mcp.tool()
    async def bridge_terminal_session_close(
        device_id: str, session_id: str, wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """Close a Bridge-owned persistent shell session."""
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.terminal.session.close",
            {"session_id": session_id}, wait_seconds,
        )

    @mcp.tool()
    async def bridge_terminal_session_list(
        device_id: str, wait_seconds: int = 75,
    ) -> dict[str, Any]:
        """List Bridge-owned persistent shell sessions."""
        return await submit_and_wait(
            authorized_client(), device_id, "bridge.terminal.session.list", {}, wait_seconds
        )

    return mcp


def main() -> int:
    import uvicorn
    from .crypto import verify_es256_jwk
    resource_url = os.environ.get("TERMUX_BRIDGE_MCP_RESOURCE_URL")
    issuer = os.environ.get("TERMUX_BRIDGE_OAUTH_ISSUER")
    audience = os.environ.get("TERMUX_BRIDGE_OAUTH_AUDIENCE")
    jwks_uri = os.environ.get("TERMUX_BRIDGE_OAUTH_JWKS_URI")
    database = os.environ.get("TERMUX_BRIDGE_RELAY_DB")
    tls_key = os.environ.get("TERMUX_BRIDGE_TLS_KEY")
    tls_cert = os.environ.get("TERMUX_BRIDGE_TLS_CERT")
    if not all((resource_url, issuer, audience, jwks_uri, database, tls_key, tls_cert)):
        raise RuntimeError(
            "Configure MCP_RESOURCE_URL, OAUTH_ISSUER, OAUTH_AUDIENCE, "
            "OAUTH_JWKS_URI, RELAY_DB, TLS_KEY and TLS_CERT."
        )
    if not resource_url.startswith("https://") or not jwks_uri.startswith("https://"):
        raise RuntimeError("MCP resource URL and JWKS URL must use HTTPS.")
    from urllib.parse import urlsplit
    hostname = urlsplit(resource_url).hostname
    if not hostname:
        raise RuntimeError("MCP resource URL hostname is invalid.")
    store = RelayQueue(database, signature_verifier=verify_es256_jwk)
    mcp = build_gateway(
        store=store, issuer=issuer, audience=audience,
        jwks_uri=jwks_uri, resource_url=resource_url, hostname=hostname,
    )
    app = mcp.streamable_http_app()
    uvicorn.run(
        app,
        host=os.environ.get("TERMUX_BRIDGE_BIND", "0.0.0.0"),
        port=int(os.environ.get("TERMUX_BRIDGE_MCP_PORT", "8787")),
        ssl_keyfile=tls_key,
        ssl_certfile=tls_cert,
        log_level="warning",
        access_log=False,
    )
    return 0
