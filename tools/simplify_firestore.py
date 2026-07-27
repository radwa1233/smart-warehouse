"""Simplify existing Firebase product and movement documents.

Dry-run is the default. Use --apply only after reviewing the displayed counts.
The migration:
1. puts each product's current units in a clear inventory section;
2. normalizes movement_type to IN, OUT, and RETRIEVE where applicable;
3. preserves technical movement names in wms_movement_type;
4. groups box prices and financial effects in readable inventory history maps.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from wms.repository import (
    FirestoreWarehouseRepository,
    create_repository_from_environment,
    decode_inventory_history_document,
    decode_product_document,
    encode_inventory_history_document,
    encode_product_document,
)


DISPLAY_NAMES = {
    "RECEIVE": "IN",
    "SHIP": "OUT",
    "RETURN": "RETRIEVE",
    "PUTAWAY": "STORE",
    "MOVE": "MOVE",
    "PICK": "PICK",
    "COUNT": "COUNT",
    "ADJUST": "ADJUST",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the simplified schema. Without this flag, only show counts.",
    )
    args = parser.parse_args()
    load_dotenv()

    if os.getenv("WMS_BACKEND", "").strip().lower() != "firebase":
        raise SystemExit("Set WMS_BACKEND=firebase in .env before running this migration.")
    repository = create_repository_from_environment()
    if not isinstance(repository, FirestoreWarehouseRepository):
        raise SystemExit("The configured repository is not Firestore.")

    product_changes: list[tuple[object, dict]] = []
    product_collection = repository.db.collection(repository.COLLECTIONS["products"])
    for document in product_collection.stream():
        current = document.to_dict() or {}
        simplified = encode_product_document(decode_product_document(current) or {})
        if current != simplified:
            product_changes.append((document.reference, simplified))

    movement_changes: list[tuple[object, dict]] = []
    movement_collection = repository.db.collection(repository.COLLECTIONS["movements"])
    for document in movement_collection.stream():
        movement = document.to_dict() or {}
        current = str(movement.get("movement_type", "")).strip().upper()
        technical = str(movement.get("wms_movement_type", "")).strip().upper()
        if not technical and current in DISPLAY_NAMES:
            technical = current
        display = str(
            movement.get("operation_type")
            or DISPLAY_NAMES.get(technical)
            or current
        ).strip().upper()
        if not display:
            continue
        update = {"movement_type": display, "operation_type": display}
        if technical:
            update["wms_movement_type"] = technical
        if any(movement.get(key) != value for key, value in update.items()):
            movement_changes.append((document.reference, update))

    history_changes: list[tuple[object, dict]] = []
    history_collection = repository.db.collection(
        repository.COLLECTIONS["inventory_history"]
    )
    for document in history_collection.stream():
        current = document.to_dict() or {}
        current.setdefault("history_id", document.id)
        simplified = encode_inventory_history_document(
            decode_inventory_history_document(current) or {}
        )
        if current != simplified:
            history_changes.append((document.reference, simplified))

    action = "Updating" if args.apply else "Would update"
    print(f"{action} {len(product_changes)} product document(s).")
    print(f"{action} {len(movement_changes)} movement document(s).")
    print(f"{action} {len(history_changes)} inventory history document(s).")
    if not args.apply:
        print("Run again with --apply to write these changes.")
        return 0

    operations = [
        ("set", reference, payload)
        for reference, payload in product_changes
    ] + [
        ("update", reference, payload)
        for reference, payload in movement_changes
    ] + [
        ("set", reference, payload)
        for reference, payload in history_changes
    ]
    for start in range(0, len(operations), 400):
        batch = repository.db.batch()
        for action_name, reference, payload in operations[start : start + 400]:
            if action_name == "set":
                batch.set(reference, payload)
            else:
                batch.update(reference, payload)
        batch.commit()
    print("Firebase documents simplified successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
