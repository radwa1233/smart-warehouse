from __future__ import annotations

import copy
import uuid
from datetime import datetime, timedelta, timezone

from .engine import (
    as_number,
    build_reallocation,
    classify_products_abc,
    clean_quantity,
    expand_location_structure,
    location_can_fit,
    location_occupancy_for_unit,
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
    friendly_name = str(location.get("name", "")).strip()
    if layout_type == "CUSTOM":
        return friendly_name or location["location_id"]
    zone = str(location.get("zone", "")).strip()
    aisle = str(location.get("aisle", "")).strip()
    rack = str(location.get("rack", "")).strip()
    level = str(location.get("level", "")).strip()
    bin_id = str(location.get("bin", "")).strip()
    if layout_type == "ZONE_ONLY":
        return f"منطقة {zone}" if zone else friendly_name or location["location_id"]
    if layout_type == "FLOOR_STORAGE":
        return f"منطقة ارضية {zone}" if zone else friendly_name or location["location_id"]
    parts = []
    if aisle:
        parts.append(f"ممر {aisle}")
    if rack:
        parts.append(f"رف {rack}")
    if layout_type == "AISLE_RACK_LEVEL_BIN" and level:
        parts.append(f"مستوى {level}")
    if bin_id:
        parts.append(f"خانة {bin_id}")
    return " / ".join(parts) or friendly_name or location["location_id"]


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
        footprint = location_occupancy_for_unit(unit)
        if location["location_id"] == unit.get("location_id"):
            used = max(0, used - footprint)
        return used + footprint <= capacity + 0.0001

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
                    "FIXED_SLOTTING": "انقل الصندوق الى المكان الثابت المخصص للمنتج.",
                    "ABC_SLOTTING": "انقل المنتج الى مكان اقرب يناسب فئة ABC الخاصة به.",
                    "NEAREST_AVAILABLE": "قلل مسافة الحركة باستخدام اقرب مكان مناسب.",
                    "DYNAMIC_RANDOM": "وازن السعة باستخدام المكان الذي يحتوي اكبر مساحة فارغة.",
                }.get(strategy, "انقل الصندوق ليتوافق مع طريقة التوزيع المختارة."),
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
    if distance_not_configured:
        setup_score -= 25
    setup_score = round(max(0, setup_score), 1)

    overall_score = round(
        (space_score * 0.25)
        + (placement_compliance * 0.35)
        + (inventory_score * 0.20)
        + (setup_score * 0.20)
    )
    has_operational_data = bool(
        products
        or active_stock
        or receiving_units
        or any(
            float(item.get("quantity", 0) or 0) > 0
            for item in units
        )
    )
    if not has_operational_data:
        overall_score = 0
        grade = "لا توجد بيانات"
    elif overall_score >= 90:
        grade = "ممتاز"
    elif overall_score >= 75:
        grade = "جيد"
    elif overall_score >= 60:
        grade = "يحتاج متابعة"
    else:
        grade = "حرج"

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

    if not has_operational_data:
        add_recommendation(
            "LOW",
            "البداية",
            "ابدأ باضافة اول منتج",
            "المخزن فارغ لذلك لا توجد حركة كافية لحساب تقييم حقيقي.",
            "اضف المنتج وحدد عدد القطع وسعر شراء وبيع الصندوق ثم انشئ QR وسجل اول دخول.",
            "بعد اولى الحركات سيظهر تقييم فعلي للمخزون والسعة والربح.",
        )
    if not storage_locations:
        add_recommendation(
            "HIGH",
            "الاعداد",
            "اضف اماكن التخزين",
            "لا يوجد مكان تخزين متاح حاليا.",
            "اضف اماكن التخزين الحقيقية وحدد السعة وترتيب المسافة في اعدادات المخزن.",
            "يشغل التسكين التلقائي وتخطيط السعة.",
        )
    if invalid_layout_locations:
        add_recommendation(
            "HIGH",
            "شكل التخزين",
            "اكمل عناوين اماكن التخزين",
            f"{len(invalid_layout_locations)} مكان لا يحتوي كل البيانات المطلوبة للشكل المختار.",
            f"حدث هذه الاماكن: {', '.join(invalid_layout_locations[:5])}.",
            "يجعل خريطة الاماكن مطابقة لشكل المخزن الحالي.",
            len(invalid_layout_locations),
        )
    if strategy == "FIXED_SLOTTING" and fixed_missing:
        add_recommendation(
            "HIGH",
            "التسكين",
            "حدد مكانا ثابتا لكل منتج",
            f"{len(fixed_missing)} منتج بدون مكان ثابت لذلك ستبقى صناديقه الجديدة في منطقة الاستلام.",
            "افتح المنتجات و QR واختر مكان التخزين الثابت لكل منتج.",
            "يمنع تأخير الاستلام والتخزين في مكان خاطئ.",
            len(fixed_missing),
        )
    if fixed_full:
        add_recommendation(
            "HIGH",
            "السعة",
            "وسع الاماكن الثابتة الممتلئة",
            f"{len(fixed_full)} مكان ثابت مخصص للمنتجات لا يحتوي سعة فارغة.",
            "زد السعة او اختر مكانا ثابتا اكبر قبل التوريد القادم.",
            "يمنع بقاء الصناديق الجديدة في منطقة الاستلام.",
            len(fixed_full),
        )
    if relocation_plan:
        strategy_action = {
            "DYNAMIC_RANDOM": "انقل الصناديق الموضحة الى اماكن بها سعة فارغة اكبر.",
            "NEAREST_AVAILABLE": "انقل الصناديق الموضحة الى اقرب اماكن مناسبة.",
            "ABC_SLOTTING": "انقل المنتجات الاكثر خروجا الى الاماكن الاقرب للبوابة.",
            "FIXED_SLOTTING": "انقل كل صندوق موضح الى المكان الثابت لمنتجه.",
        }.get(strategy, "نفذ قائمة النقل المقترحة.")
        add_recommendation(
            "HIGH" if placement_compliance < 60 else "MEDIUM",
            "التحسين",
            "انقل الصناديق الموجودة في اماكن غير مناسبة",
            f"يوجد {len(relocation_plan)} صندوق في مكان لا يناسب اعداد التوزيع الحالي.",
            strategy_action,
            f"بعد النقل سترتفع نسبة الصناديق الموجودة في اماكن مناسبة من {placement_compliance}% باتجاه 100%.",
            len(relocation_plan),
        )
    if critical_locations:
        add_recommendation(
            "HIGH",
            "السعة",
            "خفف الضغط عن الاماكن الممتلئة",
            f"{len(critical_locations)} مكان ممتلئ بنسبة 95% او اكثر.",
            "انقل جزءا من المخزون الى اماكن اقل استخداما واترك 15% على الاقل للاستلام الجديد.",
            "يقلل خطر الامتلاء وتعطل الاستلام.",
            len(critical_locations),
        )
    elif crowded_locations:
        add_recommendation(
            "MEDIUM",
            "السعة",
            "حافظ على سعة فارغة للاستلام",
            f"{len(crowded_locations)} مكان مستخدم بنسبة اكثر من 85%.",
            "وزع المخزون على اماكن فارغة او قليلة الاستخدام قبل التوريد القادم.",
            "يحافظ على عمل التسكين التلقائي وقت الضغط.",
            len(crowded_locations),
        )
    if receiving_units > 0:
        add_recommendation(
            "HIGH",
            "العمليات",
            "افرغ منطقة الاستلام",
            f"{clean_quantity(receiving_units)} قطعة تنتظر خارج اماكن التخزين العادية.",
            "حل مشكلة المكان او السعة ثم سكن الصناديق المنتظرة.",
            "يعيد دقة الرصيد المتاح ويفرغ منطقة الاستلام.",
        )
    if reorder_products:
        add_recommendation(
            "HIGH" if len(reorder_products) >= 3 else "MEDIUM",
            "المخزون",
            "جهز طلب شراء للمنتجات الناقصة",
            f"{len(reorder_products)} منتج وصل للحد الذي يحتاج طلب شراء.",
            "ابدأ بالمنتجات الاكثر خروجا ثم راجع مدة التوريد وانشئ طلبات الشراء.",
            "يقلل احتمال نفاد المنتج وقت الحاجة.",
            len(reorder_products),
        )
    if distance_not_configured:
        add_recommendation(
            "MEDIUM",
            "المسافة",
            "فرق ترتيب المسافة بين الاماكن",
            "كل الاماكن لها نفس ترتيب المسافة لذلك لا يمكن اختيار الاقرب فعليا.",
            "اجعل الرقم 1 لاقرب مكان ثم زد الرقم كلما بعد المكان.",
            "يسمح للنظام باختيار مسارات اقصر فعلا.",
        )
    if not recommendations:
        add_recommendation(
            "LOW",
            "المتابعة",
            "حافظ على اعداد المخزن الحالي",
            "لم تظهر مشكلة حرجة في التسكين او السعة او اعادة الطلب.",
            "راجع هذه الشاشة بعد كل توريد كبير او تغيير في الاعدادات.",
            "يحافظ على استقرار الاداء مع زيادة الحركة.",
        )

    recommendations.sort(
        key=lambda item: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(
            item["priority"],
            3,
        )
    )
    strategy_titles = {
        "DYNAMIC_RANDOM": "موازنة السعة تعمل حاليا",
        "NEAREST_AVAILABLE": "تقليل مسافة الحركة يعمل حاليا",
        "ABC_SLOTTING": "التسكين حسب حركة المنتج يعمل حاليا",
        "FIXED_SLOTTING": "المكان الثابت لكل منتج يعمل حاليا",
    }
    strategy_descriptions = {
        "DYNAMIC_RANDOM": (
            "الصناديق الجديدة تذهب الى المكان المناسب صاحب اكبر سعة فارغة "
            f"وهناك {len(relocation_plan)} صندوق حالي يحتاج مكانا مختلفا حسب هذه القاعدة"
        ),
        "NEAREST_AVAILABLE": (
            "الصناديق الجديدة تذهب الى اقرب مكان لديه سعة كافية "
            f"ونسبة مطابقة التسكين الحالية {placement_compliance}%"
        ),
        "ABC_SLOTTING": (
            "حركة الخروج تحدد فئات A و B و C ثم توضع المنتجات الاسرع في اماكن اقرب "
            f"وهناك {len(relocation_plan)} صندوق يحتاج اعادة ترتيب"
        ),
        "FIXED_SLOTTING": (
            "كل منتج يستخدم المكان الثابت المخصص له فقط "
            f"وما زال هناك {len(fixed_missing)} منتج يحتاج تحديد مكان"
        ),
    }
    return {
        "score": overall_score,
        "grade": grade,
        "has_operational_data": has_operational_data,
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
            "تحليل تسكين المخزن",
        ),
        "strategy_description": strategy_descriptions.get(
            strategy,
            "التحليل يستخدم طريقة التوزيع المختارة حاليا.",
        ),
        "settings_impact_message": "طريقة التوزيع المختارة ستطبق على الصناديق الجديدة.",
        "recommendations": recommendations[:10],
        "relocation_plan": relocation_plan[:100],
    }


class WarehouseService:
    def __init__(self, repository: WarehouseRepository, qr_codec: QRCodec) -> None:
        self.repository = repository
        self.qr_codec = qr_codec

    def ensure_box_capacity_accounting(self) -> dict:
        """One-time migration from piece-based to box-based location usage.

        Older builds stored the number of pieces in ``location.current_units``.
        The UI treated ``capacity_units`` as physical warehouse places, which
        made one 12-piece box consume 12 of 100 places.  The migration rebuilds
        every location from the actual stock-unit documents so one container is
        counted as one occupied box while product balances remain in pieces.
        """

        config = self.repository.get_config()
        if config.get("capacity_accounting_mode") == "BOXES_V1":
            return {"migrated": False, "location_count": 0}

        locations = self.repository.list_locations()
        units = self.repository.list_stock_units()
        products = {
            product["sku"]: product
            for product in self.repository.list_products()
        }
        location_map = {
            location["location_id"]: {
                **copy.deepcopy(location),
                "current_units": 0,
                "current_weight": 0,
                "current_volume": 0,
            }
            for location in locations
        }

        for unit in units:
            quantity = float(unit.get("quantity", 0) or 0)
            if quantity <= 0 or unit.get("status") in {"SHIPPED", "EMPTY"}:
                continue
            location = location_map.get(unit.get("location_id"))
            if not location:
                continue
            product = products.get(unit.get("sku"), {})
            location["current_units"] = clean_quantity(
                float(location.get("current_units", 0) or 0)
                + location_occupancy_for_unit(unit)
            )
            location["current_weight"] = clean_quantity(
                float(location.get("current_weight", 0) or 0)
                + float(product.get("unit_weight", 0) or 0) * quantity
            )
            location["current_volume"] = clean_quantity(
                float(location.get("current_volume", 0) or 0)
                + float(product.get("unit_volume", 0) or 0) * quantity
            )
            location["updated_at"] = utc_now_iso()

        updated_config = {
            **copy.deepcopy(config),
            "capacity_accounting_mode": "BOXES_V1",
            "updated_at": utc_now_iso(),
        }
        self.repository.save_config_and_locations(
            updated_config,
            list(location_map.values()),
        )
        return {
            "migrated": True,
            "location_count": len(location_map),
        }

    def get_settings(self) -> dict:
        return self.repository.get_config()

    def change_settings(self, payload: dict) -> dict:
        current = self.repository.get_config()
        updated = validate_settings(payload, current)
        products = self.repository.list_products()
        locations = self.repository.list_locations()
        location_updates: list[dict] = []
        generation_summary = {
            "created": 0,
            "reactivated": 0,
            "kept_with_stock": 0,
            "deactivated": 0,
            "total": 0,
        }
        if (
            updated.get("layout_type") == "CUSTOM"
            and "location_structure" in payload
        ):
            (
                location_updates,
                generation_summary,
            ) = self._prepare_generated_locations(updated, locations)
            updates_by_id = {
                item["location_id"]: item for item in location_updates
            }
            locations = [
                updates_by_id.get(item["location_id"], item)
                for item in locations
            ]
            known_ids = {item["location_id"] for item in locations}
            locations.extend(
                item
                for item in location_updates
                if item["location_id"] not in known_ids
            )
        # Existing locations keep their friendly names when the warehouse layout
        # changes.  Blocking the settings save until every old address was
        # rewritten made the page look broken and is unnecessary for placement.
        # New or edited locations are still validated by save_location().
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
        # Save the warehouse definition and its generated locations together.
        # This avoids a partially saved layout when a remote backend accepts
        # the settings document but the following locations write fails.
        self.repository.save_configuration(
            updated,
            product_updates,
            tasks,
            location_updates,
        )
        return {
            "settings": updated,
            "reallocation_tasks_created": len(tasks),
            "location_generation": generation_summary,
            "message": (
                "تم حفظ الإعدادات وإنشاء مهام النقل."
                if tasks
                else "تم حفظ إعدادات المخزن والأماكن الجديدة."
            ),
        }

    def _prepare_generated_locations(
        self,
        config: dict,
        existing_locations: list[dict],
    ) -> tuple[list[dict], dict]:
        specs = expand_location_structure(config.get("location_structure", []))
        default_capacity = config.get("default_location_capacity", 100)
        storage_locations = [
            item
            for item in existing_locations
            if item.get("location_type") == "STORAGE"
        ]
        by_structure_key = {
            str(item.get("structure_key", "")).strip(): item
            for item in storage_locations
            if str(item.get("structure_key", "")).strip()
        }
        by_name = {
            str(item.get("name", "")).strip().casefold(): item
            for item in storage_locations
            if str(item.get("name", "")).strip()
        }

        updates: list[dict] = []
        desired_ids: set[str] = set()
        created = 0
        reactivated = 0
        for travel_rank, spec in enumerate(specs, start=1):
            existing = by_structure_key.get(spec["structure_key"])
            if not existing:
                existing = by_name.get(spec["name"].casefold())
            if existing and existing.get("active", True) is False:
                reactivated += 1
            if not existing:
                created += 1
            location_id = (
                existing["location_id"] if existing else _new_id("LOC")
            )
            relative_position = travel_rank / max(1, len(specs))
            automatic_classes = (
                ["A"]
                if relative_position <= 0.34
                else (["B"] if relative_position <= 0.67 else ["C"])
            )
            location = normalize_location(
                {
                    "location_id": location_id,
                    "name": spec["name"],
                    "location_type": "STORAGE",
                    "zone": spec["name"].split(" / ", 1)[0],
                    "capacity_units": (
                        existing.get("capacity_units", default_capacity)
                        if existing
                        else default_capacity
                    ),
                    "travel_rank": (
                        existing.get("travel_rank", travel_rank)
                        if existing
                        else travel_rank
                    ),
                    "abc_classes": (
                        existing.get("abc_classes", automatic_classes)
                        if existing
                        else automatic_classes
                    ),
                    "generated_by_structure": True,
                    "structure_key": spec["structure_key"],
                    "structure_parts": spec["structure_parts"],
                    "active": True,
                },
                existing,
            )
            updates.append(location)
            desired_ids.add(location_id)

        kept_with_stock = 0
        deactivated = 0
        for existing in storage_locations:
            if (
                not existing.get("generated_by_structure")
                or existing["location_id"] in desired_ids
                or not existing.get("active", True)
            ):
                continue
            if float(existing.get("current_units", 0) or 0) > 0:
                kept_with_stock += 1
                continue
            updates.append(normalize_location({"active": False}, existing))
            deactivated += 1

        return updates, {
            "created": created,
            "reactivated": reactivated,
            "kept_with_stock": kept_with_stock,
            "deactivated": deactivated,
            "total": len(specs),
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
        requested_location_id = str(payload.get("to_location_id", "")).strip().upper()
        if requested_location_id:
            requested_location_id = validate_identifier(
                requested_location_id,
                "to_location_id",
            ).upper()
            self._get_active_storage_location(requested_location_id)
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
            placement = (
                self._store_unit_at_location(
                    unit_id,
                    requested_location_id,
                    operation_id,
                    movements,
                    operator_id=operator_id,
                    display_operation_type="IN",
                )
                if requested_location_id
                else self._auto_store_unit(
                    unit_id,
                    operation_id,
                    movements,
                    operator_id=operator_id,
                    display_operation_type="IN",
                )
            )
            message = (
                f"تم استلام الصندوق وتسكينه في {placement['location_id']}"
                if placement["stored"]
                else placement["message"]
            )
        elif operation_type == "RETURN":
            reason = str(payload.get("reason", "")).strip()
            if not reason:
                raise DomainError(
                    "اكتب سبب المرتجع.",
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
                    "يمكن تسجيل المرتجع لصندوق خرج من المخزن من قبل فقط.",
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
                    "quantity": int(
                        unit.get(
                            "units_per_box",
                            product.get("units_per_box", 1),
                        )
                        or 1
                    ),
                    "source": source,
                    "operator_id": operator_id,
                    "reason": reason,
                }
            )
            movements.append(movement["movement"])
            placement = (
                self._store_unit_at_location(
                    unit_id,
                    requested_location_id,
                    operation_id,
                    movements,
                    operator_id=operator_id,
                    display_operation_type="RETRIEVE",
                )
                if requested_location_id
                else self._auto_store_unit(
                    unit_id,
                    operation_id,
                    movements,
                    operator_id=operator_id,
                    display_operation_type="RETRIEVE",
                )
            )
            message = (
                f"تم تسجيل المرتجع وتسكينه في {placement['location_id']}"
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
            message = "تم تسجيل خروج الصندوق وخصم كميته من المخزون."
        return {
            "status": "success",
            "operation_type": operation_type,
            "message": message,
            "unit": self.repository.get_stock_unit(unit_id),
            "movements": movements,
            "placement": placement if operation_type in {"IN", "RETURN"} else None,
        }

    def _get_active_storage_location(self, location_id: str) -> dict:
        destination = self.repository.get_location(location_id)
        if not destination or not destination.get("active", True):
            raise DomainError(
                "مكان التخزين المختار غير موجود او غير نشط.",
                code="INVALID_RELOCATION_DESTINATION",
                status_code=404,
            )
        if destination.get("location_type") != "STORAGE":
            raise DomainError(
                "اختر مكان تخزين فعليا للصندوق.",
                code="RELOCATION_REQUIRES_STORAGE",
                status_code=409,
            )
        return destination

    def _store_unit_at_location(
        self,
        unit_id: str,
        location_id: str,
        operation_id: str,
        movements: list[dict],
        *,
        operator_id: str = "",
        display_operation_type: str = "IN",
    ) -> dict:
        """Put a received/returned box in the location chosen by the user."""

        unit = self.repository.get_stock_unit(unit_id)
        if not unit:
            return {
                "stored": False,
                "location_id": "",
                "strategy": "MANUAL",
                "error_code": "STOCK_UNIT_NOT_FOUND",
                "message": "لم يتم العثور على الصندوق بعد الاستلام.",
            }
        destination = self._get_active_storage_location(location_id)
        product = self.repository.get_product(unit.get("sku", "")) or {}
        config = self.repository.get_config()
        if not location_can_fit(config, product, unit, destination):
            return {
                "stored": False,
                "location_id": unit.get("location_id", ""),
                "strategy": "MANUAL",
                "error_code": "LOCATION_CAPACITY_EXCEEDED",
                "message": (
                    "تم تسجيل الصندوق لكن المكان المختار ممتلئ. "
                    "اختر مكانا آخر من شاشة تغيير مكان صندوق."
                ),
            }
        try:
            movement = self.create_movement(
                {
                    "event_id": f"{operation_id}-STORE",
                    "movement_type": "PUTAWAY",
                    "display_operation_type": display_operation_type,
                    "unit_id": unit_id,
                    "quantity": unit["quantity"],
                    "to_location_id": location_id,
                    "source": "MANUAL_ALLOCATION",
                    "operator_id": operator_id,
                }
            )
        except DomainError as error:
            if error.code in {
                "LOCATION_CAPACITY_EXCEEDED",
                "LOCATION_WEIGHT_CAPACITY_EXCEEDED",
                "LOCATION_VOLUME_CAPACITY_EXCEEDED",
            }:
                return {
                    "stored": False,
                    "location_id": unit.get("location_id", ""),
                    "strategy": "MANUAL",
                    "error_code": error.code,
                    "message": (
                        "تم تسجيل الصندوق لكن المكان المختار لم يعد متاحا. "
                        "اختر مكانا آخر من شاشة تغيير مكان صندوق."
                    ),
                }
            raise
        movements.append(movement["movement"])
        return {
            "stored": True,
            "location_id": location_id,
            "location_name": destination.get("name", ""),
            "strategy": "MANUAL",
            "error_code": "",
            "message": "",
        }

    def relocate_box(self, payload: dict) -> dict:
        """Move one whole box between storage locations without changing stock."""
        if not isinstance(payload, dict):
            raise DomainError("بيانات نقل الصندوق غير صحيحة.", code="INVALID_RELOCATION")

        unit_id = validate_identifier(payload.get("unit_id"), "unit_id").upper()
        to_location_id = validate_identifier(
            payload.get("to_location_id"),
            "to_location_id",
        ).upper()
        unit = self.repository.get_stock_unit(unit_id)
        if not unit:
            raise DomainError(
                "الصندوق غير موجود في سجل المخزن.",
                code="STOCK_UNIT_NOT_FOUND",
                status_code=404,
            )
        destination = self.repository.get_location(to_location_id)
        if not destination or not destination.get("active", True):
            raise DomainError(
                "مكان التخزين الجديد غير موجود او غير نشط.",
                code="INVALID_RELOCATION_DESTINATION",
                status_code=404,
            )
        if destination.get("location_type") != "STORAGE":
            raise DomainError(
                "اختر مكان تخزين فعليا لنقل الصندوق.",
                code="RELOCATION_REQUIRES_STORAGE",
            )
        if unit.get("location_id") == to_location_id:
            raise DomainError(
                "الصندوق موجود بالفعل في هذا المكان.",
                code="SAME_LOCATION",
                status_code=409,
            )
        quantity = float(unit.get("quantity", 0) or 0)
        if quantity <= 0:
            raise DomainError(
                "لا يمكن نقل صندوق فارغ او خرج من المخزن.",
                code="INVALID_RELOCATION_BOX",
                status_code=409,
            )

        operation_id = validate_identifier(
            payload.get("operation_id") or _new_id("MOVE"),
            "operation_id",
        ).upper()
        result = self.create_movement(
            {
                "event_id": f"{operation_id}-MOVE",
                "movement_type": "MOVE",
                "display_operation_type": "MOVE",
                "unit_id": unit_id,
                "quantity": quantity,
                "to_location_id": to_location_id,
                "source": str(payload.get("source", "INVENTORY_RELOCATION")).strip().upper()
                or "INVENTORY_RELOCATION",
                "operator_id": str(payload.get("operator_id", "")).strip(),
                "reason": str(payload.get("reason", "")).strip(),
            }
        )
        movement = result["movement"]
        return {
            "status": "success",
            "message": f"تم نقل الصندوق من {movement.get('from_location_id', '')} الى {movement.get('to_location_id', '')}.",
            "unit": self.repository.get_stock_unit(unit_id),
            "movement": movement,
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
                "message": "لم يتم العثور على الصندوق بعد الاستلام.",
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
                        "تم الاستلام في منطقة الاستلام وحدد مكانا ثابتا لهذا المنتج."
                    ),
                    "FIXED_LOCATION_FULL": (
                        "تم الاستلام في منطقة الاستلام لكن المكان الثابت ممتلئ."
                    ),
                    "INVALID_FIXED_LOCATION": (
                        "تم الاستلام في منطقة الاستلام لكن المكان الثابت غير صالح او غير نشط."
                    ),
                    "NO_LOCATION_AVAILABLE": (
                        "تم الاستلام في منطقة الاستلام ولا يوجد مكان بسعة كافية حاليا."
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

    def dashboard(self, *, include_records: bool = False) -> dict:
        config = self.repository.get_config()
        products = self.repository.list_products()
        units = self.repository.list_stock_units()
        locations = self.repository.list_locations()
        movements = self.repository.list_movements(200)
        inventory_history = self.repository.list_inventory_history(500)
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
        product_lookup = {item["sku"]: item for item in products}
        stock_financials_by_sku: dict[str, dict[str, float]] = {}
        for unit in units:
            quantity = float(unit.get("quantity", 0) or 0)
            if quantity <= 0 or unit.get("status") in {"SHIPPED", "EMPTY"}:
                continue
            sku = str(unit.get("sku", "")).strip().upper()
            product = product_lookup.get(sku, {})
            units_per_box = max(
                1,
                int(
                    unit.get("units_per_box", product.get("units_per_box", 1))
                    or 1
                ),
            )
            box_count = quantity / units_per_box
            purchase_per_box = float(
                unit.get(
                    "purchase_price_per_box",
                    product.get("purchase_price_per_box", 0),
                )
                or 0
            )
            selling_per_box = float(
                unit.get(
                    "selling_price_per_box",
                    product.get("selling_price_per_box", 0),
                )
                or 0
            )
            totals = stock_financials_by_sku.setdefault(
                sku,
                {"purchase_value": 0.0, "selling_value": 0.0},
            )
            totals["purchase_value"] += box_count * purchase_per_box
            totals["selling_value"] += box_count * selling_per_box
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
            units_per_box = max(1, int(product.get("units_per_box", 1) or 1))
            purchase_per_box = float(product.get("purchase_price_per_box", 0) or 0)
            selling_per_box = float(product.get("selling_price_per_box", 0) or 0)
            profit_per_box = selling_per_box - purchase_per_box
            margin_percent = (
                (profit_per_box / selling_per_box) * 100
                if selling_per_box > 0
                else 0
            )
            stock_financials = stock_financials_by_sku.get(
                sku,
                {"purchase_value": 0.0, "selling_value": 0.0},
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
                    "units_per_box": units_per_box,
                    "purchase_price_per_box": clean_quantity(purchase_per_box),
                    "selling_price_per_box": clean_quantity(selling_per_box),
                    "purchase_price_per_unit": clean_quantity(
                        purchase_per_box / units_per_box
                    ),
                    "selling_price_per_unit": clean_quantity(
                        selling_per_box / units_per_box
                    ),
                    "profit_per_box": clean_quantity(profit_per_box),
                    "margin_percent": round(margin_percent, 2),
                    "stock_purchase_value": clean_quantity(
                        stock_financials["purchase_value"]
                    ),
                    "stock_selling_value": clean_quantity(
                        stock_financials["selling_value"]
                    ),
                    "potential_stock_profit": clean_quantity(
                        stock_financials["selling_value"]
                        - stock_financials["purchase_value"]
                    ),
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
        stock_purchase_value = sum(
            item["purchase_value"] for item in stock_financials_by_sku.values()
        )
        stock_selling_value = sum(
            item["selling_value"] for item in stock_financials_by_sku.values()
        )
        potential_stock_profit = stock_selling_value - stock_purchase_value
        potential_margin_percent = (
            potential_stock_profit / stock_selling_value * 100
            if stock_selling_value > 0
            else 0
        )
        recorded_sales = sum(
            float(item.get("sales_effect", 0) or 0)
            for item in inventory_history
        )
        recorded_cost = sum(
            float(item.get("cost_effect", 0) or 0)
            for item in inventory_history
        )
        recorded_gross_profit = sum(
            float(item.get("profit_effect", 0) or 0)
            for item in inventory_history
        )
        recorded_margin_percent = (
            recorded_gross_profit / recorded_sales * 100
            if recorded_sales > 0
            else 0
        )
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

        result = {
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
                "financials": {
                    "currency": "EGP",
                    "stock_purchase_value": clean_quantity(stock_purchase_value),
                    "stock_selling_value": clean_quantity(stock_selling_value),
                    "potential_stock_profit": clean_quantity(potential_stock_profit),
                    "potential_margin_percent": round(
                        potential_margin_percent,
                        2,
                    ),
                    "recorded_sales": clean_quantity(recorded_sales),
                    "recorded_cost": clean_quantity(recorded_cost),
                    "recorded_gross_profit": clean_quantity(recorded_gross_profit),
                    "recorded_margin_percent": round(recorded_margin_percent, 2),
                },
                "zones": zone_analytics,
                "locations": location_analytics,
                "products": product_analytics,
                "intelligence": intelligence,
            },
            "recent_movements": movements,
            "recent_inventory_history": inventory_history[:100],
            "pending_relocation_tasks": pending_tasks[:20],
            "generated_at": utc_now_iso(),
        }
        if include_records:
            # The dashboard already loaded these records to calculate its
            # statistics. Returning the same in-memory values lets the browser
            # hydrate every page with one request instead of reading the same
            # Firestore collections several times per refresh.
            result["records"] = {
                "products": products,
                "locations": locations,
                "stock_units": units,
                "inventory_history": inventory_history,
            }
        return result
