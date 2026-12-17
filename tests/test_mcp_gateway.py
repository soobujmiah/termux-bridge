import importlib.util
import unittest

from termux_bridge.mcp_gateway import JwtTokenVerifier
from termux_bridge.oauth import OAuthPrincipal


@unittest.skipUnless(importlib.util.find_spec("mcp"), "optional MCP SDK is not installed")
class McpGatewayTests(unittest.IsolatedAsyncioTestCase):
    async def test_jwt_verifier_maps_verified_subject_to_mcp_access_token(self):
        class Verifier:
            def verify(self, authorization, *, required_scope):
                self.authorization = authorization
                self.required_scope = required_scope
                return OAuthPrincipal(
                    subject="owner-subject",
                    issuer="https://identity.example",
                    scopes=("bridge.remote", "profile"),
                    expires_at=2000,
                )

        verifier = Verifier()
        adapter = JwtTokenVerifier(verifier, "https://bridge.example/mcp")
        token = await adapter.verify_token("signed.jwt.token")
        self.assertEqual(verifier.authorization, "Bearer signed.jwt.token")
        self.assertEqual(verifier.required_scope, "bridge.remote")
        self.assertEqual(token.client_id, "owner-subject")
        self.assertEqual(token.subject, "owner-subject")
        self.assertEqual(token.scopes, ["bridge.remote", "profile"])
        self.assertEqual(token.resource, "https://bridge.example/mcp")
        self.assertEqual(token.expires_at, 2000)


    async def test_gateway_builds_oauth_protected_streamable_http_app(self):
        import tempfile
        from pathlib import Path
        from termux_bridge.mcp_gateway import build_gateway
        from termux_bridge.relay_store import RelayQueue

        with tempfile.TemporaryDirectory() as directory:
            store = RelayQueue(
                Path(directory) / "relay.sqlite3",
                signature_verifier=lambda *args: True,
            )
            try:
                server = build_gateway(
                    store=store,
                    issuer="https://identity.example/",
                    audience="https://bridge.example/mcp",
                    jwks_uri="https://identity.example/.well-known/jwks.json",
                    resource_url="https://bridge.example/mcp",
                    hostname="bridge.example",
                )
                from mcp.server.transport_security import TransportSecuritySettings
                app = server.streamable_http_app(
                    host="0.0.0.0",
                    json_response=True,
                    stateless_http=True,
                    max_request_body_size=262144,
                    transport_security=TransportSecuritySettings(
                        enable_dns_rebinding_protection=True,
                        allowed_hosts=["bridge.example", "bridge.example:443"],
                        allowed_origins=["https://chatgpt.com", "https://chat.openai.com"],
                    ),
                )
                paths = {route.path for route in app.routes if hasattr(route, "path")}
                self.assertIn("/mcp", paths)
                self.assertTrue(any("oauth-protected-resource" in path for path in paths))
            finally:
                store.close()

    async def test_invalid_token_is_rejected_without_leaking_decoder_details(self):
        class Verifier:
            def verify(self, authorization, *, required_scope):
                raise ValueError("sensitive token decoder details")
        adapter = JwtTokenVerifier(Verifier(), "https://bridge.example/mcp")
        self.assertIsNone(await adapter.verify_token("bad-token"))


if __name__ == "__main__":
    unittest.main()
