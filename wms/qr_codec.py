from __future__ import annotations

import base64
import hashlib
import hmac
import re

from .errors import DomainError

QR_VERSION = "WMS1"
ENTITY_TO_CODE = {
    "PRODUCT": "P",
    "STOCK_UNIT": "U",
    "CONTAINER": "C",
    "LOCATION": "L",
}
CODE_TO_ENTITY = {value: key for key, value in ENTITY_TO_CODE.items()}
SAFE_ID = re.compile(r"^[A-Za-z0-9._:-]{1,96}$")


def _validate_entity(entity_type: str, entity_id: str) -> tuple[str, str]:
    normalized_type = str(entity_type or "").strip().upper()
    normalized_id = str(entity_id or "").strip()
    if normalized_type not in ENTITY_TO_CODE:
        raise DomainError(
            "نوع الـQR غير مدعوم.",
            code="INVALID_QR_ENTITY_TYPE",
            details={"allowed": sorted(ENTITY_TO_CODE)},
        )
    if not SAFE_ID.fullmatch(normalized_id):
        raise DomainError(
            "معرّف الـQR غير صالح.",
            code="INVALID_QR_ENTITY_ID",
        )
    return normalized_type, normalized_id


class QRCodec:
    """Short signed QR payloads that never contain location or stock state."""

    def __init__(self, secret: str) -> None:
        if not secret or len(secret) < 16:
            raise ValueError("WMS_QR_SECRET must contain at least 16 characters.")
        self._secret = secret.encode("utf-8")

    def encode(self, entity_type: str, entity_id: str) -> str:
        normalized_type, normalized_id = _validate_entity(entity_type, entity_id)
        body = f"{QR_VERSION}|{ENTITY_TO_CODE[normalized_type]}|{normalized_id}"
        signature = hmac.new(
            self._secret,
            body.encode("utf-8"),
            hashlib.sha256,
        ).digest()[:12]
        token = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
        return f"{body}|{token}"

    def decode(self, payload: str) -> dict:
        text = str(payload or "").strip()
        parts = text.split("|")
        if len(parts) != 4 or parts[0] != QR_VERSION:
            raise DomainError(
                "صيغة الـQR غير صحيحة أو قديمة.",
                code="INVALID_QR_FORMAT",
            )
        _, entity_code, entity_id, supplied_signature = parts
        entity_type = CODE_TO_ENTITY.get(entity_code)
        if not entity_type:
            raise DomainError("نوع الـQR غير معروف.", code="INVALID_QR_ENTITY_TYPE")
        _validate_entity(entity_type, entity_id)

        body = "|".join(parts[:3])
        expected = hmac.new(
            self._secret,
            body.encode("utf-8"),
            hashlib.sha256,
        ).digest()[:12]
        expected_signature = base64.urlsafe_b64encode(expected).decode("ascii").rstrip("=")
        if not hmac.compare_digest(expected_signature, supplied_signature):
            raise DomainError(
                "توقيع الـQR غير صحيح.",
                code="INVALID_QR_SIGNATURE",
                status_code=403,
            )
        return {
            "version": QR_VERSION,
            "entity_type": entity_type,
            "entity_id": entity_id,
        }
