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
        "لا توجد بيانات": "No data yet", "ممتاز": "Excellent", "جيد": "Good", "يحتاج متابعة": "Needs attention", "حرج": "Critical", "شكل التخزين —": "Storage layout —", "طريقة التوزيع —": "Placement method —",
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
        "المخزون حسب المكان": "Inventory by location", "موجود ايه في كل مكان؟": "What is stored in each location?", "اختار مكانا لتعرف المنتجات الموجودة فيه وعدد الصناديق والقطع": "Choose a location to see its products, box count, and total units.", "مكان التخزين": "Storage location", "كل اماكن التخزين": "All storage locations", "لا يوجد مخزون في الاماكن حاليا": "There is currently no stock in any location.", "لا يوجد مخزون في هذا المكان": "There is no stock in this location.", "كود المنتج": "Product SKU", "اجمالي القطع": "Total units", "عدد الصناديق": "Box count",
        "الحالة": "Status", "سجل المخزون": "Inventory history", "كل ما دخل وخرج وارتجع": "Everything received, shipped, and returned", "الرصيد بعدها": "Balance after", "السبب": "Reason",
        "اعداد بسيط": "Simple setup", "كيف يعمل مخزنك؟": "How does your warehouse work?", "اختر الوصف الاقرب لمخزنك وتغيير هذه الاعدادات لا يغير اي QR مطبوع": "Choose the closest description of your warehouse. Changing these settings never changes a printed QR.",
        "جاهز": "Ready", "اسم المخزن": "Warehouse name", "الاسم الذي سيظهر اعلى النظام": "The name shown at the top of the system", "المخزن الرئيسي": "Main warehouse",
        "كيف تسمي اماكن التخزين؟": "How do you name storage locations?", "مناطق فقط": "Zones only", "مثال منطقة A ومنطقة B": "Example: Zone A and Zone B",
        "ممر ورف وخانة": "Aisle, rack, and bin", "مثال ممر 1 ثم رف 2 ثم خانة 4": "Example: Aisle 1, Rack 2, Bin 4", "ارفف متعددة المستويات": "Multi-level racking", "ممر ورف ومستوى وخانة": "Aisle, rack, level, and bin", "تخزين ارضي": "Floor storage", "مناطق كبيرة بدون ارفف": "Large zones without racks",
        "كيف يختار النظام مكان كل صندوق؟": "How should the system place each box?", "الاسهل": "Easiest", "تلقائي ومرن": "Automatic and flexible", "يختار مكانا مناسبا تلقائيا حسب السعة": "Automatically chooses a suitable location based on capacity.", "اقرب مكان متاح": "Nearest available", "يقلل وقت ومسافة الحركة": "Reduces travel time and distance", "ABC حسب حركة المنتج": "Movement-based ABC", "المنتجات الاسرع حركة تبقى اقرب": "Fast-moving products stay closer", "مكان ثابت لكل منتج": "Fixed product locations", "لكل منتج مكان تخزين مخصص": "Each product has a dedicated storage location",
        "حفظ اعدادات المخزن": "Save warehouse settings", "الغاء التعديلات": "Cancel changes", "خريطة التخزين": "Storage map", "اضافة اماكن التخزين الحقيقية": "Add actual storage locations", "كود المكان": "Location code", "اسم المكان": "Location name", "المنطقة": "Zone", "الممر": "Aisle", "الرف": "Rack", "المستوى": "Level", "الخانة": "Bin", "السعة بعدد القطع": "Capacity in units", "ترتيب المسافة": "Distance rank", "فئات ABC المسموح بها": "Allowed ABC classes", "حفظ المكان": "Save location", "العنوان": "Address", "فئات ABC": "ABC classes",
        "للمدير فقط": "Administrators only", "مستخدمو المخزن": "Warehouse users", "انشئ حسابا لكل عامل حتى تسجل كل حركة باسم من نفذها": "Create an account for each operator so every operation records who performed it.", "انشاء مستخدم": "Create user", "الصلاحية": "Role", "عامل عمليات يومية": "Operator — daily operations", "مدير بصلاحيات كاملة": "Administrator — full access", "الحسابات المسجلة": "Registered accounts", "فريق العمل": "Team", "دعم المخزن الذكي": "Smart Warehouse Support",
        "موازنة السعة تعمل حاليا": "Capacity-balanced placement is active",
        "تقليل مسافة الحركة يعمل حاليا": "Nearest-location placement is active",
        "التسكين حسب حركة المنتج يعمل حاليا": "Movement-based placement is active",
        "المكان الثابت لكل منتج يعمل حاليا": "Fixed product locations are active",
        "تحليل تسكين المخزن": "Warehouse placement analysis",
        "التحليل يستخدم طريقة التوزيع المختارة حاليا.": "The analysis uses the currently selected placement method.",
        "تم اعادة حساب التحليل حسب الاعدادات الحالية والصناديق الموجودة ستبقى في اماكنها حتى ينقلها شخص او جهاز متصل بينما كل عمليات الدخول الجديدة ستستخدم الطريقة الجديدة فورا": "The analysis has been recalculated for the current settings. Existing boxes stay in place until moved by a person or connected device; all new Box In operations use the new method immediately.",
        "كل المنتجات اعلى من نقطة اعادة الطلب": "All products are above their reorder point",
        "لا توجد مشكلة": "No issue", "السعة": "Capacity", "الاستلام": "Receiving", "مخزون منخفض": "Low stock",
        "لا يوجد مخزون": "No inventory", "غير محدودة": "Unlimited", "غير محدد": "Not set",
        "اطلب كمية": "Reorder", "الكمية جيدة": "Stock is sufficient", "مستوى المخزون جيد": "Stock level is healthy",
        "لا توجد توصيات حتى الآن": "No recommendations yet", "عالي": "High", "متوسط": "Medium", "منخفض": "Low",
        "الاجراء المقترح": "Recommended action", "المخزن": "Warehouse"
    };

    Object.assign(arToEn, {
        "البداية": "Getting started", "ابدأ باضافة اول منتج": "Add your first product",
        "المخزن فارغ لذلك لا توجد حركة كافية لحساب تقييم حقيقي.": "The warehouse is empty, so there is not enough activity for a meaningful score yet.",
        "اضف المنتج وحدد عدد القطع وسعر شراء وبيع الصندوق ثم انشئ QR وسجل اول دخول.": "Add a product, enter its units and box prices, generate its QR labels, then record the first Box In.",
        "بعد اولى الحركات سيظهر تقييم فعلي للمخزون والسعة والربح.": "After the first operations, the system will show meaningful stock, capacity, and profit analysis.",
        "الاعداد": "Setup", "اضف اماكن التخزين": "Add storage locations",
        "لا يوجد مكان يمكن للنظام تسكين الصناديق الجديدة فيه تلقائيا.": "There is no storage location where the system can place new boxes automatically.",
        "اضف اماكن التخزين الحقيقية وحدد السعة وترتيب المسافة في اعدادات المخزن.": "Add the real storage locations, then set their capacity and distance rank in Warehouse Settings.",
        "يشغل التسكين التلقائي وتخطيط السعة.": "Enables automatic placement and capacity planning.",
        "شكل التخزين": "Storage layout", "اكمل عناوين اماكن التخزين": "Complete storage location addresses",
        "يجعل خريطة الاماكن مطابقة لشكل المخزن الحالي.": "Makes the location map match the warehouse's actual layout.",
        "التسكين": "Placement", "حدد مكانا ثابتا لكل منتج": "Assign a fixed location to every product",
        "افتح المنتجات و QR واختر مكان التخزين الثابت لكل منتج.": "Open Products & QR and select a fixed storage location for each product.",
        "يمنع تأخير الاستلام والتخزين في مكان خاطئ.": "Prevents receiving delays and boxes being stored in the wrong location.",
        "وسع الاماكن الثابتة الممتلئة": "Increase capacity at full fixed locations",
        "زد السعة او اختر مكانا ثابتا اكبر قبل التوريد القادم.": "Increase capacity or assign a larger fixed location before the next delivery.",
        "يمنع بقاء الصناديق الجديدة في منطقة الاستلام.": "Prevents new boxes from remaining in Receiving.",
        "التحسين": "Optimization", "اعد ترتيب الصناديق حسب الطريقة المختارة": "Realign boxes with the selected placement method",
        "انقل الصناديق الموضحة الى اماكن بها سعة فارغة اكبر.": "Move the listed boxes to suitable locations with more free capacity.",
        "انقل الصناديق الموضحة الى اقرب اماكن مناسبة.": "Move the listed boxes to the nearest suitable locations.",
        "انقل المنتجات الاسرع حركة الى اماكن اقرب تناسب فئة ABC.": "Move faster-moving products to closer locations that accept their ABC class.",
        "انقل كل صندوق موضح الى المكان الثابت لمنتجه.": "Move each listed box to its product's fixed location.",
        "نفذ قائمة النقل المقترحة.": "Complete the proposed moves.",
        "خفف الضغط عن الاماكن الممتلئة": "Relieve full locations",
        "انقل جزءا من المخزون الى اماكن اقل استخداما واترك 15% على الاقل للاستلام الجديد.": "Move some stock to less-used locations and keep at least 15% free for new receipts.",
        "يقلل خطر الامتلاء وتعطل الاستلام.": "Reduces the risk of full locations blocking receiving.",
        "حافظ على سعة فارغة للاستلام": "Keep free capacity for receiving",
        "وزع المخزون على اماكن فارغة او قليلة الاستخدام قبل التوريد القادم.": "Distribute stock across empty or lightly used locations before the next delivery.",
        "يحافظ على عمل التسكين التلقائي وقت الضغط.": "Keeps automatic placement working during busy periods.",
        "العمليات": "Operations", "افرغ منطقة الاستلام": "Clear the receiving area",
        "حل مشكلة المكان او السعة ثم سكن الصناديق المنتظرة.": "Resolve the location or capacity issue, then place the waiting boxes into storage.",
        "يعيد دقة الرصيد المتاح ويفرغ منطقة الاستلام.": "Restores accurate available stock and clears Receiving.",
        "راجع طلبات الشراء": "Review purchasing requirements",
        "ابدأ بمنتجات فئة A ثم راجع مدة التوريد وانشئ طلبات الشراء.": "Start with Class A products, review supplier lead times, then prepare purchase orders.",
        "يقلل احتمال نفاد المخزون بناء على الخروج الفعلي.": "Reduces stockout risk using actual Box Out activity.",
        "فرق ترتيب المسافة بين الاماكن": "Give locations different distance ranks",
        "كل الاماكن لها نفس ترتيب المسافة لذلك لا يمكن اختيار الاقرب فعليا.": "All locations have the same distance rank, so the system cannot identify the nearest one.",
        "اجعل الرقم 1 لاقرب مكان ثم زد الرقم كلما بعد المكان.": "Use 1 for the nearest location and increase the number as locations get farther away.",
        "يسمح للنظام باختيار مسارات اقصر فعلا.": "Allows the system to choose genuinely shorter routes.",
        "اكمل تغطية اماكن ABC": "Complete ABC location coverage",
        "حدث قواعد الاماكن حتى يكون لكل فئة A و B و C مكان واحد مناسب على الاقل.": "Update location rules so Classes A, B, and C each have at least one suitable location.",
        "يمنع التسكين البديل الذي يضعف تحسين ABC.": "Prevents fallback placement from weakening ABC optimization.",
        "المساحة": "Space", "اجمع المخزون قليل الحركة": "Consolidate low-activity stock",
        "اجمع المنتجات البطيئة في اماكن اقل واترك الباقي لفترات الضغط.": "Consolidate low-activity products into fewer locations and keep the remaining space available for peaks.",
        "يسهل الجرد ويقلل الحركة غير الضرورية.": "Makes stock checks easier and reduces unnecessary travel.",
        "المتابعة": "Monitoring", "حافظ على اعداد المخزن الحالي": "Maintain the current warehouse setup",
        "لم تظهر مشكلة حرجة في التسكين او السعة او اعادة الطلب.": "No critical placement, capacity, or reorder issue was detected.",
        "راجع هذه الشاشة بعد كل توريد كبير او تغيير في الاعدادات.": "Review this screen after each major delivery or settings change.",
        "يحافظ على استقرار الاداء مع زيادة الحركة.": "Keeps performance stable as warehouse activity grows."
    });

    const arDynamicRules = [
        [/^(\S+) مخزن$/, "$1 stored"],
        [/^(\S+) قطعة مخزنة من سعة (\S+) قطعة$/, "$1 units stored out of a $2-unit capacity"],
        [/^(\S+) من (\S+) صندوق مطابق لطريقة التخزين$/, "$1 of $2 boxes follow the selected placement method"],
        [/^(\S+) منتج يحتاج مراجعة الكمية$/, "$1 products need a stock review"],
        [/^(\S+) مكان ممتلئ بشكل حرج$/, "$1 locations are critically full"],
        [/^(\S+) قطعة تنتظر في منطقة الاستلام$/, "$1 units are waiting in Receiving"],
        [/^(\S+) مكان قريب من الامتلاء$/, "$1 locations are close to full capacity"],
        [/^هامش الربح (\S+)%$/, "Profit margin $1%"],
        [/^هامش الربح الفعلي (\S+)%$/, "Recorded profit margin $1%"],
        [/^(\S+) توصية$/, "$1 recommendations"],
        [/^(\S+) قطعة$/, "$1 units"],
        [/^(\S+) صندوق$/, "$1 boxes"],
        [/^(\S+) منتج$/, "$1 products"],
        [/^(\S+) قطعة متاحة$/, "$1 units available"],
        [/^(\S+) تنبيه اعادة طلب$/, "$1 reorder alerts"],
        [/^(\S+)% مستخدم$/, "$1% used"],
        [/^المسافة رقم (\S+) · ABC (.+)$/, "Distance rank $1 · ABC $2"],
        [/^(\S+) مكان فارغ بينما استخدام المخزن (\S+)% فقط\.$/, "$1 locations are empty while warehouse utilization is only $2%."],
        [/^حركة الخروج تحدد فئات A و B و C ثم توضع المنتجات الاسرع في اماكن اقرب وهناك (\S+) صندوق يحتاج اعادة ترتيب$/, "Box Out activity assigns A, B, and C classes, then keeps faster-moving products closer. $1 boxes currently need to be moved."],
        [/^الصناديق الجديدة تذهب الى المكان المناسب صاحب اكبر سعة فارغة وهناك (\S+) صندوق حالي يحتاج مكانا مختلفا حسب هذه القاعدة$/, "New boxes go to the suitable location with the most free capacity. $1 existing boxes need a different location under this rule."],
        [/^الصناديق الجديدة تذهب الى اقرب مكان لديه سعة كافية ونسبة مطابقة التسكين الحالية (\S+)%$/, "New boxes go to the nearest location with enough capacity. Current placement compliance is $1%."],
        [/^كل منتج يستخدم المكان الثابت المخصص له فقط وما زال هناك (\S+) منتج يحتاج تحديد مكان$/, "Each product uses its assigned fixed location. $1 products still need a location assignment."],
        [/^(\S+) منتج بدون مكان ثابت لذلك ستبقى صناديقه الجديدة في منطقة الاستلام\.$/, "$1 products have no fixed location, so their new boxes will remain in Receiving."],
        [/^(\S+) صندوق لا يطابق طريقة التسكين الحالية\.$/, "$1 boxes do not match the current placement method."],
        [/^يرفع مطابقة التسكين من (\S+)% باتجاه 100%\.$/, "Raises placement compliance from $1% toward 100%."],
        [/^(\S+) مكان ممتلئ بنسبة 95% او اكثر\.$/, "$1 locations are 95% full or more."],
        [/^(\S+) مكان مستخدم بنسبة اكثر من 85%\.$/, "$1 locations are more than 85% utilized."],
        [/^(\S+) قطعة تنتظر خارج اماكن التخزين العادية\.$/, "$1 units are waiting outside normal storage locations."],
        [/^(\S+) منتج وصل الى نقطة اعادة الطلب او اقل منها\.$/, "$1 products are at or below their reorder point."],
        [/^ممر (.+?) \/ رف (.+?) \/ مستوى (.+?) \/ خانة (.+)$/, "Aisle $1 / Rack $2 / Level $3 / Bin $4"],
        [/^ممر (.+?) \/ رف (.+?) \/ خانة (.+)$/, "Aisle $1 / Rack $2 / Bin $3"],
        [/^منطقة ارضية (.+)$/, "Floor zone $1"],
        [/^منطقة (.+)$/, "Zone $1"],
        [/^الاصدار (.+)$/, "Version $1"],
        [/^(.+) · متصل$/, "$1 · Connected"],
        [/^تم حفظ (.+) ويمكنك الآن انشاء ملصقات الصناديق$/, "$1 was saved. You can now generate box labels."],
        [/^ربح الصندوق (.+) وهامش الربح (.+)% · سعر القطعة محسوب داخليا شراء (.+) وبيع (.+)$/, "Profit per box: $1 · Margin: $2% · Calculated unit cost: $3 · Unit selling price: $4"],
        [/^(\S+) ملصق صندوق مختلف × (\S+) قطعة = (\S+) قطعة اجمالا$/, "$1 unique box labels × $2 units = $3 total units"],
        [/^(\S+) منتج · (\S+) صندوق · (\S+) قطعة$/, "$1 products · $2 boxes · $3 units"],
    ];

    const enToAr = Object.fromEntries(Object.entries(arToEn).map(([ar, en]) => [en, ar]));
    const languageKey = "smart-warehouse-language";
    const sourceTexts = new WeakMap();
    const sourceAttributes = new WeakMap();
    let currentLanguage = localStorage.getItem(languageKey) === "en" ? "en" : "ar";

    function translate(text, language = currentLanguage) {
        if (typeof text !== "string") return text;
        if (language === "ar") return enToAr[text] || text;
        const exact = arToEn[text];
        if (exact) return exact;
        const numberedTitle = text.match(/^(\d+)\. (.+)$/);
        if (numberedTitle) return `${numberedTitle[1]}. ${translate(numberedTitle[2], "en")}`;
        const expectedImpact = text.match(/^النتيجة المتوقعة: (.+)$/);
        if (expectedImpact) return `Expected impact: ${translate(expectedImpact[1], "en")}`;
        for (const [pattern, replacement] of arDynamicRules) {
            if (pattern.test(text)) {
                return text.replace(pattern, replacement).replace(/[٠-٩]/g, (digit) => "٠١٢٣٤٥٦٧٨٩".indexOf(digit));
            }
        }
        return text;
    }

    function translateTextNode(node) {
        const raw = node.nodeValue;
        const leading = raw.match(/^\s*/)?.[0] || "";
        const trailing = raw.match(/\s*$/)?.[0] || "";
        const currentBody = raw.trim();
        if (!sourceTexts.has(node)) sourceTexts.set(node, currentBody);
        const body = sourceTexts.get(node);
        if (!body) return;
        const next = translate(body);
        if (next !== currentBody) node.nodeValue = `${leading}${next}${trailing}`;
    }

    function translateTree(root = document.body) {
        if (!root) return;
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        const nodes = [];
        while (walker.nextNode()) nodes.push(walker.currentNode);
        nodes.forEach(translateTextNode);
        root.querySelectorAll?.("[placeholder], [title], [aria-label]").forEach((element) => {
            if (!sourceAttributes.has(element)) sourceAttributes.set(element, {});
            const originals = sourceAttributes.get(element);
            ["placeholder", "title", "aria-label"].forEach((attribute) => {
                const value = element.getAttribute(attribute);
                if (value && !originals[attribute]) originals[attribute] = value;
                if (originals[attribute]) element.setAttribute(attribute, translate(originals[attribute]));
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
