# Changelog

## v29 - Lower database reads and reliable Vercel camera writes

- Replaced the six-request dashboard refresh with one bundled snapshot that
  reuses records already loaded for dashboard calculations.
- Replaced one-minute polling with a 15-minute safety refresh, a five-minute
  resume check, immediate refresh after successful writes, and instant
  same-browser tab synchronization.
- Camera scans now record Box In and Box Out immediately. The write is retried
  once on a temporary Vercel/network failure using the same idempotent
  operation ID, so a retry cannot create a second movement.
- Camera-originated movements are stored with `source: CAMERA` for audit.
- A deployment with Firebase credentials automatically selects the persistent
  backend when `WMS_BACKEND` was accidentally omitted.
- Added Vercel support for base64, raw JSON, or JSON-in-
  `FIREBASE_SERVICE_ACCOUNT` credentials and expanded regression coverage for
  bundled refreshes and camera auto-commit.

## v28 - Reliable Firebase warehouse builder

- Saves the warehouse definition and all generated storage locations through
  one repository write flow, preventing a settings-only partial save.
- Allows repeated everyday part names such as two different shelf sections
  while keeping every generated location identity unique.
- Reworded the custom warehouse builder around simple "address parts" instead
  of technical levels and made its rows more compact on desktop and mobile.
- Unexpected server errors now include a short reference number that can be
  matched directly in Vercel Runtime Logs without exposing technical details
  to warehouse users.
- Added a Firebase batch-write regression test. The suite now contains 70
  Python tests plus the frontend DOM workflow check.

## v27 - Custom warehouse builder

- Replaced the four fixed storage-layout choices with a warehouse builder whose level names and counts are defined by the user.
- Supports up to eight custom levels such as building, floor, room, cold store, cabinet, shelf, or bin, and generates every resulting physical storage location in one save.
- The generated location names are used consistently in Box In allocation, box relocation, inventory by location, product fixed locations, analytics, Firebase, CSV, and PDF reports.
- Keeps manually added locations and safely retains any removed generated location that still contains stock; empty removed locations are hidden from future allocation.
- Added an individual-location form for irregular warehouse sections that do not follow the main generated structure.
- Added Arabic and English wording for the complete builder and expanded automated coverage to 68 Python tests plus the frontend DOM workflow check.

## v26 - Layout-aware location names

- Storage locations now follow the layout selected in Warehouse Settings everywhere in the interface.
- Zone-only, floor-storage, aisle/rack/bin, and multi-level layouts each show only their relevant address parts.
- Removed internal `LOC-...` identifiers from normal location lists while preserving them internally for safe tracking.
- Updated box relocation, inventory, fixed product locations, location summaries, analytics, and reports together when the layout changes.

## v25 - Cleaner warehouse wording

- Removed the Firebase connection badge and all database or collection names from the user interface.
- Removed technical implementation notes from products, box relocation, and inventory history.
- Shortened operation, camera, analytics, and settings guidance in both Arabic and English.
- Kept connection and storage checks running internally without exposing backend details to warehouse users.

## v24 - Clear box relocation and location review

- Added a scan-or-search box relocation action inside Inventory; it moves the whole box to a selected storage location without changing quantity, stock value, or profit.
- Every relocation records its previous and new location, time, operator, and optional note as a readable `MOVE` history event.
- Added a simple Home location review: boxes in real storage, boxes waiting in Receiving, boxes that differ from a fixed product location, and actual boxes/units per location.
- Kept Box In, Box Out, and Retrieve as the only Home quick operations.

## v23 - Instant language switch and readable Firebase inventory

- Changed the stock KPI to show products close to running out, not products safely above the reorder point.
- Arabic and English now switch immediately for live Firebase values, generated rows, numbers, and recommendations without a page refresh.
- Warehouse settings now save even when old location addresses use a previous layout; existing locations keep their friendly names and can be edited later.
- Product documents now expose a clear `inventory` map with units in the warehouse and units currently available.
- Inventory history documents group box prices and financial effects into readable sections while remaining backward compatible with old documents.
- The current box inventory table now shows purchase price, selling price, and profit per box.

## v22 - Human-friendly traffic and location setup

- Replaced the technical score and strategy banner with live product-traffic guidance.
- High-traffic products now show a direct near-the-gate recommendation based on the last 30 days of Box Out activity.
- Removed the detailed ABC, distance, and capacity tables from the analytics page.
- Replaced visible ABC classes with plain High, Medium, Low, or Not enough Box Out data labels.
- Added an Edit button for every storage location, with clear capacity and gate-distance wording.
- Friendly location names are now used throughout analytics instead of duplicate generated addresses.
- Fresh Firebase setups and resets no longer create fake A/B/C sample storage locations.
- Existing old sample locations remain safely editable so stock is never silently deleted.

## v21 - Clear action-first analytics

- Removed the location-capacity map from the main analytics page.
- Removed the low-activity stock consolidation recommendation.
- Added a simple color key: green is good, yellow needs review, and red needs action.
- Analytics KPI cards now change their full visual state; a 0% placement result is clearly red.
- Reworded placement, stock, and priority messages as direct warehouse actions.
- Kept detailed location and product tables collapsed as optional review information.

## v20 - Complete bilingual UI and location inventory

- Completed Arabic/English translation for live analytics and recommendations.
- Removed the fast/slow product panel from the dashboard.
- Added a location-first inventory view with product, box, and unit totals.
- Removed the technical first-setup note from the login screen.
- Kept editable box purchase and selling prices with historical price snapshots.

## v18 - Arabic finance and inventory history

- Added purchase and selling prices per box with automatic per-unit calculations.
- Snapshots each box price at Box In so later price edits never rewrite old history.
- Added gross profit, margin, current stock value, expected sales value, and realized profit analytics.
- Added a compact `inventory_history` Firestore collection for IN, OUT, and RETRIEVE only.
- Added a visible inventory-history table and financial dashboard.
- Converted the daily dashboard, settings, products, inventory, and users interface to Arabic RTL.
- Camera scanning now starts automatically on the operation page and stays active between boxes.
- Empty warehouses now show that there is not enough operational data instead of a misleading score.
- Added inventory-history reset coverage and new financial regression tests.

## Clean Firebase Reset and Clearer Warehouse Numbers

- Added `Reset-Firebase.cmd`, a dry-run-first reset that creates a JSON backup before deleting operational warehouse data.
- The reset preserves the `users` collection, so administrator and operator accounts remain available.
- Hidden equipment and robot connection details from the normal dashboard while keeping the secured API and ready adapter in the project.
- Renamed analytics around plain warehouse questions and added an expandable explanation of every calculation.
- Storage capacity is explicitly described as product units stored divided by the unit capacities entered for storage locations; it is not square metres.
- Total stock shows its stored, Receiving, quarantine, and staging components.
- ABC classification waits for real Box Out history instead of assigning arbitrary A/B/C classes to new products.

## Support, Equipment Handoff, and Clear Movement Names

- Removed the large blue Quick Operations/Refresh banner and replaced it with a compact title and refresh control.
- Added the two requested support contacts to the login screen and the dashboard footer.
- Expanded the Webots adapter to resolve QR labels and record Box In, Box Out, Retrieve, and advanced robot moves with a configurable equipment ID.
- Robot-originated simple operations now retain `ROBOT_API` as their audit source.
- New Firebase movement documents use `IN`, `OUT`, and `RETRIEVE` as the business-facing `movement_type`; the internal transition is preserved in `wms_movement_type`.
- Simplified Firestore product documents: user-configured fields remain at the top level while stock, QR serial counters, and analytics are grouped under `system_generated`.
- Added backward-compatible product decoding, so old and simplified documents can run together during migration.
- Added one safe dry-run-first utility to simplify historical product documents and normalize historical movement names.
- Added a complete API-key-only robot scan-and-operation integration test.

## Warehouse Intelligence and Downloadable Reports

- Rebuilt Home analytics as an optimization command center with a 0–100 health score, four subscores, operational risk, placement compliance, and strategy-specific explanations.
- Warehouse layout and placement settings now immediately recalculate display addresses, compliance, the optimization score, and recommendations.
- Existing stock is never silently moved after a settings change; the system produces a proposed relocation plan while every new Box In follows the current method immediately.
- Added prioritized, actionable guidance for capacity pressure, Receiving backlog, replenishment, ABC coverage, distance ranks, fixed-location configuration, and space consolidation.
- Added a visual capacity map and ABC inventory profile while keeping the detailed location and product tables available on demand.
- Added administrator-only PDF and Excel-compatible CSV downloads containing executive KPIs, recommendations, relocations, location capacity, and product planning.
- Added report and settings-recalculation coverage. The complete suite now contains 56 Python tests plus the frontend DOM workflow check.

## Real Locations, Strategy-Aware Placement, and Analytics

- Added a user-facing storage-location manager with address fields that adapt to the selected layout, unit capacity, distance rank, and allowed ABC classes.
- Added product safety stock, supplier lead time, and fixed storage location to the normal Products page.
- Fixed placement is now strict: a missing, invalid, or full dedicated location leaves the box safely in Receiving with a clear warning instead of silently falling back elsewhere.
- Automatic, nearest, ABC, and fixed allocation now affect the actual Box In and Retrieve placement path.
- Dynamic ABC ranking now uses outbound movement volume and count.
- Added Home analytics for space utilization, location capacity, reorder-point estimates, recent turnover, travel rank, ABC product planning, and missing fixed assignments.
- Movement records now include the operator-facing `operation_type` (`IN`, `OUT`, or `RETRIEVE`) alongside the internal WMS movement type.
- Kept locations out of QR payloads so setup changes never require label reprinting.
- Expanded the suite to 49 Python tests plus the frontend DOM workflow check.

## Auth, Production Hardening, and Firestore Query Safety

- `WMS_API_KEY` is now required when `WMS_ENV=production`, mirroring the existing `WMS_QR_SECRET` guard (previously a missing key only showed as a quiet `security_warning` string inside `/api/health`).
- Completed the English login screen, signed-in user menu, sign-out flow, and administrator-only Users page.
- Added `POST /api/login`, `POST /api/logout`, `GET /api/me`, `GET /api/auth/status`, and `GET/POST /api/users`. Passwords are stored as versioned, salted PBKDF2-SHA256 hashes, never in plain text.
- Production now refuses to start without an active administrator. `Start-WMS.cmd` safely bootstraps one and keeps its recovery login outside the project.
- Added administrator/operator authorization: operators can perform the daily operations and view inventory; product setup, QR batches, warehouse settings, and user management require an administrator.
- Movements and simple operations now record the **logged-in dashboard user** as `operator_id` automatically, instead of trusting a client-supplied value. Requests authenticated only with `X-WMS-API-Key` (robots, scripts, Webots client) are unaffected and may still set their own `operator_id`.
- Added login throttling, duplicate-user protection, protected session cookies, and safe public Firebase health errors.
- Expanded the automated suite to 46 Python tests plus the authenticated frontend DOM workflow check at that stage.
- Fixed `FirestoreWarehouseRepository.list_movements`: it previously swallowed *any* query failure (permission errors, revoked credentials, service outages) and silently fell back to scanning the entire collection. It now only falls back for the specific "missing composite index" case, and re-raises (with logging) everything else.
- Added `.env.example` entries for the two new optional variables.

## Scan-First English Dashboard

- Replaced the administrative interface with an English, user-friendly daily dashboard.
- Limited the visible workflow to Box In, Box Out, and Retrieve Box.
- Added one guided scan → review → confirm flow for USB scanners, camera scanning, and manual box IDs.
- Made Box In and Retrieve perform storage allocation automatically.
- Added a simplified `/api/simple-operations` endpoint while preserving the advanced movement API for optional equipment.
- Removed the access-key prompt from trusted local dashboard use without exposing the equipment API key.
- Rebuilt Warehouse Settings as clear visual choices and made normal changes apply immediately without hidden relocation tasks.
- Kept printed QR labels independent from warehouse layout, allocation, quantity, and state.
- Added full workflow, dashboard-session, remote-access, authentication, authorization, and English DOM coverage.

## Batch QR and Settings Debug

- إضافة عدد قطع ثابت لكل صندوق على مستوى المنتج.
- إضافة توليد من 1 إلى 5000 QR في دفعة واحدة بسيريالات فريدة ومتتابعة.
- تنزيل الدفعة كملف ZIP يحتوي صور PNG وCSV وصفحة ملصقات جاهزة للطباعة.
- ربط الصندوق المولّد بالمنتج والكمية داخل قاعدة البيانات، مع تعبئة الاستلام تلقائيًا عند المسح.
- الإبقاء على QR مستقلًا عن Layout وAllocation وPicking وحالة المخزن.
- إضافة مسار مستقل بدون روبوتات عبر الكاميرا أو قارئ QR يدوي USB أو الإدخال اليدوي، مع بقاء API المعدات اختياريًا.
- حفظ سر توقيع QR ورمز API خارج مجلد المشروع حتى تظل الأكواد صالحة بعد تحديث النسخة أو نقلها.
- إصلاح تجربة صفحة إعدادات المخزن: تحميل مباشر، حالة وإصدار ظاهرين، ونتيجة حفظ أو خطأ تفصيلية.
- جعل تشغيل Windows يفضّل Python 3.13 ثم يعيد بناء البيئة التالفة تلقائيًا.
- رفع التغطية إلى 37 اختبار Python مع فحص DOM للواجهة.

## Firebase Quick Start

- إضافة `Start-WMS.cmd` لتجهيز وتشغيل النظام على Windows بنقرة واحدة.
- إضافة اختيار مفتاح Firebase في أول تشغيل وحفظه داخل مجلد المستخدم خارج المشروع.
- إنشاء أسرار QR وAPI منفصلة تلقائيًا مع إعادة استخدامها في التشغيلات التالية.
- تثبيت المتطلبات، وفحص اتصال Firebase، وفتح المتصفح تلقائيًا.
- نسخ رمز الوصول للحافظة وفتح نافذته تلقائيًا داخل الواجهة.
- جعل أداة ترحيل البيانات القديمة تقرأ ملف `.env`.

## Universal WMS Rewrite

- فصل Layout عن Allocation وTracking وPicking.
- إضافة إعدادات قابلة للتركيب بدل Mode واحد.
- استبدال QR القائم على `-IN/-OUT` بهوية ثابتة موقعة.
- إضافة Product وContainer/Stock Unit وLocation models.
- إضافة الحركات: Receive, Putaway, Move, Pick, Ship, Return, Count, Adjust.
- إضافة Idempotency ومنع المسح المكرر.
- منع المخزون السالب وتجاوز السعة.
- إضافة Firestore Transactions.
- إضافة Reallocation Tasks عند تغيير الإعدادات.
- حساب Dashboard من الحالة الحالية بدل عدّ السجلات التاريخية.
- إضافة حماية اختيارية بـAPI Key.
- إزالة Firebase Service Account من المشروع.
- إزالة بيئات Python المكررة من ZIP.
- إضافة وضع Memory للتجربة المحلية.
- إضافة QR scanner محلي بدون CDN.
- إضافة 33 اختبارًا لمنطق المخزن وFlask API، مع فحص DOM للواجهة.
