"""Safely reset Smart Warehouse operational data in Firebase.

Users are always preserved so the administrator can still sign in. The script
is dry-run by default. Applying a reset first writes a JSON backup under the
current Windows user's SmartWarehouse backups folder.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from wms.constants import DEFAULT_CONFIG, DEFAULT_LOCATIONS
from wms.engine import utc_now_iso
from wms.repository import FirestoreWarehouseRepository, create_repository_from_environment


RESET_COLLECTIONS = (
    "container_labels",
    "locations",
    "movements",
    "inventory_history",
    "products",
    "reallocation_tasks",
    "settings",
    "stock_units",
    # Legacy collections are included so old data cannot be migrated back by mistake.
    "products_catalog",
    "warehouse_logs",
)
CONFIRMATION_PHRASE = "RESET-WAREHOUSE-DATA"


def _backup_folder() -> Path:
    local_app_data = os.getenv("LOCALAPPDATA", "").strip()
    base = Path(local_app_data) if local_app_data else Path.home()
    return base / "SmartWarehouse" / "backups"


def _read_documents(db) -> tuple[dict[str, dict[str, dict]], dict[str, int]]:
    backup: dict[str, dict[str, dict]] = {}
    counts: dict[str, int] = {}
    for collection_name in RESET_COLLECTIONS:
        documents = {
            document.id: document.to_dict()
            for document in db.collection(collection_name).stream()
        }
        backup[collection_name] = documents
        counts[collection_name] = len(documents)
    return backup, counts


def _delete_documents(db, backup: dict[str, dict[str, dict]]) -> None:
    references = [
        db.collection(collection_name).document(document_id)
        for collection_name, documents in backup.items()
        for document_id in documents
    ]
    for start in range(0, len(references), 400):
        batch = db.batch()
        for reference in references[start : start + 400]:
            batch.delete(reference)
        batch.commit()


def _create_clean_warehouse(db) -> None:
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["updated_at"] = utc_now_iso()
    db.collection("settings").document("wms_config").set(config)
    batch = db.batch()
    for location in DEFAULT_LOCATIONS:
        clean_location = copy.deepcopy(location)
        clean_location["updated_at"] = utc_now_iso()
        batch.set(
            db.collection("locations").document(clean_location["location_id"]),
            clean_location,
        )
    batch.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Back up and reset the warehouse. Without this flag, only show document counts.",
    )
    parser.add_argument(
        "--confirm",
        default="",
        help=f"Required with --apply. Must be exactly {CONFIRMATION_PHRASE}.",
    )
    args = parser.parse_args()
    load_dotenv(PROJECT_ROOT / ".env")

    if os.getenv("WMS_BACKEND", "").strip().lower() != "firebase":
        raise SystemExit("Set WMS_BACKEND=firebase in .env before running this reset.")
    repository = create_repository_from_environment()
    if not isinstance(repository, FirestoreWarehouseRepository):
        raise SystemExit("The configured repository is not Firestore.")

    backup, counts = _read_documents(repository.db)
    print("Warehouse documents found:")
    for collection_name in RESET_COLLECTIONS:
        print(f"  {collection_name}: {counts[collection_name]}")
    print("  users: PRESERVED")
    print(f"Total documents to reset: {sum(counts.values())}")

    if not args.apply:
        print("Dry run only. No Firebase data was changed.")
        print(
            "To continue, run again with "
            f"--apply --confirm {CONFIRMATION_PHRASE}"
        )
        return 0
    if args.confirm != CONFIRMATION_PHRASE:
        raise SystemExit(
            f"Reset cancelled. --confirm must be exactly {CONFIRMATION_PHRASE}."
        )

    backup_folder = _backup_folder()
    backup_folder.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_folder / f"firebase-warehouse-backup-{timestamp}.json"
    backup_payload = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preserved_collections": ["users"],
        "collections": backup,
    }
    backup_path.write_text(
        json.dumps(backup_payload, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    _delete_documents(repository.db, backup)
    _create_clean_warehouse(repository.db)
    print(f"Backup saved to: {backup_path}")
    print("Firebase warehouse data reset successfully. Users were preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
