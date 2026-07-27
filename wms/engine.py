from __future__ import annotations

import copy
import itertools
import math
import re
from datetime import datetime, timezone

from .constants import (
    ALLOCATION_STRATEGIES,
    LAYOUT_TYPES,
    LOCATION_TYPES,
    MOVEMENT_TYPES,
    PICKING_STRATEGIES,
    TRACKING_TYPES,
)
from .errors import DomainError

SAFE_IDENTIFIER = re.compile(r"^[A-Za-z0-9._:-]{1,96}$")
AVAILABLE_STATUSES = {"AVAILABLE"}
NON_EMPTY_STATUSES = {
    "RECEIVED",
    "AVAILABLE",
    "PICKED",
    "QUARANTINE",
}
BOX_CAPACITY_TRACKING_TYPES = {"CONTAINER", "SERIAL"}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def as_number(value, *, field: str, minimum: float | None = None) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise DomainError(
            f"قيمة {field} يجب أن تكون رقمًا.",
            code="INVALID_NUMBER",
            details={"field": field},
        )
    if not math.isfinite(result):
        raise DomainError(
            f"قيمة {field} غير صالحة.",
            code="INVALID_NUMBER",
            details={"field": field},
        )
    if minimum is not None and result < minimum:
        raise DomainError(
            f"قيمة {field} يجب ألا تقل عن {minimum}.",
            code="NUMBER_OUT_OF_RANGE",
            details={"field": field, "minimum": minimum},
        )
    return result


def clean_quantity(value: float) -> int | float:
    rounded = round(float(value), 4)
    return int(rounded) if rounded.is_integer() else rounded


def location_capacity_footprint(
    tracking_type: str | None,
    quantity: float | int | None,
) -> float:
    """Return how much physical location capacity an inventory unit consumes.

    Product quantities are still stored as pieces.  Location capacity, however,
    is a count of physical boxes/containers for container-tracked inventory.
    This keeps a box containing 12 pieces equal to *one* occupied place.
    Quantity- and lot-tracked inventory continue to consume their numeric
    quantity because they are not represented by one physical container.
    """

    parsed_quantity = float(quantity or 0)
    if parsed_quantity <= 0:
        return 0.0
    normalized_tracking = str(tracking_type or "CONTAINER").strip().upper()
    if normalized_tracking in BOX_CAPACITY_TRACKING_TYPES:
        return 1.0
    return parsed_quantity


def location_occupancy_for_unit(unit: dict | None) -> float:
    if not unit:
        return 0.0
    return location_capacity_footprint(
        unit.get("tracking_type", "CONTAINER"),
        unit.get("quantity", 0),
    )


def _move_occupancy_deltas(source_unit: dict, quantity: float) -> tuple[float, float]:
    """Return source/destination capacity deltas for a move or pick.

    A whole container moves one occupied box from A to B.  A partial split
    leaves the original box in A and creates one new box in B, so only B gains
    one occupied place.  Non-container tracking keeps the legacy quantity
    semantics.
    """

    tracking_type = str(source_unit.get("tracking_type", "CONTAINER")).upper()
    source_quantity = float(source_unit.get("quantity", 0) or 0)
    if tracking_type in BOX_CAPACITY_TRACKING_TYPES:
        whole_unit = quantity >= source_quantity - 0.0001
        return (-1.0 if whole_unit else 0.0, 1.0)
    return (-quantity, quantity)


def _quantity_change_occupancy_delta(
    tracking_type: str | None,
    old_quantity: float,
    new_quantity: float,
) -> float:
    normalized_tracking = str(tracking_type or "CONTAINER").strip().upper()
    if normalized_tracking in BOX_CAPACITY_TRACKING_TYPES:
        return float(int(new_quantity > 0.0001) - int(old_quantity > 0.0001))
    return new_quantity - old_quantity


def positive_integer(value, *, field: str, maximum: int | None = None) -> int:
    parsed = as_number(value, field=field, minimum=1)
    if not parsed.is_integer():
        raise DomainError(
            f"قيمة {field} يجب أن تكون عددًا صحيحًا.",
            code="INVALID_INTEGER",
            details={"field": field},
        )
    result = int(parsed)
    if maximum is not None and result > maximum:
        raise DomainError(
            f"قيمة {field} يجب ألا تزيد عن {maximum}.",
            code="NUMBER_OUT_OF_RANGE",
            details={"field": field, "maximum": maximum},
        )
    return result


def validate_identifier(value: str, field: str) -> str:
    normalized = str(value or "").strip()
    if not SAFE_IDENTIFIER.fullmatch(normalized):
        raise DomainError(
            f"قيمة {field} غير صالحة.",
            code="INVALID_IDENTIFIER",
            details={"field": field},
        )
    return normalized


def validate_settings(candidate: dict, current: dict) -> dict:
    if not isinstance(candidate, dict):
        raise DomainError("بيانات إعدادات المخزن غير صحيحة.", code="INVALID_SETTINGS")

    updated = copy.deepcopy(current)
    scalar_fields = {
        "warehouse_name": None,
        "layout_type": LAYOUT_TYPES,
        "allocation_strategy": ALLOCATION_STRATEGIES,
        "default_tracking_type": TRACKING_TYPES,
        "picking_strategy": PICKING_STRATEGIES,
    }
    for field, allowed in scalar_fields.items():
        if field not in candidate:
            continue
        value = str(candidate[field] or "").strip().upper() if allowed else str(candidate[field] or "").strip()
        if allowed and value not in allowed:
            raise DomainError(
                f"قيمة {field} غير مدعومة.",
                code="INVALID_SETTINGS_VALUE",
                details={"field": field, "allowed": sorted(allowed)},
            )
        if not value:
            raise DomainError(
                f"قيمة {field} مطلوبة.",
                code="MISSING_SETTINGS_VALUE",
                details={"field": field},
            )
        updated[field] = value

    if "capacity_rules" in candidate:
        rules = candidate["capacity_rules"]
        if not isinstance(rules, dict):
            raise DomainError("قواعد السعة غير صحيحة.", code="INVALID_CAPACITY_RULES")
        merged = copy.deepcopy(updated.get("capacity_rules", {}))
        for key in ("enforce_units", "enforce_weight", "enforce_volume"):
            if key in rules:
                merged[key] = bool(rules[key])
        updated["capacity_rules"] = merged

    if "location_structure" in candidate:
        updated["location_structure"] = normalize_location_structure(
            candidate["location_structure"]
        )
    if "default_location_capacity" in candidate:
        updated["default_location_capacity"] = clean_quantity(
            as_number(
                candidate["default_location_capacity"],
                field="default_location_capacity",
                minimum=1,
            )
        )

    updated["config_version"] = int(current.get("config_version", 0)) + 1
    updated["updated_at"] = utc_now_iso()
    return updated


def normalize_location_structure(value) -> list[dict]:
    if not isinstance(value, list) or not value:
        raise DomainError(
            "اضف جزء واحدا على الاقل لعنوان المكان.",
            code="INVALID_LOCATION_STRUCTURE",
        )
    if len(value) > 8:
        raise DomainError(
            "يمكن استخدام 8 اجزاء كحد اقصى لعنوان المكان.",
            code="LOCATION_STRUCTURE_TOO_DEEP",
        )

    normalized = []
    total_locations = 1
    for index, raw_level in enumerate(value, start=1):
        if not isinstance(raw_level, dict):
            raise DomainError(
                "بيانات جزء عنوان المكان غير صحيحة.",
                code="INVALID_LOCATION_STRUCTURE",
            )
        label = " ".join(str(raw_level.get("label", "")).strip().split())
        if not label:
            raise DomainError(
                f"اكتب اسم الجزء رقم {index}.",
                code="LOCATION_LEVEL_LABEL_REQUIRED",
            )
        if len(label) > 50:
            raise DomainError(
                "اسم الجزء طويل جدا.",
                code="LOCATION_LEVEL_LABEL_TOO_LONG",
            )
        count = positive_integer(
            raw_level.get("count", 1),
            field=f"location_level_{index}_count",
            maximum=500,
        )
        total_locations *= count
        if total_locations > 500:
            raise DomainError(
                "التقسيم سينشئ اكثر من 500 مكان. قلل الاعداد او انشئ كل جزء على حدة.",
                code="TOO_MANY_GENERATED_LOCATIONS",
                details={"maximum": 500},
            )
        normalized.append({"label": label, "count": count})
    return normalized


def expand_location_structure(structure: list[dict]) -> list[dict]:
    normalized = normalize_location_structure(structure)
    ranges = [range(1, level["count"] + 1) for level in normalized]
    locations = []
    for indexes in itertools.product(*ranges):
        parts = []
        key_parts = []
        for level_position, (level, item_index) in enumerate(
            zip(normalized, indexes),
            start=1,
        ):
            count = level["count"]
            width = max(2, len(str(count)))
            suffix = f" {item_index:0{width}d}" if count > 1 else ""
            parts.append(f"{level['label']}{suffix}")
            key_parts.append(
                f"{level_position}:{level['label'].casefold()}={item_index}"
            )
        locations.append(
            {
                "name": " / ".join(parts),
                "structure_key": "|".join(key_parts),
                "structure_parts": [
                    {
                        "label": level["label"],
                        "number": item_index,
                    }
                    for level, item_index in zip(normalized, indexes)
                ],
            }
        )
    return locations


def normalize_product(payload: dict, default_tracking_type: str, existing: dict | None = None) -> dict:
    if not isinstance(payload, dict):
        raise DomainError("بيانات المنتج غير صحيحة.", code="INVALID_PRODUCT")
    current = copy.deepcopy(existing or {})
    sku = validate_identifier(payload.get("sku") or current.get("sku"), "sku").upper()
    name = str(payload.get("name", current.get("name", sku))).strip()
    tracking_type = str(
        payload.get("tracking_type", current.get("tracking_type", default_tracking_type))
    ).strip().upper()
    if tracking_type not in TRACKING_TYPES:
        raise DomainError(
            "طريقة تتبع المنتج غير مدعومة.",
            code="INVALID_TRACKING_TYPE",
            details={"allowed": sorted(TRACKING_TYPES)},
        )
    product = {
        **current,
        "sku": sku,
        "name": name or sku,
        "tracking_type": tracking_type,
        "safety_stock": clean_quantity(as_number(payload.get("safety_stock", current.get("safety_stock", 2)), field="safety_stock", minimum=0)),
        "lead_time_days": positive_integer(
            payload.get("lead_time_days", current.get("lead_time_days", 7)),
            field="lead_time_days",
            maximum=365,
        ),
        "fixed_location_id": str(payload.get("fixed_location_id", current.get("fixed_location_id", ""))).strip(),
        "weight_class": str(payload.get("weight_class", current.get("weight_class", "MEDIUM"))).strip().upper(),
        "unit_weight": clean_quantity(as_number(payload.get("unit_weight", current.get("unit_weight", 0)), field="unit_weight", minimum=0)),
        "unit_volume": clean_quantity(as_number(payload.get("unit_volume", current.get("unit_volume", 0)), field="unit_volume", minimum=0)),
        "units_per_box": positive_integer(
            payload.get("units_per_box", current.get("units_per_box", 1)),
            field="units_per_box",
        ),
        "purchase_price_per_box": clean_quantity(
            as_number(
                payload.get(
                    "purchase_price_per_box",
                    current.get("purchase_price_per_box", 0),
                ),
                field="purchase_price_per_box",
                minimum=0,
            )
        ),
        "selling_price_per_box": clean_quantity(
            as_number(
                payload.get(
                    "selling_price_per_box",
                    current.get("selling_price_per_box", 0),
                ),
                field="selling_price_per_box",
                minimum=0,
            )
        ),
        "on_hand": clean_quantity(as_number(current.get("on_hand", 0), field="on_hand", minimum=0)),
        "available": clean_quantity(as_number(current.get("available", 0), field="available", minimum=0)),
        "movement_count": int(current.get("movement_count", 0)),
        "outbound_movement_count": int(current.get("outbound_movement_count", 0)),
        "outbound_units_total": clean_quantity(
            as_number(current.get("outbound_units_total", 0), field="outbound_units_total", minimum=0)
        ),
        "abc_class": str(current.get("abc_class", "C")).upper(),
        "last_container_serial": int(current.get("last_container_serial", 0) or 0),
        "updated_at": utc_now_iso(),
    }
    return product


def normalize_location(payload: dict, existing: dict | None = None) -> dict:
    if not isinstance(payload, dict):
        raise DomainError("بيانات الموقع غير صحيحة.", code="INVALID_LOCATION")
    current = copy.deepcopy(existing or {})
    location_id = validate_identifier(
        payload.get("location_id") or current.get("location_id"),
        "location_id",
    ).upper()
    location_type = str(
        payload.get("location_type", current.get("location_type", "STORAGE"))
    ).strip().upper()
    if location_type not in LOCATION_TYPES:
        raise DomainError(
            "نوع الموقع غير مدعوم.",
            code="INVALID_LOCATION_TYPE",
            details={"allowed": sorted(LOCATION_TYPES)},
        )
    classes = payload.get("abc_classes", current.get("abc_classes", ["A", "B", "C"]))
    if isinstance(classes, str):
        classes = [item.strip().upper() for item in classes.split(",") if item.strip()]
    classes = sorted({str(item).upper() for item in classes if str(item).upper() in {"A", "B", "C"}})
    if not classes:
        classes = ["A", "B", "C"]
    current_units = clean_quantity(
        as_number(current.get("current_units", 0), field="current_units", minimum=0)
    )
    capacity = clean_quantity(
        as_number(payload.get("capacity_units", current.get("capacity_units", 0)), field="capacity_units", minimum=0)
    )
    if capacity and current_units > capacity:
        raise DomainError(
            "سعة الموقع الجديدة أقل من الكمية الموجودة داخله.",
            code="LOCATION_CAPACITY_BELOW_USAGE",
        )
    current_weight = clean_quantity(
        as_number(current.get("current_weight", 0), field="current_weight", minimum=0)
    )
    capacity_weight = clean_quantity(
        as_number(payload.get("capacity_weight", current.get("capacity_weight", 0)), field="capacity_weight", minimum=0)
    )
    current_volume = clean_quantity(
        as_number(current.get("current_volume", 0), field="current_volume", minimum=0)
    )
    capacity_volume = clean_quantity(
        as_number(payload.get("capacity_volume", current.get("capacity_volume", 0)), field="capacity_volume", minimum=0)
    )
    if capacity_weight and current_weight > capacity_weight:
        raise DomainError(
            "حد الوزن الجديد أقل من الوزن الموجود في الموقع.",
            code="LOCATION_WEIGHT_CAPACITY_BELOW_USAGE",
        )
    if capacity_volume and current_volume > capacity_volume:
        raise DomainError(
            "حد الحجم الجديد أقل من الحجم الموجود في الموقع.",
            code="LOCATION_VOLUME_CAPACITY_BELOW_USAGE",
        )
    return {
        **current,
        "location_id": location_id,
        "name": str(payload.get("name", current.get("name", location_id))).strip() or location_id,
        "location_type": location_type,
        "zone": str(payload.get("zone", current.get("zone", ""))).strip().upper(),
        "aisle": str(payload.get("aisle", current.get("aisle", ""))).strip().upper(),
        "rack": str(payload.get("rack", current.get("rack", ""))).strip().upper(),
        "level": str(payload.get("level", current.get("level", ""))).strip().upper(),
        "bin": str(payload.get("bin", current.get("bin", ""))).strip().upper(),
        "capacity_units": capacity,
        "current_units": current_units,
        "capacity_weight": capacity_weight,
        "current_weight": current_weight,
        "capacity_volume": capacity_volume,
        "current_volume": current_volume,
        "travel_rank": int(as_number(payload.get("travel_rank", current.get("travel_rank", 100)), field="travel_rank", minimum=0)),
        "abc_classes": classes,
        "generated_by_structure": bool(
            payload.get(
                "generated_by_structure",
                current.get("generated_by_structure", False),
            )
        ),
        "structure_key": str(
            payload.get("structure_key", current.get("structure_key", ""))
        ).strip(),
        "structure_parts": copy.deepcopy(
            payload.get("structure_parts", current.get("structure_parts", []))
        ),
        "active": bool(payload.get("active", current.get("active", True))),
        "updated_at": utc_now_iso(),
    }


def validate_locations_for_layout(locations: list[dict], layout_type: str) -> None:
    required_by_layout = {
        "ZONE_ONLY": ["zone"],
        "FLOOR_STORAGE": ["zone"],
        "AISLE_RACK_BIN": ["aisle", "rack", "bin"],
        "AISLE_RACK_LEVEL_BIN": ["aisle", "rack", "level", "bin"],
    }
    required = required_by_layout.get(layout_type, [])
    issues = []
    for location in locations:
        if location.get("location_type") != "STORAGE" or not location.get("active", True):
            continue
        missing = [field for field in required if not str(location.get(field, "")).strip()]
        if missing:
            issues.append(
                {
                    "location_id": location.get("location_id"),
                    "missing_fields": missing,
                }
            )
    if issues:
        raise DomainError(
            "بعض مواقع التخزين لا تحتوي حقول العنوان المطلوبة للشكل المختار.",
            code="LOCATIONS_INCOMPATIBLE_WITH_LAYOUT",
            status_code=409,
            details={"layout_type": layout_type, "locations": issues[:50]},
        )


def _copy_location(location: dict | None, *, required: bool = False) -> dict | None:
    if not location and required:
        raise DomainError("موقع التخزين غير موجود.", code="LOCATION_NOT_FOUND", status_code=404)
    return copy.deepcopy(location) if location else None


def _assert_active_location(location: dict) -> None:
    if not location.get("active", True):
        raise DomainError("موقع التخزين غير نشط.", code="LOCATION_INACTIVE")


def _change_location_usage(
    location: dict,
    delta: float,
    enforce_capacity: bool,
    *,
    weight_delta: float = 0,
    volume_delta: float = 0,
    enforce_weight: bool = False,
    enforce_volume: bool = False,
) -> dict:
    updated = copy.deepcopy(location)
    new_value = as_number(updated.get("current_units", 0), field="current_units") + delta
    if new_value < -0.0001:
        raise DomainError(
            "إشغال الموقع لا يمكن أن يصبح سالبًا.",
            code="NEGATIVE_LOCATION_USAGE",
        )
    capacity = as_number(updated.get("capacity_units", 0), field="capacity_units", minimum=0)
    if enforce_capacity and capacity > 0 and new_value > capacity + 0.0001:
        raise DomainError(
            "الموقع لا يملك سعة كافية.",
            code="LOCATION_CAPACITY_EXCEEDED",
            details={
                "location_id": updated.get("location_id"),
                "capacity": capacity,
                "requested_usage": clean_quantity(new_value),
            },
        )
    new_weight = as_number(updated.get("current_weight", 0), field="current_weight") + weight_delta
    weight_capacity = as_number(updated.get("capacity_weight", 0), field="capacity_weight", minimum=0)
    if new_weight < -0.0001:
        raise DomainError("وزن الموقع لا يمكن أن يصبح سالبًا.", code="NEGATIVE_LOCATION_WEIGHT")
    if enforce_weight and weight_capacity > 0 and new_weight > weight_capacity + 0.0001:
        raise DomainError(
            "الموقع لا يملك سعة وزن كافية.",
            code="LOCATION_WEIGHT_CAPACITY_EXCEEDED",
            details={
                "location_id": updated.get("location_id"),
                "capacity_weight": weight_capacity,
                "requested_weight": clean_quantity(new_weight),
            },
        )
    new_volume = as_number(updated.get("current_volume", 0), field="current_volume") + volume_delta
    volume_capacity = as_number(updated.get("capacity_volume", 0), field="capacity_volume", minimum=0)
    if new_volume < -0.0001:
        raise DomainError("حجم الموقع لا يمكن أن يصبح سالبًا.", code="NEGATIVE_LOCATION_VOLUME")
    if enforce_volume and volume_capacity > 0 and new_volume > volume_capacity + 0.0001:
        raise DomainError(
            "الموقع لا يملك سعة حجم كافية.",
            code="LOCATION_VOLUME_CAPACITY_EXCEEDED",
            details={
                "location_id": updated.get("location_id"),
                "capacity_volume": volume_capacity,
                "requested_volume": clean_quantity(new_volume),
            },
        )
    updated["current_units"] = clean_quantity(max(0, new_value))
    updated["current_weight"] = clean_quantity(max(0, new_weight))
    updated["current_volume"] = clean_quantity(max(0, new_volume))
    updated["updated_at"] = utc_now_iso()
    return updated


def _default_product(sku: str, tracking_type: str) -> dict:
    return {
        "sku": sku,
        "name": sku,
        "tracking_type": tracking_type,
        "safety_stock": 2,
        "lead_time_days": 7,
        "fixed_location_id": "",
        "weight_class": "MEDIUM",
        "unit_weight": 0,
        "unit_volume": 0,
        "units_per_box": 1,
        "purchase_price_per_box": 0,
        "selling_price_per_box": 0,
        "on_hand": 0,
        "available": 0,
        "movement_count": 0,
        "outbound_movement_count": 0,
        "outbound_units_total": 0,
        "abc_class": "C",
        "updated_at": utc_now_iso(),
    }


def _update_product(
    product: dict,
    *,
    on_hand_delta: float,
    available_delta: float,
    outbound_quantity: float = 0,
) -> dict:
    updated = copy.deepcopy(product)
    on_hand = as_number(updated.get("on_hand", 0), field="on_hand") + on_hand_delta
    available = as_number(updated.get("available", 0), field="available") + available_delta
    if on_hand < -0.0001 or available < -0.0001 or available > on_hand + 0.0001:
        raise DomainError(
            "الحركة ستنتج رصيدًا غير صالح.",
            code="INVALID_STOCK_BALANCE",
            details={
                "on_hand": clean_quantity(on_hand),
                "available": clean_quantity(available),
            },
        )
    updated["on_hand"] = clean_quantity(max(0, on_hand))
    updated["available"] = clean_quantity(max(0, available))
    updated["movement_count"] = int(updated.get("movement_count", 0)) + 1
    if outbound_quantity > 0:
        updated["outbound_movement_count"] = int(updated.get("outbound_movement_count", 0)) + 1
        updated["outbound_units_total"] = clean_quantity(
            as_number(updated.get("outbound_units_total", 0), field="outbound_units_total", minimum=0)
            + outbound_quantity
        )
    updated["updated_at"] = utc_now_iso()
    return updated


def _validate_tracking(tracking_type: str, quantity: float, command: dict) -> None:
    if tracking_type not in TRACKING_TYPES:
        raise DomainError("طريقة التتبع غير صالحة.", code="INVALID_TRACKING_TYPE")
    if tracking_type == "SERIAL" and quantity != 1:
        raise DomainError(
            "المنتج المتسلسل يجب أن تكون كميته 1.",
            code="SERIAL_QUANTITY_MUST_BE_ONE",
        )
    if tracking_type == "LOT" and not str(command.get("lot_number", "")).strip():
        raise DomainError(
            "رقم التشغيلة مطلوب للمنتج المتتبع بالـLot.",
            code="LOT_NUMBER_REQUIRED",
        )


def _movement_record(
    command: dict,
    config: dict,
    *,
    sku: str,
    quantity: float,
    unit_id: str,
    from_location_id: str | None,
    to_location_id: str | None,
    stock_delta: float,
    now: str,
    result_unit_id: str | None = None,
) -> dict:
    operation_types = {
        "RECEIVE": "IN",
        "SHIP": "OUT",
        "RETURN": "RETRIEVE",
        "COUNT": "COUNT",
        "PUTAWAY": "STORE",
        "MOVE": "MOVE",
        "PICK": "PICK",
        "ADJUST": "ADJUST",
    }
    wms_movement_type = command["movement_type"]
    operation_type = str(
        command.get("display_operation_type")
        or operation_types.get(wms_movement_type, wms_movement_type)
    ).strip().upper()
    return {
        "event_id": command["event_id"],
        # Keep the business-facing movement consistent with the Home workflow.
        # The technical WMS transition remains available for diagnostics.
        "movement_type": operation_type,
        "operation_type": operation_type,
        "wms_movement_type": wms_movement_type,
        "sku": sku,
        "unit_id": unit_id,
        "result_unit_id": result_unit_id or unit_id,
        "quantity": clean_quantity(quantity),
        "from_location_id": from_location_id,
        "to_location_id": to_location_id,
        "stock_delta": clean_quantity(stock_delta),
        "source": str(command.get("source", "DASHBOARD")).strip().upper(),
        "reason": str(command.get("reason", "")).strip(),
        "operator_id": str(command.get("operator_id", "")).strip(),
        "config_version": int(config.get("config_version", 1)),
        "occurred_at": now,
        "created_at": now,
    }


def _add_financial_snapshot(
    movement: dict,
    *,
    product: dict,
    source_unit: dict | None,
) -> tuple[dict, dict | None]:
    """Attach immutable price facts and create a simple business history row."""
    technical_type = movement.get("wms_movement_type", "")
    price_source = source_unit or product
    units_per_box = max(
        1,
        int(
            price_source.get(
                "units_per_box",
                product.get("units_per_box", 1),
            )
            or 1
        ),
    )
    purchase_per_box = float(
        price_source.get(
            "purchase_price_per_box",
            product.get("purchase_price_per_box", 0),
        )
        or 0
    )
    selling_per_box = float(
        price_source.get(
            "selling_price_per_box",
            product.get("selling_price_per_box", 0),
        )
        or 0
    )
    quantity = float(movement.get("quantity", 0) or 0)
    box_count = quantity / units_per_box
    purchase_total = box_count * purchase_per_box
    selling_total = box_count * selling_per_box
    gross_profit = selling_total - purchase_total
    margin_percent = (
        (selling_per_box - purchase_per_box) / selling_per_box * 100
        if selling_per_box > 0
        else 0
    )

    movement = {
        **movement,
        "units_per_box": units_per_box,
        "box_count": clean_quantity(box_count),
        "purchase_price_per_box": clean_quantity(purchase_per_box),
        "selling_price_per_box": clean_quantity(selling_per_box),
        "purchase_price_per_unit": clean_quantity(purchase_per_box / units_per_box),
        "selling_price_per_unit": clean_quantity(selling_per_box / units_per_box),
        "margin_percent": round(margin_percent, 2),
    }

    if technical_type == "RECEIVE":
        inventory_value_effect = purchase_total
        sales_effect = 0
        cost_effect = 0
        profit_effect = 0
    elif technical_type == "SHIP":
        inventory_value_effect = -purchase_total
        sales_effect = selling_total
        cost_effect = purchase_total
        profit_effect = gross_profit
    elif technical_type == "RETURN":
        inventory_value_effect = purchase_total
        sales_effect = -selling_total
        cost_effect = -purchase_total
        profit_effect = -gross_profit
    else:
        inventory_value_effect = 0
        sales_effect = 0
        cost_effect = 0
        profit_effect = 0

    movement.update(
        {
            "inventory_value_effect": clean_quantity(inventory_value_effect),
            "sales_effect": clean_quantity(sales_effect),
            "cost_effect": clean_quantity(cost_effect),
            "profit_effect": clean_quantity(profit_effect),
            "balance_after": clean_quantity(product.get("on_hand", 0)),
        }
    )
    if technical_type not in {"RECEIVE", "SHIP", "RETURN", "MOVE"}:
        return movement, None

    operation_type = movement["operation_type"]
    history = {
        "history_id": movement["event_id"],
        "event_id": movement["event_id"],
        "operation_type": operation_type,
        "sku": movement["sku"],
        "unit_id": movement["unit_id"],
        "quantity": movement["quantity"],
        "box_count": movement["box_count"],
        "in_quantity": movement["quantity"] if operation_type == "IN" else 0,
        "out_quantity": movement["quantity"] if operation_type == "OUT" else 0,
        "retrieved_quantity": (
            movement["quantity"] if operation_type == "RETRIEVE" else 0
        ),
        "balance_after": movement["balance_after"],
        "units_per_box": units_per_box,
        "purchase_price_per_box": movement["purchase_price_per_box"],
        "selling_price_per_box": movement["selling_price_per_box"],
        "purchase_price_per_unit": movement["purchase_price_per_unit"],
        "selling_price_per_unit": movement["selling_price_per_unit"],
        "inventory_value_effect": movement["inventory_value_effect"],
        "sales_effect": movement["sales_effect"],
        "cost_effect": movement["cost_effect"],
        "profit_effect": movement["profit_effect"],
        "margin_percent": movement["margin_percent"],
        "from_location_id": movement.get("from_location_id"),
        "to_location_id": movement.get("to_location_id"),
        "operator_id": movement.get("operator_id", ""),
        "reason": movement.get("reason", ""),
        "occurred_at": movement["occurred_at"],
        "created_at": movement["created_at"],
    }
    return movement, history


def _move_or_split_unit(
    source_unit: dict,
    quantity: float,
    *,
    destination_location_id: str,
    destination_status: str,
    new_unit_id: str | None,
    now: str,
) -> tuple[list[dict], str]:
    source_quantity = as_number(source_unit.get("quantity", 0), field="source_quantity", minimum=0)
    if quantity > source_quantity + 0.0001:
        raise DomainError(
            "الكمية المطلوبة أكبر من كمية وحدة المخزون.",
            code="INSUFFICIENT_UNIT_QUANTITY",
            details={"available": clean_quantity(source_quantity)},
        )
    tracking_type = source_unit.get("tracking_type", "CONTAINER")
    if quantity < source_quantity - 0.0001:
        if tracking_type == "SERIAL":
            raise DomainError(
                "لا يمكن تقسيم قطعة لها Serial Number.",
                code="SERIAL_CANNOT_BE_SPLIT",
            )
        if not new_unit_id:
            raise DomainError(
                "يلزم إنشاء معرّف جديد للجزء المنقول.",
                code="SPLIT_UNIT_ID_REQUIRED",
            )
        remaining = copy.deepcopy(source_unit)
        remaining["quantity"] = clean_quantity(source_quantity - quantity)
        remaining["updated_at"] = now
        split_unit = copy.deepcopy(source_unit)
        split_unit["unit_id"] = new_unit_id
        split_unit["quantity"] = clean_quantity(quantity)
        split_unit["location_id"] = destination_location_id
        split_unit["status"] = destination_status
        split_unit["parent_unit_id"] = source_unit["unit_id"]
        split_unit["created_at"] = now
        split_unit["updated_at"] = now
        return [remaining, split_unit], new_unit_id

    moved = copy.deepcopy(source_unit)
    moved["location_id"] = destination_location_id
    moved["status"] = destination_status
    moved["updated_at"] = now
    return [moved], moved["unit_id"]


def build_movement_plan(state: dict, command: dict, now: str | None = None) -> dict:
    now = now or utc_now_iso()
    movement_type = str(command.get("movement_type", "")).strip().upper()
    if movement_type not in MOVEMENT_TYPES:
        raise DomainError(
            "نوع الحركة غير مدعوم.",
            code="INVALID_MOVEMENT_TYPE",
            details={"allowed": sorted(MOVEMENT_TYPES)},
        )
    command = {**command, "movement_type": movement_type}
    command["event_id"] = validate_identifier(command.get("event_id"), "event_id")
    config = copy.deepcopy(state["config"])
    capacity_rules = config.get("capacity_rules", {})
    enforce_capacity = bool(capacity_rules.get("enforce_units", True))
    enforce_weight = bool(capacity_rules.get("enforce_weight", False))
    enforce_volume = bool(capacity_rules.get("enforce_volume", False))
    product = copy.deepcopy(state.get("product")) if state.get("product") else None
    source_unit = copy.deepcopy(state.get("source_unit")) if state.get("source_unit") else None
    source_location = _copy_location(state.get("source_location"))
    destination_location = _copy_location(state.get("destination_location"))

    location_updates: list[dict] = []
    unit_updates: list[dict] = []

    if movement_type in {"RECEIVE", "RETURN"}:
        quantity = as_number(command.get("quantity"), field="quantity", minimum=0.0001)
        sku = validate_identifier(command.get("sku"), "sku").upper()
        tracking_type = str(
            command.get(
                "tracking_type",
                (product or {}).get("tracking_type", config.get("default_tracking_type", "CONTAINER")),
            )
        ).strip().upper()
        _validate_tracking(tracking_type, quantity, command)
        if product and product.get("tracking_type") != tracking_type:
            raise DomainError(
                "طريقة تتبع الحركة لا تطابق إعداد المنتج.",
                code="TRACKING_TYPE_MISMATCH",
                details={
                    "product_tracking_type": product.get("tracking_type"),
                    "movement_tracking_type": tracking_type,
                },
            )
        unit_id = validate_identifier(command.get("unit_id"), "unit_id").upper()
        if source_unit:
            can_return_existing = (
                movement_type == "RETURN"
                and source_unit.get("status") == "SHIPPED"
            )
            if not can_return_existing:
                raise DomainError(
                    "معرّف وحدة المخزون مستخدم بالفعل.",
                    code="STOCK_UNIT_ALREADY_EXISTS",
                    status_code=409,
                )
        if not destination_location:
            raise DomainError("الموقع المستهدف مطلوب.", code="DESTINATION_REQUIRED")
        _assert_active_location(destination_location)
        expected_type = "RECEIVING" if movement_type == "RECEIVE" else "QUARANTINE"
        if destination_location.get("location_type") != expected_type:
            raise DomainError(
                f"حركة {movement_type} يجب أن تتجه إلى موقع من نوع {expected_type}.",
                code="INVALID_DESTINATION_TYPE",
            )
        product = product or _default_product(sku, tracking_type)
        unit_weight = float(product.get("unit_weight", 0) or 0)
        unit_volume = float(product.get("unit_volume", 0) or 0)
        occupancy_delta = location_capacity_footprint(tracking_type, quantity)
        destination_location = _change_location_usage(
            destination_location,
            occupancy_delta,
            enforce_capacity,
            weight_delta=unit_weight * quantity,
            volume_delta=unit_volume * quantity,
            enforce_weight=enforce_weight,
            enforce_volume=enforce_volume,
        )
        location_updates.append(destination_location)
        status = "RECEIVED" if movement_type == "RECEIVE" else "QUARANTINE"
        unit = copy.deepcopy(source_unit) if source_unit else {}
        unit.update(
            {
                "unit_id": unit_id,
                "sku": sku,
                "tracking_type": tracking_type,
                "quantity": clean_quantity(quantity),
                "status": status,
                "location_id": destination_location["location_id"],
                "lot_number": str(
                    command.get("lot_number", unit.get("lot_number", ""))
                ).strip(),
                "expiry_date": str(
                    command.get("expiry_date", unit.get("expiry_date", ""))
                ).strip(),
                "serial_number": str(
                    command.get("serial_number", unit.get("serial_number", ""))
                ).strip(),
                "parent_unit_id": unit.get("parent_unit_id", ""),
                "units_per_box": int(product.get("units_per_box", 1) or 1),
                "purchase_price_per_box": clean_quantity(
                    float(
                        unit.get(
                            "purchase_price_per_box",
                            product.get("purchase_price_per_box", 0),
                        )
                        or 0
                    )
                ),
                "selling_price_per_box": clean_quantity(
                    float(
                        unit.get(
                            "selling_price_per_box",
                            product.get("selling_price_per_box", 0),
                        )
                        or 0
                    )
                ),
                "created_at": unit.get("created_at", now),
                "updated_at": now,
            }
        )
        unit_updates.append(unit)
        product = _update_product(product, on_hand_delta=quantity, available_delta=0)
        movement = _movement_record(
            command,
            config,
            sku=sku,
            quantity=quantity,
            unit_id=unit_id,
            from_location_id=None,
            to_location_id=destination_location["location_id"],
            stock_delta=quantity,
            now=now,
        )

    elif movement_type in {"PUTAWAY", "MOVE", "PICK"}:
        if not source_unit:
            raise DomainError("وحدة المخزون غير موجودة.", code="STOCK_UNIT_NOT_FOUND", status_code=404)
        if not source_location:
            raise DomainError("الموقع الحالي غير موجود.", code="SOURCE_LOCATION_NOT_FOUND", status_code=404)
        if not destination_location:
            raise DomainError("الموقع المستهدف مطلوب.", code="DESTINATION_REQUIRED")
        _assert_active_location(destination_location)
        if source_location["location_id"] == destination_location["location_id"]:
            raise DomainError("الموقع الحالي والجديد متطابقان.", code="SAME_LOCATION")
        quantity = as_number(
            command.get("quantity", source_unit.get("quantity")),
            field="quantity",
            minimum=0.0001,
        )
        sku = source_unit["sku"]
        product = product or _default_product(sku, source_unit.get("tracking_type", "CONTAINER"))
        source_status = source_unit.get("status")
        if source_status not in NON_EMPTY_STATUSES:
            raise DomainError(
                "حالة وحدة المخزون لا تسمح بهذه الحركة.",
                code="INVALID_UNIT_STATUS",
                details={"status": source_status},
            )

        if movement_type == "PUTAWAY":
            if destination_location.get("location_type") != "STORAGE":
                raise DomainError("التسكين يجب أن يتجه إلى موقع تخزين.", code="PUTAWAY_REQUIRES_STORAGE")
            destination_status = "AVAILABLE"
            available_delta = quantity if source_status not in AVAILABLE_STATUSES else 0
        elif movement_type == "PICK":
            if source_status != "AVAILABLE":
                raise DomainError("لا يمكن تجهيز وحدة غير متاحة.", code="UNIT_NOT_AVAILABLE")
            if destination_location.get("location_type") != "STAGING":
                raise DomainError("التجهيز يجب أن يتجه إلى منطقة الشحن.", code="PICK_REQUIRES_STAGING")
            destination_status = "PICKED"
            available_delta = -quantity
        else:
            if destination_location.get("location_type") not in {"STORAGE", "RECEIVING", "STAGING"}:
                raise DomainError("الموقع غير صالح للنقل الداخلي.", code="INVALID_MOVE_DESTINATION")
            destination_status = source_status
            available_delta = 0

        unit_weight = float(product.get("unit_weight", 0) or 0)
        unit_volume = float(product.get("unit_volume", 0) or 0)
        source_occupancy_delta, destination_occupancy_delta = _move_occupancy_deltas(
            source_unit,
            quantity,
        )
        source_location = _change_location_usage(
            source_location,
            source_occupancy_delta,
            enforce_capacity=False,
            weight_delta=-(unit_weight * quantity),
            volume_delta=-(unit_volume * quantity),
        )
        destination_location = _change_location_usage(
            destination_location,
            destination_occupancy_delta,
            enforce_capacity,
            weight_delta=unit_weight * quantity,
            volume_delta=unit_volume * quantity,
            enforce_weight=enforce_weight,
            enforce_volume=enforce_volume,
        )
        location_updates.extend([source_location, destination_location])
        new_unit_id = command.get("new_unit_id")
        if new_unit_id:
            new_unit_id = validate_identifier(new_unit_id, "new_unit_id").upper()
        unit_updates, result_unit_id = _move_or_split_unit(
            source_unit,
            quantity,
            destination_location_id=destination_location["location_id"],
            destination_status=destination_status,
            new_unit_id=new_unit_id,
            now=now,
        )
        product = _update_product(product, on_hand_delta=0, available_delta=available_delta)
        movement = _movement_record(
            command,
            config,
            sku=sku,
            quantity=quantity,
            unit_id=source_unit["unit_id"],
            result_unit_id=result_unit_id,
            from_location_id=source_location["location_id"],
            to_location_id=destination_location["location_id"],
            stock_delta=0,
            now=now,
        )

    elif movement_type == "SHIP":
        if not source_unit or not source_location:
            raise DomainError("وحدة المخزون أو موقعها غير موجود.", code="STOCK_UNIT_NOT_FOUND", status_code=404)
        source_status = source_unit.get("status")
        if source_status not in NON_EMPTY_STATUSES:
            raise DomainError("حالة الوحدة لا تسمح بالشحن.", code="UNIT_NOT_SHIPPABLE")
        quantity = as_number(command.get("quantity"), field="quantity", minimum=0.0001)
        source_quantity = as_number(source_unit.get("quantity"), field="source_quantity", minimum=0)
        if quantity > source_quantity + 0.0001:
            raise DomainError("الكمية المطلوبة غير متاحة.", code="INSUFFICIENT_UNIT_QUANTITY")
        updated_unit = copy.deepcopy(source_unit)
        updated_unit["quantity"] = clean_quantity(source_quantity - quantity)
        updated_unit["status"] = "SHIPPED" if updated_unit["quantity"] == 0 else source_status
        updated_unit["updated_at"] = now
        unit_updates.append(updated_unit)
        sku = source_unit["sku"]
        product = product or _default_product(sku, source_unit.get("tracking_type", "CONTAINER"))
        unit_weight = float(product.get("unit_weight", 0) or 0)
        unit_volume = float(product.get("unit_volume", 0) or 0)
        occupancy_delta = _quantity_change_occupancy_delta(
            source_unit.get("tracking_type", "CONTAINER"),
            source_quantity,
            source_quantity - quantity,
        )
        source_location = _change_location_usage(
            source_location,
            occupancy_delta,
            enforce_capacity=False,
            weight_delta=-(unit_weight * quantity),
            volume_delta=-(unit_volume * quantity),
        )
        location_updates.append(source_location)
        available_delta = -quantity if source_status == "AVAILABLE" else 0
        product = _update_product(
            product,
            on_hand_delta=-quantity,
            available_delta=available_delta,
            outbound_quantity=quantity,
        )
        movement = _movement_record(
            command,
            config,
            sku=sku,
            quantity=quantity,
            unit_id=source_unit["unit_id"],
            from_location_id=source_location["location_id"],
            to_location_id=None,
            stock_delta=-quantity,
            now=now,
        )

    elif movement_type in {"COUNT", "ADJUST"}:
        if not source_unit or not source_location:
            raise DomainError("وحدة المخزون أو موقعها غير موجود.", code="STOCK_UNIT_NOT_FOUND", status_code=404)
        old_quantity = as_number(source_unit.get("quantity"), field="source_quantity", minimum=0)
        if movement_type == "COUNT":
            new_quantity = as_number(command.get("actual_quantity"), field="actual_quantity", minimum=0)
            delta = new_quantity - old_quantity
            movement_quantity = abs(delta)
        else:
            reason = str(command.get("reason", "")).strip()
            if not reason:
                raise DomainError("سبب التسوية مطلوب.", code="ADJUSTMENT_REASON_REQUIRED")
            delta = as_number(command.get("adjustment"), field="adjustment")
            if abs(delta) < 0.0001:
                raise DomainError("قيمة التسوية لا يمكن أن تكون صفرًا.", code="ZERO_ADJUSTMENT")
            new_quantity = old_quantity + delta
            if new_quantity < -0.0001:
                raise DomainError("التسوية ستنتج كمية سالبة.", code="NEGATIVE_STOCK")
            movement_quantity = abs(delta)

        updated_unit = copy.deepcopy(source_unit)
        updated_unit["quantity"] = clean_quantity(max(0, new_quantity))
        if updated_unit["quantity"] == 0:
            updated_unit["status"] = "EMPTY"
        elif source_unit.get("status") == "EMPTY" and source_location.get("location_type") == "STORAGE":
            updated_unit["status"] = "AVAILABLE"
        updated_unit["updated_at"] = now
        unit_updates.append(updated_unit)
        sku = source_unit["sku"]
        product = product or _default_product(sku, source_unit.get("tracking_type", "CONTAINER"))
        unit_weight = float(product.get("unit_weight", 0) or 0)
        unit_volume = float(product.get("unit_volume", 0) or 0)
        occupancy_delta = _quantity_change_occupancy_delta(
            source_unit.get("tracking_type", "CONTAINER"),
            old_quantity,
            new_quantity,
        )
        source_location = _change_location_usage(
            source_location,
            occupancy_delta,
            enforce_capacity,
            weight_delta=unit_weight * delta,
            volume_delta=unit_volume * delta,
            enforce_weight=enforce_weight,
            enforce_volume=enforce_volume,
        )
        location_updates.append(source_location)
        available_delta = (
            delta
            if source_unit.get("status") == "AVAILABLE"
            or (source_unit.get("status") == "EMPTY" and updated_unit.get("status") == "AVAILABLE")
            else 0
        )
        product = _update_product(product, on_hand_delta=delta, available_delta=available_delta)
        movement = _movement_record(
            command,
            config,
            sku=sku,
            quantity=movement_quantity,
            unit_id=source_unit["unit_id"],
            from_location_id=source_location["location_id"],
            to_location_id=source_location["location_id"],
            stock_delta=delta,
            now=now,
        )

    else:
        raise DomainError("الحركة غير مدعومة.", code="INVALID_MOVEMENT_TYPE")

    movement, inventory_history = _add_financial_snapshot(
        movement,
        product=product,
        source_unit=source_unit,
    )
    return {
        "movement": movement,
        "inventory_history": inventory_history,
        "product": product,
        "unit_updates": unit_updates,
        "location_updates": location_updates,
    }


def _remaining_capacity(location: dict) -> float:
    capacity = float(location.get("capacity_units", 0) or 0)
    if capacity <= 0:
        return float("inf")
    return capacity - float(location.get("current_units", 0) or 0)


def location_can_fit(config: dict, product: dict, unit: dict, location: dict) -> bool:
    quantity = float(unit.get("quantity", 0) or 0)
    capacity_footprint = location_occupancy_for_unit(unit)
    rules = config.get("capacity_rules", {})
    if (
        rules.get("enforce_units", True)
        and _remaining_capacity(location) < capacity_footprint - 0.0001
    ):
        return False
    if rules.get("enforce_weight", False):
        capacity = float(location.get("capacity_weight", 0) or 0)
        requested = float(location.get("current_weight", 0) or 0) + (
            float(product.get("unit_weight", 0) or 0) * quantity
        )
        if capacity > 0 and requested > capacity + 0.0001:
            return False
    if rules.get("enforce_volume", False):
        capacity = float(location.get("capacity_volume", 0) or 0)
        requested = float(location.get("current_volume", 0) or 0) + (
            float(product.get("unit_volume", 0) or 0) * quantity
        )
        if capacity > 0 and requested > capacity + 0.0001:
            return False
    return True


def suggest_location(config: dict, product: dict, unit: dict, locations: list[dict]) -> dict | None:
    candidates = [
        location
        for location in locations
        if location.get("active", True)
        and location.get("location_type") == "STORAGE"
        and location_can_fit(config, product, unit, location)
    ]
    if not candidates:
        return None

    strategy = config.get("allocation_strategy", "DYNAMIC_RANDOM")
    if strategy == "FIXED_SLOTTING":
        fixed_id = product.get("fixed_location_id")
        fixed_location = next(
            (item for item in candidates if item["location_id"] == fixed_id),
            None,
        )
        if fixed_location:
            return fixed_location
        return None

    if strategy == "ABC_SLOTTING":
        abc_class = product.get("abc_class", "C")
        compatible = [item for item in candidates if abc_class in item.get("abc_classes", [])]
        candidates = compatible or candidates
        return min(
            candidates,
            key=lambda item: (int(item.get("travel_rank", 999999)), -_remaining_capacity(item)),
        )

    if strategy == "NEAREST_AVAILABLE":
        return min(candidates, key=lambda item: int(item.get("travel_rank", 999999)))

    return max(
        candidates,
        key=lambda item: (_remaining_capacity(item), -int(item.get("travel_rank", 999999))),
    )


def suggest_pick_plan(
    config: dict,
    sku: str,
    requested_quantity: float,
    units: list[dict],
    locations: list[dict],
) -> dict:
    quantity = as_number(
        requested_quantity,
        field="quantity",
        minimum=0.0001,
    )
    normalized_sku = validate_identifier(sku, "sku").upper()
    location_map = {item["location_id"]: item for item in locations}
    candidates = [
        copy.deepcopy(unit)
        for unit in units
        if unit.get("sku") == normalized_sku
        and unit.get("status") == "AVAILABLE"
        and float(unit.get("quantity", 0) or 0) > 0
    ]
    strategy = config.get("picking_strategy", "FIFO")
    if strategy == "FEFO":
        candidates.sort(
            key=lambda item: (
                not bool(item.get("expiry_date")),
                item.get("expiry_date") or "9999-12-31",
                item.get("created_at") or "",
            )
        )
    elif strategy == "LIFO":
        candidates.sort(
            key=lambda item: item.get("created_at") or "",
            reverse=True,
        )
    elif strategy == "NEAREST":
        candidates.sort(
            key=lambda item: int(
                location_map.get(item.get("location_id"), {}).get("travel_rank", 999999)
            )
        )
    else:
        candidates.sort(
            key=lambda item: (
                not bool(item.get("created_at")),
                item.get("created_at") or "",
            )
        )

    available = sum(float(item.get("quantity", 0) or 0) for item in candidates)
    if available + 0.0001 < quantity:
        raise DomainError(
            "الكمية المتاحة لا تكفي لتنفيذ طلب التجهيز.",
            code="INSUFFICIENT_AVAILABLE_STOCK",
            status_code=409,
            details={
                "sku": normalized_sku,
                "requested": clean_quantity(quantity),
                "available": clean_quantity(available),
            },
        )

    remaining = quantity
    picks: list[dict] = []
    for unit in candidates:
        if remaining <= 0.0001:
            break
        pick_quantity = min(remaining, float(unit.get("quantity", 0) or 0))
        picks.append(
            {
                "unit_id": unit["unit_id"],
                "location_id": unit.get("location_id"),
                "quantity": clean_quantity(pick_quantity),
                "lot_number": unit.get("lot_number", ""),
                "expiry_date": unit.get("expiry_date", ""),
            }
        )
        remaining -= pick_quantity
    return {
        "sku": normalized_sku,
        "strategy": strategy,
        "requested_quantity": clean_quantity(quantity),
        "picks": picks,
    }


def classify_products_abc(products: list[dict]) -> list[dict]:
    ranked = sorted(
        (copy.deepcopy(product) for product in products),
        key=lambda item: (
            float(item.get("outbound_units_total", 0) or 0),
            int(item.get("outbound_movement_count", 0) or 0),
            int(item.get("movement_count", 0) or 0),
        ),
        reverse=True,
    )
    has_outbound_history = any(
        float(product.get("outbound_units_total", 0) or 0) > 0
        or int(product.get("outbound_movement_count", 0) or 0) > 0
        for product in ranked
    )
    if not has_outbound_history:
        for product in ranked:
            product["abc_class"] = "N"
            product["updated_at"] = utc_now_iso()
        return ranked

    total = len(ranked)
    class_a_count = max(1, math.ceil(total * 0.2)) if total else 0
    class_b_end = max(class_a_count, math.ceil(total * 0.5)) if total else 0
    for index, product in enumerate(ranked):
        product["abc_class"] = (
            "A"
            if index < class_a_count
            else ("B" if index < class_b_end else "C")
        )
        product["updated_at"] = utc_now_iso()
    return ranked


def build_reallocation(
    config: dict,
    products: list[dict],
    units: list[dict],
    locations: list[dict],
    now: str | None = None,
) -> tuple[list[dict], list[dict]]:
    now = now or utc_now_iso()
    classified = classify_products_abc(products)
    product_map = {item["sku"]: item for item in classified}
    projected_locations = {
        location["location_id"]: copy.deepcopy(location)
        for location in locations
    }
    tasks: list[dict] = []
    for unit in units:
        if unit.get("status") != "AVAILABLE" or float(unit.get("quantity", 0) or 0) <= 0:
            continue
        product = product_map.get(unit.get("sku"))
        if not product:
            continue
        target = suggest_location(
            config,
            product,
            unit,
            list(projected_locations.values()),
        )
        if not target or target["location_id"] == unit.get("location_id"):
            continue
        task_id = f"RELOC-{config['config_version']}-{unit['unit_id']}"
        tasks.append(
            {
                "task_id": task_id,
                "task_type": "RELOCATE",
                "unit_id": unit["unit_id"],
                "sku": unit["sku"],
                "quantity": unit["quantity"],
                "from_location_id": unit.get("location_id"),
                "to_location_id": target["location_id"],
                "config_version": config["config_version"],
                "status": "PENDING",
                "created_at": now,
                "completed_at": "",
            }
        )
        quantity = float(unit.get("quantity", 0) or 0)
        capacity_footprint = location_occupancy_for_unit(unit)
        unit_weight = float(product.get("unit_weight", 0) or 0)
        unit_volume = float(product.get("unit_volume", 0) or 0)
        source = projected_locations.get(unit.get("location_id"))
        if source:
            source["current_units"] = max(
                0,
                float(source.get("current_units", 0) or 0) - capacity_footprint,
            )
            source["current_weight"] = max(
                0,
                float(source.get("current_weight", 0) or 0) - unit_weight * quantity,
            )
            source["current_volume"] = max(
                0,
                float(source.get("current_volume", 0) or 0) - unit_volume * quantity,
            )
        projected_target = projected_locations[target["location_id"]]
        projected_target["current_units"] = (
            float(projected_target.get("current_units", 0) or 0) + capacity_footprint
        )
        projected_target["current_weight"] = (
            float(projected_target.get("current_weight", 0) or 0) + unit_weight * quantity
        )
        projected_target["current_volume"] = (
            float(projected_target.get("current_volume", 0) or 0) + unit_volume * quantity
        )
    return classified, tasks
