"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

const projectRoot = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(projectRoot, "dashboard", "index.html"), "utf8");
const script = fs.readFileSync(path.join(projectRoot, "dashboard", "app.js"), "utf8");
const i18nScript = fs.readFileSync(path.join(projectRoot, "dashboard", "i18n.js"), "utf8");

const settings = {
    warehouse_id: "WH-01",
    warehouse_name: "Test Warehouse",
    layout_type: "CUSTOM",
    location_structure: [
        { label: "ممر", count: 2 },
        { label: "رف", count: 1 },
    ],
    default_location_capacity: 100,
    allocation_strategy: "ABC_SLOTTING",
    default_tracking_type: "CONTAINER",
    picking_strategy: "FIFO",
    capacity_rules: {
        enforce_units: true,
        enforce_weight: false,
        enforce_volume: false,
    },
    status: "ACTIVE",
    config_version: 2,
};

const product = {
    sku: "ITEM-1",
    name: "Test item",
    tracking_type: "CONTAINER",
    units_per_box: 12,
    purchase_price_per_box: 100,
    selling_price_per_box: 150,
    generated_label_count: 1,
    on_hand: 8,
    available: 8,
    safety_stock: 2,
    lead_time_days: 7,
    abc_class: "A",
    fixed_location_id: "LOC-A-1",
};

const location = {
    location_id: "LOC-A-1",
    name: "Aisle A / Rack 1",
    location_type: "STORAGE",
    zone: "A",
    aisle: "A",
    rack: "1",
    level: "1",
    bin: "1",
    capacity_units: 100,
    current_units: 8,
    travel_rank: 1,
    abc_classes: ["A", "B", "C"],
    active: true,
};

const locationB = {
    location_id: "LOC-B-1",
    name: "Aisle B / Rack 1",
    location_type: "STORAGE",
    zone: "B",
    aisle: "B",
    rack: "1",
    level: "1",
    bin: "1",
    capacity_units: 100,
    current_units: 0,
    travel_rank: 2,
    abc_classes: ["A", "B", "C"],
    active: true,
};

const responses = {
    "/api/auth/status": {
        status: "ok",
        auth_required: true,
    },
    "/api/health": {
        status: "ok",
        backend: "firebase",
        api_key_configured: true,
    },
    "/api/dashboard": {
        settings,
        stats: {
            product_count: 1,
            stock_unit_count: 1,
            on_hand: 8,
            available: 8,
            receiving: 0,
            picked: 0,
            quarantine: 0,
        },
        low_stock_alerts: [],
        analytics: {
            financials: {
                stock_purchase_value: 100,
                stock_selling_value: 150,
                potential_stock_profit: 50,
                potential_margin_percent: 33.33,
                recorded_gross_profit: 50,
                recorded_margin_percent: 33.33,
            },
            space: { used: 8, capacity: 100, utilization_pct: 8 },
            reorder_product_count: 0,
            turnover_30d_estimate: 0.5,
            average_travel_rank: 1,
            allocation_strategy: "ABC_SLOTTING",
            layout_type: "AISLE_RACK_LEVEL_BIN",
            fixed_assignments_missing: 0,
            intelligence: {
                score: 91,
                grade: "Excellent",
                subscores: {
                    space: 85,
                    placement: 100,
                    inventory: 100,
                    setup: 100,
                },
                placement_compliance_pct: 100,
                stored_box_count: 1,
                compliant_box_count: 1,
                relocation_candidate_count: 0,
                critical_location_count: 0,
                crowded_location_count: 0,
                receiving_units: 0,
                strategy_title: "التسكين حسب حركة المنتج يعمل حاليا",
                strategy_description: "حركة الخروج تحدد فئات A و B و C ثم توضع المنتجات الاسرع في اماكن اقرب وهناك ٠ صندوق يحتاج اعادة ترتيب",
                settings_impact_message: "طريقة التوزيع المختارة ستطبق على الصناديق الجديدة.",
                recommendations: [
                    {
                        priority: "LOW",
                        category: "المتابعة",
                        title: "حافظ على اعداد المخزن الحالي",
                        detail: "لم تظهر مشكلة حرجة في التسكين او السعة او اعادة الطلب.",
                        action: "راجع هذه الشاشة بعد كل توريد كبير او تغيير في الاعدادات.",
                        impact: "يحافظ على استقرار الاداء مع زيادة الحركة.",
                    },
                ],
                relocation_plan: [],
            },
            locations: [
                {
                    location_id: "LOC-A-1",
                    name: "Aisle A / Rack 1",
                    used: 8,
                    capacity: 100,
                    utilization_pct: 8,
                    travel_rank: 1,
                    abc_classes: ["A", "B", "C"],
                },
            ],
            products: [
                {
                    sku: "ITEM-1",
                    name: "Test item",
                    abc_class: "A",
                    available: 8,
                    shipped_30d: 8,
                    reorder_point: 2,
                    reorder_now: false,
                },
            ],
        },
        recent_movements: [],
    },
    "/api/products": { products: [product] },
    "/api/locations": { locations: [location, locationB] },
    "/api/stock-units": {
        stock_units: [
            {
                unit_id: "BOX-1",
                sku: "ITEM-1",
                tracking_type: "CONTAINER",
                quantity: 8,
                units_per_box: 12,
                purchase_price_per_box: 100,
                selling_price_per_box: 150,
                status: "AVAILABLE",
                location_id: "LOC-A-1",
            },
        ],
    },
    "/api/inventory-history": {
        inventory_history: [],
    },
    "/api/settings": settings,
    "/api/scan/resolve": {
        status: "success",
        entity_type: "CONTAINER",
        entity_id: "ITEM-1-SN000001",
        entity: {
            container_id: "ITEM-1-SN000001",
            sku: "ITEM-1",
            units_per_box: 12,
            status: "GENERATED",
        },
    },
    "/api/simple-operations": {
        status: "success",
        operation_type: "IN",
        message: "Box received and stored automatically.",
        unit: {
            unit_id: "ITEM-1-SN000001",
            sku: "ITEM-1",
            quantity: 12,
            status: "AVAILABLE",
            location_id: "LOC-A-1",
        },
        movements: [],
    },
    "/api/users": {
        users: [
            { username: "admin", role: "admin", active: true },
            { username: "operator1", role: "operator", active: true },
        ],
    },
};

responses["/api/dashboard"].records = {
    products: responses["/api/products"].products,
    locations: responses["/api/locations"].locations,
    stock_units: responses["/api/stock-units"].stock_units,
    inventory_history: responses["/api/inventory-history"].inventory_history,
};
responses["/api/dashboard"].recent_inventory_history = (
    responses["/api/inventory-history"].inventory_history
);

function jsonResponse(payload, status = 200) {
    return {
        ok: status >= 200 && status < 300,
        status,
        headers: new Headers({ "Content-Type": "application/json" }),
        json: async () => JSON.parse(JSON.stringify(payload)),
    };
}

async function waitForUi(milliseconds = 30) {
    await new Promise((resolve) => setTimeout(resolve, milliseconds));
}

async function run() {
    const dom = new JSDOM(html, {
        url: "http://127.0.0.1:5000/",
        runScripts: "outside-only",
        pretendToBeVisual: true,
    });
    const { window } = dom;
    const errors = [];
    const fetchCalls = [];
    let loggedInUser = null;
    window.Headers = global.Headers;
    window.scrollTo = () => {};
    window.setInterval = () => 0;
    window.console.error = (...items) => errors.push(items.join(" "));
    window.fetch = async (requestPath, options = {}) => {
        const parsed = new URL(String(requestPath), window.location.href);
        const method = String(options.method || "GET").toUpperCase();
        fetchCalls.push({ pathname: parsed.pathname, method, body: options.body });

        if (parsed.pathname === "/api/me") {
            return loggedInUser
                ? jsonResponse({ status: "success", ...loggedInUser })
                : jsonResponse({ status: "error", error: "UNAUTHENTICATED" }, 401);
        }
        if (parsed.pathname === "/api/login" && method === "POST") {
            const body = JSON.parse(options.body);
            loggedInUser = body.username === "operator1"
                ? { username: "operator1", role: "operator" }
                : { username: "admin", role: "admin" };
            return jsonResponse({ status: "success", ...loggedInUser });
        }
        if (parsed.pathname === "/api/logout" && method === "POST") {
            loggedInUser = null;
            return jsonResponse({ status: "success" });
        }
        if (parsed.pathname === "/api/users" && method === "POST") {
            const body = JSON.parse(options.body);
            responses["/api/users"].users.push({
                username: body.username,
                role: body.role,
                active: true,
            });
            return jsonResponse({
                status: "success",
                username: body.username,
                role: body.role,
            }, 201);
        }
        if (parsed.pathname === "/api/settings" && method === "POST") {
            const body = JSON.parse(options.body);
            Object.assign(settings, body, {
                config_version: settings.config_version + 1,
                status: "ACTIVE",
            });
            return jsonResponse({
                status: "success",
                settings,
                reallocation_tasks_created: 0,
                location_generation: {
                    total: body.location_structure
                        .reduce((total, level) => total * level.count, 1),
                    kept_with_stock: 0,
                },
            });
        }
        if (parsed.pathname === "/api/locations" && method === "POST") {
            const body = JSON.parse(options.body);
            const existingIndex = responses["/api/locations"].locations.findIndex(
                (item) => item.location_id === body.location_id,
            );
            const savedLocation = {
                ...(existingIndex >= 0 ? responses["/api/locations"].locations[existingIndex] : {}),
                ...body,
                current_units: existingIndex >= 0
                    ? responses["/api/locations"].locations[existingIndex].current_units
                    : 0,
            };
            if (existingIndex >= 0) responses["/api/locations"].locations[existingIndex] = savedLocation;
            else responses["/api/locations"].locations.push(savedLocation);
            return jsonResponse({
                status: "success",
                location: savedLocation,
            }, 201);
        }
        if (parsed.pathname === "/api/box-relocations" && method === "POST") {
            const body = JSON.parse(options.body);
            const unit = responses["/api/stock-units"].stock_units.find(
                (item) => item.unit_id === body.unit_id,
            );
            const fromLocationId = unit.location_id;
            unit.location_id = body.to_location_id;
            return jsonResponse({
                status: "success",
                message: `تم نقل الصندوق من ${fromLocationId} الى ${body.to_location_id}.`,
                unit,
                movement: {
                    movement_type: "MOVE",
                    unit_id: body.unit_id,
                    from_location_id: fromLocationId,
                    to_location_id: body.to_location_id,
                },
            });
        }
        const payload = responses[parsed.pathname];
        if (!payload) {
            return jsonResponse({ message: `Missing mock for ${parsed.pathname}` }, 404);
        }
        return jsonResponse(payload);
    };

    window.eval(i18nScript);
    window.eval(script);
    window.document.dispatchEvent(new window.Event("DOMContentLoaded"));
    await waitForUi();

    assert.equal(errors.length, 0, errors.join("\n"));
    assert.equal(window.document.documentElement.lang, "ar");
    assert.equal(window.document.documentElement.dir, "rtl");
    assert.ok(!window.document.querySelector("#login-screen").classList.contains("hidden"));
    assert.ok(window.document.querySelector("#app-shell").classList.contains("hidden"));

    window.document.querySelector("#login-username").value = "admin";
    window.document.querySelector("#login-password").value = "AdminPass123";
    window.document.querySelector("#login-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(60);

    assert.ok(window.document.querySelector("#login-screen").classList.contains("hidden"));
    assert.ok(!window.document.querySelector("#app-shell").classList.contains("hidden"));
    assert.equal(window.document.querySelector("#current-username").textContent, "admin");
    assert.ok(
        fetchCalls.some(
            (call) => call.pathname === "/api/dashboard" && call.method === "GET",
        ),
    );
    assert.equal(
        fetchCalls.some((call) => [
            "/api/health",
            "/api/products",
            "/api/locations",
            "/api/stock-units",
            "/api/inventory-history",
        ].includes(call.pathname) && call.method === "GET"),
        false,
    );
    assert.equal(window.document.querySelectorAll(".nav-item").length, 5);
    assert.equal(window.document.querySelectorAll(".nav-item.hidden").length, 0);
    assert.equal(window.document.querySelectorAll(".operation-card").length, 3);
    assert.equal(window.document.querySelector(".welcome-card"), null);
    assert.equal(window.document.querySelectorAll("#refresh-all").length, 1);
    assert.equal(window.document.querySelectorAll(".support-footer a").length, 2);
    assert.equal(window.document.querySelectorAll(".login-support a").length, 2);
    assert.equal(window.document.querySelector(".equipment-integration"), null);
    assert.equal(window.document.querySelector("#connection-status"), null);
    assert.equal(window.document.body.textContent.includes("Equipment & robot integration"), false);
    assert.equal(/Firebase|inventory_history|Firestore|collection/i.test(window.document.body.textContent), false);
    assert.equal(window.document.querySelector("#stat-on-hand").textContent, "٨");
    assert.equal(window.document.querySelector("#stat-boxes").textContent, "١");
    assert.match(window.document.querySelector("#warehouse-summary").textContent, /Test Warehouse/);
    assert.equal(window.document.querySelectorAll("#products-table-body tr").length, 1);
    assert.equal(window.document.querySelectorAll("#locations-table-body tr").length, 2);
    assert.equal(window.document.querySelector("#analytics-space").textContent, "٨%");
    assert.equal(
        window.document.querySelector("#analytics-space-detail").textContent,
        "٨ صندوق من اجمالي سعة الاماكن المسجلة ١٠٠ صندوق",
    );
    assert.equal(window.document.querySelector("#analytics-placement-detail").textContent.includes("١ من ١"), true);
    assert.equal(window.document.querySelector("#analytics-inventory").textContent, "٠ / ١");
    assert.match(
        window.document.querySelector("#analytics-inventory").closest(".analytics-card").textContent,
        /منتجات قربت تخلص/,
    );
    assert.equal(window.document.querySelector("#calculation-total-units").textContent, "٨ قطعة = ٨ قطعة متاحة");
    assert.equal(window.document.querySelector("#calculation-capacity").textContent, "٨ صندوق ÷ ١٠٠ صندوق = ٨%");
    assert.equal(window.document.querySelector("#intelligence-score"), null);
    assert.equal(window.document.querySelector(".analytics-details"), null);
    assert.equal(window.document.querySelectorAll("#traffic-guidance-list .traffic-guidance-card").length, 1);
    assert.match(window.document.querySelector("#traffic-guidance-list").textContent, /Test item.*٨ قطعة/);
    assert.equal(window.document.querySelector("#location-review-stored").textContent, "١");
    assert.equal(window.document.querySelector("#location-review-waiting").textContent, "٠");

    window.document.querySelector("#stock-units-table-body button").click();
    assert.equal(window.document.querySelector("#relocation-box-input").value, "BOX-1");
    assert.equal(
        window.document.querySelector("#relocation-current-location").value,
        "Aisle A / Rack 1",
    );
    assert.equal(
        window.document.querySelector("#relocation-target-location").textContent.includes("LOC-A-1"),
        false,
    );
    window.document.querySelector("#relocation-target-location").value = "LOC-B-1";
    window.document.querySelector("#relocation-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(60);
    const relocation = fetchCalls.findLast(
        (call) => call.pathname === "/api/box-relocations" && call.method === "POST",
    );
    assert.equal(JSON.parse(relocation.body).unit_id, "BOX-1");
    assert.equal(JSON.parse(relocation.body).to_location_id, "LOC-B-1");
    assert.equal(responses["/api/stock-units"].stock_units[0].location_id, "LOC-B-1");

    window.document.querySelector("#setting-name").value = "Updated Test Warehouse";
    window.document.querySelector(
        'input[name="allocation_strategy"][value="NEAREST_AVAILABLE"]',
    ).checked = true;
    const levelRows = window.document.querySelectorAll(".location-level-row");
    levelRows[0].querySelector(".location-level-label").value = "مبنى";
    levelRows[0].querySelector(".location-level-count").value = "2";
    levelRows[1].querySelector(".location-level-label").value = "غرفة";
    levelRows[1].querySelector(".location-level-count").value = "3";
    window.document.querySelector("#settings-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(60);
    const settingsSave = fetchCalls.findLast(
        (call) => call.pathname === "/api/settings" && call.method === "POST",
    );
    assert.equal(JSON.parse(settingsSave.body).warehouse_name, "Updated Test Warehouse");
    assert.equal(JSON.parse(settingsSave.body).allocation_strategy, "NEAREST_AVAILABLE");
    assert.equal(JSON.parse(settingsSave.body).layout_type, "CUSTOM");
    assert.deepEqual(
        JSON.parse(settingsSave.body).location_structure,
        [
            { label: "مبنى", count: 2 },
            { label: "غرفة", count: 3 },
        ],
    );
    assert.equal(JSON.parse(settingsSave.body).default_location_capacity, 100);
    assert.equal(window.document.querySelector("#setting-name").value, "Updated Test Warehouse");
    assert.equal(
        window.document.querySelector(
            'input[name="allocation_strategy"][value="NEAREST_AVAILABLE"]',
        ).checked,
        true,
    );
    assert.match(
        window.document.querySelector("#settings-result").textContent,
        /6|٦/,
    );
    assert.match(
        window.document.querySelector("#locations-table-body").textContent,
        /Aisle A \/ Rack 1.*Aisle B \/ Rack 1/,
    );
    assert.match(
        window.document.querySelector("#relocation-target-location").textContent,
        /Aisle A \/ Rack 1.*Aisle B \/ Rack 1/,
    );
    window.document.querySelector("#reload-settings").click();
    await waitForUi();
    assert.equal(window.document.querySelector("#setting-name").value, "Updated Test Warehouse");

    window.document.querySelector("#locations-table-body button").click();
    assert.equal(window.document.querySelector("#location-name").value, "Aisle A / Rack 1");
    assert.equal(window.document.querySelector("#location-capacity").value, "100");
    assert.equal(window.document.querySelector("#save-location").textContent, "حفظ التعديلات");
    window.document.querySelector("#location-capacity").value = "120";
    window.document.querySelector("#location-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(60);
    assert.equal(window.document.querySelector("#location-id").value, "");
    const locationSave = fetchCalls.findLast(
        (call) => call.pathname === "/api/locations" && call.method === "POST",
    );
    assert.equal(JSON.parse(locationSave.body).location_id, "LOC-A-1");
    assert.equal(JSON.parse(locationSave.body).capacity_units, 120);
    assert.match(window.document.querySelector("#locations-table-body").textContent, /٨ من ١٢٠ صندوق/);
    assert.equal(window.document.querySelectorAll("#recommendations-list .recommendation-card").length, 1);
    assert.equal(window.document.querySelectorAll(".report-actions a").length, 2);
    assert.equal(window.document.querySelectorAll("#stock-units-table-body tr").length, 1);
    assert.match(
        window.document.querySelector("#stock-units-table-body").textContent,
        /١٠٠ ج\.م.*١٥٠ ج\.م.*٥٠ ج\.م/,
    );
    assert.equal(window.document.querySelector("#qr-batch-product").value, "ITEM-1");
    assert.equal(window.document.querySelector("#qr-batch-count").value, "100");
    assert.equal(window.document.querySelector("[data-access-key]"), null);
    assert.equal(/[\u0600-\u06ff]/.test(window.document.body.textContent), true);
    assert.equal(window.document.querySelector("#analytics-abc-summary"), null);
    assert.equal(window.document.querySelector("#analytics-location-map"), null);
    assert.match(window.document.querySelector("#products-table-body").textContent, /حركة عالية/);
    assert.ok(
        window.document.querySelector("#analytics-placement")
            .closest(".analytics-card")
            .classList.contains("status-good"),
    );
    assert.equal(window.document.querySelectorAll(".language-selector").length, 2);
    assert.equal(window.document.querySelectorAll(".location-level-row").length, 2);
    assert.equal(
        [...window.document.querySelectorAll(".location-structure-field")]
            .every((field) => field.classList.contains("hidden")),
        true,
    );

    responses["/api/dashboard"].analytics.intelligence.placement_compliance_pct = 0;
    responses["/api/dashboard"].analytics.intelligence.compliant_box_count = 0;
    window.document.querySelector("#refresh-all").click();
    await waitForUi(60);
    assert.ok(
        window.document.querySelector("#analytics-placement")
            .closest(".analytics-card")
            .classList.contains("status-danger"),
    );
    responses["/api/dashboard"].analytics.intelligence.placement_compliance_pct = 100;
    responses["/api/dashboard"].analytics.intelligence.compliant_box_count = 1;
    window.document.querySelector("#refresh-all").click();
    await waitForUi(60);

    const languageSelector = window.document.querySelector(".language-selector");
    languageSelector.value = "en";
    languageSelector.dispatchEvent(new window.Event("change", { bubbles: true }));
    await waitForUi();
    assert.equal(window.document.documentElement.lang, "en");
    assert.equal(window.document.documentElement.dir, "ltr");
    assert.match(window.document.querySelector(".main-nav").textContent, /Home/);
    assert.match(
        window.document.querySelector("#view-settings").textContent,
        /Build your warehouse layout/,
    );
    assert.equal(window.document.querySelector("#stat-on-hand").textContent, "8");
    assert.match(window.document.querySelector("#stat-on-hand-detail").textContent, /1 boxes in warehouse · 8 total units/);
    assert.match(
        window.document.querySelector("#analytics-inventory").closest(".analytics-card").textContent,
        /Products close to running out/,
    );
    assert.equal(/[\u0600-\u06ff]/.test(window.document.querySelector("#traffic-guidance-list").textContent), false);
    assert.equal(
        /[\u0600-\u06ff]/.test(window.document.querySelector("#recommendations-list").textContent),
        false,
        window.document.querySelector("#recommendations-list").textContent,
    );
    assert.equal(
        /[\u0600-\u06ff]/.test(window.document.querySelector("#view-dashboard").textContent),
        false,
        window.document.querySelector("#view-dashboard").textContent,
    );
    languageSelector.value = "ar";
    languageSelector.dispatchEvent(new window.Event("change", { bubbles: true }));
    await waitForUi();
    assert.equal(window.document.documentElement.lang, "ar");
    assert.equal(window.document.documentElement.dir, "rtl");
    assert.equal(window.document.querySelector("#stat-on-hand").textContent, "٨");
    assert.match(window.document.querySelector(".main-nav").textContent, /الرئيسية/);
    assert.match(
        window.document.querySelector("#analytics-inventory").closest(".analytics-card").textContent,
        /منتجات قربت تخلص/,
    );
    assert.equal(window.document.querySelectorAll("#inventory-by-location-body tr").length, 1);
    assert.match(window.document.querySelector("#inventory-location-summary").textContent, /١ منتج.*١ صندوق.*٨ قطعة/);

    window.document.querySelector('[data-operation="IN"]').click();
    assert.ok(window.document.querySelector("#view-operations").classList.contains("active"));
    window.document.querySelector("#scan-input").value = "SIGNED-QR-FROM-USB-SCANNER";
    window.document.querySelector("#scan-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi();
    assert.equal(window.document.querySelector("#scan-box-id").textContent, "ITEM-1-SN000001");
    assert.equal(window.document.querySelector("#scan-quantity").textContent, "١٢ قطعة");
    assert.ok(!window.document.querySelector("#operation-details").classList.contains("hidden"));

    window.document.querySelector("#confirm-operation").click();
    await waitForUi(50);
    assert.ok(
        fetchCalls.some(
            (call) => call.pathname === "/api/simple-operations" && call.method === "POST",
        ),
    );
    const scanOperation = fetchCalls.findLast(
        (call) => call.pathname === "/api/simple-operations" && call.method === "POST",
    );
    assert.equal(JSON.parse(scanOperation.body).source, "MANUAL_SCANNER");
    assert.match(
        window.document.querySelector("#operation-result").textContent,
        /Box received and stored automatically/,
    );

    let cameraSuccess = null;
    window.Html5QrcodeSupportedFormats = { QR_CODE: "QR_CODE" };
    window.Html5Qrcode = class {
        async start(_camera, _config, onSuccess) {
            cameraSuccess = onSuccess;
        }

        pause() {}

        async stop() {}

        clear() {}
    };
    window.document.querySelector('[data-view="dashboard"]').click();
    window.document.querySelector('[data-operation="IN"]').click();
    await waitForUi(180);
    assert.equal(typeof cameraSuccess, "function");
    const operationsBeforeCamera = fetchCalls.filter(
        (call) => call.pathname === "/api/simple-operations" && call.method === "POST",
    ).length;
    await cameraSuccess("SIGNED-QR-FROM-CAMERA");
    await waitForUi(80);
    const cameraOperations = fetchCalls.filter(
        (call) => call.pathname === "/api/simple-operations" && call.method === "POST",
    );
    assert.equal(cameraOperations.length, operationsBeforeCamera + 1);
    assert.equal(
        JSON.parse(cameraOperations.at(-1).body).source,
        "CAMERA",
    );

    window.document.querySelector('[data-view="settings"]').click();
    await waitForUi();
    assert.ok(window.document.querySelector("#view-settings").classList.contains("active"));
    window.document.querySelector("#setting-name").value = "Updated Warehouse";
    window.document.querySelector("#settings-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(50);
    assert.ok(
        fetchCalls.some((call) => call.pathname === "/api/settings" && call.method === "POST"),
    );
    assert.match(window.document.querySelector("#settings-result").textContent, /تم حفظ التقسيم/);
    assert.match(window.document.querySelector("#warehouse-summary").textContent, /Updated Warehouse/);

    window.document.querySelector('[data-view="products"]').click();
    await waitForUi();
    window.document.querySelector("#products-table-body button").click();
    assert.equal(window.document.querySelector("#product-sku").readOnly, true);
    assert.equal(window.document.querySelector("#product-sku").value, "ITEM-1");
    window.document.querySelector("#product-selling-price-per-box").value = "175";
    window.document.querySelector("#product-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(50);
    const productSave = fetchCalls.findLast((call) => call.pathname === "/api/products" && call.method === "POST");
    assert.equal(JSON.parse(productSave.body).selling_price_per_box, 175);

    window.document.querySelector('[data-view="users"]').click();
    await waitForUi();
    assert.ok(window.document.querySelector("#view-users").classList.contains("active"));
    assert.equal(window.document.querySelectorAll("#users-table-body tr").length, 2);
    window.document.querySelector("#new-username").value = "operator2";
    window.document.querySelector("#new-user-password").value = "OperatorPass123";
    window.document.querySelector("#user-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(50);
    assert.match(window.document.querySelector("#user-result").textContent, /operator2/);
    assert.equal(window.document.querySelectorAll("#users-table-body tr").length, 3);

    window.document.querySelector("#logout-button").click();
    await waitForUi();
    window.document.querySelector("#login-username").value = "operator1";
    window.document.querySelector("#login-password").value = "OperatorPass123";
    window.document.querySelector("#login-form").dispatchEvent(
        new window.Event("submit", { bubbles: true, cancelable: true }),
    );
    await waitForUi(60);
    assert.equal(window.document.querySelector("#current-role").textContent, "عامل");
    assert.equal(window.document.querySelectorAll(".nav-item.admin-only.hidden").length, 3);

    const ids = [...window.document.querySelectorAll("[id]")].map((element) => element.id);
    assert.equal(new Set(ids).size, ids.length, "Duplicate HTML ids detected");
    console.log("Frontend DOM check passed.");
    dom.window.close();
}

run().catch((error) => {
    console.error(error);
    process.exit(1);
});
