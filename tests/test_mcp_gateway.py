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

    async def test_invalid_token_is_rejected_without_leaking_decoder_details(self):
        class Verifier:
            def verify(self, authorization, *, required_scope):
                raise ValueError("sensitive token decoder details")
        adapter = JwtTokenVerifier(Verifier(), "https://bridge.example/mcp")
        self.assertIsNone(await adapter.verify_token("bad-token"))


if __name__ == "__main__":
    unittest.main()
