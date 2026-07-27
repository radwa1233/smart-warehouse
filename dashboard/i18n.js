"use strict";

/*
 * The dashboard is Arabic first.  English is not a machine translation: these
 * are the terms an operator would normally see in a warehouse system.
 */
(() => {
    const arToEn = {
        "المخزن الذكي": "Smart Warehouse",
        "دخول آمن لنظام المخزن": "Secure warehouse access",
        "اهلا بعودتك": "Welcome back",
        "سجل الدخول للمتابعة": "Sign in to continue",
        "استخدم حساب المخزن الذي حصلت عليه من المدير": "Use the warehouse account provided by your administrator.",
        "اسم المستخدم": "Username", "كلمة المرور": "Password", "تسجيل الدخول": "Sign in",
        "اللغة": "Language", "اختيار اللغة": "Choose language",
        "محتاج مساعدة؟": "Need help?", "ارقام الدعم": "Support numbers",
        "الذهاب للرئيسية": "Go to home", "جار الاتصال بالمخزن": "Connecting to warehouse", "جار الاتصال": "Connecting",
        "مستخدم محلي": "Local user", "مدير": "Administrator", "عامل": "Operator", "تسجيل الخروج": "Sign out",
        "القائمة الرئيسية": "Main navigation", "الرئيسية": "Home", "المنتجات و QR": "Products & QR",
        "المخزون": "Inventory", "اعدادات المخزن": "Warehouse settings", "المستخدمون": "Users",
        "العمليات السريعة": "Quick operations", "↻ تحديث": "↻ Refresh", "تحديث بيانات المخزن": "Refresh warehouse data",
        "دخول صندوق": "Box In", "استلام واضافة للمخزون": "Receive and add to inventory",
        "خروج صندوق": "Box Out", "صرف وخصم من المخزون": "Ship and deduct from inventory",
        "مرتجع": "Retrieve", "اعادة صندوق خرج من قبل مع تسجيل السبب": "Return a shipped box and record the reason",
        "القطع داخل المخزن": "Units in stock", "كل القطع الموجودة حاليا": "All units currently in the warehouse",
        "الصناديق داخل المخزن": "Boxes in warehouse", "عدد الصناديق الموجودة فعليا": "Boxes physically available",
        "المنتجات": "Products", "الاصناف المسجلة": "Registered SKUs",
        "تنبيهات المخزون": "Stock alerts", "منتجات تحتاج مراجعة الكمية": "Products that need a stock review",
        "ملخص المخزن": "Warehouse overview", "حالة المخزون والتخزين": "Stock and storage health",
        "عرض بسيط لما هو موجود وما يحتاج تدخل وما يجب تحسينه بعد ذلك": "A clear view of what is stored, what needs attention, and what to improve next.",
        "تحميل CSV": "Download CSV", "تحميل تقرير PDF": "Download PDF report", "التقييم العام": "Overall score",
        "لا توجد بيانات": "No data yet", "شكل التخزين —": "Storage layout —", "طريقة التوزيع —": "Placement method —",
        "جار تحليل اعدادات المخزن": "Analysing warehouse settings", "النظام يراجع السعة وحركة المنتجات واماكن الصناديق الحالية": "The system is reviewing capacity, product movement, and current box locations.",
        "السعة المستخدمة": "Space utilization", "الصناديق في المكان الصحيح": "Boxes in the right location",
        "منتجات كميتها كافية": "Products with sufficient stock", "الاولوية الحالية": "Current priority",
        "لا توجد مشكلة عاجلة": "No urgent issue", "لا توجد مشكلة سعة عاجلة": "No urgent capacity issue",
        "التحليل المالي": "Financial analysis", "قيمة المخزون والربح": "Inventory value and profit",
        "الحساب مبني على سعر كل صندوق وقت دخوله حتى لا تتغير الحركات القديمة عند تعديل السعر": "Calculations use the price recorded when each box entered, so past movements do not change when prices are updated.",
        "تكلفة المخزون الحالي": "Current inventory cost", "قيمة البيع المتوقعة": "Expected sales value",
        "الربح المتوقع": "Expected profit", "الربح المسجل من الخروج": "Recorded profit from Box Out",
        "كيف يتم حساب هذه الارقام؟": "How are these figures calculated?", "اجمالي القطع": "Total units",
        "كل القطع الموجودة حاليا بما فيها منطقة الاستلام": "All current units, including the receiving area.",
        "القطع المخزنة مقسومة على السعة التي ادخلتها للمواقع وليست بالمتر المربع": "Stored units divided by the capacity entered for locations; this is not square metres.",
        "تنبيه المخزون": "Stock alert", "الرصيد المتاح اقل من او يساوي نقطة اعادة الطلب": "Available stock is at or below the reorder point.",
        "المكان الصحيح": "Correct location", "خطة العمل": "Action plan", "ما الذي يحتاج تحسينه بعد ذلك؟": "What should be improved next?",
        "سعة الاماكن": "Location capacity", "القطع المخزنة في كل مكان": "Units stored in each location",
        "عرض جداول المخزن بالتفصيل": "Show detailed warehouse tables", "استخدام اماكن التخزين": "Storage location use",
        "المكان": "Location", "المستخدم من السعة": "Used / capacity", "نسبة الاستخدام": "Utilization", "المسافة": "Distance",
        "تخطيط المنتجات": "Product planning", "المنتج": "Product", "المتاح": "Available", "نقطة اعادة الطلب": "Reorder point", "المطلوب": "Action",
        "احدث النشاطات": "Latest activity", "اخر العمليات": "Recent operations", "الحركة": "Operation", "الصندوق": "Box", "الكمية": "Quantity", "المستخدم": "User", "الوقت": "Time",
        "العودة للرئيسية →": "← Back to home", "عملية موجهة": "Guided operation", "امسح QR الصندوق وسيتم تسجيل المنتج والكمية والمكان تلقائيا": "Scan the box QR. Product, quantity, and location will be recorded automatically.",
        "دخول": "Box In", "خروج": "Box Out", "امسح الصندوق": "Scan box", "قارئ QR او كود الصندوق": "QR scanner or box code",
        "امسح الكود او اكتبه ثم اضغط Enter": "Scan the code or type it, then press Enter.", "قراءة الكود": "Read code",
        "او استخدم كاميرا الجهاز وستعمل تلقائيا": "Or use this device camera; it starts automatically.", "تشغيل الكاميرا": "Start camera", "ايقاف": "Stop",
        "تعمل بكاميرا الموبايل او قارئ USB او كتابة كود الصندوق يدويا": "Works with a phone camera, USB scanner, or manual box-code entry.",
        "نتيجة القراءة": "Scan result", "في انتظار قراءة صندوق": "Waiting for a box scan", "بيانات الصندوق ستظهر هنا وتتم العملية تلقائيا": "Box details will appear here and the operation will be recorded automatically.",
        "تم التعرف على الصندوق": "Box identified", "الحالة الحالية": "Current status", "المكان الحالي": "Current location",
        "ما سبب المرتجع؟": "Why is this box being returned?", "مثال مرتجع عميل او رفض الاستلام": "Example: customer return or rejected delivery", "تسجيل المرتجع": "Record return",
        "اعداد مرة واحدة": "One-time setup", "المنتجات واكواد QR": "Products and QR labels",
        "اضف المنتج مرة واحدة ثم اختر عدد ملصقات الصناديق التي تحتاجها": "Add the product once, then choose how many box labels you need.",
        "بيانات المنتج": "Product details", "كود المنتج SKU": "Product SKU", "اسم المنتج": "Product name", "مثال مياه معدنية": "Example: Mineral Water",
        "عدد القطع الثابت داخل كل صندوق": "Fixed units in each box", "سعر شراء الصندوق": "Box purchase price", "سعر بيع الصندوق": "Box selling price",
        "مخزون الامان": "Safety stock", "مدة التوريد بالايام": "Supplier lead time (days)", "مكان التخزين الثابت": "Fixed storage location", "بدون مكان ثابت": "No fixed location",
        "يستخدم فقط مع نظام المكان الثابت والـQR يحتفظ بهوية الصندوق فقط لذلك يمكن تغيير المكان من Firebase بدون طباعة كود جديد": "Used only with fixed locations. The QR keeps the box identity only, so its location can change without printing a new code.",
        "حفظ المنتج": "Save product", "انشاء ملصقات الصناديق": "Generate box labels", "اختر المنتج": "Choose product", "اختر منتجا": "Choose a product",
        "عدد الصناديق واكواد QR": "Number of boxes and QR labels", "انشاء وتحميل": "Generate and download", "المنتجات المسجلة": "Registered products", "قائمة المنتجات": "Product list",
        "قطع بالصندوق": "Units / box", "شراء الصندوق": "Box cost", "بيع الصندوق": "Box price", "الربح": "Profit", "الملصقات": "Labels", "الرصيد الحالي": "Current stock", "المكان الثابت": "Fixed location", "تعديل": "Edit", "تعديل السعر": "Edit prices", "حفظ التعديلات": "Save changes", "الغاء تعديل المنتج": "Cancel product edit",
        "كل صندوق وكميته وحالته ومكانه في شاشة واحدة": "Every box, its quantity, status, and location in one view.", "بحث في المخزون": "Search inventory", "ابحث بكود الصندوق او المنتج": "Search by box code or product",
        "الحالة": "Status", "سجل المخزون": "Inventory history", "كل ما دخل وخرج وارتجع": "Everything received, shipped, and returned", "الرصيد بعدها": "Balance after", "السبب": "Reason",
        "اعداد بسيط": "Simple setup", "كيف يعمل مخزنك؟": "How does your warehouse work?", "اختر الوصف الاقرب لمخزنك وتغيير هذه الاعدادات لا يغير اي QR مطبوع": "Choose the closest description of your warehouse. Changing these settings never changes a printed QR.",
        "جاهز": "Ready", "اسم المخزن": "Warehouse name", "الاسم الذي سيظهر اعلى النظام": "The name shown at the top of the system", "المخزن الرئيسي": "Main warehouse",
        "كيف تسمي اماكن التخزين؟": "How do you name storage locations?", "مناطق فقط": "Zones only", "مثال منطقة A ومنطقة B": "Example: Zone A and Zone B",
        "ممر ورف وخانة": "Aisle, rack, and bin", "مثال ممر 1 ثم رف 2 ثم خانة 4": "Example: Aisle 1, Rack 2, Bin 4", "ارفف متعددة المستويات": "Multi-level racking", "ممر ورف ومستوى وخانة": "Aisle, rack, level, and bin", "تخزين ارضي": "Floor storage", "مناطق كبيرة بدون ارفف": "Large zones without racks",
        "كيف يختار النظام مكان كل صندوق؟": "How should the system place each box?", "الاسهل": "Easiest", "تلقائي ومرن": "Automatic and flexible", "يختار مكانا مناسبا تلقائيا حسب السعة": "Automatically chooses a suitable location based on capacity.", "اقرب مكان متاح": "Nearest available", "يقلل وقت ومسافة الحركة": "Reduces travel time and distance", "ABC حسب حركة المنتج": "Movement-based ABC", "المنتجات الاسرع حركة تبقى اقرب": "Fast-moving products stay closer", "مكان ثابت لكل منتج": "Fixed product locations", "لكل منتج مكان تخزين مخصص": "Each product has a dedicated storage location",
        "حفظ اعدادات المخزن": "Save warehouse settings", "الغاء التعديلات": "Cancel changes", "خريطة التخزين": "Storage map", "اضافة اماكن التخزين الحقيقية": "Add actual storage locations", "كود المكان": "Location code", "اسم المكان": "Location name", "المنطقة": "Zone", "الممر": "Aisle", "الرف": "Rack", "المستوى": "Level", "الخانة": "Bin", "السعة بعدد القطع": "Capacity in units", "ترتيب المسافة": "Distance rank", "فئات ABC المسموح بها": "Allowed ABC classes", "حفظ المكان": "Save location", "العنوان": "Address", "فئات ABC": "ABC classes",
        "للمدير فقط": "Administrators only", "مستخدمو المخزن": "Warehouse users", "انشئ حسابا لكل عامل حتى تسجل كل حركة باسم من نفذها": "Create an account for each operator so every operation records who performed it.", "انشاء مستخدم": "Create user", "الصلاحية": "Role", "عامل عمليات يومية": "Operator — daily operations", "مدير بصلاحيات كاملة": "Administrator — full access", "الحسابات المسجلة": "Registered accounts", "فريق العمل": "Team", "دعم المخزن الذكي": "Smart Warehouse Support"
    };

    const enToAr = Object.fromEntries(Object.entries(arToEn).map(([ar, en]) => [en, ar]));
    const languageKey = "smart-warehouse-language";
    let currentLanguage = localStorage.getItem(languageKey) === "en" ? "en" : "ar";

    function translate(text, language = currentLanguage) {
        if (typeof text !== "string") return text;
        return language === "en" ? (arToEn[text] || text) : (enToAr[text] || text);
    }

    function translateTextNode(node) {
        const raw = node.nodeValue;
        const leading = raw.match(/^\s*/)?.[0] || "";
        const trailing = raw.match(/\s*$/)?.[0] || "";
        const body = raw.trim();
        if (!body) return;
        const next = translate(body);
        if (next !== body) node.nodeValue = `${leading}${next}${trailing}`;
    }

    function translateTree(root = document.body) {
        if (!root) return;
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        const nodes = [];
        while (walker.nextNode()) nodes.push(walker.currentNode);
        nodes.forEach(translateTextNode);
        root.querySelectorAll?.("[placeholder], [title], [aria-label]").forEach((element) => {
            ["placeholder", "title", "aria-label"].forEach((attribute) => {
                const value = element.getAttribute(attribute);
                if (value) element.setAttribute(attribute, translate(value));
            });
        });
    }

    function applyLanguage(language) {
        currentLanguage = language === "en" ? "en" : "ar";
        localStorage.setItem(languageKey, currentLanguage);
        window.wmsLanguage = currentLanguage;
        document.documentElement.lang = currentLanguage;
        document.documentElement.dir = currentLanguage === "ar" ? "rtl" : "ltr";
        document.body.classList.toggle("language-en", currentLanguage === "en");
        document.querySelectorAll(".language-selector").forEach((select) => { select.value = currentLanguage; });
        translateTree();
    }

    window.WMSI18n = { translate, applyLanguage, get language() { return currentLanguage; } };

    document.addEventListener("DOMContentLoaded", () => {
        document.querySelectorAll(".language-selector").forEach((select) => {
            select.value = currentLanguage;
            select.addEventListener("change", () => applyLanguage(select.value));
        });
        applyLanguage(currentLanguage);
        new MutationObserver((records) => {
            records.forEach((record) => record.addedNodes.forEach((node) => {
                if (node.nodeType === Node.TEXT_NODE) translateTextNode(node);
                else if (node.nodeType === Node.ELEMENT_NODE) translateTree(node);
            }));
        }).observe(document.body, { childList: true, subtree: true });
    });
})();
