# Smart Warehouse

A scan-first warehouse management system for Firebase. The daily dashboard is intentionally limited to three clear operations:

- **Box In** — scan a newly generated box label; the product, fixed quantity, and storage location are handled automatically.
- **Box Out** — scan an in-stock box; its full quantity is shipped.
- **Retrieve Box** — scan a previously shipped box, record the return reason, then return it to stock.

The interface is in Arabic and works without robots. A USB QR scanner, the device camera, or a manually entered box ID can all use the same workflow. Industrial cameras, robots, or a WCS can be connected later through the API.

## Core model

- Every physical box has one unique signed QR and an automatically generated serial, such as `ITEM-104-SN000001`.
- The product defines a fixed `units_per_box`.
- A user chooses the batch size, from 1 to 5000 labels, and downloads one ZIP containing the PNG labels, `manifest.csv`, and a printable `labels.html`.
- The QR stores only a stable identity and signature. Quantity, current status, location, layout, and allocation strategy stay in Firebase.
- Changing the warehouse setup never changes or invalidates a printed QR.
- The same QR follows a box through Box In, Box Out, Retrieve, and optional equipment workflows.
- Movement writes are transactional in Firestore and use `event_id` for idempotency.
- Firestore movement documents use the same daily names shown to staff: `IN`, `OUT`, and `RETRIEVE`. The technical transition is retained separately as `wms_movement_type` for diagnostics.

## Windows quick start with Firebase

1. Extract the ZIP completely.
2. Double-click `Start-WMS.cmd`.
3. On the first run only, select the Firebase service account JSON file.
4. Wait for `Firebase is connected and the WMS is ready`.
5. The dashboard opens at `http://127.0.0.1:5000`.
6. Sign in with the administrator username shown in the setup window. On the first run, the generated password is copied to the clipboard.

The setup script:

- selects a supported Python version (3.10–3.13);
- rebuilds a broken `.venv` automatically;
- installs the required packages;
- keeps the Firebase key and persistent QR/API secrets under `%LOCALAPPDATA%\SmartWarehouse\credentials`;
- creates the first administrator account and stores the recovery login in the same protected credentials folder;
- verifies the Firebase connection before opening the dashboard.

There is no access-key prompt in normal local or trusted-LAN dashboard use. The API key remains available for external equipment through the `X-WMS-API-Key` header.

Keep the command window open while using the system. After the first setup, start the system by double-clicking `Start-WMS.cmd` again.

## Publish online with Cloud Run

For a public HTTPS URL, deploy the Flask application to **Google Cloud Run**. The supplied `Deploy-CloudRun.ps1` script keeps all existing secrets out of the project and GitHub: it reads them from the protected local SmartWarehouse credentials folder and stores them in Google Secret Manager. The Cloud Run service accesses Firestore using its own service account, not the local Firebase JSON key.

1. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) and sign in with an Owner/Editor account for the Firebase project with billing enabled.
2. Run `Start-WMS.cmd` locally once, so the protected credentials folder exists.
3. In PowerShell, run `./Deploy-CloudRun.ps1 -ProjectId YOUR_FIREBASE_PROJECT_ID`.
4. The script prints the public `https://...run.app` URL after deployment. Sign in using the existing `admin-login.txt` credentials.

Do not upload `serviceAccountKey.json`, `security.env`, `.env`, or the contents of `%LOCALAPPDATA%\SmartWarehouse\credentials` to GitHub. Cloud Run requires a billing account but supports low-traffic use within Google's available quotas; create a budget alert in Google Cloud before real use.

## Publish on Vercel

The included `vercel.json` and `api/index.py` deploy the dashboard and Flask API
under the same HTTPS address, so the phone camera can write through the same
signed-in session.

1. Push the project to a private GitHub repository and import it into Vercel.
2. Run `Prepare-Render-Firebase-Secret.ps1` locally and copy the encoded
   Firebase credential.
3. In Vercel Project Settings → Environment Variables, add
   `FIREBASE_SERVICE_ACCOUNT_BASE64` with the copied value.
4. Add `WMS_ENV=production`, `WMS_BACKEND=firebase`,
   `WMS_QR_SECRET`, `WMS_API_KEY`, `WMS_SESSION_SECRET`,
   `WMS_ADMIN_USERNAME`, and `WMS_ADMIN_PASSWORD`.
5. Redeploy after changing environment variables. Open `/api/health` once and
   verify that `backend` is `firebase` and `firebase_connected` is `true`.

Do not put the Firebase JSON file in GitHub. If
`FIREBASE_SERVICE_ACCOUNT_BASE64` is present, this version also selects the
persistent backend automatically when `WMS_BACKEND` was omitted.

## Free demo hosting with Render

For a no-card demo deployment, Render's **Free Web Service** can run this Docker-based project while Firebase remains the database. It is suitable for a demo, not continuous warehouse operations: Render spins an idle free service down after 15 minutes and the next request can take about one minute to wake it.

1. Create a **private** GitHub repository and push this project. Never commit Firebase JSON files, `.env`, or `security.env`.
2. Run `Prepare-Render-Firebase-Secret.ps1` locally. It copies the Firebase key in the required encoded form to your clipboard without printing it.
3. In [Render](https://render.com), choose **New → Web Service**, connect the GitHub repository, select **Docker**, and select the **Free** instance type.
4. In the service's Environment screen, add these as **Secret** environment variables: `WMS_QR_SECRET`, `WMS_API_KEY`, `WMS_SESSION_SECRET`, `WMS_ADMIN_USERNAME`, and `WMS_ADMIN_PASSWORD`. Copy their values from `%LOCALAPPDATA%\SmartWarehouse\credentials\security.env`.
5. Add `FIREBASE_SERVICE_ACCOUNT_BASE64` as a **Secret** environment variable and paste the clipboard value from step 2. Add `WMS_ENV=production`, `WMS_BACKEND=firebase`, `WMS_COOKIE_SECURE=true`, and `WMS_SYNC_ADMIN_PASSWORD=1` as normal environment variables.
6. Deploy and open the generated `https://...onrender.com` address. `/api/health` must report `firebase_connected: true` before using the dashboard.

The supplied `render.yaml` records the non-secret production configuration; keep all secret values only in Render's Environment screen.

## Users and permissions

The production dashboard requires a username and password:

- **Administrator** — daily operations, products and QR batches, warehouse settings, and user management.
- **Operator** — Box In, Box Out, Retrieve, and inventory viewing.

An administrator can open **Users** and create an account for each warehouse operator. Every confirmed movement records the signed-in username as its operator, so the recent activity log shows who performed it. Passwords are stored in Firebase only as salted PBKDF2-SHA256 hashes.

Robots and integration clients do not use a human login. They continue to authenticate with `X-WMS-API-Key`, and can provide their equipment identifier as `operator_id`.

Support:

- Phone: **+20 10 11700521**
- WhatsApp: **+20 1553091284**

## Daily use

### Add a product and generate labels

1. Open **Products & QR**.
2. Enter the SKU, product name, fixed units in each box, safety stock, and supplier lead time.
3. If the warehouse uses **Fixed product locations**, choose the product's storage location.
4. Save the product once.
5. Select the product, enter the required number of boxes, and choose **Generate and download**.
6. Print `labels.html` from the downloaded ZIP or use the individual PNG files.

### Process a box

1. On **Home**, choose Box In, Box Out, or Retrieve Box.
2. Scan with a USB reader, open the camera, or type the box ID.
3. Box In and Box Out are recorded immediately.
4. Retrieve asks for a return reason before saving the box back to stock.

No location, SKU, serial, or quantity entry is required for Box In or Box Out. Retrieve asks only for the return reason.

### Change warehouse setup

1. Open **Warehouse Settings**.
2. Build the warehouse using its real level names. Add as many levels as needed (up to eight), for example:
   - `Building × 2`
   - `Floor × 3`
   - `Room × 4`
   - `Shelf × 5`
3. Enter the count for each level. The system previews the number of physical locations and creates every combination when the settings are saved.
4. Enter the default unit capacity for each new location. Each generated location can be edited later with its own capacity and distance from the gate.
5. Choose automatic placement:
   - Automatic and flexible
   - Nearest available
   - Movement-based ABC
   - Fixed product locations
6. Save the warehouse setup.

The builder is not limited to aisle/rack/bin. Its labels can match any warehouse, such as warehouse/room/cabinet, building/floor/cold store/shelf, or one single main storage area. For an irregular section, use the individual-location form below the builder and type its complete real name or path.

The new setup is used by future Box In allocation, box relocation, inventory by location, fixed product locations, analytics, Firebase records, and downloadable reports. Existing boxes are not silently moved. A generated location removed from the layout is hidden only when it is empty; if it still contains stock, the system retains it until the box is moved. Existing QR labels are never rewritten.

## Allocation and analytics

The selected placement method changes real Box In and Retrieve behavior:

- **Automatic and flexible** chooses the suitable location with the most remaining capacity.
- **Nearest available** chooses the eligible location with the lowest distance rank.
- **Movement-based ABC** classifies products from outbound activity and keeps fast-moving Class A products in compatible closer locations.
- **Fixed product locations** uses only the location assigned to that product.

The Home **Warehouse Intelligence** section reports:

- a 0–100 optimization score with separate space, placement, inventory, and setup health;
- live strategy compliance and a proposed relocation plan for existing boxes;
- prioritized recommendations with the finding, exact action, and expected operational impact;
- space utilization by location and across the warehouse, including crowded and critical areas;
- a reorder point estimate from recent daily demand, supplier lead time, and safety stock;
- a recent inventory-turnover estimate;
- average occupied-location travel rank;
- dynamic ABC classification, receiving backlog, and fixed-location setup warnings.

These are operational planning estimates. Reorder and turnover accuracy improves as the system accumulates real Box Out history.

Administrators can download the same live analysis from Home as a formatted PDF management report or an Excel-compatible CSV file. The reports include executive KPIs, recommendations, the location-capacity map, proposed relocations, and product planning.

## Manual operation and optional equipment

The system is fully usable without robots:

- A USB handheld scanner acts like a keyboard and submits on Enter.
- The local device camera can scan directly from the operation page.
- A box ID can be typed or pasted when a scanner is unavailable.

The camera works on `localhost`. Browsers require HTTPS for camera access when opening the dashboard from another device. USB scanning and manual entry still work over a trusted local network.

Optional automation can use:

```http
POST /api/scan/resolve
X-WMS-API-Key: your-api-key

POST /api/simple-operations
X-WMS-API-Key: your-api-key
```

Advanced endpoints remain available for integrations that need explicit Receive, Putaway, Move, Pick, Ship, Return, Count, or Adjust events, but those steps are not exposed in the daily dashboard.

Equipment details are intentionally hidden from the normal dashboard. The secured connection point remains documented here for an integration engineer, and a ready adapter is included at `examples/webots_movement_client.py`. On the robot controller set:

```powershell
$env:WMS_SERVER_URL="https://YOUR-WMS-ADDRESS"
$env:WMS_API_KEY="YOUR-PROTECTED-API-KEY"
$env:WMS_EQUIPMENT_ID="ROBOT-01"
```

Product documents keep the fields staff configure at the top level and expose a
small `inventory` map with `units_in_warehouse` and `units_available`. QR serial
counters and internal activity stay under `system_generated`. New Firestore
movement documents use `IN`, `OUT`, and `RETRIEVE` in `movement_type`.

Purchase and selling prices are entered per box. Every Box In snapshots those
prices on the physical box, so changing a product price later does not rewrite
old stock or profit history. A separate `inventory_history` collection stores
IN, OUT, RETRIEVE, and internal MOVE events. A Move changes a box location only;
it never changes its quantity, stock value, sales, cost, or profit. Each document has a readable
`box_snapshot` for the purchase/selling prices and a `financial_effect` section
for sales, cost, and profit.

Historical documents keep their old shape until migrated. The supplied tool simplifies products and movement names together. Preview first, then apply:

```powershell
.\.venv\Scripts\python.exe .\tools\simplify_firestore.py
.\.venv\Scripts\python.exe .\tools\simplify_firestore.py --apply
```

## Reset warehouse data in Firebase

Close the running server, then double-click `Reset-Firebase.cmd`. It first lists the
documents that would be removed. The reset runs only after typing
`RESET-WAREHOUSE-DATA`, creates a JSON backup under
`%LOCALAPPDATA%\SmartWarehouse\backups`, and preserves all users and administrator
login data. Products, QR labels, boxes, movements, locations, and warehouse settings
are reset; clean default settings and locations are then created.

## Important endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/api/settings` | Read or save warehouse setup |
| POST | `/api/login` | Start a dashboard user session |
| POST | `/api/logout` | End the dashboard user session |
| GET | `/api/me` | Current signed-in user |
| GET/POST | `/api/users` | List or create users (administrator only) |
| GET/POST | `/api/products` | Product catalog |
| GET/POST | `/api/locations` | Real storage locations, capacities, and distance/ABC rules |
| GET | `/api/stock-units` | Current physical boxes |
| GET/POST | `/api/movements` | Advanced explicit movement API |
| POST | `/api/simple-operations` | Box In, Box Out, and Retrieve workflows |
| POST | `/api/box-relocations` | Move a whole box to another storage location without changing stock |
| POST | `/api/scan/resolve` | Resolve a signed QR or raw box ID |
| POST | `/api/qr/batches` | Generate 1–5000 unique box labels |
| GET | `/api/dashboard` | Dashboard data |
| GET | `/api/reports/warehouse.pdf` | Download the management PDF report (administrator only) |
| GET | `/api/reports/warehouse.csv` | Download the Excel-compatible analysis (administrator only) |
| GET | `/api/health` | Server and backend status |

The old `/api/scan` endpoint resolves a QR only; it does not auto-toggle stock.

## QR independence

Example QR payload:

```text
WMS1|C|ITEM-104-SN000001|signature
```

It does **not** contain:

- quantity;
- current location;
- IN or OUT state;
- warehouse layout;
- allocation or picking strategy.

Do not change `WMS_QR_SECRET` after printing real labels. The setup script reuses the same secret from the user credentials folder when the project is updated or moved.

## Local demo mode

For a temporary non-Firebase test:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe main_server.py
```

Then open `http://127.0.0.1:5000`. The default `memory` backend resets when the server stops.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The 63-test Python suite covers QR signature stability, batch serial uniqueness, fixed box quantities, price snapshots, profit history, internal box relocation, empty-warehouse scoring, idempotency, strict fixed-location placement, capacity checks, settings-aware warehouse intelligence, readable Firebase inventory schemas, safe Firebase reset behavior, PDF/CSV reports, Firebase-ready API behavior, production security, login and roles, operator audit history, settings persistence, and the full Box In → Box Out → Retrieve workflow. A separate DOM test verifies login, administrator/operator views, user creation, locations, intelligence analytics, box relocation, report downloads, immediate Arabic/English switching without a refresh, the scan-first interface, box pricing, and settings persistence.

## Legacy data

`tools/migrate_legacy_firestore.py` performs a dry run by default and does not delete the old collections:

```powershell
.\.venv\Scripts\python.exe tools\migrate_legacy_firestore.py
```

After reviewing conflicts and taking a Firestore backup:

```powershell
.\.venv\Scripts\python.exe tools\migrate_legacy_firestore.py --apply
```
