import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

PBKDF2_ITERATIONS = 260_000
SESSION_DAYS = 7
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,28}[A-Za-z0-9]$")

# Precomputed dummy hash so failed lookups take similar time to real ones
_DUMMY_SALT = b"air-index-dummy!"
_DUMMY_HASH = hashlib.pbkdf2_hmac("sha256", b"dummy-password", _DUMMY_SALT, PBKDF2_ITERATIONS).hex()


def validate_username(raw_username: str) -> str:
    username = re.sub(r"\s+", " ", (raw_username or "").strip())
    if len(username) < 2 or len(username) > 30 or not USERNAME_PATTERN.match(username):
        raise ValueError("Username must be 2-30 characters (letters, numbers, spaces, ., _, -).")
    return username


def validate_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    if len(password) > 128:
        raise ValueError("Password must be 128 characters or fewer.")
    return password


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, TypeError):
        return False

    computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()
    return hmac.compare_digest(computed, expected_hex)


def burn_password_check(password: str) -> None:
    computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _DUMMY_SALT, PBKDF2_ITERATIONS).hex()
    hmac.compare_digest(computed, _DUMMY_HASH)


def generate_session_token() -> tuple[str, str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    expires_at = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
    return raw_token, token_hash, expires_at


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
