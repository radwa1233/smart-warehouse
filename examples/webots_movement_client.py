"""Small Webots-side adapter for the Smart Warehouse API.

Set WMS_SERVER_URL, WMS_API_KEY, and WMS_EQUIPMENT_ID on the robot controller,
then call scan_and_record for normal Box In, Box Out, or Retrieve operations.
"""

from __future__ import annotations

import os
import uuid

import requests

SERVER_URL = os.getenv("WMS_SERVER_URL", "http://127.0.0.1:5000")
API_KEY = os.getenv("WMS_API_KEY", "")
EQUIPMENT_ID = os.getenv("WMS_EQUIPMENT_ID", "ROBOT-01")


def _headers() -> dict:
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["X-WMS-API-Key"] = API_KEY
    return headers


def resolve_qr(qr_code: str) -> dict:
    response = requests.post(
        f"{SERVER_URL}/api/scan/resolve",
        json={"qr_code": qr_code},
        headers=_headers(),
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def record_box_operation(
    unit_id: str,
    operation_type: str,
    *,
    reason: str = "",
) -> dict:
    """Record IN, OUT, or RETURN after the robot resolves the box QR."""
    payload = {
        "operation_id": f"ROBOT-{uuid.uuid4().hex}",
        "operation_type": operation_type.upper(),
        "unit_id": unit_id,
        "source": "ROBOT_API",
        "operator_id": EQUIPMENT_ID,
    }
    if reason:
        payload["reason"] = reason
    response = requests.post(
        f"{SERVER_URL}/api/simple-operations",
        json=payload,
        headers=_headers(),
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def scan_and_record(qr_code: str, operation_type: str, *, reason: str = "") -> dict:
    """Resolve a signed QR, then record the requested warehouse operation."""
    resolved = resolve_qr(qr_code)
    return record_box_operation(
        resolved["entity_id"],
        operation_type,
        reason=reason,
    )


def record_move(unit_id: str, target_location_id: str, quantity: float) -> dict:
    response = requests.post(
        f"{SERVER_URL}/api/movements",
        json={
            "event_id": f"ROBOT-{uuid.uuid4().hex}",
            "movement_type": "MOVE",
            "unit_id": unit_id,
            "quantity": quantity,
            "to_location_id": target_location_id,
            "source": "ROBOT_API",
            "operator_id": EQUIPMENT_ID,
        },
        headers=_headers(),
        timeout=10,
    )
    response.raise_for_status()
    return response.json()
