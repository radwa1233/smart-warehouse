"use strict";

const state = {
    dashboard: null,
    products: [],
    locations: [],
    stockUnits: [],
    users: [],
    settings: null,
    currentUser: null,
    authRequired: false,
    appStarted: false,
    activeOperation: "IN",
    scanned: null,
    scanner: null,
    scannerBusy: false,
    refreshInFlight: false,
};

const operations = {
    IN: {
        title: "Box In",
        help: "Scan a new box QR. The product, fixed quantity, and storage location are handled automatically.",
        icon: "↓",
        className: "operation-in",
        confirm: "",
    },
    OUT: {
        title: "Box Out",
        help: "Scan a box currently in the warehouse. Its full quantity will be shipped.",
        icon: "↑",
        className: "operation-out",
        confirm: "",
    },
    RETURN: {
        title: "Retrieve Box",
        help: "Scan a previously shipped box, record why it returned, then add it back to stock.",
        icon: "↶",
        className: "operation-return",
        confirm: "Confirm Retrieve",
    },
};

const movementLabels = {
    IN: "Box In",
    OUT: "Box Out",
    RETRIEVE: "Retrieve",
    RECEIVE: "Box In",
    SHIP: "Box Out",
    RETURN: "Retrieve",
};

const layoutLabels = {
    ZONE_ONLY: "Zones only",
    AISLE_RACK_BIN: "Aisle / rack / bin",
    AISLE_RACK_LEVEL_BIN: "Multi-level racking",
    FLOOR_STORAGE: "Floor storage",
};

const strategyLabels = {
    DYNAMIC_RANDOM: "Automatic and flexible",
    NEAREST_AVAILABLE: "Nearest available",
    ABC_SLOTTING: "Movement-based ABC",
    FIXED_SLOTTING: "Fixed product locations",
};

const statusLabels = {
    GENERATED: "Label ready — not received yet",
    RECEIVED: "Received",
    AVAILABLE: "In stock",
    PICKED: "Ready to ship",
    SHIPPED: "Outside warehouse",
    QUARANTINE: "Under review",
    EMPTY: "Empty",
};

const errorMessages = {
    UNAUTHORIZED: "Your local dashboard session expired. Refresh the page and try again.",
    UNTRUSTED_DEVICE: "Refresh the dashboard page before signing in.",
    UNAUTHENTICATED: "Your login session expired. Sign in again.",
    INVALID_CREDENTIALS: "Incorrect username or password.",
    TOO_MANY_LOGIN_ATTEMPTS: "Too many failed attempts. Try again in a few minutes.",
    FORBIDDEN: "You do not have permission to perform this action.",
    USER_ALREADY_EXISTS: "A user with this username already exists.",
    INVALID_USERNAME: "Use 3–32 lowercase letters, numbers, dots, underscores, or hyphens.",
    INVALID_PASSWORD: "The password must contain at least 8 characters.",
    INVALID_ROLE: "Choose Administrator or Operator.",
    QR_ENTITY_NOT_FOUND: "No box was found with this QR or box ID.",
    INVALID_QR_SIGNATURE: "This QR code is invalid or has been changed.",
    STOCK_UNIT_NOT_FOUND: "This box is not currently available for this operation.",
    STOCK_UNIT_ALREADY_EXISTS: "This box is already inside the warehouse.",
    UNIT_NOT_SHIPPABLE: "This box is not ready for Box Out.",
    UNIT_ALREADY_OUT: "This box is already outside the warehouse.",
    UNIT_NOT_SHIPPED: "Only a previously shipped box can be retrieved.",
    CONTAINER_QUANTITY_MISMATCH: "The box quantity does not match the product's fixed units per box.",
    NO_LOCATION_AVAILABLE: "No storage location has enough free capacity for this box.",
    INVALID_FIXED_LOCATION: "Choose an active storage location for this product.",
    FIXED_LOCATION_REQUIRED: "Assign a fixed storage location to this product first.",
    FIXED_LOCATION_FULL: "This product's fixed storage location is full.",
    LOCATION_CAPACITY_BELOW_USAGE: "The new capacity is lower than the quantity already stored in this location.",
    LOCATIONS_INCOMPATIBLE_WITH_LAYOUT: "Some current locations do not match the selected location structure.",
    PRODUCT_NOT_FOUND: "Add this product before generating box labels.",
    PRODUCT_NOT_CONTAINER_TRACKED: "QR batches can only be generated for box-tracked products.",
    NUMBER_OUT_OF_RANGE: "The entered number is outside the allowed range.",
    RETURN_REASON_REQUIRED: "Enter the reason for this retrieval.",
};

function byId(id) {
    return document.getElementById(id);
}

function setText(id, value) {
    byId(id).textContent = value === null || value === undefined ? "" : String(value);
}

function number(value) {
    return new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 }).format(Number(value || 0));
}

function formatDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat("en-GB", {
        dateStyle: "medium",
        timeStyle: "short",
    }).format(date);
}

function friendlyError(payload, status) {
    if (payload?.error && errorMessages[payload.error]) return errorMessages[payload.error];
    if (status === 401) return errorMessages.UNAUTHORIZED;
    return "The operation could not be completed. Check the entered data and try again.";
}

function toast(message, type = "success") {
    const item = document.createElement("div");
    item.className = `toast ${type}`;
    item.textContent = message;
    byId("toast-region").append(item);
    window.setTimeout(() => item.remove(), 4000);
}

async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    let body = options.body;
    if (body && typeof body !== "string") {
        headers.set("Content-Type", "application/json");
        body = JSON.stringify(body);
    }
    const response = await fetch(path, { ...options, headers, body });
    let payload;
    try {
        payload = await response.json();
    } catch {
        payload = {};
    }
    if (!response.ok) {
        const error = new Error(friendlyError(payload, response.status));
        error.payload = payload;
        error.status = response.status;
        throw error;
    }
    return payload;
}

function badge(label, style = "neutral") {
    const element = document.createElement("span");
    element.className = `badge ${style}`;
    element.textContent = label;
    return element;
}

function tableCell(content) {
    const cell = document.createElement("td");
    if (content instanceof Node) cell.append(content);
    else cell.textContent = content === null || content === undefined || content === "" ? "—" : String(content);
    return cell;
}

function tableRow(items) {
    const row = document.createElement("tr");
    items.forEach((item) => row.append(tableCell(item)));
    return row;
}

function emptyTable(tbody, columns, message) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = columns;
    cell.className = "table-empty";
    cell.textContent = message;
    row.append(cell);
    tbody.replaceChildren(row);
}

function statusBadge(status) {
    const styles = {
        GENERATED: "warning",
        AVAILABLE: "success",
        RECEIVED: "warning",
        PICKED: "warning",
        SHIPPED: "neutral",
        QUARANTINE: "warning",
        EMPTY: "neutral",
    };
    return badge(statusLabels[status] || status || "Unknown", styles[status] || "neutral");
}

function showView(viewName) {
    if (
        ["products", "settings", "users"].includes(viewName)
        && state.currentUser?.role !== "admin"
    ) {
        toast("Administrator access is required.", "error");
        viewName = "dashboard";
    }
    document.querySelectorAll(".view").forEach((view) => {
        view.classList.toggle("active", view.id === `view-${viewName}`);
    });
    document.querySelectorAll(".nav-item").forEach((item) => {
        item.classList.toggle("active", item.dataset.view === viewName);
    });
    if (viewName !== "operations") void stopScanner();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function selectedLayout() {
    return document.querySelector('input[name="layout_type"]:checked')?.value
        || state.settings?.layout_type
        || "AISLE_RACK_LEVEL_BIN";
}

function updateLocationFieldVisibility() {
    const visibleFields = {
        ZONE_ONLY: new Set(["zone"]),
        FLOOR_STORAGE: new Set(["zone"]),
        AISLE_RACK_BIN: new Set(["aisle", "rack", "bin"]),
        AISLE_RACK_LEVEL_BIN: new Set(["aisle", "rack", "level", "bin"]),
    }[selectedLayout()] || new Set(["zone", "aisle", "rack", "level", "bin"]);
    document.querySelectorAll(".location-structure-field").forEach((field) => {
        const isVisible = visibleFields.has(field.dataset.locationField);
        field.classList.toggle("hidden", !isVisible);
        const input = field.querySelector("input");
        if (input) input.required = isVisible;
    });
}

function renderSettings(settings) {
    if (!settings) return;
    state.settings = settings;
    setText("warehouse-summary", `${settings.warehouse_name} · Online`);
    setText("settings-version", `Version ${settings.config_version ?? "—"}`);
    setText("settings-status", settings.status === "ACTIVE" ? "Ready" : "Updating");
    byId("settings-status").className = `badge ${settings.status === "ACTIVE" ? "success" : "warning"}`;
    byId("setting-name").value = settings.warehouse_name || "";
    const layout = document.querySelector(`input[name="layout_type"][value="${settings.layout_type}"]`);
    const allocation = document.querySelector(
        `input[name="allocation_strategy"][value="${settings.allocation_strategy}"]`,
    );
    if (layout) layout.checked = true;
    if (allocation) allocation.checked = true;
    updateLocationFieldVisibility();
}

function abcBadge(abcClass) {
    const styles = { A: "success", B: "warning", C: "neutral" };
    if (abcClass === "N") {
        return badge("Not classified", "neutral");
    }
    return badge(`Class ${abcClass || "C"}`, styles[abcClass] || "neutral");
}

function utilizationCell(value) {
    const wrapper = document.createElement("div");
    wrapper.className = "utilization-cell";
    const bar = document.createElement("span");
    bar.className = "utilization-bar";
    const fill = document.createElement("span");
    fill.style.width = `${Math.max(0, Math.min(100, Number(value || 0)))}%`;
    bar.append(fill);
    const label = document.createElement("strong");
    label.textContent = `${number(value)}%`;
    wrapper.append(bar, label);
    return wrapper;
}

function setMeter(id, value) {
    byId(id).style.width = `${Math.max(0, Math.min(100, Number(value || 0)))}%`;
}

function renderRecommendations(items) {
    const container = byId("recommendations-list");
    setText(
        "recommendation-count",
        `${number(items.length)} recommendation${items.length === 1 ? "" : "s"}`,
    );
    if (!items.length) {
        const empty = document.createElement("div");
        empty.className = "recommendation-empty";
        empty.textContent = "No recommendation is available yet.";
        container.replaceChildren(empty);
        return;
    }
    const priorityIcons = { HIGH: "!", MEDIUM: "↗", LOW: "✓" };
    container.replaceChildren(
        ...items.map((item, index) => {
            const card = document.createElement("article");
            card.className = `recommendation-card priority-${String(item.priority || "LOW").toLowerCase()}`;

            const marker = document.createElement("span");
            marker.className = "recommendation-marker";
            marker.textContent = priorityIcons[item.priority] || "•";

            const content = document.createElement("div");
            const meta = document.createElement("div");
            meta.className = "recommendation-meta";
            meta.append(
                badge(item.priority || "LOW", item.priority === "HIGH" ? "danger" : (item.priority === "MEDIUM" ? "warning" : "success")),
                badge(item.category || "Warehouse", "neutral"),
            );

            const title = document.createElement("h4");
            title.textContent = `${index + 1}. ${item.title}`;
            const detail = document.createElement("p");
            detail.textContent = item.detail;

            const action = document.createElement("div");
            action.className = "recommendation-action";
            const actionLabel = document.createElement("strong");
            actionLabel.textContent = "Recommended action";
            const actionText = document.createElement("span");
            actionText.textContent = item.action;
            action.append(actionLabel, actionText);

            const impact = document.createElement("small");
            impact.className = "recommendation-impact";
            impact.textContent = `Expected impact: ${item.impact}`;
            content.append(meta, title, detail, action, impact);
            card.append(marker, content);
            return card;
        }),
    );
}

function renderLocationMap(locations) {
    const container = byId("analytics-location-map");
    if (!locations.length) {
        const empty = document.createElement("div");
        empty.className = "visual-empty";
        empty.textContent = "Create storage locations to build the capacity map.";
        container.replaceChildren(empty);
        return;
    }
    container.replaceChildren(
        ...locations.slice(0, 10).map((location) => {
            const row = document.createElement("div");
            row.className = "location-map-row";
            const heading = document.createElement("div");
            const name = document.createElement("strong");
            name.textContent = location.display_name || location.name || location.location_id;
            const values = document.createElement("span");
            values.textContent = `${number(location.used)} / ${Number(location.capacity) > 0 ? number(location.capacity) : "Unlimited"} units`;
            heading.append(name, values);

            const track = document.createElement("div");
            track.className = "capacity-track";
            const fill = document.createElement("span");
            const utilization = Math.max(0, Math.min(100, Number(location.utilization_pct || 0)));
            fill.style.width = `${utilization}%`;
            fill.className = utilization >= 95 ? "critical" : (utilization >= 85 ? "warning" : "healthy");
            track.append(fill);

            const footer = document.createElement("div");
            footer.className = "location-map-footer";
            const utilizationLabel = document.createElement("span");
            utilizationLabel.textContent = `${number(location.utilization_pct)}% used`;
            const rules = document.createElement("span");
            rules.textContent = `Distance #${number(location.travel_rank)} · ABC ${(location.abc_classes || []).join(", ")}`;
            footer.append(utilizationLabel, rules);
            row.append(heading, track, footer);
            return row;
        }),
    );
}

function renderAbcSummary(products) {
    const container = byId("analytics-abc-summary");
    if (products.length && products.every((product) => product.abc_class === "N")) {
        const empty = document.createElement("div");
        empty.className = "visual-empty";
        empty.textContent = "Not enough Box Out history yet. Products will be grouped automatically after real outbound movement.";
        container.replaceChildren(empty);
        return;
    }
    const summaries = ["A", "B", "C"].map((abcClass) => {
        const classProducts = products.filter((product) => product.abc_class === abcClass);
        return {
            abcClass,
            productCount: classProducts.length,
            available: classProducts.reduce(
                (total, product) => total + Number(product.available || 0),
                0,
            ),
            reorderCount: classProducts.filter((product) => product.reorder_now).length,
        };
    });
    container.replaceChildren(
        ...summaries.map((summary) => {
            const card = document.createElement("div");
            card.className = `abc-profile abc-${summary.abcClass.toLowerCase()}`;
            const className = document.createElement("strong");
            className.textContent = `Class ${summary.abcClass}`;
            const count = document.createElement("span");
            count.textContent = `${number(summary.productCount)} products`;
            const units = document.createElement("small");
            units.textContent = `${number(summary.available)} units available`;
            const alert = document.createElement("em");
            alert.textContent = summary.reorderCount
                ? `${number(summary.reorderCount)} reorder alert${summary.reorderCount === 1 ? "" : "s"}`
                : "Stock level healthy";
            card.append(className, count, units, alert);
            return card;
        }),
    );
}

function renderAnalytics(data) {
    const analytics = data.analytics || {};
    const intelligence = analytics.intelligence || {};
    const space = analytics.space || {};
    const products = analytics.products || [];
    const reorderCount = Number(analytics.reorder_product_count || 0);
    const healthyProductCount = Math.max(0, products.length - reorderCount);
    setText("analytics-space", `${number(space.utilization_pct)}%`);
    setText(
        "analytics-space-detail",
        `${number(space.used)} stored units ÷ ${number(space.capacity)} location capacity`,
    );
    setMeter("analytics-space-meter", space.utilization_pct);
    setText("analytics-turnover", `${number(analytics.turnover_30d_estimate)}×`);
    setText("analytics-travel", number(analytics.average_travel_rank));
    setText(
        "analytics-placement",
        `${number(intelligence.placement_compliance_pct)}%`,
    );
    setText(
        "analytics-placement-detail",
        `${number(intelligence.compliant_box_count)} of ${number(intelligence.stored_box_count)} stored boxes follow the selected method`,
    );
    setMeter("analytics-placement-meter", intelligence.placement_compliance_pct);
    setText("analytics-inventory", `${number(healthyProductCount)} / ${number(products.length)}`);
    setText(
        "analytics-inventory-detail",
        reorderCount
            ? `${number(reorderCount)} product(s) need stock review`
            : "All products are above their reorder level",
    );
    setMeter(
        "analytics-inventory-meter",
        products.length ? (healthyProductCount / products.length) * 100 : 100,
    );

    const criticalCount = Number(intelligence.critical_location_count || 0);
    const crowdedCount = Number(intelligence.crowded_location_count || 0);
    const receivingUnits = Number(intelligence.receiving_units || 0);
    const risk = criticalCount > 0 || receivingUnits > 0
        ? "High"
        : (crowdedCount > 0 || reorderCount > 0 ? "Medium" : "Low");
    const priority = criticalCount
        ? "Capacity"
        : (receivingUnits
            ? "Receiving"
            : (crowdedCount
                ? "Capacity"
                : (reorderCount ? "Low stock" : "All clear")));
    setText("analytics-risk", priority);
    setText(
        "analytics-risk-detail",
        criticalCount
            ? `${number(criticalCount)} critical location(s)`
            : (receivingUnits
                ? `${number(receivingUnits)} units waiting in Receiving`
                : (crowdedCount
                    ? `${number(crowdedCount)} crowded location(s)`
                    : "No urgent capacity issue")),
    );
    byId("analytics-risk").className = `risk-${risk.toLowerCase()}`;

    const stats = data.stats || {};
    const stockParts = [
        `${number(space.used)} stored`,
        Number(stats.receiving || 0) ? `${number(stats.receiving)} receiving` : "",
        Number(stats.quarantine || 0) ? `${number(stats.quarantine)} quarantine` : "",
        Number(stats.picked || 0) ? `${number(stats.picked)} staging` : "",
    ].filter(Boolean);
    setText(
        "calculation-total-units",
        `${number(stats.on_hand)} units = ${stockParts.join(" + ") || "no stock"}`,
    );
    setText(
        "calculation-capacity",
        `${number(space.used)} ÷ ${number(space.capacity)} = ${number(space.utilization_pct)}%`,
    );
    setText(
        "calculation-placement",
        `${number(intelligence.compliant_box_count)} of ${number(intelligence.stored_box_count)} stored boxes`,
    );

    setText("intelligence-score", number(intelligence.score));
    setText("intelligence-grade", intelligence.grade || "Waiting for data");
    byId("intelligence-grade").className = `health-grade grade-${String(intelligence.grade || "").toLowerCase().replaceAll(" ", "-")}`;
    byId("intelligence-score-ring").style.setProperty(
        "--score",
        Math.max(0, Math.min(100, Number(intelligence.score || 0))),
    );
    setText("strategy-insight-title", intelligence.strategy_title || "Warehouse analysis");
    setText("strategy-insight-text", intelligence.strategy_description || "");
    setText("settings-impact-note", intelligence.settings_impact_message || "");
    setText(
        "analytics-layout",
        layoutLabels[analytics.layout_type] || analytics.layout_type || "Layout —",
    );
    setText(
        "analytics-strategy",
        strategyLabels[analytics.allocation_strategy]
            || analytics.allocation_strategy
            || "Strategy —",
    );

    const warning = byId("analytics-warning");
    if (Number(analytics.fixed_assignments_missing || 0) > 0) {
        warning.textContent = `${number(analytics.fixed_assignments_missing)} product(s) still need a fixed storage location. New boxes for them will stay in Receiving until assigned.`;
        warning.classList.remove("hidden");
    } else {
        warning.classList.add("hidden");
    }

    renderRecommendations(intelligence.recommendations || []);
    renderLocationMap(analytics.locations || []);
    renderAbcSummary(analytics.products || []);

    const locationsBody = byId("analytics-locations-body");
    const locations = analytics.locations || [];
    if (!locations.length) {
        emptyTable(locationsBody, 5, "Create storage locations to see utilization.");
    } else {
        locationsBody.replaceChildren(
            ...locations.slice(0, 12).map((location) =>
                tableRow([
                    location.display_name || location.name || location.location_id,
                    `${number(location.used)} / ${Number(location.capacity) > 0 ? number(location.capacity) : "Unlimited"}`,
                    utilizationCell(location.utilization_pct),
                    `#${number(location.travel_rank)}`,
                    (location.abc_classes || []).join(", "),
                ]),
            ),
        );
    }

    const productsBody = byId("analytics-products-body");
    const tableProducts = analytics.products || [];
    if (!tableProducts.length) {
        emptyTable(productsBody, 5, "Add products to see planning recommendations.");
    } else {
        productsBody.replaceChildren(
            ...tableProducts.slice(0, 12).map((product) =>
                tableRow([
                    `${product.sku} — ${product.name}`,
                    abcBadge(product.abc_class),
                    number(product.available),
                    number(product.reorder_point),
                    product.reorder_now
                        ? badge("Reorder", "danger")
                        : badge("Healthy", "success"),
                ]),
            ),
        );
    }
}

function renderDashboard(data) {
    state.dashboard = data;
    const stats = data.stats || {};
    const boxesInStock = state.stockUnits.filter(
        (unit) => Number(unit.quantity || 0) > 0 && !["SHIPPED", "EMPTY"].includes(unit.status),
    ).length;
    setText("stat-on-hand", number(stats.on_hand));
    const stockDetailParts = [
        `${number(data.analytics?.space?.used || 0)} stored`,
        Number(stats.receiving || 0) ? `${number(stats.receiving)} receiving` : "",
        Number(stats.quarantine || 0) ? `${number(stats.quarantine)} quarantine` : "",
        Number(stats.picked || 0) ? `${number(stats.picked)} staging` : "",
    ].filter(Boolean);
    setText("stat-on-hand-detail", stockDetailParts.join(" · ") || "No units inside");
    setText("stat-boxes", number(boxesInStock));
    setText("stat-products", number(stats.product_count));
    setText("stat-alerts", number((data.low_stock_alerts || []).length));
    setText(
        "stat-alerts-detail",
        data.low_stock_alerts?.length
            ? "Products at or below their reorder level"
            : "All products have enough stock",
    );
    renderSettings(data.settings);
    renderAnalytics(data);

    const visibleMovements = (data.recent_movements || [])
        .filter((movement) => movementLabels[movement.operation_type || movement.movement_type])
        .slice(0, 10);
    const tbody = byId("movements-table-body");
    if (!visibleMovements.length) {
        emptyTable(tbody, 6, "No warehouse operations yet.");
        return;
    }
    tbody.replaceChildren(
        ...visibleMovements.map((movement) =>
            tableRow([
                badge(movementLabels[movement.operation_type || movement.movement_type], "neutral"),
                movement.unit_id,
                movement.sku,
                number(movement.quantity),
                movement.operator_id || "System",
                formatDate(movement.occurred_at),
            ]),
        ),
    );
}

function renderProducts() {
    const tbody = byId("products-table-body");
    if (!state.products.length) {
        emptyTable(tbody, 7, "Add your first product to start generating box labels.");
        return;
    }
    const analyticsBySku = new Map(
        (state.dashboard?.analytics?.products || []).map((item) => [item.sku, item]),
    );
    tbody.replaceChildren(
        ...state.products.map((product) =>
            tableRow([
                product.sku,
                product.name,
                number(product.units_per_box || 1),
                number(product.generated_label_count || 0),
                number(product.on_hand),
                abcBadge(analyticsBySku.get(product.sku)?.abc_class || product.abc_class),
                product.fixed_location_id || "Not assigned",
            ]),
        ),
    );
}

function locationAddress(location) {
    const layout = state.settings?.layout_type || "AISLE_RACK_LEVEL_BIN";
    if (["ZONE_ONLY", "FLOOR_STORAGE"].includes(layout)) {
        return location.zone || "—";
    }
    const fields = layout === "AISLE_RACK_BIN"
        ? [location.aisle, location.rack, location.bin]
        : [location.aisle, location.rack, location.level, location.bin];
    return fields.filter(Boolean).join(" / ") || location.zone || "—";
}

function renderLocations() {
    const storageLocations = state.locations.filter(
        (location) => location.location_type === "STORAGE" && location.active !== false,
    );
    const tbody = byId("locations-table-body");
    if (!storageLocations.length) {
        emptyTable(tbody, 5, "Create your first storage location.");
        return;
    }
    tbody.replaceChildren(
        ...storageLocations.map((location) =>
            tableRow([
                `${location.location_id} — ${location.name}`,
                locationAddress(location),
                `${number(location.current_units)} / ${Number(location.capacity_units) > 0 ? number(location.capacity_units) : "Unlimited"}`,
                `#${number(location.travel_rank)}`,
                (location.abc_classes || []).join(", "),
            ]),
        ),
    );
}

function updateFixedLocationOptions() {
    const select = byId("product-fixed-location");
    const current = select.value;
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "No fixed location";
    const options = state.locations
        .filter((location) => location.location_type === "STORAGE" && location.active !== false)
        .map((location) => {
            const option = document.createElement("option");
            option.value = location.location_id;
            option.textContent = `${location.location_id} — ${location.name}`;
            return option;
        });
    select.replaceChildren(placeholder, ...options);
    if (current && options.some((option) => option.value === current)) {
        select.value = current;
    }
}

function renderInventory() {
    const query = byId("inventory-search").value.trim().toUpperCase();
    const units = state.stockUnits.filter((unit) => {
        if (!query) return true;
        return `${unit.unit_id} ${unit.sku}`.toUpperCase().includes(query);
    });
    const tbody = byId("stock-units-table-body");
    if (!units.length) {
        emptyTable(tbody, 5, query ? "No matching boxes found." : "No boxes have been received yet.");
        return;
    }
    tbody.replaceChildren(
        ...units.map((unit) =>
            tableRow([
                unit.unit_id,
                unit.sku,
                number(unit.quantity),
                statusBadge(unit.status),
                unit.location_id,
            ]),
        ),
    );
}

function updateQrProducts() {
    const select = byId("qr-batch-product");
    const current = select.value;
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = state.products.length ? "Select a product" : "Add a product first";
    const options = state.products
        .filter((product) => product.tracking_type === "CONTAINER")
        .map((product) => {
            const option = document.createElement("option");
            option.value = product.sku;
            option.textContent = `${product.sku} — ${product.name}`;
            return option;
        });
    select.replaceChildren(placeholder, ...options);
    if (current && options.some((option) => option.value === current)) {
        select.value = current;
    } else if (options.length === 1) {
        select.value = options[0].value;
    }
    updateQrSummary();
}

async function loadAll() {
    if (state.refreshInFlight || !state.appStarted) return;
    state.refreshInFlight = true;
    try {
        const [health, dashboard, products, locations, stockUnits] = await Promise.all([
            api("/api/health"),
            api("/api/dashboard"),
            api("/api/products"),
            api("/api/locations"),
            api("/api/stock-units"),
        ]);
        state.products = products.products || [];
        state.locations = locations.locations || [];
        state.stockUnits = stockUnits.stock_units || [];
        renderDashboard(dashboard);
        renderProducts();
        renderLocations();
        renderInventory();
        updateQrProducts();
        updateFixedLocationOptions();
        const connection = byId("connection-status");
        connection.className = "connection online";
        connection.lastElementChild.textContent = health.backend === "firebase" ? "Firebase connected" : "Local demo";
    } catch (error) {
        if (error.payload?.error === "UNAUTHENTICATED") {
            showLogin("Your session expired. Sign in again.");
            return;
        }
        const connection = byId("connection-status");
        connection.className = "connection offline";
        connection.lastElementChild.textContent = "Connection failed";
        toast(error.message, "error");
    } finally {
        state.refreshInFlight = false;
    }
}

function applyUserPermissions() {
    const isAdmin = state.currentUser?.role === "admin";
    document.querySelectorAll(".admin-only").forEach((element) => {
        element.classList.toggle("hidden", !isAdmin);
    });
}

function showLogin(message = "") {
    state.appStarted = false;
    state.currentUser = null;
    byId("app-shell").classList.add("hidden");
    byId("login-screen").classList.remove("hidden");
    const result = byId("login-result");
    if (message) {
        result.className = "result-box error";
        result.textContent = message;
        result.classList.remove("hidden");
    } else {
        result.classList.add("hidden");
    }
    byId("login-password").value = "";
    window.setTimeout(() => byId("login-username").focus(), 50);
}

async function showApplication(user, { authRequired = true } = {}) {
    state.authRequired = authRequired;
    state.currentUser = user;
    state.appStarted = true;
    byId("login-screen").classList.add("hidden");
    byId("app-shell").classList.remove("hidden");
    setText("current-username", user.username);
    setText("current-role", user.role === "admin" ? "Administrator" : "Operator");
    const userMenu = byId("user-menu");
    userMenu.querySelector(".user-avatar").textContent = user.username.slice(0, 1).toUpperCase();
    byId("logout-button").classList.toggle("hidden", !authRequired);
    applyUserPermissions();
    selectOperation("IN", { open: false });
    showView("dashboard");
    await loadAll();
}

async function initializeAuth() {
    try {
        const status = await api("/api/auth/status");
        state.authRequired = Boolean(status.auth_required);
        if (!state.authRequired) {
            await showApplication(
                { username: "Local demo", role: "admin" },
                { authRequired: false },
            );
            return;
        }
        try {
            const user = await api("/api/me");
            await showApplication(user, { authRequired: true });
        } catch (error) {
            if (error.payload?.error !== "UNAUTHENTICATED") throw error;
            showLogin();
        }
    } catch (error) {
        showLogin("The server could not be reached. Check the server window and refresh.");
    }
}

async function submitLogin(event) {
    event.preventDefault();
    const button = byId("login-button");
    const result = byId("login-result");
    button.disabled = true;
    button.textContent = "Signing in…";
    try {
        const user = await api("/api/login", {
            method: "POST",
            body: {
                username: byId("login-username").value,
                password: byId("login-password").value,
            },
        });
        result.classList.add("hidden");
        await showApplication(user, { authRequired: true });
    } catch (error) {
        result.className = "result-box error";
        result.textContent = error.message;
        result.classList.remove("hidden");
        byId("login-password").value = "";
        byId("login-password").focus();
    } finally {
        button.disabled = false;
        button.textContent = "Sign in";
    }
}

async function logout() {
    try {
        await api("/api/logout", { method: "POST" });
    } catch {
        // Clearing the local UI is still safe if the server session already expired.
    }
    showLogin();
}

async function loadUsers() {
    if (state.currentUser?.role !== "admin") return;
    const tbody = byId("users-table-body");
    try {
        const result = await api("/api/users");
        state.users = result.users || [];
        if (!state.users.length) {
            emptyTable(tbody, 3, "No users found.");
            return;
        }
        tbody.replaceChildren(
            ...state.users.map((user) =>
                tableRow([
                    user.username,
                    badge(user.role === "admin" ? "Administrator" : "Operator", "neutral"),
                    badge(user.active === false ? "Disabled" : "Active", user.active === false ? "warning" : "success"),
                ]),
            ),
        );
    } catch (error) {
        emptyTable(tbody, 3, error.message);
    }
}

async function createUser(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = byId("create-user-button");
    const resultBox = byId("user-result");
    button.disabled = true;
    button.textContent = "Creating…";
    try {
        const result = await api("/api/users", {
            method: "POST",
            body: {
                username: byId("new-username").value,
                password: byId("new-user-password").value,
                role: byId("new-user-role").value,
            },
        });
        resultBox.className = "result-box success";
        resultBox.textContent = `${result.username} was created as ${result.role}.`;
        resultBox.classList.remove("hidden");
        form.reset();
        await loadUsers();
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "Create user";
    }
}

function operationEntityQuantity(entity) {
    if (entity?.quantity !== undefined) return Number(entity.quantity);
    return Number(entity?.units_per_box || 0);
}

function validateScannedBox(entity) {
    const status = entity?.status;
    if (state.activeOperation === "IN" && status !== "GENERATED") {
        return status === "SHIPPED"
            ? "This box is outside the warehouse. Use Retrieve Box and record the reason."
            : "This box is already inside the warehouse.";
    }
    if (state.activeOperation === "OUT" && !["AVAILABLE", "PICKED"].includes(status)) {
        return status === "SHIPPED"
            ? "This box is already outside the warehouse."
            : "This box is not ready for Box Out.";
    }
    if (state.activeOperation === "RETURN" && status !== "SHIPPED") {
        return "This box is already inside the warehouse.";
    }
    return "";
}

function resetOperation({ keepResult = false } = {}) {
    state.scanned = null;
    byId("scan-input").value = "";
    byId("retrieve-reason").value = "";
    byId("operation-placeholder").classList.remove("hidden");
    byId("operation-details").classList.add("hidden");
    if (!keepResult) byId("operation-result").classList.add("hidden");
    const button = byId("confirm-operation");
    const needsConfirmation = state.activeOperation === "RETURN";
    button.classList.toggle("hidden", !needsConfirmation);
    button.disabled = false;
    button.textContent = operations[state.activeOperation].confirm;
}

function selectOperation(operationType, { open = true } = {}) {
    if (!operations[operationType]) return;
    state.activeOperation = operationType;
    const operation = operations[operationType];
    const icon = byId("active-operation-icon");
    icon.textContent = operation.icon;
    icon.className = `operation-icon large ${operation.className}`;
    setText("active-operation-title", operation.title);
    setText("active-operation-help", operation.help);
    document.querySelectorAll(".operation-choice").forEach((button) => {
        button.classList.toggle("active", button.dataset.operation === operationType);
    });
    byId("retrieve-reason-field").classList.toggle("hidden", operationType !== "RETURN");
    resetOperation();
    if (open) showView("operations");
    window.setTimeout(() => byId("scan-input").focus(), 50);
}

function showOperationError(message) {
    const result = byId("operation-result");
    result.className = "result-box error";
    result.textContent = message;
    result.classList.remove("hidden");
    toast(message, "error");
}

function applyScannedBox(result) {
    if (!["CONTAINER", "STOCK_UNIT"].includes(result.entity_type)) {
        showOperationError("Scan a box QR code, not a product or location code.");
        return false;
    }
    const validationMessage = validateScannedBox(result.entity);
    if (validationMessage) {
        showOperationError(validationMessage);
        return false;
    }
    state.scanned = result;
    const entity = result.entity || {};
    const product = state.products.find((item) => item.sku === entity.sku);
    const quantity = entity.status === "SHIPPED" && product
        ? Number(product.units_per_box || 0)
        : operationEntityQuantity(entity);
    setText("scan-box-id", result.entity_id);
    setText("scan-product", product ? `${entity.sku} — ${product.name}` : entity.sku);
    setText("scan-quantity", `${number(quantity)} units`);
    setText("scan-status", statusLabels[entity.status] || entity.status || "Unknown");
    setText("scan-location", entity.location_id || "Not assigned yet");
    byId("operation-placeholder").classList.add("hidden");
    byId("operation-details").classList.remove("hidden");
    byId("operation-result").classList.add("hidden");
    const button = byId("confirm-operation");
    const needsConfirmation = state.activeOperation === "RETURN";
    button.classList.toggle("hidden", !needsConfirmation);
    button.disabled = false;
    button.textContent = operations[state.activeOperation].confirm;
    return true;
}

async function resolveScanValue(value) {
    const normalized = String(value || "").trim();
    if (!normalized) {
        showOperationError("Scan a QR code or enter the box ID first.");
        return false;
    }
    try {
        const result = await api("/api/scan/resolve", {
            method: "POST",
            body: { qr_code: normalized },
        });
        const accepted = applyScannedBox(result);
        if (accepted && state.activeOperation !== "RETURN") {
            await confirmOperation();
        }
        return accepted;
    } catch (error) {
        showOperationError(error.message);
        return false;
    }
}

async function submitScan(event) {
    event.preventDefault();
    const resolved = await resolveScanValue(byId("scan-input").value);
    if (resolved) byId("scan-input").value = "";
}

function newOperationId() {
    const random = Math.random().toString(16).slice(2, 10).toUpperCase();
    return `UI-${Date.now()}-${random}`;
}

async function confirmOperation() {
    if (!state.scanned) {
        showOperationError("Scan a box before confirming the operation.");
        return;
    }
    const button = byId("confirm-operation");
    const body = {
        operation_type: state.activeOperation,
        unit_id: state.scanned.entity_id,
        operation_id: newOperationId(),
    };
    if (state.activeOperation === "RETURN") {
        const reason = byId("retrieve-reason").value.trim();
        if (!reason) {
            showOperationError("Enter the reason for this retrieval.");
            return;
        }
        body.reason = reason;
    }
    button.disabled = true;
    button.textContent = "Processing…";
    try {
        const result = await api("/api/simple-operations", {
            method: "POST",
            body,
        });
        const resultBox = byId("operation-result");
        const placementWarning = result.placement && result.placement.stored === false;
        resultBox.className = `result-box ${placementWarning ? "warning" : "success"}`;
        const placementDetail = result.placement?.stored
            ? ` Placement method: ${strategyLabels[result.placement.strategy] || result.placement.strategy}.`
            : "";
        resultBox.textContent = `${result.message}${placementDetail} You can scan the next box now.`;
        resultBox.classList.remove("hidden");
        button.textContent = "Completed";
        toast(result.message, placementWarning ? "error" : "success");
        await loadAll();
        state.scanned = null;
        byId("scan-input").focus();
    } catch (error) {
        showOperationError(error.message);
        button.disabled = false;
        button.textContent = operations[state.activeOperation].confirm;
    }
}

async function saveProduct(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const resultBox = byId("product-result");
    try {
        const response = await api("/api/products", {
            method: "POST",
            body: {
                sku: byId("product-sku").value,
                name: byId("product-name").value,
                tracking_type: "CONTAINER",
                units_per_box: Number(byId("product-units-per-box").value),
                safety_stock: Number(byId("product-safety-stock").value),
                lead_time_days: Number(byId("product-lead-time").value),
                fixed_location_id: byId("product-fixed-location").value,
            },
        });
        resultBox.className = "result-box success";
        resultBox.textContent = `${response.product.name} was saved. You can generate its box labels now.`;
        resultBox.classList.remove("hidden");
        const savedSku = response.product.sku;
        form.reset();
        byId("product-units-per-box").value = "1";
        byId("product-safety-stock").value = "2";
        byId("product-lead-time").value = "7";
        await loadAll();
        byId("qr-batch-product").value = savedSku;
        updateQrSummary();
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    }
}

function updateQrSummary() {
    const product = state.products.find((item) => item.sku === byId("qr-batch-product").value);
    const count = Number(byId("qr-batch-count").value || 0);
    if (!product || !Number.isInteger(count) || count < 1) {
        setText("qr-batch-summary", "Select a product and enter the number of boxes.");
        return;
    }
    const unitsPerBox = Number(product.units_per_box || 1);
    setText(
        "qr-batch-summary",
        `${number(count)} unique box labels × ${number(unitsPerBox)} units = ${number(count * unitsPerBox)} total units.`,
    );
}

async function generateQrBatch(event) {
    event.preventDefault();
    const sku = byId("qr-batch-product").value;
    const count = Number(byId("qr-batch-count").value);
    const button = byId("generate-qr-batch");
    const resultBox = byId("qr-batch-result");
    if (!sku || !Number.isInteger(count) || count < 1 || count > 5000) {
        resultBox.className = "result-box error";
        resultBox.textContent = "Select a product and enter a whole number from 1 to 5000.";
        resultBox.classList.remove("hidden");
        return;
    }
    button.disabled = true;
    button.textContent = "Generating labels…";
    try {
        const response = await fetch("/api/qr/batches", {
            method: "POST",
            headers: {
                Accept: "application/zip",
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ sku, count }),
        });
        if (!response.ok) {
            let payload = {};
            try {
                payload = await response.json();
            } catch {
                // A non-JSON server error is converted to one friendly message below.
            }
            throw new Error(friendlyError(payload, response.status));
        }
        const archive = await response.blob();
        const url = URL.createObjectURL(archive);
        const link = document.createElement("a");
        link.href = url;
        link.download = `QR-BATCH-${sku}-${count}.zip`;
        document.body.append(link);
        link.click();
        link.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        resultBox.className = "result-box success";
        resultBox.textContent = `${number(count)} unique QR labels were generated and downloaded.`;
        resultBox.classList.remove("hidden");
        toast("QR label batch downloaded.", "success");
        await loadAll();
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "Generate and download";
    }
}

async function saveLocation(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = byId("save-location");
    const resultBox = byId("location-result");
    button.disabled = true;
    button.textContent = "Saving…";
    try {
        const result = await api("/api/locations", {
            method: "POST",
            body: {
                location_id: byId("location-id").value,
                name: byId("location-name").value,
                location_type: "STORAGE",
                zone: byId("location-zone").value,
                aisle: byId("location-aisle").value,
                rack: byId("location-rack").value,
                level: byId("location-level").value,
                bin: byId("location-bin").value,
                capacity_units: Number(byId("location-capacity").value),
                travel_rank: Number(byId("location-travel-rank").value),
                abc_classes: byId("location-abc-classes").value,
                active: true,
            },
        });
        resultBox.className = "result-box success";
        resultBox.textContent = `${result.location.name} was saved and is available for automatic placement.`;
        resultBox.classList.remove("hidden");
        form.reset();
        byId("location-capacity").value = "100";
        byId("location-travel-rank").value = "1";
        byId("location-abc-classes").value = "A,B,C";
        updateLocationFieldVisibility();
        await loadAll();
        toast("Storage location saved.", "success");
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "Save location";
    }
}

async function loadSettingsPage() {
    const resultBox = byId("settings-result");
    try {
        const settings = await api("/api/settings");
        renderSettings(settings);
        resultBox.classList.add("hidden");
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    }
}

async function saveSettings(event) {
    event.preventDefault();
    const layout = document.querySelector('input[name="layout_type"]:checked');
    const allocation = document.querySelector('input[name="allocation_strategy"]:checked');
    const button = byId("save-settings");
    const resultBox = byId("settings-result");
    if (!layout || !allocation) {
        resultBox.className = "result-box error";
        resultBox.textContent = "Choose one location structure and one placement method.";
        resultBox.classList.remove("hidden");
        return;
    }
    button.disabled = true;
    button.textContent = "Saving…";
    try {
        const result = await api("/api/settings", {
            method: "POST",
            body: {
                warehouse_name: byId("setting-name").value,
                layout_type: layout.value,
                allocation_strategy: allocation.value,
            },
        });
        renderSettings(result.settings);
        resultBox.className = "result-box success";
        resultBox.textContent = "Warehouse settings saved. New Box In operations will use this setup automatically.";
        resultBox.classList.remove("hidden");
        toast("Warehouse settings saved.", "success");
        await loadAll();
    } catch (error) {
        resultBox.className = "result-box error";
        const locations = error.payload?.details?.locations || [];
        const details = locations.length
            ? ` Update these locations first: ${locations.map((item) => item.location_id).join(", ")}.`
            : "";
        resultBox.textContent = `${error.message}${details}`;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "Save warehouse setup";
    }
}

async function stopScanner() {
    if (!state.scanner) return;
    try {
        await state.scanner.clear();
    } catch {
        // The camera may already be closed by the browser.
    }
    state.scanner = null;
    byId("reader").replaceChildren();
}

async function onScanSuccess(decodedText) {
    if (state.scannerBusy) return;
    state.scannerBusy = true;
    await stopScanner();
    await resolveScanValue(decodedText);
    window.setTimeout(() => {
        state.scannerBusy = false;
    }, 1000);
}

async function startScanner() {
    await stopScanner();
    if (typeof Html5QrcodeScanner === "undefined") {
        showOperationError("The camera scanner is not available. Use a USB scanner or enter the box ID.");
        return;
    }
    if (!window.isSecureContext && !["localhost", "127.0.0.1"].includes(location.hostname)) {
        showOperationError("Camera scanning needs HTTPS when the dashboard is opened from another device.");
        return;
    }
    state.scanner = new Html5QrcodeScanner(
        "reader",
        {
            fps: 10,
            qrbox: { width: 240, height: 240 },
            rememberLastUsedCamera: true,
            supportedScanTypes: [
                Html5QrcodeScanType.SCAN_TYPE_CAMERA,
                Html5QrcodeScanType.SCAN_TYPE_FILE,
            ],
        },
        false,
    );
    state.scanner.render(onScanSuccess, () => {});
}

function registerEvents() {
    document.querySelectorAll("[data-view]").forEach((button) => {
        button.addEventListener("click", () => {
            showView(button.dataset.view);
            if (button.dataset.view === "settings") void loadSettingsPage();
            if (button.dataset.view === "users") void loadUsers();
        });
    });
    document.querySelectorAll("[data-operation]").forEach((button) => {
        button.addEventListener("click", () => selectOperation(button.dataset.operation));
    });
    byId("scan-form").addEventListener("submit", submitScan);
    byId("confirm-operation").addEventListener("click", confirmOperation);
    byId("start-scanner").addEventListener("click", startScanner);
    byId("stop-scanner").addEventListener("click", stopScanner);
    byId("product-form").addEventListener("submit", saveProduct);
    byId("qr-batch-form").addEventListener("submit", generateQrBatch);
    byId("qr-batch-product").addEventListener("change", updateQrSummary);
    byId("qr-batch-count").addEventListener("input", updateQrSummary);
    byId("inventory-search").addEventListener("input", renderInventory);
    byId("settings-form").addEventListener("submit", saveSettings);
    byId("location-form").addEventListener("submit", saveLocation);
    document.querySelectorAll('input[name="layout_type"]').forEach((input) => {
        input.addEventListener("change", updateLocationFieldVisibility);
    });
    byId("reload-settings").addEventListener("click", loadSettingsPage);
    byId("refresh-all").addEventListener("click", loadAll);
    byId("login-form").addEventListener("submit", submitLogin);
    byId("logout-button").addEventListener("click", logout);
    byId("user-form").addEventListener("submit", createUser);
}

document.addEventListener("DOMContentLoaded", async () => {
    registerEvents();
    await initializeAuth();
    window.setInterval(loadAll, 10000);
});
