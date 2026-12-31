"""Password hashing and session tokens, from the standard library."""
import hashlib
import hmac
import secrets
import threading

from .db import Db


# each hash needs 16 MB, and the free server has little to spare
_HASHING = threading.BoundedSemaphore(2)


def _scrypt(password: str, salt: bytes) -> bytes:
    with _HASHING:
        return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def check_password(password: str, stored: str | None) -> bool:
    salt, _, digest = (stored or "").partition("$")
    if not digest:
        _scrypt(password, b"no such user....")  # takes as long as a real check
        return False
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def start_session(db: Db, user_id: int, hours: int) -> str:
    """Returns the token for the cookie. Only its hash is stored."""
    token = secrets.token_urlsafe(32)
    db.new_session(_digest(token), user_id, hours)
    return token


def user_for(db: Db, token: str | None) -> dict | None:
    return db.session_user(_digest(token)) if token else None


def end_session(db: Db, token: str | None) -> None:
    if token:
        db.end_session(_digest(token))
