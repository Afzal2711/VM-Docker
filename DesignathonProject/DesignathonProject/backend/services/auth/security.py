"""Password hashing and signed sign-in tokens, using only the standard library."""

import base64
import hashlib
import hmac
import json
import secrets
import time

from config import settings

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${_b64encode(salt)}${_b64encode(_scrypt(password, salt))}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt, expected = stored.split("$")
        if scheme != "scrypt":
            return False
        return hmac.compare_digest(_scrypt(password, _b64decode(salt)), _b64decode(expected))
    except (ValueError, TypeError):
        return False


def _sign(payload: str) -> str:
    return _b64encode(hmac.new(settings.auth_secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest())


def create_token(user_id: int, now: float | None = None) -> str:
    issued = time.time() if now is None else now
    claims = {"sub": user_id, "exp": int(issued + settings.auth_token_hours * 3600)}
    payload = _b64encode(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    return f"{payload}.{_sign(payload)}"


def read_token(token: str, now: float | None = None) -> int | None:
    """The user id inside a valid, unexpired token, or None."""
    try:
        payload, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(payload)):
            return None
        claims = json.loads(_b64decode(payload))
        current = time.time() if now is None else now
        if int(claims["exp"]) <= current:
            return None
        return int(claims["sub"])
    except (ValueError, TypeError, KeyError, UnicodeError):
        return None
