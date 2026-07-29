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
        "مستخدم محلي": "Local user", "مدير المخزن": "Warehouse manager", "مدير": "Administrator", "عامل": "Operator", "تسجيل الخروج": "Sign out",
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
        "منتجات وصلت لنقطة اعادة الطلب": "Products have reached the reorder point",
        "كل المنتجات كميتها كافية": "All products have sufficient stock",
        "ملخص المخزن": "Warehouse overview", "حالة المخزون والتخزين": "Stock and storage health",
        "عرض بسيط لما هو موجود وما يحتاج تدخل وما يجب تحسينه بعد ذلك": "A clear view of what is stored, what needs attention, and what to improve next.",
        "ترتيب عملي حسب حركة الخروج": "Practical placement based on Box Out activity",
        "ايه يتحط قريب من البوابة؟": "What should be kept near the gate?",
        "حسب حركات الخروج خلال اخر 30 يوم": "Based on Box Out activity during the last 30 days.",
        "لسه مفيش حركات خروج كفاية بعد اول عمليات خروج هنقولك انهي منتجات تتحط قريب من البوابة": "There is not enough Box Out activity yet. After the first shipments, the system will show which products should be kept near the gate.",
        "تحميل CSV": "Download CSV", "تحميل تقرير PDF": "Download PDF report", "100 يعني افضل حالة": "100 means best condition",
        "لا توجد بيانات": "No data yet", "ممتاز": "Excellent", "جيد": "Good", "يحتاج متابعة": "Needs attention", "حرج": "Critical", "شكل التخزين —": "Storage layout —", "طريقة التوزيع —": "Placement method —",
        "جار تحميل بيانات المخزن": "Loading warehouse data.",
        "استخدام اماكن التخزين": "Storage capacity use", "الصناديق في اماكن مناسبة": "Boxes in suitable locations",
        "منتجات قربت تخلص": "Products close to running out", "اهم شيء يحتاج تدخل": "Most important action",
        "الوضع مستقر": "Everything is stable", "لا يوجد اجراء عاجل": "No urgent action is needed",
        "● اخضر يعني الوضع جيد": "● Green means good", "● اصفر يعني يحتاج متابعة": "● Yellow means review needed", "● احمر يعني يحتاج تدخل": "● Red means action needed",
        "لا توجد بيانات بعد": "No data yet", "سجل اول دخول ليبدأ التحليل": "Record the first Box In to start the analysis",
        "التحليل المالي": "Financial analysis", "قيمة المخزون والربح": "Inventory value and profit",
        "حسب سعر الصندوق وقت دخوله": "Based on the box price when it entered.",
        "تكلفة المخزون الحالي": "Current inventory cost", "قيمة البيع المتوقعة": "Expected sales value",
        "قيمة شراء الصناديق الموجودة حاليا": "Purchase value of the boxes currently in stock",
        "لو تم بيع المخزون الحالي بالسعر المسجل": "If the current stock is sold at the recorded price",
        "الربح المتوقع": "Expected profit", "الربح المسجل من الخروج": "Recorded profit from Box Out",
        "كيف يتم حساب هذه الارقام؟": "How are these figures calculated?", "اجمالي القطع": "Total units",
        "كل القطع الموجودة حاليا بما فيها منطقة الاستلام": "All current units, including the receiving area.",
        "السعة المستخدمة": "Used capacity",
        "السعة هي مجموع سعات اماكن التخزين التي اضفتها في اعدادات المخزن وليست مساحة بالمتر": "Capacity is the total capacity of the storage locations added in Warehouse Settings; it is not floor area.",
        "تنبيه المخزون": "Stock alert", "الرصيد المتاح اقل من او يساوي نقطة اعادة الطلب": "Available stock is at or below the reorder point.",
        "نقطة اعادة الطلب تساوي مخزون الامان زائد متوسط الخروج اليومي في مدة التوريد": "Reorder point equals safety stock plus average daily Box Out during the supplier lead time.",
        "يقارن مكان الصندوق بطريقة التوزيع المختارة في اعدادات المخزن": "Compares the box location with the placement method selected in Warehouse Settings.",
        "المكان الصحيح": "Correct location", "خطة العمل": "Action plan", "ما الذي يحتاج تحسينه بعد ذلك؟": "What should be improved next?",
        "تفاصيل اضافية للمراجعة (اختياري)": "Additional review details (optional)", "استخدام اماكن التخزين": "Storage location use",
        "المكان": "Location", "المستخدم من السعة": "Used / capacity", "نسبة الاستخدام": "Utilization", "المسافة": "Distance",
        "تخطيط المنتجات": "Product planning", "المنتج": "Product", "المتاح": "Available", "نقطة اعادة الطلب": "Reorder point", "المطلوب": "Action",
        "احدث النشاطات": "Latest activity", "اخر العمليات": "Recent operations", "الحركة": "Operation", "الصندوق": "Box", "الكمية": "Quantity", "المستخدم": "User", "الوقت": "Time",
        "العودة للرئيسية →": "← Back to home", "عملية موجهة": "Guided operation", "امسح كود الصندوق": "Scan the box code.",
        "امسح كود الصندوق الموجود داخل المخزن": "Scan the code of a box inside the warehouse.",
        "امسح صندوقا خرج من قبل واكتب سبب رجوعه ثم سجله كمرتجع": "Scan a previously shipped box, enter the return reason, then record it.",
        "دخول": "Box In", "خروج": "Box Out", "امسح الصندوق": "Scan box", "قارئ QR او كود الصندوق": "QR scanner or box code",
        "امسح الكود او اكتبه ثم اضغط Enter": "Scan the code or type it, then press Enter.", "قراءة الكود": "Read code",
        "او استخدم الكاميرا": "Or use the camera.", "تشغيل الكاميرا": "Start camera", "ايقاف": "Stop",
        "مكان التخزين بعد العملية": "Storage location after the operation", "اختر مكان التخزين": "Choose a storage location",
        "كل صندوق يشغل مكانا واحدا مهما كان عدد القطع داخله.": "Each box uses one storage place regardless of the number of units inside it.",
        "كاميرا الموبايل او قارئ USB او كتابة الكود": "Phone camera, USB scanner, or manual code entry.",
        "نتيجة القراءة": "Scan result", "في انتظار قراءة صندوق": "Waiting for a box scan", "ستظهر بيانات الصندوق هنا": "Box details will appear here.",
        "تم التعرف على الصندوق": "Box identified", "الحالة الحالية": "Current status", "المكان الحالي": "Current location",
        "ما سبب المرتجع؟": "Why is this box being returned?", "مثال مرتجع عميل او رفض الاستلام": "Example: customer return or rejected delivery", "تسجيل المرتجع": "Record return",
        "اعداد مرة واحدة": "One-time setup", "المنتجات واكواد QR": "Products and QR labels",
        "اضف المنتج مرة واحدة ثم اختر عدد ملصقات الصناديق التي تحتاجها": "Add the product once, then choose how many box labels you need.",
        "بيانات المنتج": "Product details", "كود المنتج SKU": "Product SKU", "اسم المنتج": "Product name", "مثال مياه معدنية": "Example: Mineral Water", "مثال رف قطع السباكة": "Example: Plumbing parts shelf",
        "عدد القطع الثابت داخل كل صندوق": "Fixed units in each box", "سعر شراء الصندوق": "Box purchase price", "سعر بيع الصندوق": "Box selling price",
        "مخزون الامان": "Safety stock", "مدة التوريد بالايام": "Supplier lead time (days)", "مكان التخزين الثابت": "Fixed storage location", "بدون مكان ثابت": "No fixed location",
        "حفظ المنتج": "Save product", "انشاء ملصقات الصناديق": "Generate box labels", "اختر المنتج": "Choose product", "اختر منتجا": "Choose a product",
        "عدد الصناديق واكواد QR": "Number of boxes and QR labels", "انشاء وتحميل": "Generate and download", "المنتجات المسجلة": "Registered products", "قائمة المنتجات": "Product list",
        "قطع بالصندوق": "Units / box", "شراء الصندوق": "Box cost", "بيع الصندوق": "Box price", "ربح الصندوق": "Box profit", "الربح": "Profit", "الملصقات": "Labels", "الرصيد الحالي": "Current stock", "المكان الثابت": "Fixed location", "تعديل": "Edit", "تعديل السعر": "Edit prices", "حفظ التعديلات": "Save changes", "الغاء تعديل المنتج": "Cancel product edit",
        "حركة المنتج": "Product activity", "حركة عالية": "High activity", "حركة متوسطة": "Medium activity", "حركة قليلة": "Low activity", "لسه مفيش خروج كفاية": "Not enough Box Out data yet",
        "كل صندوق وكميته وحالته ومكانه في شاشة واحدة": "Every box, its quantity, status, and location in one view.", "بحث في المخزون": "Search inventory", "ابحث بكود الصندوق او المنتج": "Search by box code or product",
        "المخزون حسب المكان": "Inventory by location", "موجود ايه في كل مكان؟": "What is stored in each location?", "اختار مكانا لتعرف المنتجات الموجودة فيه وعدد الصناديق والقطع": "Choose a location to see its products, box count, and total units.", "مكان التخزين": "Storage location", "كل اماكن التخزين": "All storage locations", "لا يوجد مخزون في الاماكن حاليا": "There is currently no stock in any location.", "لا يوجد مخزون في هذا المكان": "There is no stock in this location.", "كود المنتج": "Product SKU", "اجمالي القطع": "Total units", "عدد الصناديق": "Box count",
        "الحالة": "Status", "إجراء": "Action", "نقل مكان": "Move location", "تغيير مكان صندوق": "Change a box location", "انقل الصندوق لمكان جديد": "Move the box to a new location", "QR او كود الصندوق": "QR or box code", "امسح الكود او اكتبه": "Scan or enter the code", "قراءة الصندوق": "Read box", "مكان الصندوق الحالي": "Current box location", "اقرأ الصندوق اولا": "Read a box first", "مكان التخزين الجديد": "New storage location", "اختر المكان الجديد": "Choose the new location", "ملاحظة النقل اختياري": "Move note (optional)", "مثال اعادة ترتيب الرف": "Example: shelf rearrangement", "تأكيد نقل الصندوق": "Confirm box move", "كل ما دخل وخرج وارتجع واتنقل": "Everything received, shipped, returned, and moved", "الرصيد بعدها": "Balance after", "السبب": "Reason",
        "لا توجد عمليات مخزن حتى الآن": "No warehouse operations yet", "لا توجد حركات مخزون حتى الآن": "No inventory movements yet",
        "متاح في المخزون": "Available in stock", "في منطقة الاستلام": "In Receiving", "جاهز للخروج": "Ready for Box Out",
        "خارج المخزن": "Outside the warehouse", "مرتجع تحت المراجعة": "Return under review", "فارغ": "Empty",
        "اعداد بسيط": "Simple setup", "كيف يعمل مخزنك؟": "How does your warehouse work?", "اختر طريقة ترتيب المخزن": "Choose how your warehouse is organised.",
        "جاهز": "Ready", "اسم المخزن": "Warehouse name", "الاسم الظاهر اعلى الصفحة": "Name shown at the top of the page", "المخزن الرئيسي": "Main warehouse",
        "كيف تسمي اماكن التخزين؟": "How do you name storage locations?", "مناطق فقط": "Zones only", "مثال منطقة A ومنطقة B": "Example: Zone A and Zone B",
        "صمم تقسيم مخزنك": "Build your warehouse layout", "اكتب مستويات التقسيم بالمسميات الموجودة عندك وحدد عدد كل مستوى": "Use your warehouse's own level names and enter how many of each you have.",
        "مستويات المكان": "Location levels", "مثال منطقة ثم دور ثم غرفة ثم رف او اي تقسيم اخر والترتيب يبدأ من الاقرب للبوابة": "Example: zone, floor, room, and shelf — or any other structure. Numbering starts with the locations nearest to the gate.", "+ اضافة مستوى": "+ Add level",
        "اسم المستوى": "Level name", "مثال منطقة او دور او رف": "Example: zone, floor, or shelf", "العدد": "Count", "حذف المستوى": "Remove level",
        "المخزن متقسم ازاي؟": "Build your warehouse layout", "اكتب الاجزاء التي تستخدمها للوصول للصندوق بالترتيب وحدد عدد كل جزء": "Enter the parts of a location address in order, then say how many of each you have.",
        "عنوان المكان بيتكون من ايه؟": "What makes up a location address?", "مثال ممر ثم رف ثم خانة ويمكنك استخدام اي اسم يناسب مخزنك": "Example: aisle, shelf, then bin. You can use any names that fit your warehouse.",
        "+ اضافة جزء": "+ Add part", "اسم الجزء": "Part name", "مثال ممر او رف او خانة": "Example: aisle, shelf, or bin", "كام واحد؟": "How many?", "حذف": "Remove",
        "سعة كل مكان جديد بالصناديق": "Box capacity of each new location", "يمكن تعديل سعة اي مكان بعد انشائه": "You can edit each location's capacity after it is created.",
        "ممر ورف وخانة": "Aisle, rack, and bin", "مثال ممر 1 ثم رف 2 ثم خانة 4": "Example: Aisle 1, Rack 2, Bin 4", "ارفف متعددة المستويات": "Multi-level racking", "ممر ورف ومستوى وخانة": "Aisle, rack, level, and bin", "تخزين ارضي": "Floor storage", "مناطق كبيرة بدون ارفف": "Large zones without racks",
        "كيف يتم اختيار مكان الصندوق؟": "How is the box location selected?", "الاسهل": "Easiest", "تلقائي ومرن": "Automatic and flexible", "حسب السعة المتاحة": "Based on available capacity.", "اقرب مكان متاح": "Nearest available", "يقلل وقت ومسافة الحركة": "Reduces travel time and distance", "حسب حركة البيع والخروج": "Based on sales and Box Out activity", "المنتجات التي تخرج اكثر تبقى اقرب للبوابة": "Products shipped more often stay closer to the gate.", "مكان ثابت لكل منتج": "Fixed product locations", "لكل منتج مكان تخزين مخصص": "Each product has a dedicated storage location",
        "حفظ اعدادات المخزن": "Save warehouse settings", "الغاء التعديلات": "Cancel changes", "خريطة التخزين": "Storage map", "اماكن مخزنك الحقيقية": "Your actual warehouse locations", "الاماكن الفعلية في المخزن": "Actual warehouse locations", "تظهر هنا الاماكن التي انشأها التقسيم ويمكنك تعديل اي مكان او اضافة مكان منفرد": "Locations created by your layout appear here. You can edit any location or add an individual one.", "اضف كل منطقة او رف مرة واحدة وحدد اقصى عدد صناديق يشيله وقربه من البوابة": "Add each zone or shelf once, then enter its maximum box capacity and how close it is to the gate.", "اسم المكان": "Location name", "اسم المكان او مساره": "Location name or path", "مثال مبنى 1 / غرفة التبريد / رف 3": "Example: Building 1 / Cold room / Shelf 3", "المنطقة": "Zone", "الممر": "Aisle", "الرف": "Rack", "المستوى": "Level", "الدور أو الجزء داخل الرف": "Floor or section inside the rack", "الخانة": "Bin", "اقصى عدد صناديق يشيله المكان": "Maximum boxes this location can hold", "مثال 100 يعني ان المكان كله يشيل 100 صندوق": "Example: 100 means this entire location can hold 100 boxes.", "ترتيب قرب المكان من البوابة": "Location order from the gate", "1 هو الاقرب وكلما زاد الرقم كان المكان ابعد": "1 is the nearest; larger numbers mean farther away.", "حفظ المكان": "Save location", "الغاء التعديل": "Cancel editing", "قربه من البوابة": "Distance from gate",
        "الاقرب للبوابة": "Nearest to the gate", "قريب من البوابة": "Near the gate", "مسافة متوسطة": "Medium distance", "بعيد عن البوابة": "Far from the gate",
        "اضف مكان تخزين قريب من البوابة من اعدادات المخزن": "Add a storage location near the gate in Warehouse Settings.",
        "للمدير فقط": "Administrators only", "مستخدمو المخزن": "Warehouse users", "انشئ حسابا لكل عامل حتى تسجل كل حركة باسم من نفذها": "Create an account for each operator so every operation records who performed it.", "انشاء مستخدم": "Create user", "انشاء المستخدم": "Create user", "الصلاحية": "Role", "عامل عمليات يومية": "Operator — daily operations", "مدير بصلاحيات كاملة": "Administrator — full access", "الحسابات المسجلة": "Registered accounts", "فريق العمل": "Team", "دعم المخزن الذكي": "Smart Warehouse Support",
        "تم حفظ المكان": "Location saved", "تم حفظ مكان التخزين": "Storage location saved",
        "موازنة السعة تعمل حاليا": "Capacity-balanced placement is active",
        "تقليل مسافة الحركة يعمل حاليا": "Nearest-location placement is active",
        "التسكين حسب حركة المنتج يعمل حاليا": "Movement-based placement is active",
        "المكان الثابت لكل منتج يعمل حاليا": "Fixed product locations are active",
        "تحليل تسكين المخزن": "Warehouse placement analysis",
        "التحليل يستخدم طريقة التوزيع المختارة حاليا.": "The analysis uses the currently selected placement method.",
        "طريقة التوزيع المختارة ستطبق على الصناديق الجديدة.": "The selected placement method will apply to new boxes.",
        "مفيش منتجات قربت تخلص": "No products are close to running out",
        "اماكن الصناديق": "Box locations", "الصناديق فين حاليا؟": "Where are the boxes now?", "عدد الصناديق والقطع في كل مكان": "Number of boxes and units in each location.", "عرض المخزون حسب المكان": "View inventory by location", "صناديق في اماكن تخزين": "Boxes in storage locations", "لا توجد صناديق مخزنة بعد": "No boxes are stored yet", "صناديق موجودة في اماكن تخزين فعلية": "Boxes are in real storage locations", "صناديق تحتاج تسكين": "Boxes waiting for storage", "لا توجد صناديق تنتظر مكانا": "No boxes are waiting for a location", "صناديق في الاستلام وتحتاج مكان تخزين": "Boxes in Receiving need a storage location", "صناديق تحتاج مراجعة مكان": "Boxes needing a location review", "لا يوجد صندوق في مكان مخالف": "No box is in an incorrect location", "صناديق في مكان مختلف عن المكان الثابت للمنتج": "Boxes are not in their product's fixed location", "لا توجد صناديق داخل اماكن التخزين حاليا": "There are currently no boxes in storage locations", "عرض الصناديق في هذا المكان": "View boxes in this location", "تم نقل الصندوق": "Box moved", "اقرأ الصندوق اولا ثم اختر المكان الجديد": "Read a box first, then choose the new location", "اختر صندوقا موجودا داخل المخزن لنقل مكانه": "Choose a box that is currently in the warehouse", "امسح QR الصندوق او اكتب كوده اولا": "Scan the box QR or enter its code first", "الكمية لم تتغير.": "Quantity did not change.",
        "لا توجد مشكلة": "No issue", "السعة": "Capacity", "الاستلام": "Receiving", "مخزون منخفض": "Low stock",
        "فرغ الاماكن الممتلئة": "Free up full locations", "سكن القطع المنتظرة": "Store waiting units",
        "راجع سعة الاماكن": "Review location capacity", "جهز طلب شراء": "Prepare a purchase order",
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
        "لا يوجد مكان تخزين متاح حاليا.": "No storage location is currently available.",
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
        "التحسين": "Optimization", "انقل الصناديق الموجودة في اماكن غير مناسبة": "Move boxes that are in unsuitable locations",
        "انقل الصناديق الموضحة الى اماكن بها سعة فارغة اكبر.": "Move the listed boxes to suitable locations with more free capacity.",
        "انقل الصناديق الموضحة الى اقرب اماكن مناسبة.": "Move the listed boxes to the nearest suitable locations.",
        "انقل المنتجات الاكثر خروجا الى الاماكن الاقرب للبوابة.": "Move the most frequently shipped products to the locations nearest the gate.",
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
        "جهز طلب شراء للمنتجات الناقصة": "Prepare purchase orders for low-stock products",
        "ابدأ بالمنتجات الاكثر خروجا ثم راجع مدة التوريد وانشئ طلبات الشراء.": "Start with the most frequently shipped products, review supplier lead times, then prepare purchase orders.",
        "يقلل احتمال نفاد المنتج وقت الحاجة.": "Reduces the chance of a product running out when it is needed.",
        "فرق ترتيب المسافة بين الاماكن": "Give locations different distance ranks",
        "كل الاماكن لها نفس ترتيب المسافة لذلك لا يمكن اختيار الاقرب فعليا.": "All locations have the same distance rank, so the system cannot identify the nearest one.",
        "اجعل الرقم 1 لاقرب مكان ثم زد الرقم كلما بعد المكان.": "Use 1 for the nearest location and increase the number as locations get farther away.",
        "يسمح للنظام باختيار مسارات اقصر فعلا.": "Allows the system to choose genuinely shorter routes.",
        "اكمل تغطية اماكن ABC": "Complete ABC location coverage",
        "حدث قواعد الاماكن حتى يكون لكل فئة A و B و C مكان واحد مناسب على الاقل.": "Update location rules so Classes A, B, and C each have at least one suitable location.",
        "يمنع التسكين البديل الذي يضعف تحسين ABC.": "Prevents fallback placement from weakening ABC optimization.",
        "المتابعة": "Monitoring", "حافظ على اعداد المخزن الحالي": "Maintain the current warehouse setup",
        "لم تظهر مشكلة حرجة في التسكين او السعة او اعادة الطلب.": "No critical placement, capacity, or reorder issue was detected.",
        "راجع هذه الشاشة بعد كل توريد كبير او تغيير في الاعدادات.": "Review this screen after each major delivery or settings change.",
        "يحافظ على استقرار الاداء مع زيادة الحركة.": "Keeps performance stable as warehouse activity grows."
    });

    const arDynamicRules = [
        [/^(\S+) مخزن$/, "$1 stored"],
        [/^(\S+) صندوق من اجمالي سعة الاماكن المسجلة (\S+) صندوق$/, "$1 boxes stored out of a total registered capacity of $2 boxes"],
        [/^(\S+) صندوق في اماكن التخزين$/, "$1 boxes in storage locations"],
        [/^(\S+) من (\S+) صندوق$/, "$1 of $2 boxes"],
        [/^اختيار تلقائي حسب إعدادات المخزن$/, "Automatic choice based on warehouse settings"],
        [/^اختيار تلقائي — لا يوجد مكان متاح حاليا$/, "Automatic choice — no location is currently available"],
        [/^(.+) — (\S+) من (\S+) صندوق(?: — ممتلئ)?$/, "$1 — $2 of $3 boxes"],
        [/^(.+) — (\S+) صندوق — سعة غير محدودة$/, "$1 — $2 boxes — unlimited capacity"],
        [/^المكان المقترح محدد تلقائيا ويمكنك تغييره\. الصندوق يشغل مكانا واحدا مهما كان بداخله (\S+) قطعة\.$/, "The suggested location is selected automatically and can be changed. The box uses one place even though it contains $1 units."],
        [/^اختر المكان الذي تريده\. الصندوق يشغل مكانا واحدا مهما كان بداخله (\S+) قطعة\.$/, "Choose the location you want. The box uses one place even though it contains $1 units."],
        [/^(\S+) من (\S+) صندوق في مكان مناسب حسب اعداداتك$/, "$1 of $2 boxes are in suitable locations under your settings"],
        [/^(\S+) منتج وصل للحد الذي يحتاج طلب شراء$/, "$1 products have reached the purchase-order level"],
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
        [/^حركة الخروج تحدد فئات A و B و C ثم توضع المنتجات الاسرع في اماكن اقرب وهناك (\S+) صندوق يحتاج اعادة ترتيب$/, "Box Out activity assigns A, B, and C classes, then keeps faster-moving products closer. $1 boxes currently need to be moved."],
        [/^الصناديق الجديدة تذهب الى المكان المناسب صاحب اكبر سعة فارغة وهناك (\S+) صندوق حالي يحتاج مكانا مختلفا حسب هذه القاعدة$/, "New boxes go to the suitable location with the most free capacity. $1 existing boxes need a different location under this rule."],
        [/^الصناديق الجديدة تذهب الى اقرب مكان لديه سعة كافية ونسبة مطابقة التسكين الحالية (\S+)%$/, "New boxes go to the nearest location with enough capacity. Current placement compliance is $1%."],
        [/^كل منتج يستخدم المكان الثابت المخصص له فقط وما زال هناك (\S+) منتج يحتاج تحديد مكان$/, "Each product uses its assigned fixed location. $1 products still need a location assignment."],
        [/^(\S+) منتج بدون مكان ثابت لذلك ستبقى صناديقه الجديدة في منطقة الاستلام\.$/, "$1 products have no fixed location, so their new boxes will remain in Receiving."],
        [/^يوجد (\S+) صندوق في مكان لا يناسب اعداد التوزيع الحالي\.$/, "$1 boxes are in locations that do not match the current placement settings."],
        [/^بعد النقل سترتفع نسبة الصناديق الموجودة في اماكن مناسبة من (\S+)% باتجاه 100%\.$/, "After the moves, the suitable-location rate will increase from $1% toward 100%."],
        [/^(\S+) مكان ممتلئ بنسبة 95% او اكثر\.$/, "$1 locations are 95% full or more."],
        [/^(\S+) مكان مستخدم بنسبة اكثر من 85%\.$/, "$1 locations are more than 85% utilized."],
        [/^(\S+) قطعة تنتظر خارج اماكن التخزين العادية\.$/, "$1 units are waiting outside normal storage locations."],
        [/^(\S+) منتج وصل للحد الذي يحتاج طلب شراء\.$/, "$1 products have reached the level that requires a purchase order."],
        [/^(.+) يتحط قريب من البوابة$/, "Keep $1 near the gate"],
        [/^خرج منه (\S+) قطعة خلال اخر 30 يوم$/, "$1 units were shipped during the last 30 days"],
        [/^اقرب مكان متاح حاليا (.+)$/, "Nearest currently available location: $1"],
        [/^(\S+) من (\S+) قطعة$/, "$1 of $2 units"],
        [/^ممر (.+?) \/ رف (.+?) \/ مستوى (.+?) \/ خانة (.+)$/, "Aisle $1 / Rack $2 / Level $3 / Bin $4"],
        [/^ممر (.+?) \/ رف (.+?) \/ خانة (.+)$/, "Aisle $1 / Rack $2 / Bin $3"],
        [/^منطقة ارضية (.+)$/, "Floor zone $1"],
        [/^منطقة (.+)$/, "Zone $1"],
        [/^الاصدار (.+)$/, "Version $1"],
        [/^(\+?\d[\d\s]+) واتساب$/, "$1 WhatsApp"],
        [/^تم حفظ (.+) ويمكنك الآن انشاء ملصقات الصناديق$/, "$1 was saved. You can now generate box labels."],
        [/^ربح الصندوق (.+) وهامش الربح (.+)% · سعر القطعة محسوب داخليا شراء (.+) وبيع (.+)$/, "Profit per box: $1 · Margin: $2% · Calculated unit cost: $3 · Unit selling price: $4"],
        [/^(\S+) ملصق صندوق مختلف × (\S+) قطعة = (\S+) قطعة اجمالا$/, "$1 unique box labels × $2 units = $3 total units"],
        [/^(\S+) منتج · (\S+) صندوق · (\S+) قطعة$/, "$1 products · $2 boxes · $3 units"],
        [/^(\S+) صندوق · (\S+) قطعة$/, "$1 boxes · $2 units"],
        [/^(\S+) صندوق داخل المخزن · (\S+) قطعة اجمالا$/, "$1 boxes in warehouse · $2 total units"],
        [/^(\S+) صندوق من اجمالي سعة الاماكن المسجلة (\S+) صندوق$/, "$1 boxes of $2 total location capacity"],
        [/^(\S+) صندوق ÷ (\S+) صندوق = (\S+)%$/, "$1 boxes ÷ $2 boxes = $3%"],
        [/^(\S+) من (\S+) صندوق$/, "$1 of $2 boxes"],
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
        const westernize = (value) => String(value).replace(
            /[٠-٩]/g,
            (digit) => "٠١٢٣٤٥٦٧٨٩".indexOf(digit),
        );
        const stockEquation = text.match(/^(\S+) قطعة = (.+)$/);
        if (stockEquation) {
            const translatedParts = stockEquation[2].split(" + ").map((part) => {
                const storage = part.match(/^(\S+) قطعة في اماكن التخزين$/);
                if (storage) return `${westernize(storage[1])} units in storage locations`;
                const receiving = part.match(/^(\S+) في الاستلام$/);
                if (receiving) return `${westernize(receiving[1])} in Receiving`;
                const returned = part.match(/^(\S+) مرتجع$/);
                if (returned) return `${westernize(returned[1])} returned`;
                const picked = part.match(/^(\S+) جاهز للخروج$/);
                if (picked) return `${westernize(picked[1])} ready for Box Out`;
                return translate(part, "en");
            });
            return `${westernize(stockEquation[1])} units = ${translatedParts.join(" + ")}`;
        }
        const numberedTitle = text.match(/^(\d+)\. (.+)$/);
        if (numberedTitle) return `${numberedTitle[1]}. ${translate(numberedTitle[2], "en")}`;
        const expectedImpact = text.match(/^النتيجة المتوقعة: (.+)$/);
        if (expectedImpact) return `Expected impact: ${translate(expectedImpact[1], "en")}`;
        for (const [pattern, replacement] of arDynamicRules) {
            if (pattern.test(text)) {
                return westernize(text.replace(pattern, replacement));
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
        window.dispatchEvent(new CustomEvent("wms:language-changed", {
            detail: { language: currentLanguage },
        }));
    }

    window.WMSI18n = {
        translate,
        applyLanguage,
        refresh: () => translateTree(),
        get language() { return currentLanguage; },
    };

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
