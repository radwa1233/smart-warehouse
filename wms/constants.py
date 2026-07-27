from __future__ import annotations

LAYOUT_TYPES = {
    "CUSTOM",
    "ZONE_ONLY",
    "AISLE_RACK_BIN",
    "AISLE_RACK_LEVEL_BIN",
    "FLOOR_STORAGE",
}

ALLOCATION_STRATEGIES = {
    "ABC_SLOTTING",
    "FIXED_SLOTTING",
    "DYNAMIC_RANDOM",
    "NEAREST_AVAILABLE",
}

TRACKING_TYPES = {
    "QUANTITY",
    "LOT",
    "CONTAINER",
    "SERIAL",
}

PICKING_STRATEGIES = {
    "FIFO",
    "FEFO",
    "LIFO",
    "NEAREST",
}

MOVEMENT_TYPES = {
    "RECEIVE",
    "PUTAWAY",
    "MOVE",
    "PICK",
    "SHIP",
    "RETURN",
    "COUNT",
    "ADJUST",
}

LOCATION_TYPES = {
    "RECEIVING",
    "STORAGE",
    "STAGING",
    "QUARANTINE",
    "DAMAGED",
}

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

DEFAULT_CONFIG = {
    "warehouse_id": "WH-01",
    "warehouse_name": "Main Warehouse",
    "layout_type": "AISLE_RACK_LEVEL_BIN",
    "allocation_strategy": "ABC_SLOTTING",
    "default_tracking_type": "CONTAINER",
    "picking_strategy": "FIFO",
    "capacity_rules": {
        "enforce_units": True,
        "enforce_weight": False,
        "enforce_volume": False,
    },
    # Physical location capacity is measured in boxes/containers. Product
    # inventory quantities continue to be measured in pieces.
    "capacity_accounting_mode": "BOXES_V1",
    "status": "ACTIVE",
    "config_version": 1,
}

DEFAULT_LOCATIONS = [
    {
        "location_id": "RECEIVING-01",
        "name": "Receiving Area",
        "location_type": "RECEIVING",
        "zone": "RECEIVING",
        "aisle": "",
        "rack": "",
        "level": "",
        "bin": "",
        "capacity_units": 100000,
        "current_units": 0,
        "travel_rank": 0,
        "abc_classes": ["A", "B", "C"],
        "active": True,
    },
    {
        "location_id": "QUARANTINE-01",
        "name": "Returns Review",
        "location_type": "QUARANTINE",
        "zone": "QUARANTINE",
        "aisle": "",
        "rack": "",
        "level": "",
        "bin": "",
        "capacity_units": 100000,
        "current_units": 0,
        "travel_rank": 100,
        "abc_classes": ["A", "B", "C"],
        "active": True,
    },
    {
        "location_id": "STAGING-01",
        "name": "Shipping Staging",
        "location_type": "STAGING",
        "zone": "STAGING",
        "aisle": "",
        "rack": "",
        "level": "",
        "bin": "",
        "capacity_units": 100000,
        "current_units": 0,
        "travel_rank": 0,
        "abc_classes": ["A", "B", "C"],
        "active": True,
    },
    {
        "location_id": "LOC-A01-R01-L01-B01",
        "name": "A01 / R01 / L01 / B01",
        "location_type": "STORAGE",
        "zone": "A",
        "aisle": "01",
        "rack": "01",
        "level": "01",
        "bin": "01",
        "capacity_units": 100,
        "current_units": 0,
        "travel_rank": 1,
        "abc_classes": ["A"],
        "active": True,
    },
    {
        "location_id": "LOC-A01-R01-L02-B01",
        "name": "A01 / R01 / L02 / B01",
        "location_type": "STORAGE",
        "zone": "A",
        "aisle": "01",
        "rack": "01",
        "level": "02",
        "bin": "01",
        "capacity_units": 100,
        "current_units": 0,
        "travel_rank": 2,
        "abc_classes": ["A", "B"],
        "active": True,
    },
    {
        "location_id": "LOC-B01-R01-L01-B01",
        "name": "B01 / R01 / L01 / B01",
        "location_type": "STORAGE",
        "zone": "B",
        "aisle": "01",
        "rack": "01",
        "level": "01",
        "bin": "01",
        "capacity_units": 150,
        "current_units": 0,
        "travel_rank": 5,
        "abc_classes": ["B", "C"],
        "active": True,
    },
    {
        "location_id": "LOC-C01-R01-L01-B01",
        "name": "C01 / R01 / L01 / B01",
        "location_type": "STORAGE",
        "zone": "C",
        "aisle": "01",
        "rack": "01",
        "level": "01",
        "bin": "01",
        "capacity_units": 250,
        "current_units": 0,
        "travel_rank": 10,
        "abc_classes": ["C"],
        "active": True,
    },
]

for _location in DEFAULT_LOCATIONS:
    _location.setdefault("capacity_weight", 0)
    _location.setdefault("current_weight", 0)
    _location.setdefault("capacity_volume", 0)
    _location.setdefault("current_volume", 0)

# Only operational areas are created automatically in Firebase. Storage
# locations must describe the user's real warehouse, so sample A/B/C racks are
# kept for the in-memory demo and tests but are no longer written after a fresh
# Firebase setup or reset.
SYSTEM_LOCATIONS = [
    location
    for location in DEFAULT_LOCATIONS
    if location.get("location_type") != "STORAGE"
]
