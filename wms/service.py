from __future__ import annotations

import copy
import uuid
from datetime import datetime, timedelta, timezone

from .engine import (
    as_number,
    build_reallocation,
    classify_products_abc,
    clean_quantity,
    normalize_location,
    normalize_product,
    positive_integer,
    suggest_location,
    suggest_pick_plan,
    utc_now_iso,
    validate_identifier,
    validate_locations_for_layout,
    validate_settings,
)
from .errors import DomainError
from .qr_codec import QRCodec
from .repository import WarehouseRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _display_location_for_layout(location: dict, layout_type: str) -> str:
    zone = str(location.get("zone", "")).strip()
    aisle = str(location.get("aisle", "")).strip()
    rack = str(location.get("rack", "")).strip()
    level = str(location.get("level", "")).strip()
    bin_id = str(location.get("bin", "")).strip()
    if layout_type == "ZONE_ONLY":
        return f"Zone {zone}" if zone else location.get("name", location["location_id"])
    if layout_type == "FLOOR_STORAGE":
        return f"Floor zone {zone}" if zone else location.get("name", location["location_id"])
    parts = []
    if aisle:
        parts.append(f"Aisle {aisle}")
    if rack:
        parts.append(f"Rack {rack}")
    if layout_type == "AISLE_RACK_LEVEL_BIN" and level:
        parts.append(f"Level {level}")
    if bin_id:
        parts.append(f"Bin {bin_id}")
    return " / ".join(parts) or location.get("name", location["location_id"])


def _build_warehouse_intelligence(
    *,
    config: dict,
    products: list[dict],
    units: list[dict],
    storage_locations: list[dict],
    location_analytics: list[dict],
    product_analytics: list[dict],
    receiving_units: float,
    utilization: float,
) -> dict:
    strategy = config.get("allocation_strategy", "DYNAMIC_RANDOM")
    layout_type = config.get("layout_type", "AISLE_RACK_LEVEL_BIN")
    product_by_sku = {item["sku"]: item for item in product_analytics}
    location_by_id = {item["location_id"]: item for item in location_analytics}
    active_stock = [
        item
        for item in units
        if item.get("status") == "AVAILABLE"
        and float(item.get("quantity", 0) or 0) > 0
        and item.get("location_id") in location_by_id
    ]

    required_fields = {
        "ZONE_ONLY": ("zone",),
        "FLOOR_STORAGE": ("zone",),
        "AISLE_RACK_BIN": ("aisle", "rack", "bin"),
        "AISLE_RACK_LEVEL_BIN": ("aisle", "rack", "level", "bin"),
    }.get(layout_type, ())
    invalid_layout_locations = [
        location["location_id"]
        for location in storage_locations
        if any(not str(location.get(field, "")).strip() for field in required_fields)
    ]

    def can_fit(location: dict, unit: dict) -> bool:
        capacity = float(location.get("capacity", 0) or 0)
        if capacity <= 0:
            return True
        used = float(location.get("used", 0) or 0)
        quantity = float(unit.get("quantity", 0) or 0)
        if location["location_id"] == unit.get("location_id"):
            used = max(0, used - quantity)
        return used + quantity <= capacity + 0.0001

    def best_location(unit: dict, product: dict) -> dict | None:
        candidates = [
            location
            for location in location_analytics
            if can_fit(location, unit)
        ]
        if not candidates:
            return None
        if strategy == "FIXED_SLOTTING":
            fixed_id = str(product.get("fixed_location_id", "")).strip()
            return next(
                (item for item in candidates if item["location_id"] == fixed_id),
                None,
            )
        if strategy == "ABC_SLOTTING":
            abc_class = product.get("abc_class", "C")
            compatible = [
                item for item in candidates if abc_class in item.get("abc_classes", [])
            ]
            candidates = compatible or candidates
            return min(
                candidates,
                key=lambda item: (
                    int(item.get("travel_rank", 999999)),
                    -float(item.get("remaining") or 0),
                ),
            )
        if strategy == "NEAREST_AVAILABLE":
            return min(
                candidates,
                key=lambda item: int(item.get("travel_rank", 999999)),
            )
        return max(
            candidates,
            key=lambda item: (
                float(item.get("remaining") or 0),
                -int(item.get("travel_rank", 999999)),
            ),
        )

    compliant_count = 0
    relocation_plan = []
    for unit in active_stock:
        product = product_by_sku.get(unit.get("sku"), {})
        target = best_location(unit, product)
        is_compliant = bool(
            target and target["location_id"] == unit.get("location_id")
        )
        if is_compliant:
            compliant_count += 1
            continue
        current = location_by_id.get(unit.get("location_id"), {})
        relocation_plan.append(
            {
                "unit_id": unit.get("unit_id", ""),
                "sku": unit.get("sku", ""),
                "quantity": unit.get("quantity", 0),
                "from_location_id": unit.get("location_id", ""),
                "from_location": current.get(
                    "display_name",
                    unit.get("location_id", ""),
                ),
                "to_location_id": target.get("location_id", "") if target else "",
                "to_location": target.get("display_name", "") if target else "",
                "reason": {
                    "FIXED_SLOTTING": "Move to the product's dedicated location.",
                    "ABC_SLOTTING": "Align the product's ABC class with a closer compatible location.",
                    "NEAREST_AVAILABLE": "Reduce handling distance by using the nearest eligible location.",
                    "DYNAMIC_RANDOM": "Balance capacity by using the location with the most free space.",
                }.get(strategy, "Align this box with the selected placement strategy."),
            }
        )

    placement_compliance = (
        round((compliant_count / len(active_stock)) * 100, 1)
        if active_stock
        else 100
    )
    crowded_locations = [
        item for item in location_analytics if item["utilization_pct"] >= 85
    ]
    critical_locations = [
        item for item in location_analytics if item["utilization_pct"] >= 95
    ]
    empty_locations = [
        item for item in location_analytics if float(item.get("used", 0) or 0) == 0
    ]
    fixed_missing = [
        item for item in product_analytics if not item.get("fixed_location_id")
    ]
    fixed_full = []
    if strategy == "FIXED_SLOTTING":
        for product in product_analytics:
            fixed_id = str(product.get("fixed_location_id", "")).strip()
            fixed_location = location_by_id.get(fixed_id)
            if fixed_id and (
                not fixed_location
                or (
                    fixed_location.get("remaining") is not None
                    and float(fixed_location.get("remaining", 0) or 0) <= 0
                )
            ):
                fixed_full.append(product)
    missing_abc_coverage = [
        abc_class
        for abc_class in ("A", "B", "C")
        if not any(
            abc_class in location.get("abc_classes", [])
            for location in location_analytics
        )
    ]
    distance_ranks = {
        int(item.get("travel_rank", 0) or 0) for item in location_analytics
    }
    distance_not_configured = (
        strategy == "NEAREST_AVAILABLE"
        and len(location_analytics) > 1
        and len(distance_ranks) <= 1
    )
    reorder_products = [item for item in product_analytics if item["reorder_now"]]

    if not storage_locations:
        space_score = 0
    elif utilization > 100:
        space_score = 0
    elif utilization >= 95:
        space_score = 35
    elif utilization >= 85:
        space_score = 70
    elif utilization >= 35:
        space_score = 100
    elif utilization >= 15:
        space_score = 85
    elif utilization > 0:
        space_score = 70
    else:
        space_score = 80

    inventory_score = (
        round(
            max(
                0,
                100 - (len(reorder_products) / max(1, len(product_analytics))) * 100,
            ),
            1,
        )
        if product_analytics
        else 100
    )
    setup_score = 100.0
    if not storage_locations:
        setup_score = 0
    if invalid_layout_locations:
        setup_score -= min(
            60,
            (len(invalid_layout_locations) / max(1, len(storage_locations))) * 60,
        )
    if strategy == "FIXED_SLOTTING" and fixed_missing:
        setup_score -= min(
            70,
            (len(fixed_missing) / max(1, len(product_analytics))) * 70,
        )
    if strategy == "ABC_SLOTTING":
        setup_score -= len(missing_abc_coverage) * 15
    if distance_not_configured:
        setup_score -= 25
    setup_score = round(max(0, setup_score), 1)

    overall_score = round(
        (space_score * 0.25)
        + (placement_compliance * 0.35)
        + (inventory_score * 0.20)
        + (setup_score * 0.20)
    )
    if overall_score >= 90:
        grade = "Excellent"
    elif overall_score >= 75:
        grade = "Good"
    elif overall_score >= 60:
        grade = "Needs attention"
    else:
        grade = "Critical"

    recommendations = []

    def add_recommendation(
        priority: str,
        category: str,
        title: str,
        detail: str,
        action: str,
        impact: str,
        affected: int = 0,
    ) -> None:
        recommendations.append(
            {
                "priority": priority,
                "category": category,
                "title": title,
                "detail": detail,
                "action": action,
                "impact": impact,
                "affected": affected,
            }
        )

    if not storage_locations:
        add_recommendation(
            "HIGH",
            "Setup",
            "Create storage locations",
            "The system has nowhere to place incoming boxes automatically.",
            "Add real storage locations with capacity and distance ranks in Warehouse Settings.",
            "Enables automatic placement and capacity planning.",
        )
    if invalid_layout_locations:
        add_recommendation(
            "HIGH",
            "Layout",
            "Complete the new location addresses",
            f"{len(invalid_layout_locations)} location(s) do not contain all fields required by the selected layout.",
            f"Update: {', '.join(invalid_layout_locations[:5])}.",
            "Makes the location map match the current warehouse structure.",
            len(invalid_layout_locations),
        )
    if strategy == "FIXED_SLOTTING" and fixed_missing:
        add_recommendation(
            "HIGH",
            "Placement",
            "Assign dedicated product locations",
            f"{len(fixed_missing)} product(s) have no fixed location, so new boxes will remain in Receiving.",
            "Open Products & QR and select a fixed storage location for every product.",
            "Prevents receiving delays and wrong-location storage.",
            len(fixed_missing),
        )
    if fixed_full:
        add_recommendation(
            "HIGH",
            "Capacity",
            "Expand full fixed locations",
            f"{len(fixed_full)} dedicated product location(s) have no free unit capacity.",
            "Increase capacity or assign a larger dedicated location before the next delivery.",
            "Prevents incoming boxes from being held in Receiving.",
            len(fixed_full),
        )
    if relocation_plan:
        strategy_action = {
            "DYNAMIC_RANDOM": "Move the listed boxes toward locations with more free capacity.",
            "NEAREST_AVAILABLE": "Move the listed boxes to the nearest eligible locations.",
            "ABC_SLOTTING": "Move fast-moving products to closer ABC-compatible locations.",
            "FIXED_SLOTTING": "Move each listed box to its product's dedicated location.",
        }.get(strategy, "Follow the proposed relocation list.")
        add_recommendation(
            "HIGH" if placement_compliance < 60 else "MEDIUM",
            "Optimization",
            "Realign existing boxes with the selected strategy",
            f"{len(relocation_plan)} existing box(es) do not match the current placement method.",
            strategy_action,
            f"Raises placement compliance from {placement_compliance}% toward 100%.",
            len(relocation_plan),
        )
    if critical_locations:
        add_recommendation(
            "HIGH",
            "Capacity",
            "Relieve critical storage locations",
            f"{len(critical_locations)} location(s) are at least 95% full.",
            "Move stock to low-utilization locations and reserve at least 15% free capacity for incoming boxes.",
            "Reduces overflow risk and receiving bottlenecks.",
            len(critical_locations),
        )
    elif crowded_locations:
        add_recommendation(
            "MEDIUM",
            "Capacity",
            "Protect free receiving capacity",
            f"{len(crowded_locations)} location(s) are above 85% utilization.",
            "Balance stock into empty or lightly used locations before the next inbound batch.",
            "Keeps putaway automatic during busy periods.",
            len(crowded_locations),
        )
    if receiving_units > 0:
        add_recommendation(
            "HIGH",
            "Operations",
            "Clear the Receiving backlog",
            f"{clean_quantity(receiving_units)} unit(s) are waiting outside normal storage.",
            "Resolve missing assignments or capacity issues, then put the waiting boxes away.",
            "Restores accurate availability and frees the receiving area.",
        )
    if reorder_products:
        add_recommendation(
            "HIGH" if len(reorder_products) >= 3 else "MEDIUM",
            "Inventory",
            "Review purchase orders",
            f"{len(reorder_products)} product(s) are at or below their calculated reorder point.",
            "Prioritize Class A products, then confirm lead times and create purchase orders.",
            "Reduces stockout risk using actual outbound demand.",
            len(reorder_products),
        )
    if distance_not_configured:
        add_recommendation(
            "MEDIUM",
            "Travel",
            "Differentiate location distance ranks",
            "All locations have the same distance rank, so Nearest available cannot optimize travel.",
            "Set rank 1 for the closest location, then increase ranks as travel distance grows.",
            "Allows the system to choose genuinely shorter routes.",
        )
    if strategy == "ABC_SLOTTING" and missing_abc_coverage:
        add_recommendation(
            "HIGH",
            "ABC",
            "Complete ABC location coverage",
            f"No active storage location accepts class(es): {', '.join(missing_abc_coverage)}.",
            "Update location ABC rules so A, B, and C products each have at least one eligible area.",
            "Prevents fallback placement that weakens ABC optimization.",
            len(missing_abc_coverage),
        )
    if (
        utilization < 20
        and len(empty_locations) >= 2
        and float(sum(item.get("used", 0) or 0 for item in location_analytics)) > 0
    ):
        add_recommendation(
            "LOW",
            "Space",
            "Consolidate lightly used storage",
            f"{len(empty_locations)} locations are empty while warehouse utilization is only {utilization}%.",
            "Consolidate slow-moving stock into fewer areas and keep unused areas available for peaks.",
            "Simplifies counting and reduces unnecessary travel.",
            len(empty_locations),
        )
    if not recommendations:
        add_recommendation(
            "LOW",
            "Control",
            "Maintain the current warehouse setup",
            "No critical placement, capacity, or replenishment issue was detected.",
            "Review this dashboard after every major inbound batch or settings change.",
            "Keeps performance stable as activity grows.",
        )

    recommendations.sort(
        key=lambda item: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(
            item["priority"],
            3,
        )
    )
    strategy_titles = {
        "DYNAMIC_RANDOM": "Capacity balancing is active",
        "NEAREST_AVAILABLE": "Travel reduction is active",
        "ABC_SLOTTING": "Movement-based slotting is active",
        "FIXED_SLOTTING": "Dedicated product placement is active",
    }
    strategy_descriptions = {
        "DYNAMIC_RANDOM": (
            "New boxes are directed to the eligible location with the most free capacity. "
            f"{len(relocation_plan)} existing box(es) would be placed differently under this rule."
        ),
        "NEAREST_AVAILABLE": (
            "New boxes are directed to the lowest distance rank with enough capacity. "
            f"Current placement compliance is {placement_compliance}%."
        ),
        "ABC_SLOTTING": (
            "Outbound movement determines A, B, and C classes, then faster products are kept closer. "
            f"{len(relocation_plan)} existing box(es) need ABC realignment."
        ),
        "FIXED_SLOTTING": (
            "Every product uses only its assigned dedicated location. "
            f"{len(fixed_missing)} product(s) still need an assignment."
        ),
    }
    return {
        "score": overall_score,
        "grade": grade,
        "subscores": {
            "space": space_score,
            "placement": placement_compliance,
            "inventory": inventory_score,
            "setup": setup_score,
        },
        "placement_compliance_pct": placement_compliance,
        "stored_box_count": len(active_stock),
        "compliant_box_count": compliant_count,
        "relocation_candidate_count": len(relocation_plan),
        "critical_location_count": len(critical_locations),
        "crowded_location_count": len(crowded_locations),
        "empty_location_count": len(empty_locations),
        "receiving_units": clean_quantity(receiving_units),
        "strategy_title": strategy_titles.get(
            strategy,
            "Warehouse placement analysis",
        ),
        "strategy_description": strategy_descriptions.get(
            strategy,
            "The analysis uses the currently selected placement method.",
        ),
        "settings_impact_message": (
            "The analysis was recalculated for the current settings. Existing boxes stay in their "
            "physical locations until a person or connected machine completes the proposed moves; "
            "all new Box In operations use the new method immediately."
        ),
        "recommendations": recommendations[:10],
        "relocation_plan": relocation_plan[:100],
    }


class WarehouseService:
    def __init__(self, repository: WarehouseRepository, qr_codec: QRCodec) -> None:
        self.repository = repository
        self.qr_codec = qr_codec

    def get_settings(self) -> dict:
        return self.repository.get_config()

    def change_settings(self, payload: dict) -> dict:
        current = self.repository.get_config()
        updated = validate_settings(payload, current)
        products = self.repository.list_products()
        locations = self.repository.list_locations()
        validate_locations_for_layout(locations, updated["layout_type"])
        product_updates: list[dict] = []
        tasks: list[dict] = []
        if bool(payload.get("reallocate_existing", False)):
            units = self.repository.list_stock_units()
            product_updates, tasks = build_reallocation(
                updated,
                products,
                units,
                locations,
            )
        updated["status"] = "RECONFIGURING" if tasks else "ACTIVE"
        updated["pending_relocation_tasks"] = len(tasks)
        self.repository.save_configuration(updated, product_updates, tasks)
        return {
            "settings": updated,
            "reallocation_tasks_created": len(tasks),
            "message": (
                "تم حفظ الإعدادات وإنشاء مهام النقل."
                if tasks
                else "تم حفظ إعدادات المخزن. ستُطبق تلقائيًا على العمليات الجديدة."
            ),
        }

    def list_products(self) -> list[dict]:
        return self.repository.list_products()

    def save_product(self, payload: dict) -> dict:
        sku = str(payload.get("sku", "")).strip().upper()
        existing = self.repository.get_product(sku) if sku else None
        product = normalize_product(
            payload,
            self.repository.get_config().get("default_tracking_type", "CONTAINER"),
            existing,
        )
        if (
            existing
            and float(existing.get("on_hand", 0) or 0) > 0
            and product["tracking_type"] != existing.get("tracking_type")
        ):
            raise DomainError(
                "لا يمكن تغيير طريقة تتبع منتج لديه مخزون حالي.",
                code="TRACKING_CHANGE_WITH_STOCK",
                status_code=409,
            )
        fixed_location_id = str(product.get("fixed_location_id", "")).strip().upper()
        if fixed_location_id:
            fixed_location = self.repository.get_location(fixed_location_id)
            if (
                not fixed_location
                or fixed_location.get("location_type") != "STORAGE"
                or not fixed_location.get("active", True)
            ):
                raise DomainError(
                    "The fixed product location must be an active storage location.",
                    code="INVALID_FIXED_LOCATION",
                    status_code=409,
                    details={"fixed_location_id": fixed_location_id},
                )
            product["fixed_location_id"] = fixed_location_id
        return self.repository.save_product(product)

    def list_locations(self) -> list[dict]:
        return self.repository.list_locations()

    def save_location(self, payload: dict) -> dict:
        location_id = str(payload.get("location_id", "")).strip().upper()
        existing = self.repository.get_location(location_id) if location_id else None
        location = normalize_location(payload, existing)
        validate_locations_for_layout(
            [location],
            self.repository.get_config().get("layout_type", "AISLE_RACK_LEVEL_BIN"),
        )
        return self.repository.save_location(location)

    def list_stock_units(self) -> list[dict]:
        return self.repository.list_stock_units()

    def create_movement(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise DomainError("بيانات الحركة غير صحيحة.", code="INVALID_MOVEMENT")
        command = copy.deepcopy(payload)
        command["movement_type"] = str(command.get("movement_type", "")).strip().upper()
        command["event_id"] = str(command.get("event_id") or _new_id("EVT")).strip().upper()
        command["source"] = str(command.get("source", "DASHBOARD")).strip().upper()
        if command.get("sku"):
            command["sku"] = str(command["sku"]).strip().upper()
        if command.get("unit_id"):
            command["unit_id"] = str(command["unit_id"]).strip().upper()
        if command.get("to_location_id"):
            command["to_location_id"] = str(command["to_location_id"]).strip().upper()

        if command["movement_type"] in {"RECEIVE", "RETURN"}:
            label = None
            if command.get("unit_id"):
                label = self.repository.get_container_label(command["unit_id"])
            if label:
                supplied_sku = str(command.get("sku", "")).strip().upper()
                if supplied_sku and supplied_sku != label["sku"]:
                    raise DomainError(
                        "الـSKU لا يطابق هوية الصندوق المولّدة.",
                        code="CONTAINER_SKU_MISMATCH",
                        status_code=409,
                    )
                command["sku"] = label["sku"]
                command["tracking_type"] = "CONTAINER"
                if command.get("quantity") not in {None, ""}:
                    supplied_quantity = as_number(
                        command["quantity"],
                        field="quantity",
                        minimum=0.0001,
                    )
                    if supplied_quantity != float(label["units_per_box"]):
                        raise DomainError(
                            "كمية الصندوق لا تطابق عدد القطع الثابت المسجل للمنتج.",
                            code="CONTAINER_QUANTITY_MISMATCH",
                            details={"units_per_box": label["units_per_box"]},
                            status_code=409,
                        )
                command["quantity"] = label["units_per_box"]
            tracking_type = str(
                command.get(
                    "tracking_type",
                    self.repository.get_config().get("default_tracking_type", "CONTAINER"),
                )
            ).strip().upper()
            command["tracking_type"] = tracking_type
            if not command.get("unit_id"):
                prefix = {
                    "QUANTITY": "QTY",
                    "LOT": "LOT",
                    "CONTAINER": "BOX",
                    "SERIAL": "SER",
                }.get(tracking_type, "UNIT")
                command["unit_id"] = _new_id(prefix)
            if not command.get("to_location_id"):
                command["to_location_id"] = (
                    "RECEIVING-01" if command["movement_type"] == "RECEIVE" else "QUARANTINE-01"
                )

        if command["movement_type"] in {"PUTAWAY", "MOVE", "PICK"} and not command.get("new_unit_id"):
            command["new_unit_id"] = _new_id("SPLIT")

        result = self.repository.process_movement(command)
        result["status"] = "success"
        if result.get("duplicate"):
            result["message"] = "تم تجاهل الطلب المكرر وإرجاع الحركة المسجلة سابقًا."
        else:
            result["message"] = "تم تسجيل الحركة بنجاح."
        return result

    def execute_simple_operation(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise DomainError("بيانات العملية غير صحيحة.", code="INVALID_OPERATION")
        operation_type = str(payload.get("operation_type", "")).strip().upper()
        allowed = {"IN", "OUT", "RETURN"}
        if operation_type not in allowed:
            raise DomainError(
                "نوع العملية غير مدعوم.",
                code="INVALID_SIMPLE_OPERATION",
                details={"allowed": sorted(allowed)},
            )
        unit_id = validate_identifier(payload.get("unit_id"), "unit_id").upper()
        operation_id = validate_identifier(
            payload.get("operation_id") or _new_id("OP"),
            "operation_id",
        ).upper()
        operator_id = str(payload.get("operator_id", "")).strip()
        source = str(payload.get("source", "SIMPLE_DASHBOARD")).strip().upper() or "SIMPLE_DASHBOARD"
        movements = []

        if operation_type == "IN":
            movement = self.create_movement(
                {
                    "event_id": f"{operation_id}-IN",
                    "movement_type": "RECEIVE",
                    "display_operation_type": "IN",
                    "unit_id": unit_id,
                    "source": source,
                    "operator_id": operator_id,
                }
            )
            movements.append(movement["movement"])
            placement = self._auto_store_unit(
                unit_id,
                operation_id,
                movements,
                operator_id=operator_id,
                display_operation_type="IN",
            )
            message = (
                f"Box received and stored in {placement['location_id']}."
                if placement["stored"]
                else placement["message"]
            )
        elif operation_type == "RETURN":
            reason = str(payload.get("reason", "")).strip()
            if not reason:
                raise DomainError(
                    "Enter the reason for this retrieval.",
                    code="RETURN_REASON_REQUIRED",
                    status_code=400,
                )
            unit = self.repository.get_stock_unit(unit_id)
            if not unit:
                raise DomainError(
                    "الصندوق غير موجود في سجل المخزن.",
                    code="STOCK_UNIT_NOT_FOUND",
                    status_code=404,
                )
            if unit.get("status") != "SHIPPED":
                raise DomainError(
                    "Only a previously shipped box can be retrieved.",
                    code="UNIT_NOT_SHIPPED",
                    status_code=409,
                )
            product = self.repository.get_product(unit["sku"]) or {}
            movement = self.create_movement(
                {
                    "event_id": f"{operation_id}-RETURN",
                    "movement_type": "RETURN",
                    "display_operation_type": "RETRIEVE",
                    "unit_id": unit_id,
                    "sku": unit["sku"],
                    "tracking_type": unit.get("tracking_type", "CONTAINER"),
                    "quantity": int(product.get("units_per_box", 1) or 1),
                    "source": source,
                    "operator_id": operator_id,
                    "reason": reason,
                }
            )
            movements.append(movement["movement"])
            placement = self._auto_store_unit(
                unit_id,
                operation_id,
                movements,
                operator_id=operator_id,
                display_operation_type="RETRIEVE",
            )
            message = (
                f"Box retrieved and stored in {placement['location_id']}."
                if placement["stored"]
                else placement["message"]
            )
        elif operation_type == "OUT":
            unit = self.repository.get_stock_unit(unit_id)
            if not unit:
                raise DomainError(
                    "الصندوق غير موجود داخل المخزن.",
                    code="STOCK_UNIT_NOT_FOUND",
                    status_code=404,
                )
            quantity = float(unit.get("quantity", 0) or 0)
            if quantity <= 0:
                raise DomainError(
                    "هذا الصندوق خارج المخزن بالفعل.",
                    code="UNIT_ALREADY_OUT",
                    status_code=409,
                )
            movement = self.create_movement(
                {
                    "event_id": f"{operation_id}-OUT",
                    "movement_type": "SHIP",
                    "display_operation_type": "OUT",
                    "unit_id": unit_id,
                    "quantity": quantity,
                    "source": source,
                    "operator_id": operator_id,
                }
            )
            movements.append(movement["movement"])
            message = "Box shipped and deducted from inventory."
        return {
            "status": "success",
            "operation_type": operation_type,
            "message": message,
            "unit": self.repository.get_stock_unit(unit_id),
            "movements": movements,
            "placement": placement if operation_type in {"IN", "RETURN"} else None,
        }

    def _auto_store_unit(
        self,
        unit_id: str,
        operation_id: str,
        movements: list[dict],
        *,
        operator_id: str = "",
        display_operation_type: str = "IN",
    ) -> dict:
        unit = self.repository.get_stock_unit(unit_id)
        if not unit:
            return {
                "stored": False,
                "location_id": "",
                "strategy": self.repository.get_config().get("allocation_strategy", ""),
                "error_code": "STOCK_UNIT_NOT_FOUND",
                "message": "The box could not be found after receipt.",
            }
        try:
            suggestion = self.suggest_unit_location(unit_id)
        except DomainError as error:
            if error.code in {
                "NO_LOCATION_AVAILABLE",
                "FIXED_LOCATION_REQUIRED",
                "FIXED_LOCATION_FULL",
                "INVALID_FIXED_LOCATION",
            }:
                messages = {
                    "FIXED_LOCATION_REQUIRED": (
                        "Box received into the receiving area. Assign a fixed location to this product."
                    ),
                    "FIXED_LOCATION_FULL": (
                        "Box received into the receiving area. Its fixed location is full."
                    ),
                    "INVALID_FIXED_LOCATION": (
                        "Box received into the receiving area. Its fixed location is inactive or invalid."
                    ),
                    "NO_LOCATION_AVAILABLE": (
                        "Box received into the receiving area. No storage location has enough free capacity."
                    ),
                }
                return {
                    "stored": False,
                    "location_id": unit.get("location_id", ""),
                    "strategy": self.repository.get_config().get("allocation_strategy", ""),
                    "error_code": error.code,
                    "message": messages[error.code],
                }
            raise
        movement = self.create_movement(
            {
                "event_id": f"{operation_id}-STORE",
                "movement_type": "PUTAWAY",
                "display_operation_type": display_operation_type,
                "unit_id": unit_id,
                "quantity": unit["quantity"],
                "to_location_id": suggestion["suggested_location"]["location_id"],
                "source": "AUTO_ALLOCATION",
                "operator_id": operator_id,
            }
        )
        movements.append(movement["movement"])
        return {
            "stored": True,
            "location_id": suggestion["suggested_location"]["location_id"],
            "location_name": suggestion["suggested_location"].get("name", ""),
            "strategy": suggestion["strategy"],
            "error_code": "",
            "message": "",
        }

    def get_reallocation_tasks(self, status: str | None = None) -> list[dict]:
        normalized = str(status or "").strip().upper() or None
        return self.repository.list_reallocation_tasks(normalized)

    def complete_reallocation_task(self, task_id: str, payload: dict | None = None) -> dict:
        task_id = validate_identifier(task_id, "task_id")
        task = self.repository.get_reallocation_task(task_id)
        if not task:
            raise DomainError("مهمة النقل غير موجودة.", code="TASK_NOT_FOUND", status_code=404)
        if task.get("status") == "COMPLETED":
            return {"status": "success", "task": task, "duplicate": True}
        if task.get("status") != "PENDING":
            raise DomainError(
                "مهمة النقل ليست في حالة تسمح بالتنفيذ.",
                code="TASK_NOT_PENDING",
                status_code=409,
            )
        event_id = str((payload or {}).get("event_id") or _new_id("RELOC-EVT")).upper()
        movement_result = self.create_movement(
            {
                "event_id": event_id,
                "movement_type": "MOVE",
                "unit_id": task["unit_id"],
                "quantity": task["quantity"],
                "to_location_id": task["to_location_id"],
                "source": str((payload or {}).get("source", "REALLOCATION")),
                "operator_id": str((payload or {}).get("operator_id", "")),
                "reason": f"Reallocation task {task_id}",
            }
        )
        completed = self.repository.complete_reallocation_task(task_id, event_id)
        if not self.repository.list_reallocation_tasks("PENDING"):
            self.repository.set_config_status("ACTIVE")
        return {
            "status": "success",
            "task": completed,
            "movement": movement_result["movement"],
        }

    def suggest_unit_location(self, unit_id: str) -> dict:
        unit_id = validate_identifier(unit_id, "unit_id").upper()
        unit = self.repository.get_stock_unit(unit_id)
        if not unit:
            raise DomainError("وحدة المخزون غير موجودة.", code="STOCK_UNIT_NOT_FOUND", status_code=404)
        product = self.repository.get_product(unit["sku"])
        if not product:
            raise DomainError("المنتج غير موجود.", code="PRODUCT_NOT_FOUND", status_code=404)
        config = self.repository.get_config()
        if config.get("allocation_strategy") == "ABC_SLOTTING":
            classified = classify_products_abc(self.repository.list_products())
            product = next(
                (item for item in classified if item.get("sku") == unit["sku"]),
                product,
            )
        if config.get("allocation_strategy") == "FIXED_SLOTTING":
            fixed_location_id = str(product.get("fixed_location_id", "")).strip().upper()
            if not fixed_location_id:
                raise DomainError(
                    "Assign a fixed storage location to this product first.",
                    code="FIXED_LOCATION_REQUIRED",
                    status_code=409,
                )
            fixed_location = self.repository.get_location(fixed_location_id)
            if (
                not fixed_location
                or fixed_location.get("location_type") != "STORAGE"
                or not fixed_location.get("active", True)
            ):
                raise DomainError(
                    "The product's fixed storage location is invalid or inactive.",
                    code="INVALID_FIXED_LOCATION",
                    status_code=409,
                )
        suggestion = suggest_location(
            config,
            product,
            unit,
            self.repository.list_locations(),
        )
        if not suggestion:
            if config.get("allocation_strategy") == "FIXED_SLOTTING":
                raise DomainError(
                    "The product's fixed location does not have enough free capacity.",
                    code="FIXED_LOCATION_FULL",
                    status_code=409,
                    details={"fixed_location_id": product.get("fixed_location_id", "")},
                )
            raise DomainError(
                "لا يوجد موقع مناسب يملك سعة كافية.",
                code="NO_LOCATION_AVAILABLE",
                status_code=409,
            )
        return {
            "unit_id": unit_id,
            "current_location_id": unit.get("location_id"),
            "suggested_location": suggestion,
            "strategy": config.get("allocation_strategy", "DYNAMIC_RANDOM"),
            "abc_class": product.get("abc_class", "C"),
        }

    def suggest_picking(self, sku: str, quantity: float) -> dict:
        return suggest_pick_plan(
            self.repository.get_config(),
            sku,
            quantity,
            self.repository.list_stock_units(),
            self.repository.list_locations(),
        )

    def generate_qr_payload(self, entity_type: str, entity_id: str) -> str:
        return self.qr_codec.encode(entity_type, entity_id)

    def generate_container_qr_batch(self, sku: str, count) -> dict:
        normalized_sku = validate_identifier(sku, "sku").upper()
        normalized_count = positive_integer(count, field="count", maximum=5000)
        product = self.repository.get_product(normalized_sku)
        if not product:
            raise DomainError(
                "المنتج غير موجود. أضف المنتج أولًا.",
                code="PRODUCT_NOT_FOUND",
                status_code=404,
            )
        if product.get("tracking_type") != "CONTAINER":
            raise DomainError(
                "توليد QR للصناديق متاح للمنتجات من نوع CONTAINER.",
                code="PRODUCT_NOT_CONTAINER_TRACKED",
                status_code=409,
            )
        batch_id = _new_id("QRB")
        labels = self.repository.reserve_container_labels(
            normalized_sku,
            normalized_count,
            batch_id,
        )
        for label in labels:
            label["qr_payload"] = self.generate_qr_payload(
                "CONTAINER",
                label["container_id"],
            )
        return {
            "batch_id": batch_id,
            "sku": normalized_sku,
            "product_name": product.get("name", normalized_sku),
            "count": normalized_count,
            "units_per_box": int(product.get("units_per_box", 1) or 1),
            "total_units": normalized_count
            * int(product.get("units_per_box", 1) or 1),
            "first_container_id": labels[0]["container_id"],
            "last_container_id": labels[-1]["container_id"],
            "labels": labels,
        }

    def resolve_qr(self, payload: str) -> dict:
        decoded = self.qr_codec.decode(payload)
        entity_type = decoded["entity_type"]
        entity_id = decoded["entity_id"].upper()
        entity = None
        if entity_type == "PRODUCT":
            entity = self.repository.get_product(entity_id)
        elif entity_type == "LOCATION":
            entity = self.repository.get_location(entity_id)
        elif entity_type in {"STOCK_UNIT", "CONTAINER"}:
            entity = self.repository.get_stock_unit(entity_id)
            if not entity:
                entity = self.repository.get_container_label(entity_id)
        if not entity:
            raise DomainError(
                "الـQR صحيح لكن العنصر غير موجود.",
                code="QR_ENTITY_NOT_FOUND",
                status_code=404,
            )
        return {**decoded, "entity_id": entity_id, "entity": entity}

    def resolve_scan_value(self, value: str) -> dict:
        normalized = str(value or "").strip()
        if normalized.startswith("WMS1|"):
            return self.resolve_qr(normalized)
        entity_id = validate_identifier(normalized, "qr_code").upper()
        entity = self.repository.get_stock_unit(entity_id)
        if entity:
            return {
                "entity_type": "CONTAINER",
                "entity_id": entity_id,
                "entity": entity,
            }
        label = self.repository.get_container_label(entity_id)
        if label:
            return {
                "entity_type": "CONTAINER",
                "entity_id": entity_id,
                "entity": label,
            }
        raise DomainError(
            "لم يتم العثور على صندوق بهذا الكود.",
            code="QR_ENTITY_NOT_FOUND",
            status_code=404,
        )

    def dashboard(self) -> dict:
        config = self.repository.get_config()
        products = self.repository.list_products()
        units = self.repository.list_stock_units()
        locations = self.repository.list_locations()
        movements = self.repository.list_movements(200)
        pending_tasks = self.repository.list_reallocation_tasks("PENDING")

        on_hand = sum(float(item.get("on_hand", 0) or 0) for item in products)
        available = sum(float(item.get("available", 0) or 0) for item in products)
        receiving = sum(
            float(item.get("quantity", 0) or 0)
            for item in units
            if item.get("status") == "RECEIVED"
        )
        quarantine = sum(
            float(item.get("quantity", 0) or 0)
            for item in units
            if item.get("status") == "QUARANTINE"
        )
        picked = sum(
            float(item.get("quantity", 0) or 0)
            for item in units
            if item.get("status") == "PICKED"
        )
        storage_locations = [
            item
            for item in locations
            if item.get("location_type") == "STORAGE" and item.get("active", True)
        ]
        capacity = sum(float(item.get("capacity_units", 0) or 0) for item in storage_locations)
        used = sum(float(item.get("current_units", 0) or 0) for item in storage_locations)
        utilization = round((used / capacity) * 100, 1) if capacity else 0

        now = datetime.now(timezone.utc)
        window_start = now - timedelta(days=30)
        outbound_by_sku: dict[str, float] = {}
        outbound_dates: list[datetime] = []
        for movement in movements:
            technical_type = (
                movement.get("wms_movement_type")
                or {
                    "IN": "RECEIVE",
                    "OUT": "SHIP",
                    "RETRIEVE": "RETURN",
                }.get(movement.get("movement_type"), movement.get("movement_type"))
            )
            if technical_type != "SHIP":
                continue
            try:
                occurred_at = datetime.fromisoformat(
                    str(movement.get("occurred_at", "")).replace("Z", "+00:00")
                )
                if occurred_at.tzinfo is None:
                    occurred_at = occurred_at.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue
            if occurred_at < window_start:
                continue
            sku = str(movement.get("sku", "")).strip().upper()
            outbound_by_sku[sku] = outbound_by_sku.get(sku, 0) + float(
                movement.get("quantity", 0) or 0
            )
            outbound_dates.append(occurred_at)

        if outbound_dates:
            demand_window_days = max(
                1,
                min(30, (now - min(outbound_dates)).days + 1),
            )
        else:
            demand_window_days = 30

        classified_products = {
            item["sku"]: item for item in classify_products_abc(products)
        }
        product_analytics = []
        for product in products:
            sku = product["sku"]
            shipped_30d = outbound_by_sku.get(sku, 0)
            average_daily_demand = shipped_30d / demand_window_days
            safety_stock = float(product.get("safety_stock", 0) or 0)
            lead_time_days = int(product.get("lead_time_days", 7) or 7)
            reorder_point = safety_stock + average_daily_demand * lead_time_days
            on_hand_value = float(product.get("on_hand", 0) or 0)
            average_inventory_estimate = max(
                1,
                (on_hand_value + shipped_30d) / 2,
            )
            product_analytics.append(
                {
                    "sku": sku,
                    "name": product.get("name", sku),
                    "abc_class": classified_products.get(sku, product).get(
                        "abc_class",
                        "C",
                    ),
                    "available": product.get("available", 0),
                    "shipped_30d": clean_quantity(shipped_30d),
                    "average_daily_demand": clean_quantity(average_daily_demand),
                    "safety_stock": product.get("safety_stock", 0),
                    "lead_time_days": lead_time_days,
                    "reorder_point": clean_quantity(reorder_point),
                    "reorder_now": float(product.get("available", 0) or 0)
                    <= reorder_point,
                    "turnover_30d_estimate": round(
                        shipped_30d / average_inventory_estimate,
                        2,
                    ),
                    "fixed_location_id": product.get("fixed_location_id", ""),
                }
            )
        product_analytics.sort(
            key=lambda item: (
                not item["reorder_now"],
                {"A": 0, "B": 1, "C": 2}.get(item["abc_class"], 3),
                item["sku"],
            )
        )

        low_stock = [
            {
                "sku": item["sku"],
                "name": item["name"],
                "available": item["available"],
                "safety_stock": item["safety_stock"],
                "reorder_point": item["reorder_point"],
            }
            for item in product_analytics
            if item["reorder_now"]
        ]

        fixed_products_by_location: dict[str, int] = {}
        for product in products:
            fixed_location_id = str(product.get("fixed_location_id", "")).strip()
            if fixed_location_id:
                fixed_products_by_location[fixed_location_id] = (
                    fixed_products_by_location.get(fixed_location_id, 0) + 1
                )

        location_analytics = []
        zone_analytics: dict[str, dict] = {}
        weighted_travel_total = 0.0
        for location in storage_locations:
            zone = location.get("zone") or "UNASSIGNED"
            location_capacity = float(location.get("capacity_units", 0) or 0)
            location_used = float(location.get("current_units", 0) or 0)
            remaining = (
                max(0, location_capacity - location_used)
                if location_capacity > 0
                else None
            )
            location_utilization = (
                round((location_used / location_capacity) * 100, 1)
                if location_capacity
                else 0
            )
            travel_rank = int(location.get("travel_rank", 0) or 0)
            weighted_travel_total += location_used * travel_rank
            location_analytics.append(
                {
                    "location_id": location["location_id"],
                    "name": location.get("name", location["location_id"]),
                    "display_name": _display_location_for_layout(
                        location,
                        config.get("layout_type", "AISLE_RACK_LEVEL_BIN"),
                    ),
                    "zone": zone,
                    "aisle": location.get("aisle", ""),
                    "rack": location.get("rack", ""),
                    "level": location.get("level", ""),
                    "bin": location.get("bin", ""),
                    "capacity": clean_quantity(location_capacity),
                    "used": clean_quantity(location_used),
                    "remaining": (
                        clean_quantity(remaining)
                        if remaining is not None
                        else None
                    ),
                    "utilization_pct": location_utilization,
                    "travel_rank": travel_rank,
                    "abc_classes": location.get("abc_classes", ["A", "B", "C"]),
                    "fixed_product_count": fixed_products_by_location.get(
                        location["location_id"],
                        0,
                    ),
                }
            )
            zone_entry = zone_analytics.setdefault(
                zone,
                {"used": 0.0, "capacity": 0.0, "location_count": 0},
            )
            zone_entry["used"] += location_used
            zone_entry["capacity"] += location_capacity
            zone_entry["location_count"] += 1
        for zone_entry in zone_analytics.values():
            zone_entry["used"] = clean_quantity(zone_entry["used"])
            zone_entry["capacity"] = clean_quantity(zone_entry["capacity"])
            zone_entry["utilization_pct"] = (
                round(
                    (float(zone_entry["used"]) / float(zone_entry["capacity"]))
                    * 100,
                    1,
                )
                if zone_entry["capacity"]
                else 0
            )
        location_analytics.sort(
            key=lambda item: (-item["utilization_pct"], item["travel_rank"])
        )

        shipped_total_30d = sum(outbound_by_sku.values())
        average_inventory_total = max(1, (on_hand + shipped_total_30d) / 2)
        missing_fixed_assignments = sum(
            1 for product in products if not product.get("fixed_location_id")
        )
        intelligence = _build_warehouse_intelligence(
            config=config,
            products=products,
            units=units,
            storage_locations=storage_locations,
            location_analytics=location_analytics,
            product_analytics=product_analytics,
            receiving_units=receiving,
            utilization=utilization,
        )

        return {
            "settings": config,
            "stats": {
                "product_count": len(products),
                "stock_unit_count": len([item for item in units if item.get("status") in {"RECEIVED", "AVAILABLE", "PICKED", "QUARANTINE"}]),
                "on_hand": on_hand,
                "available": available,
                "receiving": receiving,
                "picked": picked,
                "quarantine": quarantine,
                "space_utilization_pct": utilization,
                "pending_relocation_tasks": len(pending_tasks),
            },
            "low_stock_alerts": low_stock,
            "zone_stats": {
                zone: details["used"]
                for zone, details in zone_analytics.items()
            },
            "analytics": {
                "demand_window_days": demand_window_days,
                "space": {
                    "used": clean_quantity(used),
                    "capacity": clean_quantity(capacity),
                    "utilization_pct": utilization,
                },
                "reorder_product_count": len(low_stock),
                "shipped_30d": clean_quantity(shipped_total_30d),
                "turnover_30d_estimate": round(
                    shipped_total_30d / average_inventory_total,
                    2,
                ),
                "average_travel_rank": round(
                    weighted_travel_total / used,
                    1,
                )
                if used
                else 0,
                "allocation_strategy": config.get(
                    "allocation_strategy",
                    "DYNAMIC_RANDOM",
                ),
                "layout_type": config.get(
                    "layout_type",
                    "AISLE_RACK_LEVEL_BIN",
                ),
                "fixed_assignments_missing": (
                    missing_fixed_assignments
                    if config.get("allocation_strategy") == "FIXED_SLOTTING"
                    else 0
                ),
                "zones": zone_analytics,
                "locations": location_analytics,
                "products": product_analytics,
                "intelligence": intelligence,
            },
            "recent_movements": movements,
            "pending_relocation_tasks": pending_tasks[:20],
            "generated_at": utc_now_iso(),
        }
