"""JWT verification tests with real RSA signatures and mocked JWKS lookup."""
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt

from auth_config import allowed_subjects
from mcp_auth import KeycloakVerifier, ISSUER, AUDIENCE, CLIENT, ROLE

SUBJECT = "11111111-1111-4111-8111-111111111111"


class TestKeycloakVerifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.verifier = KeycloakVerifier(SUBJECT)
        self.lookup = patch.object(
            self.verifier.jwks, "get_signing_key_from_jwt",
            return_value=SimpleNamespace(key=self.key.public_key()),
        )
        self.lookup.start()
        self.addCleanup(self.lookup.stop)
        now = int(time.time())
        self.claims = {
            "iss": ISSUER, "aud": AUDIENCE, "azp": CLIENT,
            "sub": SUBJECT, "iat": now - 1, "exp": now + 300,
            "typ": "Bearer", "scope": "openid",
            "realm_access": {"roles": [ROLE]},
        }

    def token(self, changes=None, key=None):
        return jwt.encode({**self.claims, **(changes or {})},
                          key or self.key, algorithm="RS256",
                          headers={"kid": "test-key"})

    def test_valid(self):
        result = self.verifier._verify(self.token())
        self.assertIsNotNone(result)
        self.assertEqual(result.client_id, CLIENT)

    def test_family_subjects(self):
        second = "22222222-2222-4222-8222-222222222222"
        outsider = "33333333-3333-4333-8333-333333333333"
        verifier = KeycloakVerifier(allowed_subjects(multiple=f"{SUBJECT}, {second}"))
        with patch.object(verifier.jwks, "get_signing_key_from_jwt",
                          return_value=SimpleNamespace(key=self.key.public_key())):
            for subject in (SUBJECT, second):
                result = verifier._verify(self.token({"sub": subject}))
                self.assertIsNotNone(result)
                self.assertEqual(result.subject, subject)
            self.assertIsNone(verifier._verify(self.token({"sub": outsider})))
            self.assertIsNone(verifier._verify(self.token({"sub": second, "realm_access": {"roles": []}})))

    def test_allowlist_configuration(self):
        self.assertEqual(allowed_subjects(legacy=SUBJECT), frozenset({SUBJECT}))
        self.assertEqual(allowed_subjects(multiple=SUBJECT), frozenset({SUBJECT}))
        for legacy, multiple in (("", ""), (SUBJECT, SUBJECT),
                                 ("", SUBJECT + ","), ("", "invalid")):
            with self.subTest(legacy=legacy, multiple=multiple), self.assertRaises(ValueError):
                allowed_subjects(legacy, multiple)

    def test_multiple_audiences(self):
        self.assertIsNotNone(self.verifier._verify(
            self.token({"aud": [AUDIENCE, "account"]})))

    def test_bad_claims(self):
        for changes in [
            {"iss": "https://wrong.invalid"},
            {"aud": "other"},
            {"azp": "other"},
            {"sub": "other"},
            {"typ": "ID"},
            {"realm_access": {"roles": []}},
            {"realm_access": {"roles": ROLE}},
            {"exp": int(time.time()) - 10},
            {"iat": int(time.time()) + 600},
        ]:
            with self.subTest(changes=changes):
                self.assertIsNone(self.verifier._verify(self.token(changes)))

    def test_wrong_signature(self):
        self.assertIsNone(self.verifier._verify(self.token(key=self.other_key)))

    def test_malformed(self):
        self.assertIsNone(self.verifier._verify("invalid-token"))

    def test_wrong_algorithm(self):
        token = jwt.encode(self.claims, "x" * 32, algorithm="HS256")
        self.assertIsNone(self.verifier._verify(token))

    def test_missing_expiration(self):
        del self.claims["exp"]
        self.assertIsNone(self.verifier._verify(self.token()))

    def test_jwks_unavailable(self):
        with patch.object(self.verifier.jwks, "get_signing_key_from_jwt",
                          side_effect=jwt.PyJWKClientError("unavailable")):
            self.assertIsNone(self.verifier._verify(self.token()))


if __name__ == "__main__":
    unittest.main()
