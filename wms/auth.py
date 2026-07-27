from __future__ import annotations

import hashlib
import hmac
import os
import re

from .errors import DomainError

_PBKDF2_ITERATIONS = 310_000
_USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,32}$")
ROLES = {"admin", "operator"}


def normalize_username(username: str) -> str:
    return str(username or "").strip().lower()


def validate_username(username: str) -> str:
    normalized = normalize_username(username)
    if not _USERNAME_RE.match(normalized):
        raise DomainError(
            "اسم المستخدم يجب أن يكون 3-32 حرفًا (a-z, 0-9, . _ -).",
            code="INVALID_USERNAME",
        )
    return normalized


def validate_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < 8:
        raise DomainError(
            "كلمة المرور يجب ألا تقل عن 8 أحرف.",
            code="INVALID_PASSWORD",
        )
    return password


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        parts = str(stored_hash or "").split("$")
        if len(parts) == 4 and parts[0] == "pbkdf2_sha256":
            iterations = int(parts[1])
            salt_hex, digest_hex = parts[2], parts[3]
        elif len(parts) == 2:
            # Read hashes created by the interrupted pre-release build.
            iterations = 260_000
            salt_hex, digest_hex = parts
        else:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, AttributeError, TypeError):
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def validate_role(role: str) -> str:
    normalized = str(role or "operator").strip().lower()
    if normalized not in ROLES:
        raise DomainError(
            "الدور يجب أن يكون admin أو operator.",
            code="INVALID_ROLE",
            details={"allowed": sorted(ROLES)},
        )
    return normalized
