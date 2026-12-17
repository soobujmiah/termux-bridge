import unittest

from termux_bridge.oauth import OAuthResourceServer, OAuthTokenError


class FakeJWT:
    def __init__(self, claims=None, error=None):
        self.claims = claims or {
            "sub": "account-123", "iss": "https://issuer.example/",
            "aud": "https://bridge.example", "exp": 2000, "iat": 1000,
            "scope": "bridge.inspect bridge.policy.preview",
        }
        self.error = error
        self.calls = []

    def decode(self, token, key, **kwargs):
        self.calls.append((token, key, kwargs))
        if self.error:
            raise self.error
        return self.claims


class FakeJwks:
    def get_signing_key_from_jwt(self, token):
        return type("SigningKey", (), {"key": "verified-public-key"})()


class OAuthResourceServerTests(unittest.TestCase):
    def make_verifier(self, jwt=None):
        module = jwt or FakeJWT()
        verifier = OAuthResourceServer(
            issuer="https://issuer.example/",
            audience="https://bridge.example",
            jwks_uri="https://issuer.example/.well-known/jwks.json",
            jwt_module=module,
            jwks_client_factory=FakeJwks,
        )
        return verifier, module

    def test_valid_token_returns_subject_and_scopes(self):
        verifier, jwt = self.make_verifier()
        principal = verifier.verify(
            "Bearer signed-token", required_scope="bridge.inspect"
        )
        self.assertEqual(principal.subject, "account-123")
        self.assertEqual(principal.scopes, (
            "bridge.inspect", "bridge.policy.preview"
        ))
        self.assertEqual(jwt.calls[0][1], "verified-public-key")
        self.assertEqual(jwt.calls[0][2]["audience"], "https://bridge.example")
        self.assertEqual(jwt.calls[0][2]["issuer"], "https://issuer.example/")

    def test_scope_is_required_and_not_inferred(self):
        verifier, _ = self.make_verifier()
        with self.assertRaisesRegex(OAuthTokenError, "scope_not_granted"):
            verifier.verify("Bearer signed-token", required_scope="bridge.terminal.execute")

    def test_invalid_signature_or_expiry_is_generic_failure(self):
        verifier, _ = self.make_verifier(FakeJWT(error=ValueError("signature mismatch")))
        with self.assertRaisesRegex(OAuthTokenError, "invalid_or_expired"):
            verifier.verify("Bearer signed-token")

    def test_subject_and_scope_claims_are_validated(self):
        verifier, _ = self.make_verifier(FakeJWT(claims={
            "sub": "", "iss": "https://issuer.example",
            "aud": "https://bridge.example", "exp": 2000, "iat": 1000,
            "scope": "bridge.inspect",
        }))
        with self.assertRaisesRegex(OAuthTokenError, "subject_invalid"):
            verifier.verify("Bearer signed-token")

    def test_bearer_token_is_required(self):
        verifier, _ = self.make_verifier()
        with self.assertRaisesRegex(OAuthTokenError, "required"):
            verifier.verify("signed-token")

    def test_only_https_issuer_and_jwks_are_accepted(self):
        with self.assertRaises(ValueError):
            OAuthResourceServer(
                issuer="http://issuer.example",
                audience="bridge",
                jwks_uri="https://issuer.example/jwks",
            )


if __name__ == "__main__":
    unittest.main()
