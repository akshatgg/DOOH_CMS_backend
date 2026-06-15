"""Password / secret hashing using only the Python stdlib.

No native deps (no bcrypt/argon2). Uses PBKDF2-HMAC-SHA256 with a random salt.
Stored format:  pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>

Reused for both CMS user passwords and API-key secret hashing.
"""

import hashlib
import hmac
import os

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 240_000
_SALT_BYTES = 16


def hash_password(password: str, *, iterations: int = _ITERATIONS) -> str:
    """Hash a plaintext secret into the storable PBKDF2 string."""
    salt = os.urandom(_SALT_BYTES)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{_ALGORITHM}${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time verify a plaintext secret against a stored PBKDF2 string."""
    if not stored:
        return False
    try:
        algorithm, iter_str, salt_hex, hash_hex = stored.split("$")
        if algorithm != _ALGORITHM:
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(dk, expected)
