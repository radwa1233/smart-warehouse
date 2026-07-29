"use strict";

const state = {
    dashboard: null,
    products: [],
    locations: [],
    stockUnits: [],
    inventoryHistory: [],
    users: [],
    settings: null,
    currentUser: null,
    authRequired: false,
    appStarted: false,
    activeOperation: "IN",
    scanned: null,
    scanner: null,
    scannerStarting: false,
    scannerBusy: false,
    scannerSession: 0,
    activeVisibleScan: "",
    lastScanSeenAt: 0,
    scanReleaseTimer: null,
    scanCycleOperationId: "",
    scanSource: "",
    refreshInFlight: false,
    lastRefreshAt: 0,
    relocationUnitId: "",
};

const REFRESH_POLICY = {
    minimumAgeMs: 2 * 60 * 1000,
    resumeAfterMs: 5 * 60 * 1000,
    backgroundIntervalMs: 15 * 60 * 1000,
};
const DATA_CHANGED_STORAGE_KEY = "wms-data-changed-at";

const operations = {
    IN: {
        title: "دخول صندوق",
        help: "امسح كود الصندوق",
        icon: "↓",
        className: "operation-in",
        confirm: "تسجيل دخول الصندوق",
    },
    OUT: {
        title: "خروج صندوق",
        help: "امسح كود الصندوق الموجود داخل المخزن",
        icon: "↑",
        className: "operation-out",
        confirm: "",
    },
    RETURN: {
        title: "مرتجع",
        help: "امسح صندوقا خرج من قبل واكتب سبب رجوعه ثم سجله كمرتجع",
        icon: "↶",
        className: "operation-return",
        confirm: "تسجيل المرتجع",
    },
};

const movementLabels = {
    IN: "دخول",
    OUT: "خروج",
    RETRIEVE: "مرتجع",
    MOVE: "نقل مكان",
    RECEIVE: "دخول",
    SHIP: "خروج",
    RETURN: "مرتجع",
};

const layoutLabels = {
    CUSTOM: "تقسيم المخزن",
    ZONE_ONLY: "مناطق فقط",
    AISLE_RACK_BIN: "ممر ورف وخانة",
    AISLE_RACK_LEVEL_BIN: "ارفف متعددة المستويات",
    FLOOR_STORAGE: "تخزين ارضي",
};

const strategyLabels = {
    DYNAMIC_RANDOM: "تلقائي ومرن",
    NEAREST_AVAILABLE: "اقرب مكان متاح",
    ABC_SLOTTING: "حسب حركة البيع والخروج",
    FIXED_SLOTTING: "مكان ثابت لكل منتج",
    MANUAL: "المكان الذي اخترته",
};

const statusLabels = {
    GENERATED: "الكود جاهز ولم يدخل بعد",
    RECEIVED: "في منطقة الاستلام",
    AVAILABLE: "متاح في المخزون",
    PICKED: "جاهز للخروج",
    SHIPPED: "خارج المخزن",
    QUARANTINE: "مرتجع تحت المراجعة",
    EMPTY: "فارغ",
};

const errorMessages = {
    UNAUTHORIZED: "انتهت الجلسة حدث الصفحة وحاول مرة اخرى",
    UNTRUSTED_DEVICE: "حدث الصفحة قبل تسجيل الدخول",
    UNAUTHENTICATED: "انتهت جلسة الدخول سجل الدخول مرة اخرى",
    INVALID_CREDENTIALS: "اسم المستخدم او كلمة المرور غير صحيح",
    TOO_MANY_LOGIN_ATTEMPTS: "محاولات كثيرة انتظر عدة دقائق ثم حاول مرة اخرى",
    FORBIDDEN: "ليس لديك صلاحية لتنفيذ هذه العملية",
    USER_ALREADY_EXISTS: "اسم المستخدم موجود بالفعل",
    INVALID_USERNAME: "استخدم من 3 الى 32 حرفا صغيرا او رقما",
    INVALID_PASSWORD: "كلمة المرور يجب الا تقل عن 8 حروف",
    INVALID_ROLE: "اختر مدير او عامل",
    QR_ENTITY_NOT_FOUND: "لم يتم العثور على صندوق بهذا الكود",
    INVALID_QR_SIGNATURE: "كود QR غير صحيح او تم تغييره",
    STOCK_UNIT_NOT_FOUND: "الصندوق غير متاح لهذه العملية حاليا",
    STOCK_UNIT_ALREADY_EXISTS: "الصندوق موجود داخل المخزن بالفعل",
    UNIT_NOT_SHIPPABLE: "لا يمكن إخراج هذا الصندوق لأنه غير موجود داخل المخزن",
    UNIT_ALREADY_OUT: "الصندوق خارج المخزن بالفعل",
    UNIT_NOT_SHIPPED: "يمكن تسجيل المرتجع لصندوق خرج من قبل فقط",
    CONTAINER_QUANTITY_MISMATCH: "كمية الصندوق لا تطابق العدد الثابت المسجل للمنتج",
    NO_LOCATION_AVAILABLE: "لا يوجد مكان تخزين بسعة كافية لهذا الصندوق",
    INVALID_FIXED_LOCATION: "اختر مكان تخزين نشطا لهذا المنتج",
    FIXED_LOCATION_REQUIRED: "حدد مكانا ثابتا للمنتج اولا",
    FIXED_LOCATION_FULL: "المكان الثابت لهذا المنتج ممتلئ",
    LOCATION_CAPACITY_BELOW_USAGE: "السعة الجديدة اقل من الكمية المخزنة حاليا",
    LOCATIONS_INCOMPATIBLE_WITH_LAYOUT: "بعض الاماكن لا تطابق شكل التخزين المختار",
    PRODUCT_NOT_FOUND: "اضف المنتج اولا قبل انشاء ملصقات الصناديق",
    PRODUCT_NOT_CONTAINER_TRACKED: "يمكن انشاء دفعات QR للمنتجات المتتبعة بالصناديق فقط",
    NUMBER_OUT_OF_RANGE: "الرقم خارج النطاق المسموح",
    INVALID_LOCATION_STRUCTURE: "اضف جزء واحدا على الاقل لعنوان المكان",
    LOCATION_STRUCTURE_TOO_DEEP: "يمكن استخدام 8 اجزاء كحد اقصى لعنوان المكان",
    LOCATION_LEVEL_LABEL_REQUIRED: "اكتب اسما لكل جزء في عنوان المكان",
    LOCATION_LEVEL_LABEL_TOO_LONG: "اسم الجزء طويل جدا",
    TOO_MANY_GENERATED_LOCATIONS: "عدد الاماكن اكبر من 500 قلل الاعداد",
    RETURN_REASON_REQUIRED: "اكتب سبب المرتجع",
    LOCATION_CAPACITY_EXCEEDED: "المكان المختار ممتلئ اختر مكانا آخر",
    INVALID_RELOCATION_DESTINATION: "مكان التخزين المختار غير موجود او غير نشط",
    RELOCATION_REQUIRES_STORAGE: "اختر مكان تخزين فعليا للصندوق",
};

function byId(id) {
    return document.getElementById(id);
}

function setText(id, value) {
    byId(id).textContent = value === null || value === undefined ? "" : String(value);
}

function number(value) {
    const language = window.wmsLanguage === "en" ? "en-GB" : "ar-EG";
    return new Intl.NumberFormat(language, { maximumFractionDigits: 4 }).format(Number(value || 0));
}

function money(value) {
    return window.wmsLanguage === "en" ? `EGP ${number(value)}` : `${number(value)} ج.م`;
}

function formatDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat(window.wmsLanguage === "en" ? "en-GB" : "ar-EG", {
        dateStyle: "medium",
        timeStyle: "short",
    }).format(date);
}

function friendlyError(payload, status) {
    if (payload?.error && errorMessages[payload.error]) return errorMessages[payload.error];
    if (status === 401) return errorMessages.UNAUTHORIZED;
    if (
        status >= 400
        && status < 500
        && typeof payload?.message === "string"
        && payload.message.trim()
    ) {
        return payload.message.trim();
    }
    if (payload?.error === "INTERNAL_SERVER_ERROR") {
        return payload.reference
            ? `حصل خطأ في السيرفر رقم ${payload.reference}`
            : "حصل خطأ في السيرفر حاول مرة اخرى";
    }
    return "تعذر تنفيذ العملية راجع البيانات وحاول مرة اخرى";
}

function toast(message, type = "success") {
    const item = document.createElement("div");
    item.className = `toast ${type}`;
    item.textContent = message;
    byId("toast-region").append(item);
    window.setTimeout(() => item.remove(), 4000);
}

function wait(milliseconds) {
    return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

function announceDataChanged() {
    try {
        window.localStorage.setItem(DATA_CHANGED_STORAGE_KEY, String(Date.now()));
    } catch {
        // Private browsing or a locked-down browser may disable localStorage.
    }
}

async function api(path, options = {}) {
    const { retryTransient = false, ...requestOptions } = options;
    const headers = new Headers(requestOptions.headers || {});
    headers.set("Accept", "application/json");
    let body = requestOptions.body;
    if (body && typeof body !== "string") {
        headers.set("Content-Type", "application/json");
        body = JSON.stringify(body);
    }

    const method = String(requestOptions.method || "GET").toUpperCase();
    let requestPath = path;
    const fetchOptions = { ...requestOptions, headers, body };
    if (method === "GET") {
        const separator = requestPath.includes("?") ? "&" : "?";
        requestPath = `${requestPath}${separator}_refresh=${Date.now()}`;
        fetchOptions.cache = "no-store";
    }

    const attempts = retryTransient ? 2 : 1;
    for (let attempt = 0; attempt < attempts; attempt += 1) {
        let response;
        try {
            response = await fetch(requestPath, fetchOptions);
        } catch (networkError) {
            if (attempt + 1 < attempts) {
                await wait(650);
                continue;
            }
            throw networkError;
        }
        let payload;
        try {
            payload = await response.json();
        } catch {
            payload = {};
        }
        if (response.ok) {
            const cleanPath = path.split("?", 1)[0];
            if (
                !["GET", "HEAD"].includes(method)
                && !["/api/login", "/api/logout"].includes(cleanPath)
            ) {
                announceDataChanged();
            }
            return payload;
        }
        if (
            attempt + 1 < attempts
            && [429, 502, 503, 504].includes(response.status)
        ) {
            await wait(650);
            continue;
        }
        const error = new Error(friendlyError(payload, response.status));
        error.payload = payload;
        error.status = response.status;
        throw error;
    }
    throw new Error("تعذر الاتصال بالسيرفر حاول مرة اخرى");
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
    return badge(statusLabels[status] || status || "غير معروف", styles[status] || "neutral");
}

function showView(viewName) {
    if (
        ["products", "settings", "users"].includes(viewName)
        && state.currentUser?.role !== "admin"
    ) {
        toast("هذه الصفحة متاحة للمدير فقط", "error");
        viewName = "dashboard";
    }
    document.querySelectorAll(".view").forEach((view) => {
        view.classList.toggle("active", view.id === `view-${viewName}`);
    });
    document.querySelectorAll(".nav-item").forEach((item) => {
        item.classList.toggle("active", item.dataset.view === viewName);
    });
    if (viewName === "operations") {
        window.setTimeout(() => void startScanner(), 150);
    } else {
        void stopScanner();
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function selectedLayout() {
    return document.querySelector('input[name="layout_type"]:checked')?.value
        || state.settings?.layout_type
        || "AISLE_RACK_LEVEL_BIN";
}

function updateLocationFieldVisibility() {
    const visibleFields = {
        CUSTOM: new Set(),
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

function legacyLocationStructure(layoutType) {
    const labels = {
        ZONE_ONLY: ["منطقة"],
        FLOOR_STORAGE: ["منطقة ارضية"],
        AISLE_RACK_BIN: ["ممر", "رف", "خانة"],
        AISLE_RACK_LEVEL_BIN: ["ممر", "رف", "مستوى", "خانة"],
    }[layoutType];
    return (labels || ["مكان"]).map((label) => ({ label, count: 1 }));
}

function createLocationLevelRow(level = { label: "", count: 1 }) {
    const row = document.createElement("div");
    row.className = "location-level-row";

    const order = document.createElement("span");
    order.className = "location-level-number";

    const labelField = document.createElement("label");
    labelField.className = "field";
    const labelTitle = document.createElement("span");
    labelTitle.className = "location-level-mobile-label";
    labelTitle.textContent = "اسم الجزء";
    const labelInput = document.createElement("input");
    labelInput.className = "location-level-label";
    labelInput.required = true;
    labelInput.type = "text";
    labelInput.maxLength = 50;
    labelInput.placeholder = "مثال ممر او رف او خانة";
    labelInput.value = level.label || "";
    labelField.append(labelTitle, labelInput);

    const countField = document.createElement("label");
    countField.className = "field";
    const countTitle = document.createElement("span");
    countTitle.className = "location-level-mobile-label";
    countTitle.textContent = "كام واحد؟";
    const countInput = document.createElement("input");
    countInput.className = "location-level-count";
    countInput.required = true;
    countInput.type = "number";
    countInput.min = "1";
    countInput.max = "500";
    countInput.step = "1";
    countInput.value = String(Math.max(1, Number(level.count || 1)));
    countField.append(countTitle, countInput);

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.className = "button button-secondary button-small remove-location-level";
    removeButton.textContent = "حذف";
    removeButton.addEventListener("click", () => {
        row.remove();
        if (!byId("location-levels").children.length) {
            byId("location-levels").append(createLocationLevelRow());
        }
        updateLocationLevelNumbers();
        updateLocationGenerationSummary();
    });
    [labelInput, countInput].forEach((input) => {
        input.addEventListener("input", updateLocationGenerationSummary);
    });
    row.append(order, labelField, countField, removeButton);
    return row;
}

function updateLocationLevelNumbers() {
    [...byId("location-levels").querySelectorAll(".location-level-row")].forEach(
        (row, index) => {
            row.querySelector(".location-level-number").textContent = number(index + 1);
        },
    );
}

function locationStructureFromForm() {
    return [...byId("location-levels").querySelectorAll(".location-level-row")].map((row) => ({
        label: row.querySelector(".location-level-label").value.trim(),
        count: Math.max(1, Number(row.querySelector(".location-level-count").value || 1)),
    }));
}

function structureExample(structure) {
    return structure
        .filter((level) => level.label)
        .map((level) => `${level.label}${level.count > 1 ? " 01" : ""}`)
        .join(" / ");
}

function updateLocationGenerationSummary() {
    const structure = locationStructureFromForm();
    const total = structure.reduce(
        (value, level) => value * Math.max(1, Number(level.count || 1)),
        1,
    );
    const summary = byId("location-generation-summary");
    const example = structureExample(structure);
    const english = window.wmsLanguage === "en";
    summary.classList.toggle("error", total > 500);
    if (total > 500) {
        summary.textContent = english
            ? `This setup creates ${number(total)} locations. The maximum is 500.`
            : `التقسيم ده هينشئ ${number(total)} مكان والحد الاقصى 500`;
        return;
    }
    summary.textContent = english
        ? `${number(total)} actual storage locations will be created${example ? `. Example: ${example}` : ""}`
        : `هيتم انشاء ${number(total)} مكان تخزين فعلي${example ? ` مثال ${example}` : ""}`;
}

function renderLocationStructure(settings) {
    const structure = settings.location_structure?.length
        ? settings.location_structure
        : legacyLocationStructure(settings.layout_type);
    const signature = JSON.stringify(structure);
    const container = byId("location-levels");
    if (container.dataset.savedStructure !== signature || !container.children.length) {
        container.replaceChildren(...structure.map((level) => createLocationLevelRow(level)));
        container.dataset.savedStructure = signature;
    }
    updateLocationLevelNumbers();
    const savedCapacity = String(
        Math.max(1, Number(settings.default_location_capacity || 100)),
    );
    if (container.dataset.savedCapacity !== savedCapacity) {
        byId("default-location-capacity").value = savedCapacity;
        container.dataset.savedCapacity = savedCapacity;
    }
    updateLocationGenerationSummary();
}

function renderSettings(settings) {
    if (!settings) return;
    state.settings = settings;
    setText("warehouse-summary", settings.warehouse_name);
    setText("settings-version", `الاصدار ${settings.config_version ?? "—"}`);
    setText("settings-status", settings.status === "ACTIVE" ? "جاهز" : "جار التحديث");
    byId("settings-status").className = `badge ${settings.status === "ACTIVE" ? "success" : "warning"}`;
    byId("setting-name").value = settings.warehouse_name || "";
    const layout = document.querySelector('input[name="layout_type"][value="CUSTOM"]');
    const allocation = document.querySelector(
        `input[name="allocation_strategy"][value="${settings.allocation_strategy}"]`,
    );
    if (layout) layout.checked = true;
    if (allocation) allocation.checked = true;
    renderLocationStructure(settings);
    updateLocationFieldVisibility();
}

function trafficBadge(product) {
    if (!product || Number(product.shipped_30d || 0) <= 0 || product.abc_class === "N") {
        return badge("لسه مفيش خروج كفاية", "neutral");
    }
    if (product.abc_class === "A") return badge("حركة عالية", "success");
    if (product.abc_class === "B") return badge("حركة متوسطة", "warning");
    return badge("حركة قليلة", "neutral");
}

function setMeter(id, value) {
    byId(id).style.width = `${Math.max(0, Math.min(100, Number(value || 0)))}%`;
}

function setAnalyticsCardStatus(valueId, status) {
    const card = byId(valueId).closest(".analytics-card");
    if (!card) return;
    card.classList.remove("status-good", "status-warning", "status-danger", "status-neutral");
    card.classList.add(`status-${status}`);
}

function renderRecommendations(items) {
    const container = byId("recommendations-list");
    setText(
        "recommendation-count",
        `${number(items.length)} توصية`,
    );
    if (!items.length) {
        const empty = document.createElement("div");
        empty.className = "recommendation-empty";
        empty.textContent = "لا توجد توصيات حتى الآن";
        container.replaceChildren(empty);
        return;
    }
    const priorityIcons = { HIGH: "!", MEDIUM: "↗", LOW: "✓" };
    const priorityLabels = { HIGH: "عالي", MEDIUM: "متوسط", LOW: "منخفض" };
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
                badge(priorityLabels[item.priority] || "منخفض", item.priority === "HIGH" ? "danger" : (item.priority === "MEDIUM" ? "warning" : "success")),
                badge(item.category || "المخزن", "neutral"),
            );

            const title = document.createElement("h4");
            title.textContent = `${index + 1}. ${item.title}`;
            const detail = document.createElement("p");
            detail.textContent = item.detail;

            const action = document.createElement("div");
            action.className = "recommendation-action";
            const actionLabel = document.createElement("strong");
            actionLabel.textContent = "الاجراء المقترح";
            const actionText = document.createElement("span");
            actionText.textContent = item.action;
            action.append(actionLabel, actionText);

            const impact = document.createElement("small");
            impact.className = "recommendation-impact";
            impact.textContent = `النتيجة المتوقعة: ${item.impact}`;
            content.append(meta, title, detail, action, impact);
            card.append(marker, content);
            return card;
        }),
    );
}

function renderTrafficGuidance(products, locations) {
    const container = byId("traffic-guidance-list");
    const movedProducts = [...products]
        .filter((product) => Number(product.shipped_30d || 0) > 0)
        .sort((a, b) => Number(b.shipped_30d || 0) - Number(a.shipped_30d || 0));
    if (!movedProducts.length) {
        const empty = document.createElement("div");
        empty.className = "traffic-guidance-empty";
        empty.textContent = "لسه مفيش حركات خروج كفاية بعد اول عمليات خروج هنقولك انهي منتجات تتحط قريب من البوابة";
        container.replaceChildren(empty);
        return;
    }

    const suitableLocations = [...locations]
        .filter((location) => (
            location.remaining === null
            || location.remaining === undefined
            || Number(location.remaining) > 0
        ))
        .sort((a, b) => Number(a.travel_rank || 999999) - Number(b.travel_rank || 999999));
    const closestLocation = suitableLocations[0];
    const highTrafficProducts = movedProducts.filter((product) => product.abc_class === "A");
    const selectedProducts = (highTrafficProducts.length ? highTrafficProducts : movedProducts).slice(0, 3);

    container.replaceChildren(
        ...selectedProducts.map((product) => {
            const card = document.createElement("article");
            card.className = "traffic-guidance-card";
            const icon = document.createElement("span");
            icon.className = "traffic-guidance-icon";
            icon.textContent = "↗";
            const content = document.createElement("div");
            const title = document.createElement("h4");
            title.textContent = `${product.name} يتحط قريب من البوابة`;
            const detail = document.createElement("p");
            detail.textContent = `خرج منه ${number(product.shipped_30d)} قطعة خلال اخر 30 يوم`;
            const action = document.createElement("strong");
            action.textContent = closestLocation
                ? `اقرب مكان متاح حاليا ${closestLocation.display_name || closestLocation.name || closestLocation.location_id}`
                : "اضف مكان تخزين قريب من البوابة من اعدادات المخزن";
            content.append(title, detail, action);
            card.append(icon, content);
            return card;
        }),
    );
}

function renderLocationReview() {
    const activeBoxes = state.stockUnits.filter((unit) => (
        Number(unit.quantity || 0) > 0
        && !["SHIPPED", "EMPTY"].includes(unit.status)
    ));
    const locationsById = new Map(state.locations.map((location) => [location.location_id, location]));
    const productsBySku = new Map(state.products.map((product) => [product.sku, product]));
    const storedBoxes = activeBoxes.filter((unit) => (
        locationsById.get(unit.location_id)?.location_type === "STORAGE"
    ));
    const waitingBoxes = activeBoxes.filter((unit) => (
        !unit.location_id
        || unit.status === "RECEIVED"
        || locationsById.get(unit.location_id)?.location_type === "RECEIVING"
    ));
    const mismatchedBoxes = storedBoxes.filter((unit) => {
        const fixedLocation = productsBySku.get(unit.sku)?.fixed_location_id;
        return fixedLocation && fixedLocation !== unit.location_id;
    });

    setText("location-review-stored", number(storedBoxes.length));
    setText(
        "location-review-stored-detail",
        storedBoxes.length ? "صناديق موجودة في اماكن تخزين فعلية" : "لا توجد صناديق مخزنة بعد",
    );
    setAnalyticsCardStatus("location-review-stored", storedBoxes.length ? "good" : "neutral");

    setText("location-review-waiting", number(waitingBoxes.length));
    setText(
        "location-review-waiting-detail",
        waitingBoxes.length ? "صناديق في الاستلام وتحتاج مكان تخزين" : "لا توجد صناديق تنتظر مكانا",
    );
    setAnalyticsCardStatus("location-review-waiting", waitingBoxes.length ? "warning" : "good");

    setText("location-review-mismatch", number(mismatchedBoxes.length));
    setText(
        "location-review-mismatch-detail",
        mismatchedBoxes.length ? "صناديق في مكان مختلف عن المكان الثابت للمنتج" : "لا يوجد صندوق في مكان مخالف",
    );
    setAnalyticsCardStatus("location-review-mismatch", mismatchedBoxes.length ? "warning" : "good");

    const groups = new Map();
    storedBoxes.forEach((unit) => {
        const current = groups.get(unit.location_id) || { boxes: 0, quantity: 0 };
        current.boxes += 1;
        current.quantity += Number(unit.quantity || 0);
        groups.set(unit.location_id, current);
    });
    const container = byId("location-review-list");
    const entries = [...groups.entries()].sort(([left], [right]) => left.localeCompare(right));
    if (!entries.length) {
        const empty = document.createElement("div");
        empty.className = "traffic-guidance-empty";
        empty.textContent = "لا توجد صناديق داخل اماكن التخزين حاليا";
        container.replaceChildren(empty);
        return;
    }
    container.replaceChildren(
        ...entries.map(([locationId, details]) => {
            const location = locationsById.get(locationId);
            const card = document.createElement("article");
            card.className = "location-review-item";
            const title = document.createElement("h4");
            title.textContent = location ? storageLocationName(location) : locationId;
            const detail = document.createElement("p");
            detail.textContent = `${number(details.boxes)} صندوق · ${number(details.quantity)} قطعة`;
            const button = document.createElement("button");
            button.type = "button";
            button.className = "button button-secondary button-small";
            button.textContent = "عرض الصناديق في هذا المكان";
            button.addEventListener("click", () => {
                showView("inventory");
                byId("inventory-location-filter").value = locationId;
                renderInventoryByLocation();
            });
            card.append(title, detail, button);
            return card;
        }),
    );
}

function renderAnalytics(data) {
    const analytics = data.analytics || {};
    const intelligence = analytics.intelligence || {};
    const space = analytics.space || {};
    const financials = analytics.financials || {};
    const products = analytics.products || [];
    const reorderCount = Number(analytics.reorder_product_count || 0);
    const hasOperationalData = intelligence.has_operational_data !== false;
    setText("analytics-space", `${number(space.utilization_pct)}%`);
    setText(
        "analytics-space-detail",
        `${number(space.used)} صندوق من اجمالي سعة الاماكن المسجلة ${number(space.capacity)} صندوق`,
    );
    setMeter("analytics-space-meter", space.utilization_pct);
    if (!hasOperationalData || Number(space.capacity || 0) <= 0) {
        setAnalyticsCardStatus("analytics-space", "neutral");
    } else if (Number(space.utilization_pct || 0) >= 95) {
        setAnalyticsCardStatus("analytics-space", "danger");
    } else if (Number(space.utilization_pct || 0) >= 85) {
        setAnalyticsCardStatus("analytics-space", "warning");
    } else {
        setAnalyticsCardStatus("analytics-space", "good");
    }
    setText("analytics-turnover", `${number(analytics.turnover_30d_estimate)}×`);
    setText("analytics-travel", number(analytics.average_travel_rank));
    setText(
        "analytics-placement",
        `${number(intelligence.placement_compliance_pct)}%`,
    );
    setText(
        "analytics-placement-detail",
        `${number(intelligence.compliant_box_count)} من ${number(intelligence.stored_box_count)} صندوق في مكان مناسب حسب اعداداتك`,
    );
    setMeter("analytics-placement-meter", intelligence.placement_compliance_pct);
    if (!hasOperationalData || Number(intelligence.stored_box_count || 0) <= 0) {
        setAnalyticsCardStatus("analytics-placement", "neutral");
    } else if (Number(intelligence.placement_compliance_pct || 0) >= 90) {
        setAnalyticsCardStatus("analytics-placement", "good");
    } else if (Number(intelligence.placement_compliance_pct || 0) >= 60) {
        setAnalyticsCardStatus("analytics-placement", "warning");
    } else {
        setAnalyticsCardStatus("analytics-placement", "danger");
    }
    setText("analytics-inventory", `${number(reorderCount)} / ${number(products.length)}`);
    setText(
        "analytics-inventory-detail",
        reorderCount
            ? `${number(reorderCount)} منتج وصل للحد الذي يحتاج طلب شراء`
            : "مفيش منتجات قربت تخلص",
    );
    setMeter(
        "analytics-inventory-meter",
        products.length ? (reorderCount / products.length) * 100 : 0,
    );
    if (!hasOperationalData || !products.length) {
        setAnalyticsCardStatus("analytics-inventory", "neutral");
    } else if (!reorderCount) {
        setAnalyticsCardStatus("analytics-inventory", "good");
    } else if (reorderCount >= products.length) {
        setAnalyticsCardStatus("analytics-inventory", "danger");
    } else {
        setAnalyticsCardStatus("analytics-inventory", "warning");
    }

    const criticalCount = Number(intelligence.critical_location_count || 0);
    const crowdedCount = Number(intelligence.crowded_location_count || 0);
    const receivingUnits = Number(intelligence.receiving_units || 0);
    const risk = !hasOperationalData
        ? "Neutral"
        : (criticalCount > 0 || receivingUnits > 0
            ? "High"
            : (crowdedCount > 0 || reorderCount > 0 ? "Medium" : "Low"));
    const priority = !hasOperationalData
        ? "لا توجد بيانات بعد"
        : (criticalCount
        ? "فرغ الاماكن الممتلئة"
        : (receivingUnits
            ? "سكن القطع المنتظرة"
            : (crowdedCount
                ? "راجع سعة الاماكن"
                : (reorderCount ? "جهز طلب شراء" : "الوضع مستقر"))));
    setText("analytics-risk", priority);
    setText(
        "analytics-risk-detail",
        !hasOperationalData
            ? "سجل اول دخول ليبدأ التحليل"
            : (criticalCount
            ? `${number(criticalCount)} مكان ممتلئ بشكل حرج`
            : (receivingUnits
                ? `${number(receivingUnits)} قطعة تنتظر في منطقة الاستلام`
                : (crowdedCount
                    ? `${number(crowdedCount)} مكان قريب من الامتلاء`
                    : (reorderCount
                        ? `${number(reorderCount)} منتج يحتاج طلب شراء`
                        : "لا يوجد اجراء عاجل")))),
    );
    byId("analytics-risk").className = `risk-${risk.toLowerCase()}`;
    setAnalyticsCardStatus(
        "analytics-risk",
        risk === "High"
            ? "danger"
            : (risk === "Medium" ? "warning" : (risk === "Neutral" ? "neutral" : "good")),
    );

    const stats = data.stats || {};
    const stockParts = [
        Number(stats.available || 0) ? `${number(stats.available)} قطعة متاحة` : "",
        Number(stats.receiving || 0) ? `${number(stats.receiving)} في الاستلام` : "",
        Number(stats.quarantine || 0) ? `${number(stats.quarantine)} مرتجع` : "",
        Number(stats.picked || 0) ? `${number(stats.picked)} جاهز للخروج` : "",
    ].filter(Boolean);
    setText(
        "calculation-total-units",
        `${number(stats.on_hand)} قطعة = ${stockParts.join(" + ") || "لا يوجد مخزون"}`,
    );
    setText(
        "calculation-capacity",
        `${number(space.used)} صندوق ÷ ${number(space.capacity)} صندوق = ${number(space.utilization_pct)}%`,
    );
    setText(
        "calculation-placement",
        `${number(intelligence.compliant_box_count)} من ${number(intelligence.stored_box_count)} صندوق`,
    );

    const warning = byId("analytics-warning");
    if (Number(analytics.fixed_assignments_missing || 0) > 0) {
        warning.textContent = `${number(analytics.fixed_assignments_missing)} منتج يحتاج مكان تخزين ثابت وستبقى صناديقه الجديدة في الاستلام حتى يتم تحديده`;
        warning.classList.remove("hidden");
    } else {
        warning.classList.add("hidden");
    }

    renderRecommendations(intelligence.recommendations || []);
    renderTrafficGuidance(analytics.products || [], analytics.locations || []);
    renderLocationReview();

    setText("analytics-stock-cost", money(financials.stock_purchase_value));
    setText("analytics-stock-sales", money(financials.stock_selling_value));
    setText("analytics-potential-profit", money(financials.potential_stock_profit));
    setText(
        "analytics-potential-margin",
        `هامش الربح ${number(financials.potential_margin_percent)}%`,
    );
    setText("analytics-recorded-profit", money(financials.recorded_gross_profit));
    setText(
        "analytics-recorded-margin",
        `هامش الربح الفعلي ${number(financials.recorded_margin_percent)}%`,
    );
}

function renderDashboard(data) {
    state.dashboard = data;
    const stats = data.stats || {};
    const boxesInStock = state.stockUnits.filter(
        (unit) => Number(unit.quantity || 0) > 0 && !["SHIPPED", "EMPTY"].includes(unit.status),
    ).length;
    setText("stat-on-hand", number(stats.on_hand));
    const stockDetailParts = [
        `${number(boxesInStock)} صندوق داخل المخزن`,
        `${number(stats.on_hand)} قطعة اجمالا`,
    ].filter(Boolean);
    setText("stat-on-hand-detail", stockDetailParts.join(" · ") || "لا توجد قطع داخل المخزن");
    setText("stat-boxes", number(boxesInStock));
    setText("stat-products", number(stats.product_count));
    setText("stat-alerts", number((data.low_stock_alerts || []).length));
    setText(
        "stat-alerts-detail",
        data.low_stock_alerts?.length
            ? "منتجات وصلت لنقطة اعادة الطلب"
            : "كل المنتجات كميتها كافية",
    );
    renderSettings(data.settings);
    renderAnalytics(data);

    const visibleMovements = (data.recent_movements || [])
        .filter((movement) => movementLabels[movement.operation_type || movement.movement_type])
        .slice(0, 10);
    const tbody = byId("movements-table-body");
    if (!visibleMovements.length) {
        emptyTable(tbody, 6, "لا توجد عمليات مخزن حتى الآن");
        return;
    }
    tbody.replaceChildren(
        ...visibleMovements.map((movement) =>
            tableRow([
                badge(movementLabels[movement.operation_type || movement.movement_type], "neutral"),
                movement.unit_id,
                movement.sku,
                number(movement.quantity),
                movement.operator_id || "غير مسجل",
                formatDate(movement.occurred_at),
            ]),
        ),
    );
}

function renderProducts() {
    const tbody = byId("products-table-body");
    if (!state.products.length) {
        emptyTable(tbody, 11, "اضف اول منتج لبدء انشاء ملصقات الصناديق");
        return;
    }
    const analyticsBySku = new Map(
        (state.dashboard?.analytics?.products || []).map((item) => [item.sku, item]),
    );
    tbody.replaceChildren(
        ...state.products.map((product) => {
            const editButton = document.createElement("button");
            editButton.type = "button";
            editButton.className = "button button-secondary button-small";
            editButton.textContent = "تعديل السعر";
            editButton.addEventListener("click", () => startProductEdit(product.sku));
            return tableRow([
                product.sku,
                product.name,
                number(product.units_per_box || 1),
                money(product.purchase_price_per_box),
                money(product.selling_price_per_box),
                `${money(
                    Number(product.selling_price_per_box || 0)
                    - Number(product.purchase_price_per_box || 0),
                )}`,
                number(product.generated_label_count || 0),
                number(product.on_hand),
                trafficBadge(analyticsBySku.get(product.sku)),
                product.fixed_location_id
                    ? storageLocationLabel(product.fixed_location_id)
                    : "غير محدد",
                editButton,
            ]);
        }),
    );
}

function startProductEdit(sku) {
    const product = state.products.find((item) => item.sku === sku);
    if (!product) return;
    byId("product-sku").value = product.sku;
    byId("product-sku").readOnly = true;
    byId("product-name").value = product.name || "";
    byId("product-units-per-box").value = Number(product.units_per_box || 1);
    byId("product-purchase-price-per-box").value = Number(product.purchase_price_per_box || 0);
    byId("product-selling-price-per-box").value = Number(product.selling_price_per_box || 0);
    byId("product-safety-stock").value = Number(product.safety_stock || 0);
    byId("product-lead-time").value = Number(product.lead_time_days || 7);
    byId("product-fixed-location").value = product.fixed_location_id || "";
    byId("save-product-button").textContent = "حفظ التعديلات";
    byId("cancel-product-edit").classList.remove("hidden");
    updateProductPricePreview();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function clearProductEdit() {
    const form = byId("product-form");
    form.reset();
    byId("product-sku").readOnly = false;
    byId("product-units-per-box").value = "1";
    byId("product-safety-stock").value = "2";
    byId("product-lead-time").value = "7";
    byId("product-purchase-price-per-box").value = "0";
    byId("product-selling-price-per-box").value = "0";
    byId("save-product-button").textContent = "حفظ المنتج";
    byId("cancel-product-edit").classList.add("hidden");
    updateProductPricePreview();
}

function locationProximityLabel(rank) {
    const value = Number(rank || 0);
    if (value <= 1) return "الاقرب للبوابة";
    if (value <= 3) return "قريب من البوابة";
    if (value <= 6) return "مسافة متوسطة";
    return "بعيد عن البوابة";
}

function automaticClassesForRank(rank) {
    const value = Number(rank || 1);
    if (value <= 2) return "A";
    if (value <= 5) return "A,B";
    return "B,C";
}

function storageLocationAddress(location) {
    if (!location) return "";
    if (location.location_type !== "STORAGE") {
        return String(location.name || location.location_id || "").trim();
    }
    const layout = selectedLayout();
    const english = window.wmsLanguage === "en";
    const zone = String(location.zone || "").trim();
    const aisle = String(location.aisle || "").trim();
    const rack = String(location.rack || "").trim();
    const level = String(location.level || "").trim();
    const bin = String(location.bin || "").trim();
    if (layout === "CUSTOM") {
        return String(location.name || location.location_id || "").trim();
    }
    if (layout === "ZONE_ONLY") {
        return zone ? `${english ? "Zone" : "منطقة"} ${zone}` : "";
    }
    if (layout === "FLOOR_STORAGE") {
        return zone ? `${english ? "Floor area" : "منطقة ارضية"} ${zone}` : "";
    }
    const parts = [];
    if (aisle) parts.push(`${english ? "Aisle" : "ممر"} ${aisle}`);
    if (rack) parts.push(`${english ? "Rack" : "رف"} ${rack}`);
    if (layout === "AISLE_RACK_LEVEL_BIN" && level) {
        parts.push(`${english ? "Level" : "مستوى"} ${level}`);
    }
    if (bin) parts.push(`${english ? "Bin" : "خانة"} ${bin}`);
    return parts.join(" / ");
}

function storageLocationName(location) {
    if (!location) return "";
    const name = String(location.name || "").trim();
    const address = storageLocationAddress(location);
    const looksLikeOldAddress = (
        name === location.location_id
        || (
            name.includes("/")
            && /(aisle|rack|level|bin|ممر|رف|مستوى|خانة|^[a-z]\d)/i.test(name)
        )
    );
    if (!address) return name || location.location_id || "";
    if (name && !looksLikeOldAddress && name !== address) return `${name} — ${address}`;
    return address;
}

function renderLocations() {
    const storageLocations = state.locations.filter(
        (location) => location.location_type === "STORAGE" && location.active !== false,
    );
    const tbody = byId("locations-table-body");
    if (!storageLocations.length) {
        emptyTable(tbody, 4, "اضف اول مكان حقيقي في مخزنك");
        return;
    }
    tbody.replaceChildren(
        ...storageLocations.map((location) => {
            const editButton = document.createElement("button");
            editButton.type = "button";
            editButton.className = "button button-secondary button-small";
            editButton.textContent = "تعديل";
            editButton.addEventListener("click", () => startLocationEdit(location.location_id));
            return tableRow([
                storageLocationName(location),
                `${number(location.current_units)} من ${Number(location.capacity_units) > 0 ? number(location.capacity_units) : "غير محدودة"} صندوق`,
                locationProximityLabel(location.travel_rank),
                editButton,
            ]);
        }),
    );
}

function startLocationEdit(locationId) {
    const location = state.locations.find((item) => item.location_id === locationId);
    if (!location) return;
    byId("location-id").value = location.location_id;
    byId("location-name").value = location.name || "";
    byId("location-zone").value = location.zone || "";
    byId("location-aisle").value = location.aisle || "";
    byId("location-rack").value = location.rack || "";
    byId("location-level").value = location.level || "";
    byId("location-bin").value = location.bin || "";
    byId("location-capacity").value = Number(location.capacity_units || 1);
    byId("location-travel-rank").value = Math.max(1, Number(location.travel_rank || 1));
    byId("location-abc-classes").value = (location.abc_classes || ["A", "B", "C"]).join(",");
    byId("save-location").textContent = "حفظ التعديلات";
    byId("cancel-location-edit").classList.remove("hidden");
    updateLocationFieldVisibility();
    byId("location-form").scrollIntoView?.({ behavior: "smooth", block: "start" });
}

function clearLocationEdit() {
    byId("location-form").reset();
    byId("location-id").value = "";
    byId("location-capacity").value = "100";
    byId("location-travel-rank").value = "1";
    byId("location-abc-classes").value = "A";
    byId("save-location").textContent = "حفظ المكان";
    byId("cancel-location-edit").classList.add("hidden");
    updateLocationFieldVisibility();
}

function newLocationId() {
    let locationId = "";
    do {
        locationId = `LOC-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
    } while (state.locations.some((location) => location.location_id === locationId));
    return locationId;
}

function updateFixedLocationOptions() {
    const select = byId("product-fixed-location");
    const current = select.value;
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "بدون مكان ثابت";
    const options = state.locations
        .filter((location) => location.location_type === "STORAGE" && location.active !== false)
        .map((location) => {
            const option = document.createElement("option");
            option.value = location.location_id;
            option.textContent = storageLocationName(location);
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
        emptyTable(tbody, 9, query ? "لا توجد صناديق مطابقة" : "لم يتم استلام صناديق بعد");
    } else {
        tbody.replaceChildren(
            ...units.map((unit) => {
                const product = state.products.find((item) => item.sku === unit.sku);
                const purchasePrice = Number(
                    unit.purchase_price_per_box
                    ?? product?.purchase_price_per_box
                    ?? 0,
                );
                const sellingPrice = Number(
                    unit.selling_price_per_box
                    ?? product?.selling_price_per_box
                    ?? 0,
                );
                const moveButton = document.createElement("button");
                moveButton.type = "button";
                moveButton.className = "button button-secondary button-small";
                moveButton.textContent = "نقل مكان";
                const canMove = Number(unit.quantity || 0) > 0
                    && !["SHIPPED", "EMPTY"].includes(unit.status);
                moveButton.disabled = !canMove;
                if (canMove) {
                    moveButton.addEventListener("click", () => prepareRelocation(unit.unit_id));
                }
                return tableRow([
                    unit.unit_id,
                    unit.sku,
                    number(unit.quantity),
                    money(purchasePrice),
                    money(sellingPrice),
                    money(sellingPrice - purchasePrice),
                    statusBadge(unit.status),
                    storageLocationLabel(unit.location_id),
                    moveButton,
                ]);
            }),
        );
    }
    const historyBody = byId("inventory-history-table-body");
    if (!state.inventoryHistory.length) {
        emptyTable(historyBody, 10, "لا توجد حركات مخزون حتى الآن");
    } else {
        historyBody.replaceChildren(
            ...state.inventoryHistory.map((item) =>
            tableRow([
                formatDate(item.occurred_at),
                badge(movementLabels[item.operation_type] || item.operation_type, "neutral"),
                item.unit_id,
                item.sku,
                number(item.quantity),
                money(item.purchase_price_per_box),
                money(item.selling_price_per_box),
                number(item.balance_after),
                item.operator_id || "غير مسجل",
                item.reason || "—",
            ]),
            ),
        );
    }
    renderInventoryByLocation();
}

function storageLocationLabel(locationId) {
    const location = state.locations.find((item) => item.location_id === locationId);
    return location ? storageLocationName(location) : (locationId || "لم يحدد بعد");
}

function updateRelocationLocationOptions() {
    const select = byId("relocation-target-location");
    if (!select) return;
    const current = select.value;
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "اختر المكان الجديد";
    const options = state.locations
        .filter((location) => location.location_type === "STORAGE" && location.active !== false)
        .sort((a, b) => storageLocationName(a).localeCompare(storageLocationName(b)))
        .map((location) => {
            const option = document.createElement("option");
            option.value = location.location_id;
            option.textContent = storageLocationName(location);
            return option;
        });
    select.replaceChildren(placeholder, ...options);
    if (current && options.some((option) => option.value === current)) select.value = current;
}

function prepareRelocation(unitId) {
    const unit = state.stockUnits.find((item) => item.unit_id === unitId);
    const resultBox = byId("relocation-result");
    if (!unit || Number(unit.quantity || 0) <= 0 || ["SHIPPED", "EMPTY"].includes(unit.status)) {
        resultBox.className = "result-box error";
        resultBox.textContent = "اختر صندوقا موجودا داخل المخزن لنقل مكانه";
        resultBox.classList.remove("hidden");
        return;
    }
    state.relocationUnitId = unit.unit_id;
    byId("relocation-box-input").value = unit.unit_id;
    byId("relocation-current-location").value = storageLocationLabel(unit.location_id);
    updateRelocationLocationOptions();
    byId("relocation-target-location").value = "";
    byId("relocation-reason").value = "";
    resultBox.classList.add("hidden");
    byId("relocation-target-location").focus();
    byId("relocation-form").closest(".relocation-panel")?.scrollIntoView?.({
        behavior: "smooth",
        block: "center",
    });
}

async function resolveRelocationBox() {
    const value = byId("relocation-box-input").value.trim();
    const resultBox = byId("relocation-result");
    if (!value) {
        resultBox.className = "result-box error";
        resultBox.textContent = "امسح QR الصندوق او اكتب كوده اولا";
        resultBox.classList.remove("hidden");
        return;
    }
    try {
        const result = await api("/api/scan/resolve", {
            method: "POST",
            body: { qr_code: value },
        });
        prepareRelocation(result.entity_id);
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    }
}

async function submitRelocation(event) {
    event.preventDefault();
    const resultBox = byId("relocation-result");
    const button = byId("confirm-relocation");
    if (!state.relocationUnitId) {
        resultBox.className = "result-box error";
        resultBox.textContent = "اقرأ الصندوق اولا ثم اختر المكان الجديد";
        resultBox.classList.remove("hidden");
        return;
    }
    const toLocationId = byId("relocation-target-location").value;
    if (!toLocationId) {
        resultBox.className = "result-box error";
        resultBox.textContent = "اختر المكان الجديد";
        resultBox.classList.remove("hidden");
        return;
    }
    button.disabled = true;
    button.textContent = "جار النقل";
    try {
        const result = await api("/api/box-relocations", {
            method: "POST",
            body: {
                unit_id: state.relocationUnitId,
                to_location_id: toLocationId,
                operation_id: state.scanCycleOperationId || newOperationId(),
                reason: byId("relocation-reason").value.trim(),
            },
        });
        resultBox.className = "result-box success";
        resultBox.textContent = `${result.message} الكمية لم تتغير.`;
        resultBox.classList.remove("hidden");
        toast("تم نقل الصندوق", "success");
        await loadAll({ force: true });
        state.relocationUnitId = "";
        byId("relocation-box-input").value = "";
        byId("relocation-current-location").value = "";
        byId("relocation-target-location").value = "";
        byId("relocation-reason").value = "";
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "تأكيد نقل الصندوق";
    }
}

function updateInventoryLocationOptions() {
    const select = byId("inventory-location-filter");
    const current = select.value;
    const allOption = document.createElement("option");
    allOption.value = "";
    allOption.textContent = "كل اماكن التخزين";
    const locationIdsWithStock = new Set(
        state.stockUnits
            .filter((unit) => Number(unit.quantity || 0) > 0 && !["SHIPPED", "EMPTY"].includes(unit.status))
            .map((unit) => unit.location_id)
            .filter(Boolean),
    );
    const knownLocations = new Map(state.locations.map((location) => [location.location_id, location]));
    const locationIds = new Set([
        ...state.locations
            .filter((location) => location.active !== false)
            .map((location) => location.location_id),
        ...locationIdsWithStock,
    ]);
    const options = [...locationIds]
        .sort()
        .map((locationId) => {
            const location = knownLocations.get(locationId);
            const option = document.createElement("option");
            option.value = locationId;
            option.textContent = location ? storageLocationName(location) : locationId;
            return option;
        });
    select.replaceChildren(allOption, ...options);
    if (current && locationIds.has(current)) select.value = current;
}

function renderInventoryByLocation() {
    const selectedLocation = byId("inventory-location-filter").value;
    const productNames = new Map(state.products.map((product) => [product.sku, product.name]));
    const locationNames = new Map(
        state.locations.map((location) => [
            location.location_id,
            storageLocationName(location),
        ]),
    );
    const grouped = new Map();
    state.stockUnits
        .filter((unit) => (
            Number(unit.quantity || 0) > 0
            && !["SHIPPED", "EMPTY"].includes(unit.status)
            && (!selectedLocation || unit.location_id === selectedLocation)
        ))
        .forEach((unit) => {
            const locationId = unit.location_id || "UNASSIGNED";
            const key = `${locationId}\u0000${unit.sku}`;
            const current = grouped.get(key) || {
                locationId,
                sku: unit.sku,
                boxes: 0,
                quantity: 0,
            };
            current.boxes += 1;
            current.quantity += Number(unit.quantity || 0);
            grouped.set(key, current);
        });

    const rows = [...grouped.values()].sort((a, b) => (
        a.locationId.localeCompare(b.locationId) || a.sku.localeCompare(b.sku)
    ));
    const tbody = byId("inventory-by-location-body");
    if (!rows.length) {
        emptyTable(tbody, 5, selectedLocation ? "لا يوجد مخزون في هذا المكان" : "لا يوجد مخزون في الاماكن حاليا");
    } else {
        tbody.replaceChildren(
            ...rows.map((row) => tableRow([
                locationNames.get(row.locationId) || row.locationId,
                row.sku,
                productNames.get(row.sku) || row.sku,
                number(row.boxes),
                number(row.quantity),
            ])),
        );
    }
    const totalBoxes = rows.reduce((total, row) => total + row.boxes, 0);
    const totalUnits = rows.reduce((total, row) => total + row.quantity, 0);
    const productCount = new Set(rows.map((row) => row.sku)).size;
    setText(
        "inventory-location-summary",
        rows.length
            ? `${number(productCount)} منتج · ${number(totalBoxes)} صندوق · ${number(totalUnits)} قطعة`
            : (selectedLocation ? "لا يوجد مخزون في هذا المكان" : "لا يوجد مخزون في الاماكن حاليا"),
    );
}

function updateQrProducts() {
    const select = byId("qr-batch-product");
    const current = select.value;
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = state.products.length ? "اختر منتجا" : "اضف منتجا اولا";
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

async function loadAll({ force = false } = {}) {
    if (state.refreshInFlight || !state.appStarted) return false;
    if (
        !force
        && state.dashboard
        && Date.now() - state.lastRefreshAt < REFRESH_POLICY.minimumAgeMs
    ) {
        return true;
    }
    state.refreshInFlight = true;
    let loaded = false;
    try {
        const dashboard = await api("/api/dashboard?include_records=1");
        const records = dashboard.records || {};
        state.products = records.products || [];
        state.locations = records.locations || [];
        state.stockUnits = records.stock_units || [];
        state.inventoryHistory = (
            records.inventory_history
            || dashboard.recent_inventory_history
            || []
        );
        renderDashboard(dashboard);
        updateInventoryLocationOptions();
        updateRelocationLocationOptions();
        renderProducts();
        renderLocations();
        renderInventory();
        updateQrProducts();
        updateFixedLocationOptions();
        state.lastRefreshAt = Date.now();
        loaded = true;
    } catch (error) {
        if (error.payload?.error === "UNAUTHENTICATED") {
            showLogin("انتهت الجلسة سجل الدخول مرة اخرى");
        } else {
            toast(error.message, "error");
        }
    } finally {
        state.refreshInFlight = false;
    }
    return loaded;
}

async function refreshAllFromButton() {
    const button = byId("refresh-all");
    if (state.refreshInFlight) {
        toast("التحديث جار بالفعل", "error");
        return;
    }

    const originalText = button.textContent;
    button.disabled = true;
    button.textContent = "جار التحديث...";
    try {
        const loaded = await loadAll({ force: true });
        if (loaded) toast("تم تحديث بيانات المخزن", "success");
    } finally {
        button.disabled = false;
        button.textContent = originalText;
    }
}

function renderLanguageSensitiveState() {
    if (!state.appStarted) {
        window.WMSI18n?.refresh();
        return;
    }
    if (state.currentUser) {
        setText("current-role", state.currentUser.role === "admin" ? "مدير" : "عامل");
    }
    if (state.settings) renderSettings(state.settings);
    if (state.dashboard) renderDashboard(state.dashboard);
    renderProducts();
    renderLocations();
    updateInventoryLocationOptions();
    updateRelocationLocationOptions();
    renderInventory();
    updateQrProducts();
    updateFixedLocationOptions();
    updateProductPricePreview();
    updateQrSummary();
    renderActiveOperationLanguage();
    if (state.users.length) renderUsers();
    window.WMSI18n?.refresh();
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
    setText("current-role", user.role === "admin" ? "مدير" : "عامل");
    const userMenu = byId("user-menu");
    userMenu.querySelector(".user-avatar").textContent = user.username.slice(0, 1).toUpperCase();
    byId("logout-button").classList.toggle("hidden", !authRequired);
    applyUserPermissions();
    selectOperation("IN", { open: false });
    showView("dashboard");
    await loadAll({ force: true });
}

async function initializeAuth() {
    try {
        const status = await api("/api/auth/status");
        state.authRequired = Boolean(status.auth_required);
        if (!state.authRequired) {
            await showApplication(
                { username: "مدير المخزن", role: "admin" },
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
        showLogin("تعذر فتح المخزن حاول تحديث الصفحة");
    }
}

async function submitLogin(event) {
    event.preventDefault();
    const button = byId("login-button");
    const result = byId("login-result");
    button.disabled = true;
    button.textContent = "جار تسجيل الدخول";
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
        button.textContent = "تسجيل الدخول";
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

function renderUsers() {
    const tbody = byId("users-table-body");
    if (!state.users.length) {
        emptyTable(tbody, 3, "لا يوجد مستخدمون");
        return;
    }
    tbody.replaceChildren(
        ...state.users.map((user) =>
            tableRow([
                user.username,
                badge(user.role === "admin" ? "مدير" : "عامل", "neutral"),
                badge(user.active === false ? "موقوف" : "نشط", user.active === false ? "warning" : "success"),
            ]),
        ),
    );
}

async function loadUsers() {
    if (state.currentUser?.role !== "admin") return;
    const tbody = byId("users-table-body");
    try {
        const result = await api("/api/users");
        state.users = result.users || [];
        renderUsers();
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
    button.textContent = "جار الانشاء";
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
        resultBox.textContent = `تم انشاء المستخدم ${result.username}`;
        resultBox.classList.remove("hidden");
        form.reset();
        await loadUsers();
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "انشاء المستخدم";
    }
}

function operationEntityQuantity(entity) {
    if (entity?.quantity !== undefined) return Number(entity.quantity);
    return Number(entity?.units_per_box || 0);
}

function operationEntityTrackingType(entity) {
    return String(entity?.tracking_type || "CONTAINER").trim().toUpperCase();
}

function operationEntityCapacityFootprint(entity) {
    const quantity = operationEntityQuantity(entity);
    if (quantity <= 0) return 0;
    return ["CONTAINER", "SERIAL"].includes(operationEntityTrackingType(entity))
        ? 1
        : quantity;
}

function locationRemainingBoxes(location) {
    const capacity = Number(location?.capacity_units || 0);
    if (capacity <= 0) return Number.POSITIVE_INFINITY;
    return Math.max(0, capacity - Number(location?.current_units || 0));
}

function operationLocationCanFit(location, entity) {
    return locationRemainingBoxes(location) + 0.0001 >= operationEntityCapacityFootprint(entity);
}

function suggestedOperationLocation(entity, locations) {
    if (!locations.length) return null;
    const product = state.products.find((item) => item.sku === entity?.sku) || {};
    const strategy = state.settings?.allocation_strategy || "DYNAMIC_RANDOM";
    let candidates = locations.filter((location) => operationLocationCanFit(location, entity));
    if (!candidates.length) return null;

    if (strategy === "FIXED_SLOTTING") {
        return candidates.find((location) => location.location_id === product.fixed_location_id) || null;
    }
    if (strategy === "ABC_SLOTTING") {
        const abcClass = product.abc_class || "C";
        const compatible = candidates.filter((location) => (
            location.abc_classes || ["A", "B", "C"]
        ).includes(abcClass));
        candidates = compatible.length ? compatible : candidates;
        return [...candidates].sort((left, right) => (
            Number(left.travel_rank || 999999) - Number(right.travel_rank || 999999)
        ))[0];
    }
    if (strategy === "NEAREST_AVAILABLE") {
        return [...candidates].sort((left, right) => (
            Number(left.travel_rank || 999999) - Number(right.travel_rank || 999999)
        ))[0];
    }
    return [...candidates].sort((left, right) => (
        locationRemainingBoxes(right) - locationRemainingBoxes(left)
        || Number(left.travel_rank || 999999) - Number(right.travel_rank || 999999)
    ))[0];
}

function updateOperationLocationOptions(entity) {
    const field = byId("operation-location-field");
    const select = byId("operation-location");
    const help = byId("operation-location-help");
    const needsLocation = ["IN", "RETURN"].includes(state.activeOperation);
    field.classList.toggle("hidden", !needsLocation);
    if (!needsLocation) {
        select.replaceChildren();
        return;
    }

    const locations = state.locations
        .filter((location) => location.location_type === "STORAGE" && location.active !== false)
        .sort((left, right) => (
            Number(left.travel_rank || 999999) - Number(right.travel_rank || 999999)
            || storageLocationName(left).localeCompare(storageLocationName(right))
        ));
    const suggestion = suggestedOperationLocation(entity, locations);
    const hasAvailableLocation = locations.some((location) => operationLocationCanFit(location, entity));
    const automatic = document.createElement("option");
    automatic.value = "";
    automatic.textContent = hasAvailableLocation
        ? "اختيار تلقائي حسب إعدادات المخزن"
        : "اختيار تلقائي — لا يوجد مكان متاح حاليا";

    const options = locations.map((location) => {
        const option = document.createElement("option");
        const used = Number(location.current_units || 0);
        const capacity = Number(location.capacity_units || 0);
        const full = !operationLocationCanFit(location, entity);
        option.value = location.location_id;
        option.disabled = full;
        const capacityText = capacity > 0
            ? `${number(used)} من ${number(capacity)} صندوق`
            : `${number(used)} صندوق — سعة غير محدودة`;
        option.textContent = `${storageLocationName(location)} — ${capacityText}${full ? " — ممتلئ" : ""}`;
        return option;
    });
    select.replaceChildren(automatic, ...options);
    if (suggestion) select.value = suggestion.location_id;
    help.textContent = suggestion
        ? `المكان المقترح محدد تلقائيا ويمكنك تغييره. الصندوق يشغل مكانا واحدا مهما كان بداخله ${number(operationEntityQuantity(entity))} قطعة.`
        : (hasAvailableLocation
            ? `اختر المكان الذي تريده. الصندوق يشغل مكانا واحدا مهما كان بداخله ${number(operationEntityQuantity(entity))} قطعة.`
            : "لا يوجد مكان به سعة كافية حاليا. يمكن تسجيل الصندوق في الاستلام ثم نقله لاحقا.");
}

function validateScannedBox(entity) {
    const status = entity?.status;
    if (state.activeOperation === "IN" && status !== "GENERATED") {
        return status === "SHIPPED"
            ? "هذا الصندوق خارج المخزن استخدم المرتجع وسجل السبب"
            : "هذا الصندوق داخل المخزن بالفعل";
    }
    if (state.activeOperation === "OUT") {
        if (status === "SHIPPED" || status === "EMPTY" || operationEntityQuantity(entity) <= 0) {
            return "هذا الصندوق خارج المخزن بالفعل";
        }
        if (status === "GENERATED") {
            return "هذا الصندوق لم يدخل المخزن بعد";
        }
    }
    if (state.activeOperation === "RETURN" && status !== "SHIPPED") {
        return "هذا الصندوق داخل المخزن بالفعل";
    }
    return "";
}

function resetOperation({ keepResult = false } = {}) {
    state.scanned = null;
    state.scanSource = "";
    byId("scan-input").value = "";
    byId("retrieve-reason").value = "";
    byId("operation-placeholder").classList.remove("hidden");
    byId("operation-details").classList.add("hidden");
    byId("operation-location-field").classList.add("hidden");
    byId("operation-location").replaceChildren();
    if (!keepResult) byId("operation-result").classList.add("hidden");
    const button = byId("confirm-operation");
    const needsConfirmation = ["IN", "RETURN"].includes(state.activeOperation);
    button.classList.toggle("hidden", !needsConfirmation);
    button.disabled = false;
    button.textContent = operations[state.activeOperation].confirm;
    updateScannerButtons();
}

function selectOperation(operationType, { open = true } = {}) {
    if (!operations[operationType]) return;
    state.activeOperation = operationType;
    state.lastScanValue = "";
    state.lastScanAt = 0;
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

function renderActiveOperationLanguage() {
    const operation = operations[state.activeOperation];
    if (!operation) return;
    setText("active-operation-title", operation.title);
    setText("active-operation-help", operation.help);
    const button = byId("confirm-operation");
    if (!button.disabled) button.textContent = operation.confirm;
    if (!state.scanned) return;
    const entity = state.scanned.entity || {};
    const product = state.products.find((item) => item.sku === entity.sku);
    const quantity = entity.status === "SHIPPED" && product
        ? Number(product.units_per_box || 0)
        : operationEntityQuantity(entity);
    setText("scan-box-id", state.scanned.entity_id);
    setText("scan-product", product ? `${entity.sku} — ${product.name}` : entity.sku);
    setText("scan-quantity", `${number(quantity)} قطعة`);
    setText("scan-status", statusLabels[entity.status] || entity.status || "غير معروف");
    setText("scan-location", entity.location_id || "لم يحدد بعد");
    updateOperationLocationOptions(entity);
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
        showOperationError("امسح QR صندوق وليس كود منتج او مكان");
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
    setText("scan-quantity", `${number(quantity)} قطعة`);
    setText("scan-status", statusLabels[entity.status] || entity.status || "غير معروف");
    setText("scan-location", entity.location_id || "لم يحدد بعد");
    updateOperationLocationOptions(entity);
    byId("operation-placeholder").classList.add("hidden");
    byId("operation-details").classList.remove("hidden");
    byId("operation-result").classList.add("hidden");
    const button = byId("confirm-operation");
    const needsConfirmation = ["IN", "RETURN"].includes(state.activeOperation);
    button.classList.toggle("hidden", !needsConfirmation);
    button.disabled = false;
    button.textContent = operations[state.activeOperation].confirm;
    return true;
}

async function resolveScanValue(
    value,
    { autoCommit = false, source = "MANUAL_SCANNER" } = {},
) {
    const normalized = String(value || "").trim();
    if (!normalized) {
        showOperationError("امسح QR او اكتب كود الصندوق اولا");
        return false;
    }
    try {
        const result = await api("/api/scan/resolve", {
            method: "POST",
            body: { qr_code: normalized },
            retryTransient: true,
        });
        const accepted = applyScannedBox(result);
        if (accepted) state.scanSource = source;
        if (
            accepted
            && (
                state.activeOperation === "OUT"
                || (autoCommit && state.activeOperation === "IN")
            )
        ) {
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
    const resolved = await resolveScanValue(
        byId("scan-input").value,
        { source: "MANUAL_SCANNER" },
    );
    if (resolved) byId("scan-input").value = "";
}

function newOperationId() {
    const random = Math.random().toString(16).slice(2, 10).toUpperCase();
    return `UI-${Date.now()}-${random}`;
}

async function confirmOperation() {
    if (!state.scanned) {
        showOperationError("امسح الصندوق اولا");
        return;
    }
    const button = byId("confirm-operation");
    const body = {
        operation_type: state.activeOperation,
        unit_id: state.scanned.entity_id,
        operation_id: state.scanCycleOperationId || newOperationId(),
        source: state.scanSource || "DASHBOARD",
    };
    if (["IN", "RETURN"].includes(state.activeOperation)) {
        const locationId = byId("operation-location").value;
        if (locationId) body.to_location_id = locationId;
    }
    if (state.activeOperation === "RETURN") {
        const reason = byId("retrieve-reason").value.trim();
        if (!reason) {
            showOperationError("اكتب سبب المرتجع");
            return;
        }
        body.reason = reason;
    }
    button.disabled = true;
    button.textContent = "جار التسجيل";
    try {
        const result = await api("/api/simple-operations", {
            method: "POST",
            body,
            retryTransient: true,
        });
        const resultBox = byId("operation-result");
        const placementWarning = result.placement && result.placement.stored === false;
        resultBox.className = `result-box ${placementWarning ? "warning" : "success"}`;
        const placementDetail = result.placement?.stored
            ? ` طريقة التوزيع ${strategyLabels[result.placement.strategy] || result.placement.strategy}`
            : "";
        const nextScanHint = window.wmsLanguage === "en"
            ? " Press Start camera to scan the next box."
            : " اضغط تشغيل الكاميرا لمسح الصندوق التالي.";
        resultBox.textContent = `${result.message}${placementDetail}${nextScanHint}`;
        resultBox.classList.remove("hidden");
        button.textContent = "تم";
        toast(result.message, placementWarning ? "error" : "success");
        await loadAll({ force: true });
        resetOperation({ keepResult: true });
        byId("scan-input").focus();
    } catch (error) {
        showOperationError(error.message);
        button.disabled = false;
        button.textContent = operations[state.activeOperation].confirm;
    }
}

function updateProductPricePreview() {
    const unitsPerBox = Math.max(1, Number(byId("product-units-per-box").value || 1));
    const purchasePerBox = Math.max(
        0,
        Number(byId("product-purchase-price-per-box").value || 0),
    );
    const sellingPerBox = Math.max(
        0,
        Number(byId("product-selling-price-per-box").value || 0),
    );
    const profitPerBox = sellingPerBox - purchasePerBox;
    const margin = sellingPerBox > 0 ? (profitPerBox / sellingPerBox) * 100 : 0;
    const purchasePerUnit = purchasePerBox / unitsPerBox;
    const sellingPerUnit = sellingPerBox / unitsPerBox;
    setText(
        "product-price-preview",
        `ربح الصندوق ${money(profitPerBox)} وهامش الربح ${number(margin)}% · سعر القطعة محسوب داخليا شراء ${money(purchasePerUnit)} وبيع ${money(sellingPerUnit)}`,
    );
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
                purchase_price_per_box: Number(
                    byId("product-purchase-price-per-box").value,
                ),
                selling_price_per_box: Number(
                    byId("product-selling-price-per-box").value,
                ),
                safety_stock: Number(byId("product-safety-stock").value),
                lead_time_days: Number(byId("product-lead-time").value),
                fixed_location_id: byId("product-fixed-location").value,
            },
        });
        resultBox.className = "result-box success";
        resultBox.textContent = `تم حفظ ${response.product.name} ويمكنك الآن انشاء ملصقات الصناديق`;
        resultBox.classList.remove("hidden");
        const savedSku = response.product.sku;
        clearProductEdit();
        await loadAll({ force: true });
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
        setText("qr-batch-summary", "اختر المنتج واكتب عدد الصناديق");
        return;
    }
    const unitsPerBox = Number(product.units_per_box || 1);
    setText(
        "qr-batch-summary",
        `${number(count)} ملصق صندوق مختلف × ${number(unitsPerBox)} قطعة = ${number(count * unitsPerBox)} قطعة اجمالا`,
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
        resultBox.textContent = "اختر المنتج واكتب عددا صحيحا من 1 الى 5000";
        resultBox.classList.remove("hidden");
        return;
    }
    button.disabled = true;
    button.textContent = "جار انشاء الملصقات";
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
        resultBox.textContent = `تم انشاء وتحميل ${number(count)} ملصق QR مختلف`;
        resultBox.classList.remove("hidden");
        toast("تم تحميل دفعة ملصقات QR", "success");
        await loadAll({ force: true });
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "انشاء وتحميل";
    }
}

async function saveLocation(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = byId("save-location");
    const resultBox = byId("location-result");
    button.disabled = true;
    button.textContent = "جار الحفظ";
    try {
        const travelRank = Math.max(1, Number(byId("location-travel-rank").value || 1));
        const locationId = byId("location-id").value || newLocationId();
        const result = await api("/api/locations", {
            method: "POST",
            body: {
                location_id: locationId,
                name: byId("location-name").value,
                location_type: "STORAGE",
                zone: byId("location-zone").value,
                aisle: byId("location-aisle").value,
                rack: byId("location-rack").value,
                level: byId("location-level").value,
                bin: byId("location-bin").value,
                capacity_units: Number(byId("location-capacity").value),
                travel_rank: travelRank,
                abc_classes: automaticClassesForRank(travelRank),
                active: true,
            },
        });
        resultBox.className = "result-box success";
        resultBox.textContent = "تم حفظ المكان";
        resultBox.classList.remove("hidden");
        clearLocationEdit();
        await loadAll({ force: true });
        toast("تم حفظ مكان التخزين", "success");
    } catch (error) {
        resultBox.className = "result-box error";
        resultBox.textContent = error.message;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = byId("location-id").value ? "حفظ التعديلات" : "حفظ المكان";
    }
}

async function loadSettingsPage({ force = false } = {}) {
    const resultBox = byId("settings-result");
    if (!force && state.settings) {
        renderSettings(state.settings);
        resultBox.classList.add("hidden");
        return;
    }
    try {
        const loaded = await loadAll({ force: true });
        if (!loaded) return;
        renderSettings(state.settings);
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
        resultBox.textContent = "اختر شكل اماكن التخزين وطريقة توزيع الصناديق";
        resultBox.classList.remove("hidden");
        return;
    }
    const locationStructure = locationStructureFromForm();
    const generatedCount = locationStructure.reduce(
        (value, level) => value * Math.max(1, Number(level.count || 1)),
        1,
    );
    if (
        locationStructure.some((level) => !level.label)
        || generatedCount > 500
    ) {
        resultBox.className = "result-box error";
        resultBox.textContent = generatedCount > 500
            ? "قلل الاعداد لان الحد الاقصى 500 مكان في المرة الواحدة"
            : "اكتب اسم كل جزء في عنوان المكان";
        resultBox.classList.remove("hidden");
        return;
    }
    button.disabled = true;
    button.textContent = "جار الحفظ";
    try {
        const result = await api("/api/settings", {
            method: "POST",
            body: {
                warehouse_name: byId("setting-name").value,
                layout_type: "CUSTOM",
                allocation_strategy: allocation.value,
                location_structure: locationStructure,
                default_location_capacity: Number(byId("default-location-capacity").value),
            },
        });
        renderSettings(result.settings);
        resultBox.className = "result-box success";
        const generation = result.location_generation || {};
        const english = window.wmsLanguage === "en";
        resultBox.textContent = generation.kept_with_stock
            ? (
                english
                    ? `Layout saved with ${number(generation.total)} locations. ${number(generation.kept_with_stock)} previous locations were kept because they still contain boxes.`
                    : `تم حفظ التقسيم وانشاء ${number(generation.total)} مكان والاحتفاظ ب ${number(generation.kept_with_stock)} مكان قديم لوجود صناديق داخله`
            )
            : (
                english
                    ? `Layout saved and ${number(generation.total || generatedCount)} storage locations are ready.`
                    : `تم حفظ التقسيم وتجهيز ${number(generation.total || generatedCount)} مكان تخزين`
            );
        resultBox.classList.remove("hidden");
        toast("تم حفظ اعدادات المخزن", "success");
        await loadAll({ force: true });
    } catch (error) {
        resultBox.className = "result-box error";
        const locations = error.payload?.details?.locations || [];
        const details = locations.length
            ? ` حدث هذه الاماكن اولا ${locations.map((item) => item.location_id).join(", ")}`
            : "";
        resultBox.textContent = `${error.message}${details}`;
        resultBox.classList.remove("hidden");
    } finally {
        button.disabled = false;
        button.textContent = "حفظ اعدادات المخزن";
    }
}

function updateScannerButtons() {
    const startButton = byId("start-scanner");
    const stopButton = byId("stop-scanner");
    if (!startButton || !stopButton) return;
    const awaitingConfirmation = (
        ["IN", "RETURN"].includes(state.activeOperation)
        && Boolean(state.scanned)
    );
    startButton.disabled = (
        Boolean(state.scanner)
        || state.scannerStarting
        || state.scannerBusy
        || awaitingConfirmation
    );
    stopButton.disabled = !state.scanner && !state.scannerStarting;
}

function forceStopReaderMedia() {
    const reader = byId("reader");
    if (!reader) return;
    reader.querySelectorAll("video").forEach((video) => {
        try {
            video.pause();
        } catch {
            // Ignore browser-specific pause errors.
        }
        const stream = video.srcObject;
        if (stream && typeof stream.getTracks === "function") {
            stream.getTracks().forEach((track) => {
                try {
                    track.stop();
                } catch {
                    // The track may already be stopped.
                }
            });
        }
        try {
            video.srcObject = null;
            video.removeAttribute("src");
        } catch {
            // The element is about to be removed anyway.
        }
    });
}

async function closeScannerInstance(scanner) {
    forceStopReaderMedia();
    if (!scanner) return;
    try {
        scanner.pause?.(true);
    } catch {
        // It may already be stopped or still starting.
    }
    try {
        await scanner.stop();
    } catch {
        // stop() throws when the camera was already closed; tracks are already stopped above.
    }
    try {
        await Promise.resolve(scanner.clear());
    } catch {
        // The reader will be cleared below.
    }
    forceStopReaderMedia();
}

async function stopScanner({ preserveOperationId = false } = {}) {
    if (state.scanReleaseTimer) {
        window.clearInterval(state.scanReleaseTimer);
        state.scanReleaseTimer = null;
    }
    state.activeVisibleScan = "";
    state.lastScanSeenAt = 0;
    if (!preserveOperationId) state.scanCycleOperationId = "";

    state.scannerSession += 1;
    const scanner = state.scanner;
    state.scanner = null;
    state.scannerStarting = false;
    forceStopReaderMedia();
    updateScannerButtons();
    await closeScannerInstance(scanner);
    byId("reader").replaceChildren();
    updateScannerButtons();
}

async function onScanSuccess(decodedText) {
    const normalized = String(decodedText || "").trim();
    if (!normalized || !state.scanner) return;

    // This lock is set synchronously before the first await. Any additional
    // camera frame received while the same scan is being resolved is ignored.
    if (state.scannerBusy || (state.activeOperation === "RETURN" && state.scanned)) {
        return;
    }
    state.scannerBusy = true;
    state.activeVisibleScan = normalized;
    state.scanCycleOperationId = newOperationId();
    state.scannerSession += 1;
    const scanner = state.scanner;
    state.scanner = null;
    state.scannerStarting = false;

    // Shut the physical stream down synchronously before the first network
    // request. Any callback already queued after this point sees scanner=null
    // or scannerBusy=true and cannot submit a second operation.
    try {
        scanner.pause?.(true);
    } catch {
        // pause is best-effort; stopping the media tracks below is definitive.
    }
    forceStopReaderMedia();
    updateScannerButtons();

    try {
        await closeScannerInstance(scanner);
        byId("reader").replaceChildren();
        await resolveScanValue(
            normalized,
            { autoCommit: true, source: "CAMERA" },
        );
    } finally {
        state.scannerBusy = false;
        updateScannerButtons();
    }
}

async function startScanner() {
    if (
        state.scanner
        || state.scannerStarting
        || state.scannerBusy
        || (["IN", "RETURN"].includes(state.activeOperation) && state.scanned)
    ) return;
    if (typeof Html5Qrcode === "undefined") {
        showOperationError("الكاميرا غير متاحة استخدم قارئ USB او اكتب كود الصندوق");
        return;
    }
    if (!window.isSecureContext && !["localhost", "127.0.0.1"].includes(location.hostname)) {
        showOperationError("تشغيل الكاميرا على جهاز اخر يحتاج رابط HTTPS");
        return;
    }

    // A new button press starts a completely new physical scan cycle.
    state.activeVisibleScan = "";
    state.scanCycleOperationId = "";
    const session = ++state.scannerSession;
    state.scannerStarting = true;
    byId("reader").replaceChildren();
    const scanner = new Html5Qrcode(
        "reader",
        {
            formatsToSupport: [Html5QrcodeSupportedFormats.QR_CODE],
            verbose: false,
        },
    );
    state.scanner = scanner;
    updateScannerButtons();
    try {
        await scanner.start(
            { facingMode: "environment" },
            {
                fps: 20,
                qrbox: (width, height) => {
                    const size = Math.max(180, Math.floor(Math.min(width, height) * 0.72));
                    return { width: size, height: size };
                },
                aspectRatio: 1.333334,
            },
            onScanSuccess,
            () => {},
        );
        if (session !== state.scannerSession || state.scanner !== scanner) {
            await closeScannerInstance(scanner);
            return;
        }
    } catch (error) {
        if (state.scanner === scanner) state.scanner = null;
        forceStopReaderMedia();
        try {
            await Promise.resolve(scanner.clear());
        } catch {
            // Ignore cleanup errors after a failed camera start.
        }
        byId("reader").replaceChildren();
        showOperationError(
            error?.message?.includes("Permission")
                ? "اسمح للموقع باستخدام الكاميرا ثم حاول مرة اخرى"
                : "تعذر تشغيل الكاميرا استخدم قارئ USB او اكتب كود الصندوق",
        );
    } finally {
        if (session === state.scannerSession) state.scannerStarting = false;
        updateScannerButtons();
    }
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
    byId("cancel-product-edit").addEventListener("click", clearProductEdit);
    byId("qr-batch-form").addEventListener("submit", generateQrBatch);
    byId("qr-batch-product").addEventListener("change", updateQrSummary);
    byId("qr-batch-count").addEventListener("input", updateQrSummary);
    byId("product-units-per-box").addEventListener("input", updateProductPricePreview);
    byId("product-purchase-price-per-box").addEventListener("input", updateProductPricePreview);
    byId("product-selling-price-per-box").addEventListener("input", updateProductPricePreview);
    byId("inventory-search").addEventListener("input", renderInventory);
    byId("inventory-location-filter").addEventListener("change", renderInventoryByLocation);
    byId("resolve-relocation-box").addEventListener("click", () => void resolveRelocationBox());
    byId("relocation-box-input").addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
            event.preventDefault();
            void resolveRelocationBox();
        }
    });
    byId("relocation-form").addEventListener("submit", submitRelocation);
    byId("settings-form").addEventListener("submit", saveSettings);
    byId("location-form").addEventListener("submit", saveLocation);
    byId("cancel-location-edit").addEventListener("click", clearLocationEdit);
    byId("add-location-level").addEventListener("click", () => {
        byId("location-levels").append(createLocationLevelRow());
        updateLocationLevelNumbers();
        updateLocationGenerationSummary();
        window.WMSI18n?.refresh();
    });
    byId("default-location-capacity").addEventListener("input", updateLocationGenerationSummary);
    document.querySelectorAll('input[name="layout_type"]').forEach((input) => {
        input.addEventListener("change", updateLocationFieldVisibility);
    });
    byId("reload-settings").addEventListener("click", () => {
        void loadSettingsPage({ force: true });
    });
    byId("refresh-all").addEventListener("click", () => void refreshAllFromButton());
    byId("login-form").addEventListener("submit", submitLogin);
    byId("logout-button").addEventListener("click", logout);
    byId("user-form").addEventListener("submit", createUser);
}

window.addEventListener("wms:language-changed", renderLanguageSensitiveState);

document.addEventListener("DOMContentLoaded", async () => {
    registerEvents();
    updateScannerButtons();
    updateProductPricePreview();
    await initializeAuth();
    window.setInterval(() => {
        if (document.visibilityState === "visible") {
            void loadAll({ force: true });
        }
    }, REFRESH_POLICY.backgroundIntervalMs);

    document.addEventListener("visibilitychange", () => {
        if (
            document.visibilityState === "visible"
            && Date.now() - state.lastRefreshAt >= REFRESH_POLICY.resumeAfterMs
        ) {
            void loadAll({ force: true });
        }
    });

    window.addEventListener("storage", (event) => {
        if (
            event.key === DATA_CHANGED_STORAGE_KEY
            && document.visibilityState === "visible"
            && state.appStarted
        ) {
            void loadAll({ force: true });
        }
    });
});
