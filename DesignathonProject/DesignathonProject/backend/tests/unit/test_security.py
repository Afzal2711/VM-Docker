"""Password hashing and sign-in tokens."""

import time

import pytest

from config import settings
from services.auth import security


class TestPasswordHashing:
    def test_hash_verifies_with_the_same_password(self):
        stored = security.hash_password("correct horse battery staple")
        assert security.verify_password("correct horse battery staple", stored)

    def test_wrong_password_is_rejected(self):
        stored = security.hash_password("correct horse battery staple")
        assert not security.verify_password("Correct horse battery staple", stored)

    def test_hashes_are_salted(self):
        assert security.hash_password("same") != security.hash_password("same")

    def test_hash_does_not_contain_the_password(self):
        assert "s3cret-value" not in security.hash_password("s3cret-value")

    @pytest.mark.parametrize("stored", ["", "plain-text", "md5$abc$def", "scrypt$only-two", "scrypt$!!$!!"])
    def test_malformed_or_foreign_hashes_never_verify(self, stored):
        assert not security.verify_password("anything", stored)


class TestTokens:
    def test_round_trip_returns_the_user_id(self):
        assert security.read_token(security.create_token(42)) == 42

    def test_expired_token_is_rejected(self):
        issued = time.time() - settings.auth_token_hours * 3600 - 1
        assert security.read_token(security.create_token(7, now=issued)) is None

    def test_token_is_valid_until_expiry(self):
        issued = time.time()
        token = security.create_token(7, now=issued)
        assert security.read_token(token, now=issued + settings.auth_token_hours * 3600 - 1) == 7

    def test_tampered_payload_is_rejected(self):
        token = security.create_token(1)
        payload, signature = token.split(".")
        forged = security._b64encode(b'{"sub":2,"exp":9999999999}')
        assert security.read_token(f"{forged}.{signature}") is None
        assert security.read_token(f"{payload}.{signature}") == 1

    def test_tampered_signature_is_rejected(self):
        payload, signature = security.create_token(1).split(".")
        flipped = ("A" if signature[0] != "A" else "B") + signature[1:]
        assert security.read_token(f"{payload}.{flipped}") is None

    def test_token_signed_with_another_secret_is_rejected(self):
        payload = security._b64encode(b'{"sub":1,"exp":9999999999}')
        import hashlib
        import hmac

        signature = security._b64encode(hmac.new(b"attacker", payload.encode(), hashlib.sha256).digest())
        assert security.read_token(f"{payload}.{signature}") is None

    @pytest.mark.parametrize("token", ["", "abc", "a.b.c", ".", "not-base64.%%%", "e30.e30"])
    def test_garbage_tokens_are_rejected(self, token):
        assert security.read_token(token) is None
