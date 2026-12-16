"""JWT resource-server verification for an external OAuth 2.1 provider.

The authorization-code/PKCE and CIMD client-identification flows belong to a
maintained identity provider. This module verifies access tokens only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class OAuthTokenError(RuntimeError):
    """An access token failed resource-server validation."""


@dataclass(frozen=True)
class OAuthPrincipal:
    subject: str
    issuer: str
    scopes: tuple[str, ...]
    expires_at: int


class OAuthResourceServer:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_uri: str,
        algorithms: tuple[str, ...] = ("RS256", "ES256"),
        leeway_seconds: int = 30,
        jwks_cache_seconds: int = 300,
        jwt_module: Any | None = None,
        jwks_client_factory=None,
    ):
        if not issuer.startswith("https://") or not audience or not jwks_uri.startswith("https://"):
            raise ValueError("oauth_issuer_audience_and_jwks_must_be_configured")
        if not algorithms or any(item not in {"RS256", "ES256"} for item in algorithms):
            raise ValueError("oauth_algorithms_not_allowed")
        if leeway_seconds < 0 or leeway_seconds > 120:
            raise ValueError("oauth_clock_leeway_invalid")
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self.jwks_uri = jwks_uri
        self.algorithms = algorithms
        self.leeway_seconds = leeway_seconds
        self.jwks_cache_seconds = jwks_cache_seconds
        self._jwt = jwt_module
        self._jwks_factory = jwks_client_factory

    def _dependencies(self):
        jwt_module = self._jwt
        factory = self._jwks_factory
        if jwt_module is None or factory is None:
            try:
                import jwt as jwt_module
                from jwt import PyJWKClient
            except ImportError as exc:
                raise RuntimeError(
                    "Install OAuth verification support: pip install 'termux-bridge[oauth]'"
                ) from exc
            factory = lambda: PyJWKClient(
                self.jwks_uri, cache_jwk_set=True,
                lifespan=self.jwks_cache_seconds,
            )
        return jwt_module, factory

    def verify(self, authorization: str, *, required_scope: str | None = None) -> OAuthPrincipal:
        if not isinstance(authorization, str) or not authorization.startswith("Bearer "):
            raise OAuthTokenError("bearer_token_required")
        token = authorization[7:].strip()
        if not token or len(token) > 16_384:
            raise OAuthTokenError("bearer_token_invalid")
        jwt_module, factory = self._dependencies()
        try:
            client = factory()
            signing_key = client.get_signing_key_from_jwt(token)
            claims = jwt_module.decode(
                token,
                signing_key.key,
                algorithms=list(self.algorithms),
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.leeway_seconds,
                options={"require": ["exp", "iat", "iss", "sub", "aud"]},
            )
        except Exception as exc:
            # Never surface decoder details or token fragments to callers/logs.
            raise OAuthTokenError("access_token_invalid_or_expired") from exc
        subject = claims.get("sub")
        expiry = claims.get("exp")
        raw_scope = claims.get("scope", "")
        if not isinstance(subject, str) or not subject or len(subject) > 128:
            raise OAuthTokenError("access_token_subject_invalid")
        if type(expiry) is not int:
            raise OAuthTokenError("access_token_expiry_invalid")
        if isinstance(raw_scope, str):
            scopes = tuple(sorted(set(raw_scope.split())))
        elif isinstance(raw_scope, list) and all(isinstance(item, str) for item in raw_scope):
            scopes = tuple(sorted(set(raw_scope)))
        else:
            raise OAuthTokenError("access_token_scope_invalid")
        if required_scope is not None and required_scope not in scopes:
            raise OAuthTokenError("scope_not_granted")
        return OAuthPrincipal(subject, self.issuer, scopes, expiry)
