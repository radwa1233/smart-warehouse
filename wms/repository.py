from __future__ import annotations

import copy
import base64
import json
import os
import threading
from typing import ClassVar, Protocol

from .constants import DEFAULT_CONFIG, DEFAULT_LOCATIONS, SYSTEM_LOCATIONS
from .engine import build_movement_plan, utc_now_iso
from .errors import DomainError


def encode_product_document(product: dict) -> dict:
    """Store user-entered fields plus a clear current-inventory summary."""
    document = {
        "sku": product["sku"],
        "name": product.get("name", product["sku"]),
        "units_per_box": int(product.get("units_per_box", 1) or 1),
        "purchase_price_per_box": product.get("purchase_price_per_box", 0),
        "selling_price_per_box": product.get("selling_price_per_box", 0),
        "safety_stock": product.get("safety_stock", 0),
        "lead_time_days": int(product.get("lead_time_days", 7) or 7),
        "inventory": {
            "units_in_warehouse": product.get("on_hand", 0),
            "units_available": product.get("available", 0),
        },
    }
    fixed_location_id = str(product.get("fixed_location_id", "")).strip()
    if fixed_location_id:
        document["fixed_location_id"] = fixed_location_id

    system_generated = {
        "schema_version": 2,
        "tracking_type": product.get("tracking_type", "CONTAINER"),
        "serials": {
            "last": int(product.get("last_container_serial", 0) or 0),
            "labels_generated": int(product.get("generated_label_count", 0) or 0),
        },
        "activity": {
            "movements": int(product.get("movement_count", 0) or 0),
            "outbound_movements": int(product.get("outbound_movement_count", 0) or 0),
            "outbound_units": product.get("outbound_units_total", 0),
            "abc_class": product.get("abc_class", "C"),
        },
        "updated_at": product.get("updated_at", ""),
    }
    unit_weight = product.get("unit_weight", 0)
    unit_volume = product.get("unit_volume", 0)
    weight_class = product.get("weight_class", "MEDIUM")
    if unit_weight or unit_volume or weight_class != "MEDIUM":
        system_generated["physical"] = {
            "unit_weight": unit_weight,
            "unit_volume": unit_volume,
            "weight_class": weight_class,
        }
    document["system_generated"] = system_generated
    return document


def decode_product_document(document: dict | None) -> dict | None:
    """Read both the compact schema and legacy flat product documents."""
    if document is None:
        return None
    product = copy.deepcopy(document)
    inventory = product.pop("inventory", {})
    system_generated = product.pop("system_generated", None)
    if not isinstance(system_generated, dict):
        if isinstance(inventory, dict):
            product["on_hand"] = inventory.get(
                "units_in_warehouse",
                product.get("on_hand", 0),
            )
            product["available"] = inventory.get(
                "units_available",
                product.get("available", 0),
            )
        return product

    serials = system_generated.get("serials", {})
    # "stock" is kept as a read fallback for documents written by v21 and older.
    stock = system_generated.get("stock", {})
    activity = system_generated.get("activity", {})
    physical = system_generated.get("physical", {})
    product.update(
        {
            "fixed_location_id": product.get("fixed_location_id", ""),
            "purchase_price_per_box": product.get("purchase_price_per_box", 0),
            "selling_price_per_box": product.get("selling_price_per_box", 0),
            "tracking_type": system_generated.get("tracking_type", "CONTAINER"),
            "last_container_serial": int(serials.get("last", 0) or 0),
            "generated_label_count": int(serials.get("labels_generated", 0) or 0),
            "on_hand": inventory.get(
                "units_in_warehouse",
                stock.get("on_hand", 0),
            ),
            "available": inventory.get(
                "units_available",
                stock.get("available", 0),
            ),
            "movement_count": int(activity.get("movements", 0) or 0),
            "outbound_movement_count": int(activity.get("outbound_movements", 0) or 0),
            "outbound_units_total": activity.get("outbound_units", 0),
            "abc_class": activity.get("abc_class", "C"),
            "unit_weight": physical.get("unit_weight", 0),
            "unit_volume": physical.get("unit_volume", 0),
            "weight_class": physical.get("weight_class", "MEDIUM"),
            "updated_at": system_generated.get("updated_at", ""),
        }
    )
    return product


def encode_inventory_history_document(history: dict) -> dict:
    """Group one box operation into small, readable Firestore sections."""
    purchase_price = history.get("purchase_price_per_box", 0)
    selling_price = history.get("selling_price_per_box", 0)
    history_id = str(
        history.get("history_id") or history.get("event_id") or ""
    ).strip()
    if not history_id:
        raise ValueError("inventory history requires history_id or event_id")
    document = {
        "history_id": history_id,
        "operation_type": history.get("operation_type", ""),
        "sku": history.get("sku", ""),
        "box_id": history.get("unit_id", ""),
        "quantity": history.get("quantity", 0),
        "balance_after": history.get("balance_after", 0),
        "box_snapshot": {
            "box_count": history.get("box_count", 0),
            "units_per_box": history.get("units_per_box", 1),
            "purchase_price": purchase_price,
            "selling_price": selling_price,
            "profit_per_box": float(selling_price or 0) - float(purchase_price or 0),
            "margin_percent": history.get("margin_percent", 0),
        },
        "financial_effect": {
            "inventory_value": history.get("inventory_value_effect", 0),
            "sales": history.get("sales_effect", 0),
            "cost": history.get("cost_effect", 0),
            "profit": history.get("profit_effect", 0),
        },
        "occurred_at": history.get("occurred_at", ""),
    }
    locations = {
        "from": history.get("from_location_id"),
        "to": history.get("to_location_id"),
    }
    if any(value for value in locations.values()):
        document["locations"] = locations
    operator_id = str(history.get("operator_id", "")).strip()
    reason = str(history.get("reason", "")).strip()
    if operator_id:
        document["operator_id"] = operator_id
    if reason:
        document["reason"] = reason
    return document


def decode_inventory_history_document(document: dict | None) -> dict | None:
    """Read the readable history schema and legacy flat history documents."""
    if document is None:
        return None
    history = copy.deepcopy(document)
    snapshot = history.pop("box_snapshot", None)
    financial = history.pop("financial_effect", None)
    locations = history.pop("locations", None)
    if not isinstance(snapshot, dict):
        return history

    history_id = history.get("history_id", history.get("event_id", ""))
    operation_type = history.get("operation_type", "")
    quantity = history.get("quantity", 0)
    purchase_price = snapshot.get("purchase_price", 0)
    selling_price = snapshot.get("selling_price", 0)
    units_per_box = max(1, int(snapshot.get("units_per_box", 1) or 1))
    financial = financial if isinstance(financial, dict) else {}
    locations = locations if isinstance(locations, dict) else {}
    history.update(
        {
            "history_id": history_id,
            "event_id": history_id,
            "unit_id": history.pop("box_id", ""),
            "box_count": snapshot.get("box_count", 0),
            "units_per_box": units_per_box,
            "purchase_price_per_box": purchase_price,
            "selling_price_per_box": selling_price,
            "purchase_price_per_unit": float(purchase_price or 0) / units_per_box,
            "selling_price_per_unit": float(selling_price or 0) / units_per_box,
            "margin_percent": snapshot.get("margin_percent", 0),
            "inventory_value_effect": financial.get("inventory_value", 0),
            "sales_effect": financial.get("sales", 0),
            "cost_effect": financial.get("cost", 0),
            "profit_effect": financial.get("profit", 0),
            "from_location_id": locations.get("from"),
            "to_location_id": locations.get("to"),
            "in_quantity": quantity if operation_type == "IN" else 0,
            "out_quantity": quantity if operation_type == "OUT" else 0,
            "retrieved_quantity": quantity if operation_type == "RETRIEVE" else 0,
            "operator_id": history.get("operator_id", ""),
            "reason": history.get("reason", ""),
            "created_at": history.get("occurred_at", ""),
        }
    )
    return history


class WarehouseRepository(Protocol):
    def get_config(self) -> dict: ...
    def list_products(self) -> list[dict]: ...
    def get_product(self, sku: str) -> dict | None: ...
    def save_product(self, product: dict) -> dict: ...
    def reserve_container_labels(
        self,
        sku: str,
        count: int,
        batch_id: str,
    ) -> list[dict]: ...
    def get_container_label(self, container_id: str) -> dict | None: ...
    def list_locations(self) -> list[dict]: ...
    def get_location(self, location_id: str) -> dict | None: ...
    def save_location(self, location: dict) -> dict: ...
    def save_locations(self, locations: list[dict]) -> list[dict]: ...
    def save_config_and_locations(self, config: dict, locations: list[dict]) -> dict: ...
    def list_stock_units(self) -> list[dict]: ...
    def get_stock_unit(self, unit_id: str) -> dict | None: ...
    def process_movement(self, command: dict) -> dict: ...
    def list_movements(self, limit: int = 50) -> list[dict]: ...
    def list_inventory_history(self, limit: int = 200) -> list[dict]: ...
    def save_configuration(
        self,
        config: dict,
        product_updates: list[dict],
        tasks: list[dict],
        location_updates: list[dict] | None = None,
    ) -> dict: ...
    def list_reallocation_tasks(self, status: str | None = None) -> list[dict]: ...
    def get_reallocation_task(self, task_id: str) -> dict | None: ...
    def complete_reallocation_task(self, task_id: str, movement_event_id: str) -> dict: ...
    def set_config_status(self, status: str) -> dict: ...
    def get_user(self, username: str) -> dict | None: ...
    def save_user(self, user: dict) -> dict: ...
    def list_users(self) -> list[dict]: ...


class InMemoryWarehouseRepository:
    """Thread-safe repository for local demos and deterministic unit tests."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.config["updated_at"] = utc_now_iso()
        self.products: dict[str, dict] = {}
        self.locations = {
            location["location_id"]: copy.deepcopy(location)
            for location in DEFAULT_LOCATIONS
        }
        self.stock_units: dict[str, dict] = {}
        self.movements: dict[str, dict] = {}
        self.inventory_history: dict[str, dict] = {}
        self.tasks: dict[str, dict] = {}
        self.container_labels: dict[str, dict] = {}
        self.users: dict[str, dict] = {}

    def get_config(self) -> dict:
        with self._lock:
            return copy.deepcopy(self.config)

    def get_user(self, username: str) -> dict | None:
        with self._lock:
            user = self.users.get(username)
            return copy.deepcopy(user) if user else None

    def save_user(self, user: dict) -> dict:
        with self._lock:
            self.users[user["username"]] = copy.deepcopy(user)
            return copy.deepcopy(user)

    def list_users(self) -> list[dict]:
        with self._lock:
            return sorted(
                (copy.deepcopy(item) for item in self.users.values()),
                key=lambda item: item.get("username", ""),
            )

    def list_products(self) -> list[dict]:
        with self._lock:
            return sorted(
                (copy.deepcopy(item) for item in self.products.values()),
                key=lambda item: item["sku"],
            )

    def get_product(self, sku: str) -> dict | None:
        with self._lock:
            product = self.products.get(sku)
            return copy.deepcopy(product) if product else None

    def save_product(self, product: dict) -> dict:
        with self._lock:
            self.products[product["sku"]] = copy.deepcopy(product)
            return copy.deepcopy(product)

    def reserve_container_labels(
        self,
        sku: str,
        count: int,
        batch_id: str,
    ) -> list[dict]:
        with self._lock:
            product = self.products.get(sku)
            if not product:
                raise DomainError(
                    "المنتج غير موجود.",
                    code="PRODUCT_NOT_FOUND",
                    status_code=404,
                )
            start = int(product.get("last_container_serial", 0) or 0) + 1
            end = start + count - 1
            width = max(6, len(str(end)))
            if len(f"{sku}-SN{'9' * width}") > 96:
                raise DomainError(
                    "كود المنتج طويل ولا يسمح بإضافة رقم الصندوق.",
                    code="CONTAINER_ID_TOO_LONG",
                )
            now = utc_now_iso()
            labels = []
            for serial in range(start, end + 1):
                container_id = f"{sku}-SN{serial:0{width}d}"
                label = {
                    "container_id": container_id,
                    "sku": sku,
                    "serial_number": serial,
                    "units_per_box": int(product.get("units_per_box", 1) or 1),
                    "batch_id": batch_id,
                    "status": "GENERATED",
                    "created_at": now,
                }
                self.container_labels[container_id] = copy.deepcopy(label)
                labels.append(label)
            product["last_container_serial"] = end
            product["generated_label_count"] = int(
                product.get("generated_label_count", 0) or 0
            ) + count
            product["updated_at"] = now
            return copy.deepcopy(labels)

    def get_container_label(self, container_id: str) -> dict | None:
        with self._lock:
            label = self.container_labels.get(container_id)
            return copy.deepcopy(label) if label else None

    def list_locations(self) -> list[dict]:
        with self._lock:
            return sorted(
                (copy.deepcopy(item) for item in self.locations.values()),
                key=lambda item: (item.get("location_type", ""), item["location_id"]),
            )

    def get_location(self, location_id: str) -> dict | None:
        with self._lock:
            location = self.locations.get(location_id)
            return copy.deepcopy(location) if location else None

    def save_location(self, location: dict) -> dict:
        with self._lock:
            self.locations[location["location_id"]] = copy.deepcopy(location)
            return copy.deepcopy(location)

    def save_locations(self, locations: list[dict]) -> list[dict]:
        with self._lock:
            for location in locations:
                self.locations[location["location_id"]] = copy.deepcopy(location)
            return copy.deepcopy(locations)

    def save_config_and_locations(self, config: dict, locations: list[dict]) -> dict:
        """Persist a small configuration migration without touching tasks."""
        with self._lock:
            for location in locations:
                self.locations[location["location_id"]] = copy.deepcopy(location)
            self.config = copy.deepcopy(config)
            return copy.deepcopy(self.config)

    def list_stock_units(self) -> list[dict]:
        with self._lock:
            return sorted(
                (copy.deepcopy(item) for item in self.stock_units.values()),
                key=lambda item: item.get("updated_at", ""),
                reverse=True,
            )

    def get_stock_unit(self, unit_id: str) -> dict | None:
        with self._lock:
            unit = self.stock_units.get(unit_id)
            return copy.deepcopy(unit) if unit else None

    def process_movement(self, command: dict) -> dict:
        with self._lock:
            event_id = command["event_id"]
            if event_id in self.movements:
                return {
                    "movement": copy.deepcopy(self.movements[event_id]),
                    "duplicate": True,
                }

            source_unit = self.stock_units.get(command.get("unit_id", ""))
            sku = command.get("sku") or (source_unit or {}).get("sku")
            source_location = self.locations.get((source_unit or {}).get("location_id", ""))
            destination_location = self.locations.get(command.get("to_location_id", ""))
            state = {
                "config": self.config,
                "product": self.products.get(sku),
                "source_unit": source_unit,
                "source_location": source_location,
                "destination_location": destination_location,
            }
            plan = build_movement_plan(state, command)

            for unit in plan["unit_updates"]:
                existing = self.stock_units.get(unit["unit_id"])
                if (
                    existing
                    and not source_unit
                    and unit["unit_id"] == command.get("unit_id")
                ):
                    raise DomainError(
                        "معرّف وحدة المخزون مستخدم بالفعل.",
                        code="STOCK_UNIT_ALREADY_EXISTS",
                        status_code=409,
                    )
                if (
                    existing
                    and source_unit
                    and unit["unit_id"] not in {source_unit["unit_id"]}
                ):
                    raise DomainError(
                        "معرّف وحدة التقسيم مستخدم بالفعل.",
                        code="STOCK_UNIT_ALREADY_EXISTS",
                        status_code=409,
                    )

            self.products[plan["product"]["sku"]] = copy.deepcopy(plan["product"])
            for unit in plan["unit_updates"]:
                self.stock_units[unit["unit_id"]] = copy.deepcopy(unit)
            for location in plan["location_updates"]:
                self.locations[location["location_id"]] = copy.deepcopy(location)
            self.movements[event_id] = copy.deepcopy(plan["movement"])
            history = plan.get("inventory_history")
            if history:
                self.inventory_history[history["history_id"]] = copy.deepcopy(history)
            return {
                "movement": copy.deepcopy(plan["movement"]),
                "units": copy.deepcopy(plan["unit_updates"]),
                "duplicate": False,
            }

    def list_movements(self, limit: int = 50) -> list[dict]:
        with self._lock:
            ordered = sorted(
                self.movements.values(),
                key=lambda item: item.get("occurred_at", ""),
                reverse=True,
            )
            return copy.deepcopy(ordered[: max(1, min(limit, 200))])

    def list_inventory_history(self, limit: int = 200) -> list[dict]:
        with self._lock:
            ordered = sorted(
                self.inventory_history.values(),
                key=lambda item: item.get("occurred_at", ""),
                reverse=True,
            )
            return copy.deepcopy(ordered[: max(1, min(limit, 1000))])

    def save_configuration(
        self,
        config: dict,
        product_updates: list[dict],
        tasks: list[dict],
        location_updates: list[dict] | None = None,
    ) -> dict:
        with self._lock:
            for task in self.tasks.values():
                if task.get("status") == "PENDING":
                    task["status"] = "CANCELLED"
                    task["completed_at"] = utc_now_iso()
            for product in product_updates:
                self.products[product["sku"]] = copy.deepcopy(product)
            for task in tasks:
                self.tasks[task["task_id"]] = copy.deepcopy(task)
            for location in location_updates or []:
                self.locations[location["location_id"]] = copy.deepcopy(location)
            self.config = copy.deepcopy(config)
            return copy.deepcopy(self.config)

    def list_reallocation_tasks(self, status: str | None = None) -> list[dict]:
        with self._lock:
            tasks = self.tasks.values()
            if status:
                tasks = [item for item in tasks if item.get("status") == status]
            return sorted(
                (copy.deepcopy(item) for item in tasks),
                key=lambda item: item.get("created_at", ""),
                reverse=True,
            )

    def get_reallocation_task(self, task_id: str) -> dict | None:
        with self._lock:
            task = self.tasks.get(task_id)
            return copy.deepcopy(task) if task else None

    def complete_reallocation_task(self, task_id: str, movement_event_id: str) -> dict:
        with self._lock:
            task = self.tasks.get(task_id)
            if not task:
                raise DomainError("مهمة النقل غير موجودة.", code="TASK_NOT_FOUND", status_code=404)
            task["status"] = "COMPLETED"
            task["movement_event_id"] = movement_event_id
            task["completed_at"] = utc_now_iso()
            return copy.deepcopy(task)

    def set_config_status(self, status: str) -> dict:
        with self._lock:
            self.config["status"] = status
            self.config["updated_at"] = utc_now_iso()
            return copy.deepcopy(self.config)


class FirestoreWarehouseRepository:
    COLLECTIONS: ClassVar[dict[str, str]] = {
        "config": "settings",
        "products": "products",
        "locations": "locations",
        "stock_units": "stock_units",
        "movements": "movements",
        "inventory_history": "inventory_history",
        "tasks": "reallocation_tasks",
        "container_labels": "container_labels",
        "users": "users",
    }

    def __init__(self, db, firestore_module) -> None:
        self.db = db
        self.firestore = firestore_module
        self._bootstrap()

    def _config_ref(self):
        return self.db.collection(self.COLLECTIONS["config"]).document("wms_config")

    @staticmethod
    def _doc_data(snapshot) -> dict | None:
        return snapshot.to_dict() if snapshot and snapshot.exists else None

    def _bootstrap(self) -> None:
        config_ref = self._config_ref()
        if not config_ref.get().exists:
            config = copy.deepcopy(DEFAULT_CONFIG)
            config["updated_at"] = utc_now_iso()
            config_ref.set(config)
        locations = self.db.collection(self.COLLECTIONS["locations"])
        if not next(locations.limit(1).stream(), None):
            batch = self.db.batch()
            for location in SYSTEM_LOCATIONS:
                batch.set(locations.document(location["location_id"]), copy.deepcopy(location))
            batch.commit()

    def get_config(self) -> dict:
        data = self._doc_data(self._config_ref().get())
        return data or copy.deepcopy(DEFAULT_CONFIG)

    def get_user(self, username: str) -> dict | None:
        return self._doc_data(
            self.db.collection(self.COLLECTIONS["users"]).document(username).get()
        )

    def save_user(self, user: dict) -> dict:
        self.db.collection(self.COLLECTIONS["users"]).document(user["username"]).set(user)
        return copy.deepcopy(user)

    def list_users(self) -> list[dict]:
        return sorted(
            (doc.to_dict() for doc in self.db.collection(self.COLLECTIONS["users"]).stream()),
            key=lambda item: item.get("username", ""),
        )

    def list_products(self) -> list[dict]:
        return sorted(
            (
                decode_product_document(doc.to_dict())
                for doc in self.db.collection(self.COLLECTIONS["products"]).stream()
            ),
            key=lambda item: item["sku"],
        )

    def get_product(self, sku: str) -> dict | None:
        return decode_product_document(
            self._doc_data(
                self.db.collection(self.COLLECTIONS["products"]).document(sku).get()
            )
        )

    def save_product(self, product: dict) -> dict:
        self.db.collection(self.COLLECTIONS["products"]).document(product["sku"]).set(
            encode_product_document(product)
        )
        return product

    def reserve_container_labels(
        self,
        sku: str,
        count: int,
        batch_id: str,
    ) -> list[dict]:
        product_ref = self.db.collection(self.COLLECTIONS["products"]).document(sku)
        transaction = self.db.transaction()
        firestore = self.firestore

        @firestore.transactional
        def reserve_range(txn):
            snapshot = product_ref.get(transaction=txn)
            if not snapshot.exists:
                raise DomainError(
                    "المنتج غير موجود.",
                    code="PRODUCT_NOT_FOUND",
                    status_code=404,
                )
            product = decode_product_document(snapshot.to_dict())
            start = int(product.get("last_container_serial", 0) or 0) + 1
            end = start + count - 1
            width = max(6, len(str(end)))
            if len(f"{sku}-SN{'9' * width}") > 96:
                raise DomainError(
                    "كود المنتج طويل ولا يسمح بإضافة رقم الصندوق.",
                    code="CONTAINER_ID_TOO_LONG",
                )
            now = utc_now_iso()
            product["last_container_serial"] = end
            product["generated_label_count"] = int(
                product.get("generated_label_count", 0) or 0
            ) + count
            product["updated_at"] = now
            txn.set(product_ref, encode_product_document(product))
            return {
                "start": start,
                "end": end,
                "width": width,
                "units_per_box": int(product.get("units_per_box", 1) or 1),
                "created_at": now,
            }

        reservation = reserve_range(transaction)
        labels = []
        operations = []
        collection = self.db.collection(self.COLLECTIONS["container_labels"])
        for serial in range(reservation["start"], reservation["end"] + 1):
            container_id = f"{sku}-SN{serial:0{reservation['width']}d}"
            label = {
                "container_id": container_id,
                "sku": sku,
                "serial_number": serial,
                "units_per_box": reservation["units_per_box"],
                "batch_id": batch_id,
                "status": "GENERATED",
                "created_at": reservation["created_at"],
            }
            labels.append(label)
            operations.append(("set", collection.document(container_id), label))
        self._commit_operations(operations)
        return labels

    def get_container_label(self, container_id: str) -> dict | None:
        return self._doc_data(
            self.db.collection(self.COLLECTIONS["container_labels"])
            .document(container_id)
            .get()
        )

    def list_locations(self) -> list[dict]:
        return sorted(
            (doc.to_dict() for doc in self.db.collection(self.COLLECTIONS["locations"]).stream()),
            key=lambda item: (item.get("location_type", ""), item["location_id"]),
        )

    def get_location(self, location_id: str) -> dict | None:
        return self._doc_data(
            self.db.collection(self.COLLECTIONS["locations"]).document(location_id).get()
        )

    def save_location(self, location: dict) -> dict:
        self.db.collection(self.COLLECTIONS["locations"]).document(location["location_id"]).set(location)
        return location

    def save_locations(self, locations: list[dict]) -> list[dict]:
        collection = self.db.collection(self.COLLECTIONS["locations"])
        self._commit_operations(
            [
                ("set", collection.document(location["location_id"]), location)
                for location in locations
            ]
        )
        return locations

    def save_config_and_locations(self, config: dict, locations: list[dict]) -> dict:
        """Atomically batch a one-time configuration/location migration.

        Unlike save_configuration(), this intentionally leaves reallocation
        tasks untouched.
        """
        operations: list[tuple[str, object, dict]] = []
        collection = self.db.collection(self.COLLECTIONS["locations"])
        for location in locations:
            operations.append(
                ("set", collection.document(location["location_id"]), location)
            )
        operations.append(("set", self._config_ref(), config))
        self._commit_operations(operations)
        return config

    def list_stock_units(self) -> list[dict]:
        return sorted(
            (doc.to_dict() for doc in self.db.collection(self.COLLECTIONS["stock_units"]).stream()),
            key=lambda item: item.get("updated_at", ""),
            reverse=True,
        )

    def get_stock_unit(self, unit_id: str) -> dict | None:
        return self._doc_data(
            self.db.collection(self.COLLECTIONS["stock_units"]).document(unit_id).get()
        )

    def process_movement(self, command: dict) -> dict:
        transaction = self.db.transaction()
        firestore = self.firestore
        collections = self.COLLECTIONS
        db = self.db
        config_ref = self._config_ref()

        @firestore.transactional
        def run_in_transaction(txn):
            movement_ref = db.collection(collections["movements"]).document(command["event_id"])
            existing_movement = movement_ref.get(transaction=txn)
            if existing_movement.exists:
                return {"movement": existing_movement.to_dict(), "duplicate": True}

            unit_ref = db.collection(collections["stock_units"]).document(command.get("unit_id", "_missing"))
            source_unit_snapshot = unit_ref.get(transaction=txn)
            source_unit = self._doc_data(source_unit_snapshot)
            sku = command.get("sku") or (source_unit or {}).get("sku")
            product_ref = db.collection(collections["products"]).document(sku or "_missing")
            product = decode_product_document(
                self._doc_data(product_ref.get(transaction=txn))
            )
            config = self._doc_data(config_ref.get(transaction=txn)) or copy.deepcopy(DEFAULT_CONFIG)

            source_location = None
            if source_unit and source_unit.get("location_id"):
                source_location = self._doc_data(
                    db.collection(collections["locations"])
                    .document(source_unit["location_id"])
                    .get(transaction=txn)
                )

            destination_location = None
            if command.get("to_location_id"):
                destination_location = self._doc_data(
                    db.collection(collections["locations"])
                    .document(command["to_location_id"])
                    .get(transaction=txn)
                )

            plan = build_movement_plan(
                {
                    "config": config,
                    "product": product,
                    "source_unit": source_unit,
                    "source_location": source_location,
                    "destination_location": destination_location,
                },
                command,
            )

            unit_refs = []
            for unit in plan["unit_updates"]:
                unit_update_ref = db.collection(collections["stock_units"]).document(unit["unit_id"])
                unit_refs.append((unit_update_ref, unit))
                if unit["unit_id"] != (source_unit or {}).get("unit_id"):
                    collision = unit_update_ref.get(transaction=txn)
                    if collision.exists:
                        raise DomainError(
                            "معرّف وحدة المخزون مستخدم بالفعل.",
                            code="STOCK_UNIT_ALREADY_EXISTS",
                            status_code=409,
                        )
            # Firestore transactions require every read to finish before the first write.
            for unit_update_ref, unit in unit_refs:
                txn.set(unit_update_ref, unit)
            for location in plan["location_updates"]:
                txn.set(
                    db.collection(collections["locations"]).document(location["location_id"]),
                    location,
                )
            txn.set(product_ref, encode_product_document(plan["product"]))
            txn.set(movement_ref, plan["movement"])
            history = plan.get("inventory_history")
            if history:
                txn.set(
                    db.collection(collections["inventory_history"]).document(
                        history["history_id"]
                    ),
                    encode_inventory_history_document(history),
                )
            return {
                "movement": plan["movement"],
                "units": plan["unit_updates"],
                "duplicate": False,
            }

        return run_in_transaction(transaction)

    def list_movements(self, limit: int = 50) -> list[dict]:
        import logging

        size = max(1, min(limit, 200))
        collection = self.db.collection(self.COLLECTIONS["movements"])
        try:
            query = collection.order_by(
                "occurred_at",
                direction=self.firestore.Query.DESCENDING,
            ).limit(size)
            return [
                decode_inventory_history_document(doc.to_dict())
                for doc in query.stream()
            ]
        except Exception as exc:  # noqa: BLE001 - Firestore client versions expose different query exceptions.
            logger = logging.getLogger("smart_warehouse")
            message = str(exc).lower()
            is_missing_index = "index" in message and (
                "requires an index" in message or "create_composite" in message
            )
            if not is_missing_index:
                # Permission errors, unavailable service, revoked credentials, etc.
                # must not be masked by a full-collection fallback scan.
                logger.exception("Firestore ordered movement query failed")
                raise
            logger.warning(
                "Falling back to in-memory sort for movements: missing Firestore "
                "index on 'occurred_at'. Create the suggested composite index to "
                "avoid pulling the full collection on every request."
            )
            return sorted(
                (doc.to_dict() for doc in collection.stream()),
                key=lambda item: item.get("occurred_at", ""),
                reverse=True,
            )[:size]

    def list_inventory_history(self, limit: int = 200) -> list[dict]:
        size = max(1, min(limit, 1000))
        collection = self.db.collection(self.COLLECTIONS["inventory_history"])
        try:
            query = collection.order_by(
                "occurred_at",
                direction=self.firestore.Query.DESCENDING,
            ).limit(size)
            return [doc.to_dict() for doc in query.stream()]
        except Exception as exc:  # noqa: BLE001
            message = str(exc).lower()
            is_missing_index = "index" in message and (
                "requires an index" in message or "create_composite" in message
            )
            if not is_missing_index:
                raise
            return sorted(
                (
                    decode_inventory_history_document(doc.to_dict())
                    for doc in collection.stream()
                ),
                key=lambda item: item.get("occurred_at", ""),
                reverse=True,
            )[:size]

    def _commit_operations(self, operations: list[tuple[str, object, dict]]) -> None:
        for start in range(0, len(operations), 400):
            batch = self.db.batch()
            for action, ref, payload in operations[start : start + 400]:
                if action == "set":
                    batch.set(ref, payload)
                else:
                    batch.update(ref, payload)
            batch.commit()

    def save_configuration(
        self,
        config: dict,
        product_updates: list[dict],
        tasks: list[dict],
        location_updates: list[dict] | None = None,
    ) -> dict:
        operations: list[tuple[str, object, dict]] = []
        pending_query = (
            self.db.collection(self.COLLECTIONS["tasks"])
            .where("status", "==", "PENDING")
            .stream()
        )
        for doc in pending_query:
            operations.append(
                (
                    "update",
                    doc.reference,
                    {"status": "CANCELLED", "completed_at": utc_now_iso()},
                )
            )
        for product in product_updates:
            operations.append(
                (
                    "set",
                    self.db.collection(self.COLLECTIONS["products"]).document(product["sku"]),
                    encode_product_document(product),
                )
            )
        for task in tasks:
            operations.append(
                (
                    "set",
                    self.db.collection(self.COLLECTIONS["tasks"]).document(task["task_id"]),
                    task,
                )
            )
        location_collection = self.db.collection(self.COLLECTIONS["locations"])
        for location in location_updates or []:
            operations.append(
                (
                    "set",
                    location_collection.document(location["location_id"]),
                    location,
                )
            )
        operations.append(("set", self._config_ref(), config))
        self._commit_operations(operations)
        return config

    def list_reallocation_tasks(self, status: str | None = None) -> list[dict]:
        collection = self.db.collection(self.COLLECTIONS["tasks"])
        docs = collection.where("status", "==", status).stream() if status else collection.stream()
        return sorted(
            (doc.to_dict() for doc in docs),
            key=lambda item: item.get("created_at", ""),
            reverse=True,
        )

    def get_reallocation_task(self, task_id: str) -> dict | None:
        return self._doc_data(
            self.db.collection(self.COLLECTIONS["tasks"]).document(task_id).get()
        )

    def complete_reallocation_task(self, task_id: str, movement_event_id: str) -> dict:
        ref = self.db.collection(self.COLLECTIONS["tasks"]).document(task_id)
        snapshot = ref.get()
        if not snapshot.exists:
            raise DomainError("مهمة النقل غير موجودة.", code="TASK_NOT_FOUND", status_code=404)
        update = {
            "status": "COMPLETED",
            "movement_event_id": movement_event_id,
            "completed_at": utc_now_iso(),
        }
        ref.update(update)
        return {**snapshot.to_dict(), **update}

    def set_config_status(self, status: str) -> dict:
        update = {"status": status, "updated_at": utc_now_iso()}
        self._config_ref().update(update)
        return {**self.get_config(), **update}


def create_repository_from_environment() -> WarehouseRepository:
    configured_backend = os.getenv("WMS_BACKEND", "").strip().lower()
    has_firebase_credentials = any(
        os.getenv(name, "").strip()
        for name in (
            "FIREBASE_SERVICE_ACCOUNT_BASE64",
            "FIREBASE_SERVICE_ACCOUNT_JSON",
            "FIREBASE_SERVICE_ACCOUNT",
        )
    )
    backend = configured_backend or (
        "firebase" if has_firebase_credentials else "memory"
    )
    if backend == "memory":
        return InMemoryWarehouseRepository()
    if backend != "firebase":
        raise RuntimeError("WMS_BACKEND must be either 'memory' or 'firebase'.")

    import firebase_admin
    from firebase_admin import credentials, firestore

    if not firebase_admin._apps:
        service_account_value = os.getenv("FIREBASE_SERVICE_ACCOUNT", "").strip()
        service_account_base64 = os.getenv("FIREBASE_SERVICE_ACCOUNT_BASE64", "").strip()
        service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
        if service_account_base64:
            try:
                service_account_json = base64.b64decode(service_account_base64, validate=True).decode("utf-8")
                service_account_data = json.loads(service_account_json)
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
                raise RuntimeError("FIREBASE_SERVICE_ACCOUNT_BASE64 is not a valid Firebase service account.") from error
            firebase_admin.initialize_app(credentials.Certificate(service_account_data))
        elif service_account_json:
            try:
                service_account_data = json.loads(service_account_json)
            except json.JSONDecodeError as error:
                raise RuntimeError("FIREBASE_SERVICE_ACCOUNT_JSON is not valid JSON.") from error
            firebase_admin.initialize_app(credentials.Certificate(service_account_data))
        elif service_account_value.startswith("{"):
            try:
                service_account_data = json.loads(service_account_value)
            except json.JSONDecodeError as error:
                raise RuntimeError("FIREBASE_SERVICE_ACCOUNT contains invalid JSON.") from error
            firebase_admin.initialize_app(credentials.Certificate(service_account_data))
        elif service_account_value:
            firebase_admin.initialize_app(credentials.Certificate(service_account_value))
        else:
            firebase_admin.initialize_app(credentials.ApplicationDefault())
    return FirestoreWarehouseRepository(firestore.client(), firestore)
