from __future__ import annotations

import unittest

from tools.migrate_legacy_firestore import build_migration
from tools.reset_firebase import (
    CONFIRMATION_PHRASE,
    RESET_COLLECTIONS,
    _create_clean_warehouse,
    _delete_documents,
    _read_documents,
)
from wms.constants import SYSTEM_LOCATIONS
from wms.engine import classify_products_abc
from wms.repository import (
    FirestoreWarehouseRepository,
    decode_inventory_history_document,
    decode_product_document,
    encode_inventory_history_document,
    encode_product_document,
)
from wms.errors import DomainError
from wms.qr_codec import QRCodec
from wms.repository import InMemoryWarehouseRepository
from wms.service import WarehouseService


class _FakeDocumentReference:
    def __init__(self, path: str) -> None:
        self.path = path


class _FakeQuery:
    def stream(self):
        return iter(())


class _FakeCollection:
    def __init__(self, name: str) -> None:
        self.name = name

    def document(self, document_id: str) -> _FakeDocumentReference:
        return _FakeDocumentReference(f"{self.name}/{document_id}")

    def where(self, *_args, **_kwargs) -> _FakeQuery:
        return _FakeQuery()


class _FakeBatch:
    def __init__(self, database) -> None:
        self.database = database
        self.operations = []

    def set(self, reference, payload) -> None:
        self.operations.append(("set", reference.path, payload))

    def update(self, reference, payload) -> None:
        self.operations.append(("update", reference.path, payload))

    def commit(self) -> None:
        self.database.commits.append(list(self.operations))


class _FakeFirestoreDatabase:
    def __init__(self) -> None:
        self.commits = []

    def collection(self, name: str) -> _FakeCollection:
        return _FakeCollection(name)

    def batch(self) -> _FakeBatch:
        return _FakeBatch(self)


class WarehouseServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = InMemoryWarehouseRepository()
        self.codec = QRCodec("test-secret-that-is-long-enough")
        self.service = WarehouseService(self.repository, self.codec)
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "safety_stock": 2,
            }
        )

    def test_empty_warehouse_does_not_show_a_misleading_health_score(self) -> None:
        empty_service = WarehouseService(
            InMemoryWarehouseRepository(),
            QRCodec("another-test-secret-that-is-long"),
        )
        intelligence = empty_service.dashboard()["analytics"]["intelligence"]
        self.assertFalse(intelligence["has_operational_data"])
        self.assertEqual(intelligence["score"], 0)
        self.assertEqual(intelligence["grade"], "لا توجد بيانات")

    def test_fresh_firebase_setup_does_not_create_fake_storage_locations(self) -> None:
        self.assertTrue(SYSTEM_LOCATIONS)
        self.assertTrue(
            all(location["location_type"] != "STORAGE" for location in SYSTEM_LOCATIONS)
        )

    def test_compact_firestore_product_schema_round_trip(self) -> None:
        product = self.repository.get_product("ITEM-103")
        product.update(
            {
                "on_hand": 24,
                "available": 18,
                "movement_count": 7,
                "outbound_movement_count": 2,
                "outbound_units_total": 6,
                "abc_class": "A",
                "last_container_serial": 50,
                "generated_label_count": 50,
            }
        )
        document = encode_product_document(product)

        self.assertEqual(
            set(document),
            {
                "sku",
                "name",
                "units_per_box",
                "purchase_price_per_box",
                "selling_price_per_box",
                "safety_stock",
                "lead_time_days",
                "inventory",
                "system_generated",
            },
        )
        self.assertNotIn("on_hand", document)
        self.assertNotIn("unit_weight", document)
        self.assertNotIn("stock", document["system_generated"])
        self.assertEqual(document["inventory"]["units_in_warehouse"], 24)
        self.assertEqual(document["inventory"]["units_available"], 18)
        self.assertEqual(
            document["system_generated"]["serials"]["labels_generated"],
            50,
        )
        self.assertEqual(decode_product_document(document), product)

    def test_readable_firestore_inventory_history_schema_round_trip(self) -> None:
        history = {
            "history_id": "EVT-PRICE-1",
            "event_id": "EVT-PRICE-1",
            "operation_type": "OUT",
            "sku": "ITEM-103",
            "unit_id": "BOX-0001",
            "quantity": 10,
            "box_count": 1,
            "in_quantity": 0,
            "out_quantity": 10,
            "retrieved_quantity": 0,
            "balance_after": 20,
            "units_per_box": 10,
            "purchase_price_per_box": 100,
            "selling_price_per_box": 150,
            "purchase_price_per_unit": 10,
            "selling_price_per_unit": 15,
            "inventory_value_effect": -100,
            "sales_effect": 150,
            "cost_effect": 100,
            "profit_effect": 50,
            "margin_percent": 33.33,
            "from_location_id": "LOC-A-1",
            "to_location_id": None,
            "operator_id": "operator1",
            "reason": "",
            "occurred_at": "2026-07-27T10:00:00+00:00",
            "created_at": "2026-07-27T10:00:00+00:00",
        }
        document = encode_inventory_history_document(history)
        self.assertEqual(document["box_id"], "BOX-0001")
        self.assertEqual(document["box_snapshot"]["purchase_price"], 100)
        self.assertEqual(document["box_snapshot"]["selling_price"], 150)
        self.assertEqual(document["box_snapshot"]["profit_per_box"], 50)
        self.assertEqual(document["financial_effect"]["profit"], 50)
        self.assertNotIn("purchase_price_per_unit", document)
        self.assertEqual(decode_inventory_history_document(document), history)

    def test_firebase_reset_preserves_users_and_requires_explicit_confirmation(self) -> None:
        self.assertNotIn("users", RESET_COLLECTIONS)
        self.assertEqual(CONFIRMATION_PHRASE, "RESET-WAREHOUSE-DATA")
        self.assertTrue(
            {
                "products",
                "stock_units",
                "movements",
                "inventory_history",
                "locations",
                "settings",
                "container_labels",
            }.issubset(set(RESET_COLLECTIONS))
        )

    def test_firebase_reset_helpers_delete_operations_but_keep_users(self) -> None:
        class FakeReference:
            def __init__(self, database, collection_name, document_id):
                self.database = database
                self.collection_name = collection_name
                self.document_id = document_id

            def set(self, value):
                self.database.data.setdefault(self.collection_name, {})[
                    self.document_id
                ] = value

        class FakeSnapshot:
            def __init__(self, reference, value):
                self.id = reference.document_id
                self.reference = reference
                self.value = value

            def to_dict(self):
                return self.value

        class FakeCollection:
            def __init__(self, database, name):
                self.database = database
                self.name = name

            def document(self, document_id):
                return FakeReference(self.database, self.name, document_id)

            def stream(self):
                return [
                    FakeSnapshot(
                        self.document(document_id),
                        value,
                    )
                    for document_id, value in self.database.data.get(
                        self.name,
                        {},
                    ).items()
                ]

        class FakeBatch:
            def __init__(self):
                self.actions = []

            def delete(self, reference):
                self.actions.append(("delete", reference, None))

            def set(self, reference, value):
                self.actions.append(("set", reference, value))

            def commit(self):
                for action, reference, value in self.actions:
                    documents = reference.database.data.setdefault(
                        reference.collection_name,
                        {},
                    )
                    if action == "delete":
                        documents.pop(reference.document_id, None)
                    else:
                        documents[reference.document_id] = value

        class FakeDatabase:
            def __init__(self):
                self.data = {
                    "users": {"admin": {"role": "admin"}},
                    "products": {"ITEM-OLD": {"name": "Old"}},
                    "movements": {"MOVE-OLD": {"movement_type": "IN"}},
                }

            def collection(self, name):
                return FakeCollection(self, name)

            def batch(self):
                return FakeBatch()

        database = FakeDatabase()
        backup, counts = _read_documents(database)
        self.assertEqual(counts["products"], 1)
        _delete_documents(database, backup)
        _create_clean_warehouse(database)

        self.assertEqual(database.data["users"]["admin"]["role"], "admin")
        self.assertEqual(database.data["products"], {})
        self.assertEqual(database.data["movements"], {})
        self.assertIn("wms_config", database.data["settings"])
        self.assertGreater(len(database.data["locations"]), 0)

    def test_abc_waits_for_real_outbound_history(self) -> None:
        classified = classify_products_abc(
            [
                {"sku": "ITEM-1", "movement_count": 3},
                {"sku": "ITEM-2", "movement_count": 0},
            ]
        )
        self.assertEqual({item["abc_class"] for item in classified}, {"N"})

    def receive(
        self,
        *,
        event_id: str = "EVT-RECEIVE-1",
        unit_id: str = "BOX-0001",
        quantity: float = 10,
        sku: str = "ITEM-103",
    ) -> dict:
        return self.service.create_movement(
            {
                "event_id": event_id,
                "movement_type": "RECEIVE",
                "sku": sku,
                "tracking_type": "CONTAINER",
                "unit_id": unit_id,
                "quantity": quantity,
                "to_location_id": "RECEIVING-01",
            }
        )

    def putaway(
        self,
        *,
        event_id: str = "EVT-PUTAWAY-1",
        unit_id: str = "BOX-0001",
        quantity: float = 10,
        destination: str = "LOC-A01-R01-L01-B01",
    ) -> dict:
        return self.service.create_movement(
            {
                "event_id": event_id,
                "movement_type": "PUTAWAY",
                "unit_id": unit_id,
                "quantity": quantity,
                "to_location_id": destination,
            }
        )

    def test_receive_creates_container_without_making_it_available(self) -> None:
        result = self.receive()
        self.assertFalse(result["duplicate"])
        unit = self.repository.get_stock_unit("BOX-0001")
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(unit["status"], "RECEIVED")
        self.assertEqual(unit["quantity"], 10)
        self.assertEqual(product["on_hand"], 10)
        self.assertEqual(product["available"], 0)
        self.assertEqual(self.repository.get_location("RECEIVING-01")["current_units"], 1)

    def test_box_prices_are_snapshotted_and_history_is_financially_correct(self) -> None:
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 10,
                "purchase_price_per_box": 100,
                "selling_price_per_box": 150,
            }
        )
        self.receive(quantity=10)
        self.putaway(quantity=10)
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 10,
                "purchase_price_per_box": 999,
                "selling_price_per_box": 1200,
            }
        )
        self.service.create_movement(
            {
                "event_id": "EVT-SHIP-PRICE",
                "movement_type": "SHIP",
                "unit_id": "BOX-0001",
                "quantity": 10,
            }
        )

        history = self.repository.list_inventory_history()
        by_operation = {item["operation_type"]: item for item in history}
        self.assertEqual(set(by_operation), {"IN", "OUT"})
        self.assertEqual(by_operation["IN"]["purchase_price_per_box"], 100)
        self.assertEqual(by_operation["OUT"]["purchase_price_per_box"], 100)
        self.assertEqual(by_operation["OUT"]["selling_price_per_box"], 150)
        self.assertEqual(by_operation["OUT"]["sales_effect"], 150)
        self.assertEqual(by_operation["OUT"]["cost_effect"], 100)
        self.assertEqual(by_operation["OUT"]["profit_effect"], 50)
        self.assertEqual(len(history), 2)

    def test_same_event_is_idempotent(self) -> None:
        self.receive()
        duplicate = self.receive()
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(self.repository.get_product("ITEM-103")["on_hand"], 10)
        self.assertEqual(len(self.repository.list_movements()), 1)

    def test_same_container_cannot_be_received_again_with_new_event(self) -> None:
        self.receive()
        with self.assertRaises(DomainError) as context:
            self.receive(event_id="EVT-RECEIVE-2")
        self.assertEqual(context.exception.code, "STOCK_UNIT_ALREADY_EXISTS")
        self.assertEqual(self.repository.get_product("ITEM-103")["on_hand"], 10)

    def test_putaway_changes_location_not_on_hand(self) -> None:
        self.receive()
        self.putaway()
        unit = self.repository.get_stock_unit("BOX-0001")
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(unit["status"], "AVAILABLE")
        self.assertEqual(unit["location_id"], "LOC-A01-R01-L01-B01")
        self.assertEqual(product["on_hand"], 10)
        self.assertEqual(product["available"], 10)
        self.assertEqual(self.repository.get_location("RECEIVING-01")["current_units"], 0)
        self.assertEqual(self.repository.get_location("LOC-A01-R01-L01-B01")["current_units"], 1)

    def test_internal_move_does_not_change_totals(self) -> None:
        self.receive()
        self.putaway()
        before = self.repository.get_product("ITEM-103")
        self.service.create_movement(
            {
                "event_id": "EVT-MOVE-1",
                "movement_type": "MOVE",
                "unit_id": "BOX-0001",
                "quantity": 10,
                "to_location_id": "LOC-B01-R01-L01-B01",
            }
        )
        after = self.repository.get_product("ITEM-103")
        self.assertEqual(after["on_hand"], before["on_hand"])
        self.assertEqual(after["available"], before["available"])
        self.assertEqual(self.repository.get_stock_unit("BOX-0001")["location_id"], "LOC-B01-R01-L01-B01")
        history = self.repository.list_inventory_history()
        self.assertEqual({item["operation_type"] for item in history}, {"IN", "MOVE"})
        moved = next(item for item in history if item["operation_type"] == "MOVE")
        self.assertEqual(moved["from_location_id"], "LOC-A01-R01-L01-B01")
        self.assertEqual(moved["to_location_id"], "LOC-B01-R01-L01-B01")
        self.assertEqual(moved["inventory_value_effect"], 0)

    def test_relocate_box_moves_the_whole_box_to_a_storage_location(self) -> None:
        self.receive()
        self.putaway()
        before = self.repository.get_product("ITEM-103")

        result = self.service.relocate_box(
            {
                "unit_id": "BOX-0001",
                "to_location_id": "LOC-B01-R01-L01-B01",
                "operator_id": "operator1",
                "reason": "Rearranging shelf",
            }
        )

        self.assertEqual(result["movement"]["movement_type"], "MOVE")
        self.assertEqual(result["movement"]["operator_id"], "operator1")
        self.assertEqual(self.repository.get_stock_unit("BOX-0001")["location_id"], "LOC-B01-R01-L01-B01")
        after = self.repository.get_product("ITEM-103")
        self.assertEqual(after["on_hand"], before["on_hand"])
        self.assertEqual(after["available"], before["available"])

    def test_pick_then_ship_has_correct_balances(self) -> None:
        self.receive()
        self.putaway()
        self.service.create_movement(
            {
                "event_id": "EVT-PICK-1",
                "movement_type": "PICK",
                "unit_id": "BOX-0001",
                "quantity": 10,
                "to_location_id": "STAGING-01",
            }
        )
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(product["on_hand"], 10)
        self.assertEqual(product["available"], 0)
        self.assertEqual(self.repository.get_stock_unit("BOX-0001")["status"], "PICKED")

        self.service.create_movement(
            {
                "event_id": "EVT-SHIP-1",
                "movement_type": "SHIP",
                "unit_id": "BOX-0001",
                "quantity": 10,
            }
        )
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(product["on_hand"], 0)
        self.assertEqual(product["available"], 0)
        self.assertEqual(self.repository.get_stock_unit("BOX-0001")["status"], "SHIPPED")

    def test_shipping_more_than_unit_quantity_is_rejected(self) -> None:
        self.receive()
        self.putaway()
        with self.assertRaises(DomainError) as context:
            self.service.create_movement(
                {
                    "event_id": "EVT-SHIP-TOO-MUCH",
                    "movement_type": "SHIP",
                    "unit_id": "BOX-0001",
                    "quantity": 11,
                }
            )
        self.assertEqual(context.exception.code, "INSUFFICIENT_UNIT_QUANTITY")
        self.assertEqual(self.repository.get_product("ITEM-103")["on_hand"], 10)

    def test_partial_pick_creates_child_unit_and_preserves_source(self) -> None:
        self.receive()
        self.putaway()
        result = self.service.create_movement(
            {
                "event_id": "EVT-PICK-PARTIAL",
                "movement_type": "PICK",
                "unit_id": "BOX-0001",
                "quantity": 4,
                "to_location_id": "STAGING-01",
            }
        )
        child_id = result["movement"]["result_unit_id"]
        self.assertNotEqual(child_id, "BOX-0001")
        self.assertEqual(self.repository.get_stock_unit("BOX-0001")["quantity"], 6)
        self.assertEqual(self.repository.get_stock_unit(child_id)["quantity"], 4)
        self.assertEqual(self.repository.get_stock_unit(child_id)["status"], "PICKED")
        self.assertEqual(self.repository.get_product("ITEM-103")["available"], 6)

    def test_return_enters_quarantine_then_putaway_releases_stock(self) -> None:
        self.service.create_movement(
            {
                "event_id": "EVT-RETURN-1",
                "movement_type": "RETURN",
                "sku": "ITEM-103",
                "tracking_type": "CONTAINER",
                "unit_id": "BOX-RETURN-1",
                "quantity": 3,
                "to_location_id": "QUARANTINE-01",
            }
        )
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(product["on_hand"], 3)
        self.assertEqual(product["available"], 0)
        self.putaway(
            event_id="EVT-RETURN-PUTAWAY",
            unit_id="BOX-RETURN-1",
            quantity=3,
        )
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(product["available"], 3)

    def test_count_and_adjustment_update_stock_atomically(self) -> None:
        self.receive()
        self.putaway()
        self.service.create_movement(
            {
                "event_id": "EVT-COUNT-1",
                "movement_type": "COUNT",
                "unit_id": "BOX-0001",
                "actual_quantity": 8,
            }
        )
        self.assertEqual(self.repository.get_product("ITEM-103")["on_hand"], 8)
        self.service.create_movement(
            {
                "event_id": "EVT-ADJUST-1",
                "movement_type": "ADJUST",
                "unit_id": "BOX-0001",
                "adjustment": 2,
                "reason": "Found during recount",
            }
        )
        product = self.repository.get_product("ITEM-103")
        self.assertEqual(product["on_hand"], 10)
        self.assertEqual(product["available"], 10)

    def test_adjustment_requires_reason(self) -> None:
        self.receive()
        self.putaway()
        with self.assertRaises(DomainError) as context:
            self.service.create_movement(
                {
                    "event_id": "EVT-ADJUST-NO-REASON",
                    "movement_type": "ADJUST",
                    "unit_id": "BOX-0001",
                    "adjustment": -1,
                }
            )
        self.assertEqual(context.exception.code, "ADJUSTMENT_REASON_REQUIRED")

    def test_serial_tracking_rejects_quantity_above_one(self) -> None:
        self.service.save_product(
            {
                "sku": "LAPTOP-1",
                "name": "Laptop",
                "tracking_type": "SERIAL",
            }
        )
        with self.assertRaises(DomainError) as context:
            self.service.create_movement(
                {
                    "event_id": "EVT-SERIAL-1",
                    "movement_type": "RECEIVE",
                    "sku": "LAPTOP-1",
                    "tracking_type": "SERIAL",
                    "serial_number": "SN-1",
                    "quantity": 2,
                }
            )
        self.assertEqual(context.exception.code, "SERIAL_QUANTITY_MUST_BE_ONE")

    def test_lot_tracking_requires_lot_number(self) -> None:
        self.service.save_product(
            {
                "sku": "MED-1",
                "name": "Medicine",
                "tracking_type": "LOT",
            }
        )
        with self.assertRaises(DomainError) as context:
            self.service.create_movement(
                {
                    "event_id": "EVT-LOT-1",
                    "movement_type": "RECEIVE",
                    "sku": "MED-1",
                    "tracking_type": "LOT",
                    "quantity": 5,
                }
            )
        self.assertEqual(context.exception.code, "LOT_NUMBER_REQUIRED")

    def test_tracking_type_cannot_change_while_stock_exists(self) -> None:
        self.receive()
        with self.assertRaises(DomainError) as context:
            self.service.save_product(
                {
                    "sku": "ITEM-103",
                    "name": "Test Item",
                    "tracking_type": "SERIAL",
                }
            )
        self.assertEqual(context.exception.code, "TRACKING_CHANGE_WITH_STOCK")

    def test_capacity_is_enforced_by_box_not_piece_quantity(self) -> None:
        self.service.save_location(
            {
                "location_id": "LOC-TINY",
                "name": "Tiny",
                "location_type": "STORAGE",
                "zone": "T",
                "aisle": "T",
                "rack": "1",
                "level": "1",
                "bin": "1",
                "capacity_units": 1,
                "abc_classes": "A,B,C",
            }
        )
        # A twelve-piece container occupies one physical box place.
        self.receive(unit_id="BOX-TINY-1", quantity=12)
        self.putaway(unit_id="BOX-TINY-1", quantity=12, destination="LOC-TINY")
        self.assertEqual(self.repository.get_location("LOC-TINY")["current_units"], 1)

        # A second container cannot enter the one-box location, even if its
        # internal quantity is only two pieces.
        self.receive(event_id="EVT-RECEIVE-TINY-2", unit_id="BOX-TINY-2", quantity=2)
        with self.assertRaises(DomainError) as context:
            self.putaway(
                event_id="EVT-PUTAWAY-TINY-2",
                unit_id="BOX-TINY-2",
                quantity=2,
                destination="LOC-TINY",
            )
        self.assertEqual(context.exception.code, "LOCATION_CAPACITY_EXCEEDED")
        self.assertEqual(self.repository.get_location("LOC-TINY")["current_units"], 1)

    def test_weight_capacity_is_enforced_when_enabled(self) -> None:
        self.service.save_product(
            {
                "sku": "HEAVY-1",
                "name": "Heavy item",
                "tracking_type": "CONTAINER",
                "unit_weight": 6,
            }
        )
        self.service.save_location(
            {
                "location_id": "LOC-WEIGHT",
                "name": "Weight limited",
                "location_type": "STORAGE",
                "zone": "W",
                "aisle": "W",
                "rack": "1",
                "level": "1",
                "bin": "1",
                "capacity_units": 10,
                "capacity_weight": 10,
            }
        )
        self.service.change_settings(
            {
                "layout_type": "AISLE_RACK_LEVEL_BIN",
                "allocation_strategy": "ABC_SLOTTING",
                "default_tracking_type": "CONTAINER",
                "picking_strategy": "FIFO",
                "capacity_rules": {
                    "enforce_units": True,
                    "enforce_weight": True,
                    "enforce_volume": False,
                },
            }
        )
        self.service.create_movement(
            {
                "event_id": "EVT-HEAVY-RECEIVE",
                "movement_type": "RECEIVE",
                "sku": "HEAVY-1",
                "tracking_type": "CONTAINER",
                "unit_id": "BOX-HEAVY",
                "quantity": 2,
            }
        )
        with self.assertRaises(DomainError) as context:
            self.service.create_movement(
                {
                    "event_id": "EVT-HEAVY-PUTAWAY",
                    "movement_type": "PUTAWAY",
                    "unit_id": "BOX-HEAVY",
                    "quantity": 2,
                    "to_location_id": "LOC-WEIGHT",
                }
            )
        self.assertEqual(context.exception.code, "LOCATION_WEIGHT_CAPACITY_EXCEEDED")

    def test_layout_rejects_locations_missing_required_address_fields(self) -> None:
        with self.assertRaises(DomainError) as context:
            self.service.save_location(
                {
                    "location_id": "LOC-INCOMPLETE",
                    "name": "Incomplete",
                    "location_type": "STORAGE",
                    "zone": "A",
                    "capacity_units": 10,
                }
            )
        self.assertEqual(context.exception.code, "LOCATIONS_INCOMPATIBLE_WITH_LAYOUT")

    def test_settings_layout_change_is_saved_without_rewriting_old_locations(self) -> None:
        self.service.save_location(
            {
                "location_id": "LOC-OLD-ADDRESS",
                "name": "رف قطع الغيار",
                "location_type": "STORAGE",
                "aisle": "7",
                "rack": "2",
                "level": "1",
                "bin": "3",
                "capacity_units": 40,
            }
        )
        result = self.service.change_settings(
            {
                "warehouse_name": "المخزن بعد التعديل",
                "layout_type": "ZONE_ONLY",
                "allocation_strategy": "NEAREST_AVAILABLE",
            }
        )
        saved = self.service.get_settings()
        self.assertEqual(result["settings"]["warehouse_name"], "المخزن بعد التعديل")
        self.assertEqual(saved["layout_type"], "ZONE_ONLY")
        self.assertEqual(saved["allocation_strategy"], "NEAREST_AVAILABLE")
        self.assertEqual(
            self.service.repository.get_location("LOC-OLD-ADDRESS")["name"],
            "رف قطع الغيار",
        )

    def test_custom_warehouse_builder_generates_any_number_of_levels(self) -> None:
        result = self.service.change_settings(
            {
                "warehouse_name": "مخزن متعدد المباني",
                "layout_type": "CUSTOM",
                "allocation_strategy": "NEAREST_AVAILABLE",
                "default_location_capacity": 40,
                "location_structure": [
                    {"label": "مبنى", "count": 2},
                    {"label": "غرفة", "count": 3},
                    {"label": "رف", "count": 2},
                ],
            }
        )

        generated = [
            location
            for location in self.service.list_locations()
            if location.get("generated_by_structure") and location.get("active")
        ]
        self.assertEqual(result["location_generation"]["total"], 12)
        self.assertEqual(result["location_generation"]["created"], 12)
        self.assertEqual(len(generated), 12)
        self.assertTrue(
            any(
                location["name"] == "مبنى 01 / غرفة 01 / رف 01"
                for location in generated
            )
        )
        self.assertTrue(all(location["capacity_units"] == 40 for location in generated))
        displayed_names = {
            location["display_name"]
            for location in self.service.dashboard()["analytics"]["locations"]
        }
        self.assertIn("مبنى 02 / غرفة 03 / رف 02", displayed_names)
        repeated = self.service.change_settings(
            {
                "layout_type": "CUSTOM",
                "allocation_strategy": "NEAREST_AVAILABLE",
                "default_location_capacity": 40,
                "location_structure": [
                    {"label": "مبنى", "count": 2},
                    {"label": "غرفة", "count": 3},
                    {"label": "رف", "count": 2},
                ],
            }
        )
        self.assertEqual(repeated["location_generation"]["created"], 0)

    def test_custom_warehouse_builder_replaces_only_empty_generated_locations(self) -> None:
        self.service.change_settings(
            {
                "layout_type": "CUSTOM",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "location_structure": [{"label": "دولاب", "count": 3}],
                "default_location_capacity": 20,
            }
        )
        result = self.service.change_settings(
            {
                "layout_type": "CUSTOM",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "location_structure": [{"label": "ثلاجة", "count": 2}],
                "default_location_capacity": 30,
            }
        )
        active_generated = [
            location
            for location in self.service.list_locations()
            if location.get("generated_by_structure") and location.get("active")
        ]
        self.assertEqual(result["location_generation"]["deactivated"], 3)
        self.assertEqual(
            {location["name"] for location in active_generated},
            {"ثلاجة 01", "ثلاجة 02"},
        )

    def test_custom_warehouse_builder_keeps_removed_locations_that_hold_stock(self) -> None:
        self.service.change_settings(
            {
                "layout_type": "CUSTOM",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "location_structure": [{"label": "رف قديم", "count": 2}],
                "default_location_capacity": 20,
            }
        )
        occupied = next(
            location
            for location in self.service.list_locations()
            if location.get("generated_by_structure") and location.get("active")
        )
        occupied["current_units"] = 4
        self.repository.save_location(occupied)

        result = self.service.change_settings(
            {
                "layout_type": "CUSTOM",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "location_structure": [{"label": "رف جديد", "count": 1}],
                "default_location_capacity": 20,
            }
        )
        preserved = self.repository.get_location(occupied["location_id"])
        self.assertTrue(preserved["active"])
        self.assertEqual(preserved["current_units"], 4)
        self.assertEqual(result["location_generation"]["kept_with_stock"], 1)

    def test_custom_warehouse_builder_rejects_more_than_500_locations(self) -> None:
        with self.assertRaises(DomainError) as context:
            self.service.change_settings(
                {
                    "layout_type": "CUSTOM",
                    "allocation_strategy": "DYNAMIC_RANDOM",
                    "location_structure": [
                        {"label": "منطقة", "count": 25},
                        {"label": "رف", "count": 25},
                    ],
                }
            )
        self.assertEqual(
            context.exception.code,
            "TOO_MANY_GENERATED_LOCATIONS",
        )

    def test_custom_warehouse_builder_allows_repeated_part_names(self) -> None:
        result = self.service.change_settings(
            {
                "layout_type": "CUSTOM",
                "allocation_strategy": "NEAREST_AVAILABLE",
                "location_structure": [
                    {"label": "رف", "count": 2},
                    {"label": "رف", "count": 3},
                ],
                "default_location_capacity": 10,
            }
        )
        generated = [
            location
            for location in self.service.list_locations()
            if location.get("generated_by_structure") and location.get("active")
        ]
        self.assertEqual(result["location_generation"]["total"], 6)
        self.assertEqual(len({location["structure_key"] for location in generated}), 6)
        self.assertIn(
            "رف 02 / رف 03",
            {location["name"] for location in generated},
        )

    def test_firestore_saves_settings_and_generated_locations_in_one_batch(self) -> None:
        database = _FakeFirestoreDatabase()
        repository = FirestoreWarehouseRepository.__new__(
            FirestoreWarehouseRepository
        )
        repository.db = database
        repository.firestore = object()

        repository.save_configuration(
            {"warehouse_name": "المخزن", "config_version": 2},
            [],
            [],
            [
                {
                    "location_id": "LOC-CUSTOM-1",
                    "name": "غرفة 01 / رف 01",
                    "location_type": "STORAGE",
                }
            ],
        )

        self.assertEqual(len(database.commits), 1)
        saved_paths = {
            path
            for action, path, _payload in database.commits[0]
            if action == "set"
        }
        self.assertEqual(
            saved_paths,
            {"locations/LOC-CUSTOM-1", "settings/wms_config"},
        )

    def test_qr_is_stable_when_warehouse_strategy_changes(self) -> None:
        self.receive()
        before = self.service.generate_qr_payload("CONTAINER", "BOX-0001")
        self.service.change_settings(
            {
                "layout_type": "ZONE_ONLY",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "default_tracking_type": "QUANTITY",
                "picking_strategy": "FEFO",
            }
        )
        after = self.service.generate_qr_payload("CONTAINER", "BOX-0001")
        self.assertEqual(before, after)
        self.assertNotIn("DYNAMIC", before)
        self.assertNotIn("QUANTITY", before)

    def test_tampered_qr_is_rejected(self) -> None:
        payload = self.service.generate_qr_payload("CONTAINER", "BOX-0001")
        tampered = payload.replace("BOX-0001", "BOX-9999")
        with self.assertRaises(DomainError) as context:
            self.codec.decode(tampered)
        self.assertEqual(context.exception.code, "INVALID_QR_SIGNATURE")

    def test_valid_qr_resolves_current_state_not_embedded_state(self) -> None:
        self.receive()
        payload = self.service.generate_qr_payload("CONTAINER", "BOX-0001")
        resolved = self.service.resolve_qr(payload)
        self.assertEqual(resolved["entity"]["quantity"], 10)
        self.putaway()
        resolved_again = self.service.resolve_qr(payload)
        self.assertEqual(resolved_again["entity"]["location_id"], "LOC-A01-R01-L01-B01")
        self.assertEqual(payload, self.service.generate_qr_payload("CONTAINER", "BOX-0001"))

    def test_batch_qr_generation_reserves_serials_and_drives_fixed_box_receipt(self) -> None:
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 12,
            }
        )
        first_batch = self.service.generate_container_qr_batch("ITEM-103", 3)
        self.assertEqual(first_batch["count"], 3)
        self.assertEqual(first_batch["total_units"], 36)
        self.assertEqual(first_batch["first_container_id"], "ITEM-103-SN000001")
        self.assertEqual(first_batch["last_container_id"], "ITEM-103-SN000003")
        self.assertEqual(
            len({label["container_id"] for label in first_batch["labels"]}),
            3,
        )

        second_batch = self.service.generate_container_qr_batch("ITEM-103", 2)
        self.assertEqual(second_batch["first_container_id"], "ITEM-103-SN000004")
        self.assertEqual(second_batch["last_container_id"], "ITEM-103-SN000005")

        generated_label = first_batch["labels"][0]
        original_payload = generated_label["qr_payload"]
        self.service.change_settings(
            {
                "layout_type": "ZONE_ONLY",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "default_tracking_type": "QUANTITY",
                "picking_strategy": "FEFO",
            }
        )
        self.assertEqual(
            self.service.generate_qr_payload(
                "CONTAINER",
                generated_label["container_id"],
            ),
            original_payload,
        )
        resolved = self.service.resolve_qr(generated_label["qr_payload"])
        self.assertEqual(resolved["entity"]["status"], "GENERATED")
        self.assertEqual(resolved["entity"]["units_per_box"], 12)

        receipt = self.service.create_movement(
            {
                "event_id": "EVT-GENERATED-RECEIVE",
                "movement_type": "RECEIVE",
                "unit_id": generated_label["container_id"],
            }
        )
        self.assertEqual(receipt["movement"]["sku"], "ITEM-103")
        self.assertEqual(receipt["movement"]["quantity"], 12)
        self.assertEqual(
            self.repository.get_stock_unit(generated_label["container_id"])["quantity"],
            12,
        )

        with self.assertRaises(DomainError) as context:
            self.service.create_movement(
                {
                    "event_id": "EVT-GENERATED-WRONG-QTY",
                    "movement_type": "RECEIVE",
                    "unit_id": first_batch["labels"][1]["container_id"],
                    "quantity": 10,
                }
            )
        self.assertEqual(context.exception.code, "CONTAINER_QUANTITY_MISMATCH")

    def test_fefo_picking_suggests_earliest_expiry_first(self) -> None:
        self.service.save_product(
            {
                "sku": "MED-FEFO",
                "name": "Medicine",
                "tracking_type": "LOT",
            }
        )
        for suffix, expiry, lot in (
            ("LATE", "2028-01-01", "LOT-LATE"),
            ("EARLY", "2027-01-01", "LOT-EARLY"),
        ):
            self.service.create_movement(
                {
                    "event_id": f"EVT-{suffix}-RECEIVE",
                    "movement_type": "RECEIVE",
                    "sku": "MED-FEFO",
                    "tracking_type": "LOT",
                    "unit_id": f"LOT-{suffix}",
                    "quantity": 5,
                    "lot_number": lot,
                    "expiry_date": expiry,
                }
            )
            self.service.create_movement(
                {
                    "event_id": f"EVT-{suffix}-PUTAWAY",
                    "movement_type": "PUTAWAY",
                    "unit_id": f"LOT-{suffix}",
                    "quantity": 5,
                    "to_location_id": (
                        "LOC-A01-R01-L01-B01"
                        if suffix == "LATE"
                        else "LOC-B01-R01-L01-B01"
                    ),
                }
            )
        self.service.change_settings(
            {
                "layout_type": "AISLE_RACK_LEVEL_BIN",
                "allocation_strategy": "ABC_SLOTTING",
                "default_tracking_type": "CONTAINER",
                "picking_strategy": "FEFO",
            }
        )
        plan = self.service.suggest_picking("MED-FEFO", 7)
        self.assertEqual(plan["strategy"], "FEFO")
        self.assertEqual(plan["picks"][0]["unit_id"], "LOT-EARLY")
        self.assertEqual(plan["picks"][0]["quantity"], 5)
        self.assertEqual(plan["picks"][1]["quantity"], 2)

    def test_settings_change_creates_real_relocation_task(self) -> None:
        self.receive()
        self.putaway()
        result = self.service.change_settings(
            {
                "layout_type": "AISLE_RACK_LEVEL_BIN",
                "allocation_strategy": "DYNAMIC_RANDOM",
                "default_tracking_type": "CONTAINER",
                "picking_strategy": "FIFO",
                "reallocate_existing": True,
            }
        )
        self.assertEqual(result["settings"]["status"], "RECONFIGURING")
        self.assertGreater(result["reallocation_tasks_created"], 0)
        task = self.service.get_reallocation_tasks("PENDING")[0]
        self.assertEqual(task["unit_id"], "BOX-0001")
        self.assertNotEqual(task["from_location_id"], task["to_location_id"])

        completion = self.service.complete_reallocation_task(task["task_id"])
        self.assertEqual(completion["task"]["status"], "COMPLETED")
        self.assertEqual(self.repository.get_stock_unit("BOX-0001")["location_id"], task["to_location_id"])
        self.assertEqual(self.service.get_settings()["status"], "ACTIVE")

    def test_simple_operations_cover_in_out_and_retrieve(self) -> None:
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 12,
            }
        )
        batch = self.service.generate_container_qr_batch("ITEM-103", 1)
        box_id = batch["first_container_id"]

        received = self.service.execute_simple_operation(
            {
                "operation_type": "IN",
                "unit_id": box_id,
                "operation_id": "SIMPLE-IN",
            }
        )
        self.assertEqual(received["unit"]["status"], "AVAILABLE")
        self.assertEqual(received["unit"]["quantity"], 12)
        self.assertEqual(len(received["movements"]), 2)

        shipped = self.service.execute_simple_operation(
            {
                "operation_type": "OUT",
                "unit_id": box_id,
                "operation_id": "SIMPLE-OUT",
            }
        )
        self.assertEqual(shipped["unit"]["status"], "SHIPPED")
        self.assertEqual(shipped["unit"]["quantity"], 0)

        retrieved = self.service.execute_simple_operation(
            {
                "operation_type": "RETURN",
                "unit_id": box_id,
                "operation_id": "SIMPLE-RETURN",
                "reason": "Customer return",
            }
        )
        self.assertEqual(retrieved["unit"]["status"], "AVAILABLE")
        self.assertEqual(retrieved["unit"]["quantity"], 12)
        self.assertEqual(retrieved["movements"][0]["reason"], "Customer return")
        self.assertEqual(received["movements"][0]["operation_type"], "IN")
        self.assertEqual(shipped["movements"][0]["operation_type"], "OUT")
        self.assertEqual(retrieved["movements"][0]["operation_type"], "RETRIEVE")

    def test_simple_in_can_use_the_location_selected_by_the_operator(self) -> None:
        self.service.save_product(
            {
                "sku": "ITEM-MANUAL",
                "name": "Manual location item",
                "tracking_type": "CONTAINER",
                "units_per_box": 12,
            }
        )
        batch = self.service.generate_container_qr_batch("ITEM-MANUAL", 1)
        box_id = batch["first_container_id"]

        received = self.service.execute_simple_operation(
            {
                "operation_type": "IN",
                "unit_id": box_id,
                "operation_id": "MANUAL-LOCATION-IN",
                "to_location_id": "LOC-B01-R01-L01-B01",
            }
        )

        self.assertTrue(received["placement"]["stored"])
        self.assertEqual(received["placement"]["strategy"], "MANUAL")
        self.assertEqual(received["unit"]["location_id"], "LOC-B01-R01-L01-B01")
        self.assertEqual(
            self.repository.get_location("LOC-B01-R01-L01-B01")["current_units"],
            1,
        )
        self.assertEqual(self.repository.get_location("RECEIVING-01")["current_units"], 0)

    def test_simple_out_accepts_a_received_box_without_a_ready_for_exit_step(self) -> None:
        self.receive(unit_id="BOX-DIRECT-OUT", quantity=12)
        self.assertEqual(
            self.repository.get_stock_unit("BOX-DIRECT-OUT")["status"],
            "RECEIVED",
        )

        shipped = self.service.execute_simple_operation(
            {
                "operation_type": "OUT",
                "unit_id": "BOX-DIRECT-OUT",
                "operation_id": "DIRECT-OUT-FROM-RECEIVING",
            }
        )

        self.assertEqual(shipped["unit"]["status"], "SHIPPED")
        self.assertEqual(shipped["unit"]["quantity"], 0)
        self.assertEqual(self.repository.get_location("RECEIVING-01")["current_units"], 0)

    def test_legacy_piece_occupancy_is_rebuilt_as_physical_boxes(self) -> None:
        self.receive(unit_id="BOX-MIGRATE-A", quantity=12)
        self.putaway(unit_id="BOX-MIGRATE-A", quantity=12)
        self.receive(
            event_id="EVT-MIGRATE-B-IN",
            unit_id="BOX-MIGRATE-B",
            quantity=5,
        )
        self.repository.locations["LOC-A01-R01-L01-B01"]["current_units"] = 12
        self.repository.locations["RECEIVING-01"]["current_units"] = 5
        self.repository.config.pop("capacity_accounting_mode", None)

        result = self.service.ensure_box_capacity_accounting()

        self.assertTrue(result["migrated"])
        self.assertEqual(
            self.repository.get_location("LOC-A01-R01-L01-B01")["current_units"],
            1,
        )
        self.assertEqual(self.repository.get_location("RECEIVING-01")["current_units"], 1)
        self.assertEqual(self.repository.get_config()["capacity_accounting_mode"], "BOXES_V1")

    def test_fixed_slotting_places_box_in_product_location_without_changing_qr(self) -> None:
        fixed_location_id = "LOC-B01-R01-L01-B01"
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 12,
                "fixed_location_id": fixed_location_id,
            }
        )
        self.service.change_settings(
            {
                "layout_type": "AISLE_RACK_LEVEL_BIN",
                "allocation_strategy": "FIXED_SLOTTING",
            }
        )
        batch = self.service.generate_container_qr_batch("ITEM-103", 1)
        qr_before = batch["labels"][0]["qr_payload"]
        received = self.service.execute_simple_operation(
            {
                "operation_type": "IN",
                "unit_id": batch["first_container_id"],
                "operation_id": "FIXED-IN",
            }
        )
        self.assertTrue(received["placement"]["stored"])
        self.assertEqual(received["unit"]["location_id"], fixed_location_id)
        self.assertEqual(
            qr_before,
            self.service.generate_qr_payload(
                "CONTAINER",
                batch["first_container_id"],
            ),
        )

    def test_full_fixed_location_keeps_box_in_receiving_with_clear_status(self) -> None:
        self.service.save_location(
            {
                "location_id": "LOC-FIXED-TINY",
                "name": "Tiny fixed location",
                "location_type": "STORAGE",
                "zone": "T",
                "aisle": "T",
                "rack": "1",
                "level": "1",
                "bin": "1",
                "capacity_units": 1,
                "travel_rank": 1,
            }
        )
        self.receive(
            event_id="EVT-FIXED-PREFILL-IN",
            unit_id="BOX-FIXED-PREFILL",
            quantity=1,
        )
        self.putaway(
            event_id="EVT-FIXED-PREFILL-PUTAWAY",
            unit_id="BOX-FIXED-PREFILL",
            quantity=1,
            destination="LOC-FIXED-TINY",
        )
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 12,
                "fixed_location_id": "LOC-FIXED-TINY",
            }
        )
        self.service.change_settings(
            {
                "layout_type": "AISLE_RACK_LEVEL_BIN",
                "allocation_strategy": "FIXED_SLOTTING",
            }
        )
        batch = self.service.generate_container_qr_batch("ITEM-103", 1)
        received = self.service.execute_simple_operation(
            {
                "operation_type": "IN",
                "unit_id": batch["first_container_id"],
                "operation_id": "FULL-FIXED-IN",
            }
        )
        self.assertFalse(received["placement"]["stored"])
        self.assertEqual(received["placement"]["error_code"], "FIXED_LOCATION_FULL")
        self.assertEqual(received["unit"]["location_id"], "RECEIVING-01")

    def test_dashboard_analytics_follow_capacity_demand_and_strategy(self) -> None:
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 10,
                "safety_stock": 5,
                "lead_time_days": 3,
            }
        )
        batch = self.service.generate_container_qr_batch("ITEM-103", 1)
        box_id = batch["first_container_id"]
        self.service.execute_simple_operation(
            {
                "operation_type": "IN",
                "unit_id": box_id,
                "operation_id": "ANALYTICS-IN",
            }
        )
        self.service.execute_simple_operation(
            {
                "operation_type": "OUT",
                "unit_id": box_id,
                "operation_id": "ANALYTICS-OUT",
            }
        )
        dashboard = self.service.dashboard()
        analytics = dashboard["analytics"]
        product = next(
            item for item in analytics["products"] if item["sku"] == "ITEM-103"
        )
        self.assertEqual(analytics["allocation_strategy"], "ABC_SLOTTING")
        self.assertGreater(product["reorder_point"], product["safety_stock"])
        self.assertTrue(product["reorder_now"])
        self.assertEqual(product["abc_class"], "A")
        self.assertGreaterEqual(analytics["turnover_30d_estimate"], 0)

    def test_intelligence_recalculates_location_names_for_the_selected_layout(self) -> None:
        self.service.save_product(
            {
                "sku": "ITEM-103",
                "name": "Test Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 60,
            }
        )
        batch = self.service.generate_container_qr_batch("ITEM-103", 1)
        self.service.execute_simple_operation(
            {
                "operation_type": "IN",
                "unit_id": batch["first_container_id"],
                "operation_id": "INTELLIGENCE-IN",
            }
        )
        before = self.service.dashboard()["analytics"]
        self.assertEqual(
            before["locations"][0]["display_name"],
            "ممر 01 / رف 01 / مستوى 01 / خانة 01",
        )
        self.assertEqual(
            before["intelligence"]["strategy_title"],
            "التسكين حسب حركة المنتج يعمل حاليا",
        )

        self.service.change_settings(
            {
                "layout_type": "AISLE_RACK_BIN",
                "allocation_strategy": "DYNAMIC_RANDOM",
            }
        )
        after = self.service.dashboard()["analytics"]
        self.assertEqual(
            after["locations"][0]["display_name"],
            "ممر 01 / رف 01 / خانة 01",
        )
        self.assertEqual(
            after["intelligence"]["strategy_title"],
            "موازنة السعة تعمل حاليا",
        )
        self.assertGreater(
            after["intelligence"]["relocation_candidate_count"],
            0,
        )
        self.service.change_settings(
            {
                "layout_type": "ZONE_ONLY",
                "allocation_strategy": "DYNAMIC_RANDOM",
            }
        )
        zone_layout = self.service.dashboard()["analytics"]
        self.assertEqual(
            zone_layout["locations"][0]["display_name"],
            "منطقة A",
        )
        self.assertTrue(
            any(
                item["category"] == "التحسين"
                for item in after["intelligence"]["recommendations"]
            )
        )
        self.assertNotEqual(
            before["intelligence"]["score"],
            after["intelligence"]["score"],
        )

    def test_invalid_combined_setting_is_rejected(self) -> None:
        with self.assertRaises(DomainError) as context:
            self.service.change_settings({"allocation_strategy": "NOT_A_STRATEGY"})
        self.assertEqual(context.exception.code, "INVALID_SETTINGS_VALUE")

    def test_dashboard_uses_current_location_occupancy(self) -> None:
        self.receive()
        self.putaway()
        dashboard = self.service.dashboard()
        self.assertEqual(dashboard["stats"]["on_hand"], 10)
        self.assertEqual(dashboard["stats"]["available"], 10)
        self.assertEqual(dashboard["zone_stats"]["A"], 10)

    def test_legacy_migration_is_non_destructive_and_builds_current_state(self) -> None:
        migration = build_migration(
            [
                {
                    "qr_code": "ITEM-103-SN001-IN",
                    "type": "IN",
                    "zone": "Zone A",
                    "timestamp": "2026-01-01 10:00:00",
                },
                {
                    "qr_code": "ITEM-103-SN002-IN",
                    "type": "IN",
                    "zone": "Zone B",
                    "timestamp": "2026-01-01 10:01:00",
                },
                {
                    "qr_code": "ITEM-103-SN001-OUT",
                    "type": "OUT",
                    "zone": "Zone A",
                    "timestamp": "2026-01-01 10:02:00",
                },
            ]
        )
        self.assertEqual(migration["summary"]["legacy_logs"], 3)
        self.assertEqual(migration["summary"]["products"], 1)
        self.assertEqual(migration["summary"]["stock_units"], 1)
        self.assertEqual(migration["products"][0]["on_hand"], 1)
        self.assertEqual(migration["stock_units"][0]["legacy_identity"], "ITEM-103-SN002")


if __name__ == "__main__":
    unittest.main()
