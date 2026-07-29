تشغيل Smart Warehouse على Firebase
==================================

الواجهة داخل النظام باللغة العربية، والاستخدام اليومي فيها ثلاث عمليات فقط:
- دخول: دخول صندوق جديد.
- خروج: خروج صندوق موجود.
- مرتجع: استرجاع صندوق خرج سابقا مع تسجيل السبب.

أول تشغيل
---------
1) فكّي ضغط الملف بالكامل.
2) شغّلي Start-WMS.cmd.
3) اختاري ملف serviceAccountKey.json عندما تظهر نافذة الاختيار.
4) انتظري حتى تظهر رسالة:
   Firebase is connected and the WMS is ready.
5) سيفتح المتصفح تلقائيًا على:
   http://127.0.0.1:5000

6) سجّلي الدخول باسم المستخدم الظاهر في نافذة التشغيل.
   في أول مرة فقط، كلمة مرور Admin تُنسخ تلقائيًا؛ الصقيها داخل Password باستخدام Ctrl+V.

بيانات Admin محفوظة خارج المشروع في ملف محمي داخل:
%LOCALAPPDATA%\SmartWarehouse\credentials\admin-login.txt

لا توجد نافذة API Access Key في الاستخدام العادي؛ الـAPI Key مخصص للمعدات والروبوتات فقط.
اتركي نافذة التشغيل مفتوحة أثناء استخدام النظام.

النشر على الإنترنت (Cloud Run)
-----------------------------
لو عايزة رابط HTTPS يعمل من أي جهاز، استخدمي `Deploy-CloudRun.ps1` الموجود مع المشروع. السكربت يقرأ الأسرار الموجودة محليًا فقط، ويحفظها في Google Secret Manager؛ لا يرفع ملف Firebase key ولا كلمات المرور مع المشروع.

1) ثبّتي Google Cloud CLI وسجّلي دخول بحساب له Owner أو Editor على مشروع Firebase مع Billing مفعل.
2) شغّلي `Start-WMS.cmd` محليًا مرة واحدة أولًا.
3) من PowerShell شغّلي:
   `./Deploy-CloudRun.ps1 -ProjectId YOUR_FIREBASE_PROJECT_ID`
4) في النهاية سيظهر رابط `https://...run.app`؛ افتحيه وسجّلي دخولك ببيانات `admin-login.txt` الموجودة على جهازك.

لا ترفعي serviceAccountKey.json أو security.env أو مجلد `%LOCALAPPDATA%\SmartWarehouse\credentials` إلى GitHub.

النشر على Vercel
----------------
1) ارفعي المشروع على GitHub خاص ثم اربطيه بـVercel.
2) شغّلي `Prepare-Render-Firebase-Secret.ps1` على جهازك وانسخي القيمة الناتجة.
3) من Vercel افتحي Project Settings ثم Environment Variables وأضيفي
   `FIREBASE_SERVICE_ACCOUNT_BASE64` والصقي القيمة.
4) أضيفي:
   `WMS_ENV=production`
   `WMS_BACKEND=firebase`
   `WMS_QR_SECRET`
   `WMS_API_KEY`
   `WMS_SESSION_SECRET`
   `WMS_ADMIN_USERNAME`
   `WMS_ADMIN_PASSWORD`
5) اعملي Redeploy بعد حفظ المتغيرات.
6) افتحي `/api/health` مرة واحدة. لازم يظهر `backend` بقيمة `firebase`
   و`firebase_connected` بقيمة `true`.

الكاميرا وواجهة النظام تعملان من نفس رابط HTTPS. في الدخول والخروج، قراءة
الكاميرا تسجّل الحركة مباشرة. لو حصل عطل مؤقت في الشبكة يعيد النظام المحاولة
مرة واحدة بنفس رقم العملية، لذلك لن تتكرر الحركة.

استضافة مجانية للديمو (Render)
----------------------------
يمكن استضافة المشروع مجانًا على Render مع بقاء البيانات في Firebase. هذا مناسب للديمو فقط: Render يوقف الخدمة المجانية بعد 15 دقيقة من عدم الاستخدام، وأول فتح بعدها قد يستغرق حوالي دقيقة.

1) أنشئي Repository خاص (Private) على GitHub ثم ارفعي المشروع. لا ترفعي ملفات Firebase JSON أو `.env` أو `security.env`.
2) من جهازك شغّلي `Prepare-Render-Firebase-Secret.ps1`. المفتاح سيُنسخ للـClipboard فقط ولن يظهر في الشاشة.
3) افتحي Render ثم اختاري New → Web Service، اربطي GitHub، اختاري Docker وFree.
4) من Environment أضيفي كـSecret: `WMS_QR_SECRET` و`WMS_API_KEY` و`WMS_SESSION_SECRET` و`WMS_ADMIN_USERNAME` و`WMS_ADMIN_PASSWORD`. قيمهم موجودة داخل `security.env` المحلي.
5) أضيفي `FIREBASE_SERVICE_ACCOUNT_BASE64` كـSecret والصقي القيمة المنسوخة في الخطوة 2. وأضيفي كقيم عادية: `WMS_ENV=production` و`WMS_BACKEND=firebase` و`WMS_COOKIE_SECURE=true` و`WMS_SYNC_ADMIN_PASSWORD=1`.
6) بعد Deploy افتحي رابط `onrender.com` الناتج. تأكدي أن `/api/health` يظهر `firebase_connected: true` قبل استخدام النظام.

المستخدمون والصلاحيات
---------------------
- Administrator: العمليات اليومية، إضافة المنتجات، توليد QR، إعدادات المخزن، وإنشاء المستخدمين.
- Operator: Box In وBox Out وRetrieve وعرض المخزون.

من صفحة Users يقدر الـAdministrator يعمل حسابًا لكل عامل. كل حركة تُحفظ باسم المستخدم الذي نفذها وتظهر في Latest operations.

إضافة منتج وتوليد QR
--------------------
1) افتحي Products & QR.
2) اكتبي SKU واسم المنتج وعدد القطع الثابت داخل كل صندوق وسعر شراء وبيع الصندوق ومخزون الامان ومدة التوريد.
3) لو طريقة التوزيع Fixed product locations، اختاري مكان المنتج من Fixed storage location.
4) اضغطي Save product.
5) اختاري المنتج واكتبي عدد الصناديق/الأكواد المطلوب من 1 إلى 5000.
6) اضغطي Generate and download.
7) الملف الناتج يحتوي صور QR منفصلة وmanifest.csv وصفحة labels.html جاهزة للطباعة.

كل صندوق يأخذ QR وسيريال فريدًا تلقائيًا. تغيير طريقة أو تقسيم المخزن لا يغيّر الأكواد المطبوعة.

تشغيل حركة
----------
1) من Home اختاري العملية.
2) امسحي QR بقارئ USB او استخدمي الكاميرا التي تعمل تلقائيا عند فتح العملية او اكتبي كود الصندوق يدويا.
3) في Box In وBox Out تُسجّل الحركة فور قراءة الـQR.
4) في Retrieve اكتبي سبب الاسترجاع ثم اضغطي Confirm.

في Box In وBox Out لا تحتاجين كتابة SKU أو السيريال أو الموقع أو الكمية. Retrieve يحتاج سبب الاسترجاع فقط.
داخل Firebase يظهر movement_type بنفس أسماء الواجهة: IN وOUT وRETRIEVE. الاسم التقني الداخلي محفوظ منفصلًا في wms_movement_type حتى لا تتأثر الحسابات.
كما تظهر مجموعة inventory_history كسجل مبسط لكل دخول وخروج ومرتجع ونقل مكان مع وقت الحركة والكمية والرصيد بعدها والمستخدم وسعر الصندوق والربح. نقل المكان لا يغير الكمية او الربح.

إعدادات المخزن
--------------
افتحي Warehouse Settings، ثم:
1) اكتبي اسم المخزن.
2) اختاري شكل المواقع: Zones أو Aisle/Rack/Bin أو Multi-level أو Floor storage.
3) اختاري طريقة التوزيع التلقائي.
4) من Create real storage locations، أضيفي كل موقع وسعته وDistance rank وفئات ABC المسموحة.
5) اضغطي Save warehouse setup.

الإعداد الجديد يطبق على العمليات التالية، ويعيد حساب Warehouse Intelligence والتوصيات فورًا، ولا يغيّر QR قديمًا.
الصناديق الموجودة لا تتحرك في الحقيقة بمجرد تغيير الإعداد. النظام يعرض Proposed Relocation Plan بالأماكن المقترحة، وتتم الحركة فعليًا عند تنفيذها يدويًا أو من خلال معدات مرتبطة.
الـQR لا يحتوي على الموقع؛ الموقع محفوظ في Firebase، لذلك يمكن تغييره بدون طباعة QR جديد.
في Fixed product locations، لو مكان المنتج ناقص أو ممتلئ سيظل الصندوق في Receiving وتظهر رسالة واضحة، ولن يختار النظام مكانًا مختلفًا من نفسه.

Warehouse Intelligence في Home تعرض:
- Optimization score من 100 ودرجة عامة للمخزن.
- Space وPlacement وInventory وSetup health.
- مدى التزام أماكن الصناديق بطريقة التوزيع المختارة.
- توصيات مرتبة حسب الأولوية، ومع كل توصية الإجراء المطلوب والنتيجة المتوقعة.
- Proposed Relocation Plan للصناديق التي تحتاج مكانًا أفضل.
- استغلال المساحة، الأماكن المزدحمة، حد إعادة الطلب، دوران المخزون، بُعد المواقع، وتصنيف ABC المتغير حسب حركة الخروج.

يمكن للـAdministrator تنزيل نفس التحليل من أزرار Download PDF وDownload CSV. تقرير PDF مناسب للعرض والإدارة، وCSV يفتح في Excel ويحتوي المؤشرات والتوصيات والمواقع وخطة النقل وتخطيط المنتجات.

مهم
----
- النظام يعمل بالكامل بدون روبوتات.
- الروبوتات والكاميرات الصناعية اختيارية ويمكن ربطها لاحقًا بالـAPI.
- تفاصيل ربط الروبوت مخفية من الواجهة العادية وموجودة للمختص داخل README.md وملف الربط الجاهز فقط.
- ملف الربط الجاهز للروبوت موجود في examples\webots_movement_client.py.
- الدعم: +20 10 11700521 وواتساب +20 1553091284.
- لا تضعي serviceAccountKey.json داخل المشروع.
- لا تحذفي مجلد:
  %LOCALAPPDATA%\SmartWarehouse\credentials
- لا تشاركي ملف admin-login.txt أو كلمة مرور Admin.

تبسيط Firebase وتوحيد الحركات القديمة
------------------------------------
وثيقة المنتج الجديدة تعرض بيانات المنتج التي يضبطها المستخدم ومعها جزء inventory واضح يحتوي عدد القطع داخل المخزن وعدد القطع المتاحة. السيريالات والحسابات الداخلية تبقى تحت system_generated.
سجل inventory_history يجمع سعر شراء وبيع الصندوق داخل box_snapshot ويجمع تأثير الحركة على البيع والتكلفة والربح داخل financial_effect.
الحركات الجديدة تُحفظ باسم IN أو OUT أو RETRIEVE. لتبسيط المنتجات والسجلات والحركات القديمة معًا:
1) معاينة بدون تعديل:
   .\.venv\Scripts\python.exe .\tools\simplify_firestore.py
2) تنفيذ التعديل بعد مراجعة العدد:
   .\.venv\Scripts\python.exe .\tools\simplify_firestore.py --apply
- لا تغيّري WMS_QR_SECRET بعد طباعة أكواد حقيقية.

عمل Reset نظيف لبيانات Firebase
--------------------------------
1) أغلقي نافذة السيرفر.
2) افتحي Reset-Firebase.cmd بدبل كليك.
3) سيعرض عدد المنتجات والصناديق والحركات والمواقع قبل المسح.
4) اكتبي RESET-WAREHOUSE-DATA فقط عندما تكوني متأكدة.
5) سيأخذ Backup تلقائيًا داخل:
   %LOCALAPPDATA%\SmartWarehouse\backups
6) المستخدمون وحساب Admin لن يتم حذفهم. بعد الانتهاء افتحي Start-WMS.cmd.

حساب الأرقام في Home
--------------------
- Total units هو كل الوحدات داخل المخزن: المخزنة + Receiving + Quarantine + Staging.
- Storage capacity used = الوحدات الموجودة فعليًا في مواقع STORAGE ÷ مجموع Capacity المكتوب لهذه المواقع.
- Capacity هنا عدد وحدات المنتج، وليست مترًا مربعًا.
- Stock alert يظهر عندما Available stock أقل من أو يساوي Reorder point.
- ABC لن يبدأ إلا بعد وجود حركة Box Out حقيقية، حتى لا يصنف المنتجات الجديدة عشوائيًا.
