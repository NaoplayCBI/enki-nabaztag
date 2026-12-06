"""Local Keycloak JWT verifier for Enki MCP. No token logging."""
import asyncio
import logging
import os
import uuid
import jwt
from mcp.server.auth.provider import AccessToken

ISSUER = os.getenv("ENKI_OAUTH_ISSUER", "http://127.0.0.1:8081/realms/enki")
RESOURCE = os.getenv("ENKI_MCP_RESOURCE", "http://127.0.0.1:8001/mcp")
AUDIENCE = os.getenv("ENKI_OAUTH_AUDIENCE", "enki-mcp")
CLIENT = os.getenv("ENKI_OAUTH_CLIENT", "enki-inspector")
# Fetch signing keys from the trusted local Keycloak, not the public issuer.
# The issuer remains the exact value validated in incoming access tokens.
JWKS = "http://127.0.0.1:8081/realms/enki/protocol/openid-connect/certs"
ROLE = "enki:speak"
LOG = logging.getLogger(__name__)


def reject(reason):
    LOG.warning("MCP authentication rejected: %s", reason)
    return None


class KeycloakVerifier:
    def __init__(self, subjects):
        if isinstance(subjects, str):
            subjects = [subjects]
        self.subjects = frozenset(str(uuid.UUID(value)) for value in subjects)
        if not self.subjects:
            raise ValueError("At least one allowed subject is required")
        self.jwks = jwt.PyJWKClient(
            JWKS, timeout=5
        )

    def _verify(self, token: str):
        if len(token) > 16384:
            return reject("token too large")
        try:
            if jwt.get_unverified_header(token).get("alg") != "RS256":
                return reject("unsupported algorithm")
            key = self.jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token, key.key, algorithms=["RS256"],
                audience=AUDIENCE, issuer=ISSUER,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
            if claims.get("typ") != "Bearer":
                return reject("not an access token")
            if claims.get("azp") != CLIENT:
                return reject("client not allowed")
            if claims.get("sub") not in self.subjects:
                return reject("subject not allowed")
            realm = claims.get("realm_access", {})
            roles = realm.get("roles", []) if isinstance(realm, dict) else []
            if not isinstance(roles, list) or ROLE not in roles:
                return reject("required role missing")
            return AccessToken(token=token, client_id=CLIENT,
                               scopes=claims.get("scope", "").split(),
                               expires_at=int(claims["exp"]),
                               subject=claims["sub"], claims={"iss": ISSUER},
                               resource=RESOURCE)
        except jwt.ExpiredSignatureError:
            return reject("expired token")
        except jwt.InvalidAudienceError:
            return reject("invalid audience")
        except jwt.InvalidIssuerError:
            return reject("invalid issuer")
        except (jwt.PyJWTError, ValueError, TypeError, AttributeError, OSError):
            return reject("invalid token or signing key unavailable")

    async def verify_token(self, token: str):
        return await asyncio.to_thread(self._verify, token)
