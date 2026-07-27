"""Safely copy legacy warehouse_logs/products_catalog into the new WMS schema.

The script is dry-run by default. It never deletes or edits legacy collections.
Use --apply only after reviewing the printed summary and taking a Firestore backup.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import os
from collections import defaultdict
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest_id(prefix: str, value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:16].upper()
    return f"{prefix}-{digest}"


def parse_legacy_code(code: str, explicit_type: str | None = None) -> tuple[str, str, str]:
    text = str(code or "").strip()
    movement_type = str(explicit_type or "").strip().upper()
    identity = text
    if identity.endswith("-IN"):
        identity = identity[:-3]
        movement_type = movement_type or "IN"
    elif identity.endswith("-OUT"):
        identity = identity[:-4]
        movement_type = movement_type or "OUT"
    if movement_type not in {"IN", "OUT"}:
        movement_type = "IN"
    sku = identity.split("-SN", 1)[0] if "-SN" in identity else identity
    return identity or "UNKNOWN", sku or "UNKNOWN", movement_type


def build_migration(legacy_logs: list[dict]) -> dict:
    sorted_logs = sorted(
        (copy.deepcopy(item) for item in legacy_logs),
        key=lambda item: str(item.get("timestamp", "")),
    )
    balances: dict[str, float] = defaultdict(float)
    balance_metadata: dict[str, dict] = {}
    movement_counts: dict[str, int] = defaultdict(int)
    movements: list[dict] = []
    conflicts: list[dict] = []

    for index, log in enumerate(sorted_logs):
        identity, sku, legacy_type = parse_legacy_code(
            log.get("qr_code", ""),
            log.get("type"),
        )
        key = identity if "-SN" in identity else sku
        delta = 1 if legacy_type == "IN" else -1
        balances[key] += delta
        movement_counts[sku] += 1
        if legacy_type == "IN" or key not in balance_metadata:
            balance_metadata[key] = {
                "identity": identity,
                "sku": sku,
                "zone": str(log.get("zone") or "UNASSIGNED").strip(),
                "tracking_type": "CONTAINER" if "-SN" in identity else "QUANTITY",
            }
        if balances[key] < 0:
            conflicts.append(
                {
                    "kind": "NEGATIVE_LEGACY_BALANCE",
                    "identity": identity,
                    "sku": sku,
                    "balance": balances[key],
                    "legacy_index": index,
                }
            )
        unit_id = digest_id("LEGACY-UNIT", key)
        location_id = digest_id("LEGACY-LOC", balance_metadata[key]["zone"])
        movements.append(
            {
                "event_id": digest_id("LEGACY-EVT", f"{index}|{log.get('qr_code')}|{log.get('timestamp')}"),
                "movement_type": "RECEIVE" if legacy_type == "IN" else "SHIP",
                "sku": sku,
                "unit_id": unit_id,
                "result_unit_id": unit_id,
                "quantity": 1,
                "from_location_id": None if legacy_type == "IN" else location_id,
                "to_location_id": location_id if legacy_type == "IN" else None,
                "stock_delta": delta,
                "source": str(log.get("source") or "LEGACY_IMPORT"),
                "reason": "Imported from warehouse_logs",
                "operator_id": "",
                "config_version": 1,
                "occurred_at": str(log.get("timestamp") or now_iso()),
                "created_at": now_iso(),
                "legacy_qr_code": log.get("qr_code"),
            }
        )

    locations: dict[str, dict] = {}
    units: list[dict] = []
    products: dict[str, dict] = {}
    for key, raw_balance in balances.items():
        quantity = max(0, raw_balance)
        metadata = balance_metadata[key]
        sku = metadata["sku"]
        if raw_balance > 1 and metadata["tracking_type"] == "CONTAINER":
            conflicts.append(
                {
                    "kind": "CONTAINER_BALANCE_ABOVE_ONE",
                    "identity": metadata["identity"],
                    "sku": sku,
                    "balance": raw_balance,
                }
            )
        if quantity <= 0:
            continue
        location_id = digest_id("LEGACY-LOC", metadata["zone"])
        location = locations.setdefault(
            location_id,
            {
                "location_id": location_id,
                "name": f"Legacy: {metadata['zone']}",
                "location_type": "STORAGE",
                "zone": metadata["zone"],
                "aisle": "",
                "rack": "",
                "level": "",
                "bin": "",
                "capacity_units": 0,
                "current_units": 0,
                "capacity_weight": 0,
                "current_weight": 0,
                "capacity_volume": 0,
                "current_volume": 0,
                "travel_rank": 999,
                "abc_classes": ["A", "B", "C"],
                "active": True,
                "created_at": now_iso(),
                "updated_at": now_iso(),
            },
        )
        location["current_units"] += quantity
        units.append(
            {
                "unit_id": digest_id("LEGACY-UNIT", key),
                "sku": sku,
                "tracking_type": metadata["tracking_type"],
                "quantity": quantity,
                "status": "AVAILABLE",
                "location_id": location_id,
                "lot_number": "",
                "expiry_date": "",
                "serial_number": metadata["identity"] if "-SN" in metadata["identity"] else "",
                "parent_unit_id": "",
                "legacy_identity": metadata["identity"],
                "created_at": now_iso(),
                "updated_at": now_iso(),
            }
        )
        product = products.setdefault(
            sku,
            {
                "sku": sku,
                "name": sku,
                "tracking_type": metadata["tracking_type"],
                "safety_stock": 2,
                "fixed_location_id": "",
                "weight_class": "MEDIUM",
                "unit_weight": 0,
                "unit_volume": 0,
                "on_hand": 0,
                "available": 0,
                "movement_count": movement_counts[sku],
                "abc_class": "C",
                "created_at": now_iso(),
                "updated_at": now_iso(),
            },
        )
        product["on_hand"] += quantity
        product["available"] += quantity

    for location in locations.values():
        location["capacity_units"] = max(100, location["current_units"] * 2)

    return {
        "products": list(products.values()),
        "locations": list(locations.values()),
        "stock_units": units,
        "movements": movements,
        "conflicts": conflicts,
        "summary": {
            "legacy_logs": len(legacy_logs),
            "products": len(products),
            "locations": len(locations),
            "stock_units": len(units),
            "movements": len(movements),
            "conflicts": len(conflicts),
        },
    }


def create_firestore_client():
    import firebase_admin
    from firebase_admin import credentials, firestore

    if not firebase_admin._apps:
        path = os.getenv("FIREBASE_SERVICE_ACCOUNT", "").strip()
        if path:
            firebase_admin.initialize_app(credentials.Certificate(path))
        else:
            firebase_admin.initialize_app(credentials.ApplicationDefault())
    return firestore.client()


def write_migration(db, migration: dict) -> None:
    operations: list[tuple[str, str, dict]] = []
    mapping = {
        "products": ("products", "sku"),
        "locations": ("locations", "location_id"),
        "stock_units": ("stock_units", "unit_id"),
        "movements": ("movements", "event_id"),
    }
    for key, (collection_name, id_field) in mapping.items():
        for document in migration[key]:
            operations.append((collection_name, document[id_field], document))

    for start in range(0, len(operations), 400):
        batch = db.batch()
        for collection_name, document_id, document in operations[start : start + 400]:
            batch.set(
                db.collection(collection_name).document(document_id),
                document,
                merge=True,
            )
        batch.commit()
    db.collection("settings").document("legacy_migration").set(
        {
            "status": "COMPLETED",
            "completed_at": now_iso(),
            "summary": migration["summary"],
            "conflicts": migration["conflicts"][:100],
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the generated documents. Without this flag the script is dry-run only.",
    )
    args = parser.parse_args()
    db = create_firestore_client()
    legacy_logs = [snapshot.to_dict() for snapshot in db.collection("warehouse_logs").stream()]
    migration = build_migration(legacy_logs)
    print("Migration summary:")
    for key, value in migration["summary"].items():
        print(f"  {key}: {value}")
    if migration["conflicts"]:
        print("Conflicts require review before trusting imported balances:")
        for conflict in migration["conflicts"][:20]:
            print(f"  {conflict}")
    if not args.apply:
        print("Dry-run complete. No data was written. Re-run with --apply after backup and review.")
        return
    write_migration(db, migration)
    print("Migration completed. Legacy collections were not modified or deleted.")


if __name__ == "__main__":
    main()
