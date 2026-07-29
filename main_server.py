from __future__ import annotations

import csv
import hmac
import html
import io
import logging
import os
import re
import time
import uuid
import zipfile
from pathlib import Path

import qrcode
from flask import Flask, jsonify, request, send_file, send_from_directory
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from waitress import serve
from werkzeug.middleware.proxy_fix import ProxyFix

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from wms.auth import (
    hash_password,
    normalize_username,
    validate_password,
    validate_role,
    validate_username,
    verify_password,
)
from wms.errors import DomainError
from wms.qr_codec import QRCodec
from wms.reports import build_warehouse_csv, build_warehouse_pdf
from wms.repository import create_repository_from_environment
from wms.service import WarehouseService

BASE_DIR = Path(__file__).resolve().parent
LOGGER = logging.getLogger("smart_warehouse")
DASHBOARD_COOKIE = "wms_dashboard_session"
DASHBOARD_SESSION_MAX_AGE = 60 * 60 * 24 * 30
USER_SESSION_COOKIE = "wms_user_session"
USER_SESSION_MAX_AGE = 60 * 60 * 12


def _qr_png_bytes(payload: str, *, box_size: int = 10) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=4,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._") or "label"


def _build_qr_batch_zip(batch: dict) -> io.BytesIO:
    archive_buffer = io.BytesIO()
    manifest_buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        manifest_buffer,
        fieldnames=[
            "container_id",
            "sku",
            "serial_number",
            "units_per_box",
            "qr_payload",
        ],
    )
    writer.writeheader()

    label_cards = []
    with zipfile.ZipFile(
        archive_buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
    ) as archive:
        for label in batch["labels"]:
            filename = f"{_safe_filename(label['container_id'])}.png"
            archive.writestr(
                f"qrs/{filename}",
                _qr_png_bytes(label["qr_payload"], box_size=7),
            )
            writer.writerow(
                {
                    "container_id": label["container_id"],
                    "sku": label["sku"],
                    "serial_number": label["serial_number"],
                    "units_per_box": label["units_per_box"],
                    "qr_payload": label["qr_payload"],
                }
            )
            label_cards.append(
                """
                <article class="label">
                    <img src="{image_path}" alt="QR {container_id}">
                    <strong>{container_id}</strong>
                    <span>SKU: {sku}</span>
                    <span>Units per box: {units_per_box}</span>
                </article>
                """.format(
                    image_path=html.escape(f"qrs/{filename}", quote=True),
                    container_id=html.escape(str(label["container_id"])),
                    sku=html.escape(str(label["sku"])),
                    units_per_box=html.escape(str(label["units_per_box"])),
                )
            )

        archive.writestr(
            "manifest.csv",
            "\ufeff" + manifest_buffer.getvalue(),
        )
        archive.writestr(
            "labels.html",
            """<!doctype html>
<html lang="en" dir="ltr">
<head>
    <meta charset="utf-8">
    <title>QR Batch {batch_id}</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{ margin: 0; padding: 12mm; font-family: "Segoe UI", Arial, sans-serif; }}
        header {{ margin-bottom: 8mm; }}
        h1 {{ margin: 0 0 2mm; font-size: 20px; }}
        p {{ margin: 0; color: #475467; }}
        .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5mm; }}
        .label {{
            display: grid; justify-items: center; gap: 2mm; break-inside: avoid;
            padding: 4mm; border: 1px dashed #98a2b3; text-align: center;
        }}
        .label img {{ width: 42mm; height: 42mm; object-fit: contain; }}
        .label strong {{ direction: ltr; font-size: 13px; }}
        .label span {{ font-size: 11px; color: #344054; }}
        @media print {{
            body {{ padding: 6mm; }}
            header {{ display: none; }}
        }}
    </style>
</head>
<body>
    <header>
        <h1>{product_name} — {count} boxes</h1>
        <p>SKU: {sku} · Units per box: {units_per_box} · Batch: {batch_id}</p>
    </header>
    <main class="grid">{cards}</main>
</body>
</html>
""".format(
                batch_id=html.escape(str(batch["batch_id"])),
                product_name=html.escape(str(batch["product_name"])),
                count=html.escape(str(batch["count"])),
                sku=html.escape(str(batch["sku"])),
                units_per_box=html.escape(str(batch["units_per_box"])),
                cards="".join(label_cards),
            ),
        )

    archive_buffer.seek(0)
    return archive_buffer


def _create_qr_codec() -> QRCodec:
    environment = os.getenv("WMS_ENV", "development").strip().lower()
    secret = os.getenv("WMS_QR_SECRET", "").strip()
    if not secret and environment == "production":
        raise RuntimeError("WMS_QR_SECRET is required in production.")
    if not secret:
        secret = "development-only-smart-wms-secret"
        LOGGER.warning("Using the development QR secret. Configure WMS_QR_SECRET before deployment.")
    return QRCodec(secret)


def _require_api_key_in_production() -> None:
    """Fail fast in production if WMS_API_KEY is missing.

    Previously a missing key only surfaced as a 'security_warning' string
    inside /api/health that nobody is forced to read, leaving every write
    endpoint (the ones robots/scanners call too) open with no auth at all.
    In production this is now a hard startup failure, same as WMS_QR_SECRET.
    """
    environment = os.getenv("WMS_ENV", "development").strip().lower()
    api_key = os.getenv("WMS_API_KEY", "").strip()
    if environment == "production" and not api_key:
        raise RuntimeError("WMS_API_KEY is required in production.")
    if not api_key:
        LOGGER.info("WMS_API_KEY is not set; development write endpoints are open.")


def _create_user_session_serializer() -> URLSafeTimedSerializer:
    # Falls back to WMS_QR_SECRET (already mandatory in production) so this
    # feature doesn't demand yet another required env var on top of it.
    secret = (
        os.getenv("WMS_SESSION_SECRET", "").strip()
        or os.getenv("WMS_QR_SECRET", "").strip()
    )
    if not secret:
        secret = "development-only-smart-wms-session-secret"
        LOGGER.warning("Using the development session secret. Configure WMS_SESSION_SECRET before deployment.")
    return URLSafeTimedSerializer(secret, salt="smart-wms-user-session")


def _bootstrap_admin_user(repo) -> None:
    """Create the configured admin, optionally sync its local recovery password."""
    username = os.getenv("WMS_ADMIN_USERNAME", "").strip()
    password = os.getenv("WMS_ADMIN_PASSWORD", "").strip()
    if not username or not password:
        return
    normalized = normalize_username(username)
    existing_user = repo.get_user(normalized)
    if existing_user and os.getenv("WMS_SYNC_ADMIN_PASSWORD", "").strip() != "1":
        return
    if existing_user:
        repo.save_user(
            {
                **existing_user,
                "username": validate_username(normalized),
                "password_hash": hash_password(validate_password(password)),
                "role": "admin",
                "active": True,
            }
        )
        LOGGER.info("Synced the local bootstrap password for admin user '%s'.", normalized)
        return
    repo.save_user(
        {
            "username": validate_username(normalized),
            "password_hash": hash_password(validate_password(password)),
            "role": "admin",
            "active": True,
        }
    )
    LOGGER.info("Bootstrapped admin user '%s' from WMS_ADMIN_USERNAME/WMS_ADMIN_PASSWORD.", normalized)


def create_app(repository=None) -> Flask:
    app = Flask(__name__, static_folder=None)
    # Cloud Run terminates HTTPS before forwarding to this Flask process.
    # Trust its single proxy hop so session cookies stay Secure on the public URL.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config["JSON_SORT_KEYS"] = False
    _require_api_key_in_production()
    repo = repository or create_repository_from_environment()
    service = WarehouseService(repo, _create_qr_codec())
    capacity_migration = service.ensure_box_capacity_accounting()
    if capacity_migration.get("migrated"):
        LOGGER.info(
            "Rebuilt location occupancy for box-based capacity across %s locations.",
            capacity_migration.get("location_count", 0),
        )
    app.extensions["warehouse_service"] = service
    user_serializer = _create_user_session_serializer()
    _bootstrap_admin_user(repo)
    configured_users = repo.list_users()
    auth_required = bool(configured_users)
    if (
        os.getenv("WMS_ENV", "development").strip().lower() == "production"
        and not any(
            user.get("role") == "admin" and user.get("active", True)
            for user in configured_users
        )
    ):
        raise RuntimeError(
            "An active administrator account is required in production. "
            "Set WMS_ADMIN_USERNAME and WMS_ADMIN_PASSWORD for first startup."
        )
    app.config["WMS_AUTH_REQUIRED"] = auth_required
    login_attempts: dict[str, list[float]] = {}

    def current_user() -> dict | None:
        """Return {'username', 'role'} for a valid login session, else None.

        This identifies *who is operating the dashboard/scanner*. It is
        separate from the WMS_API_KEY / dashboard-session gate in
        protect_mutations, which decides *whether a request is allowed at
        all* (robots and scripts keep authenticating with X-WMS-API-Key and
        never need a login session).
        """
        token = request.cookies.get(USER_SESSION_COOKIE, "")
        if not token:
            return None
        try:
            data = user_serializer.loads(token, max_age=USER_SESSION_MAX_AGE)
        except (BadSignature, SignatureExpired):
            return None
        if not isinstance(data, dict) or "username" not in data or "role" not in data:
            return None
        return data

    def api_key_is_valid() -> bool:
        expected = os.getenv("WMS_API_KEY", "").strip()
        supplied = request.headers.get("X-WMS-API-Key", "")
        return bool(expected and supplied and hmac.compare_digest(expected, supplied))

    def dashboard_session_is_valid(expected: str) -> bool:
        token = request.cookies.get(DASHBOARD_COOKIE, "")
        if not token:
            return False
        serializer = URLSafeTimedSerializer(expected, salt="smart-wms-dashboard")
        try:
            return (
                serializer.loads(token, max_age=DASHBOARD_SESSION_MAX_AGE)
                == "local-dashboard"
            )
        except (BadSignature, SignatureExpired):
            return False

    def admin_access_required() -> bool:
        if request.path == "/api/users":
            return True
        if request.path.startswith("/api/reports/"):
            return True
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return False
        return (
            request.path in {
                "/api/settings",
                "/api/products",
                "/api/locations",
                "/api/qr/batches",
            }
            or request.path.startswith("/api/reallocation/tasks/")
        )

    @app.before_request
    def protect_api_access():
        if not request.path.startswith("/api/"):
            return None

        # Vercel rewrites the public site URL to its Python entry point.  That
        # entry point must remain public so it can render the login screen and
        # create the short-lived dashboard bootstrap cookie; it is not an API
        # endpoint that returns warehouse data.
        if request.path in {"/api/index", "/api/health", "/api/auth/status"}:
            return None

        expected = os.getenv("WMS_API_KEY", "").strip()
        equipment_request = api_key_is_valid()

        if request.path == "/api/login":
            if expected and not equipment_request and not dashboard_session_is_valid(expected):
                return jsonify(
                    {
                        "status": "error",
                        "error": "UNTRUSTED_DEVICE",
                        "message": "افتح صفحة النظام قبل تسجيل الدخول.",
                    }
                ), 401
            return None

        if request.path == "/api/logout":
            return None

        # Robots and integration clients authenticate with the API key and do
        # not need an interactive dashboard account.
        if equipment_request:
            return None

        if auth_required:
            user = current_user()
            if not user:
                return jsonify(
                    {
                        "status": "error",
                        "error": "UNAUTHENTICATED",
                        "message": "سجل الدخول للمتابعة.",
                    }
                ), 401
            if admin_access_required() and user.get("role") != "admin":
                return jsonify(
                    {
                        "status": "error",
                        "error": "FORBIDDEN",
                        "message": "هذه العملية تحتاج صلاحية المدير.",
                    }
                ), 403

        if (
            request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and expected
            and not dashboard_session_is_valid(expected)
        ):
            return jsonify(
                {
                    "status": "error",
                    "error": "UNAUTHORIZED",
                    "message": "حدث صفحة النظام وحاول مرة اخرى.",
                }
            ), 401
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
        return response

    @app.errorhandler(DomainError)
    def handle_domain_error(error: DomainError):
        return jsonify(error.to_dict()), error.status_code

    @app.errorhandler(404)
    def handle_not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify(
                {
                    "status": "error",
                    "error": "NOT_FOUND",
                    "message": "مسار API المطلوب غير موجود.",
                }
            ), 404
        return send_from_directory(BASE_DIR / "dashboard", "index.html")

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        reference = uuid.uuid4().hex[:8].upper()
        LOGGER.exception("Unhandled request error [%s]", reference)
        return jsonify(
            {
                "status": "error",
                "error": "INTERNAL_SERVER_ERROR",
                "message": "حدث خطأ داخلي في السيرفر.",
                "reference": reference,
            }
        ), 500

    @app.get("/api/health")
    def health():
        api_key_configured = bool(os.getenv("WMS_API_KEY", "").strip())
        backend = os.getenv("WMS_BACKEND", "memory").strip().lower()

        firebase_connected = None
        firebase_error = None
        if backend == "firebase":
            try:
                # A real, lightweight read against Firestore. If the service
                # account key is invalid, the project is unreachable, or
                # permissions are missing, this raises instead of silently
                # reporting a healthy backend.
                repo.get_config()
                firebase_connected = True
            except Exception:  # noqa: BLE001 - the detailed failure stays in the protected log
                LOGGER.exception("Firebase health check failed")
                firebase_connected = False
                firebase_error = (
                    "Firestore connection failed. Check the Firebase project, "
                    "service account permissions, and internet connection."
                )

        payload = {
            "status": "ok",
            "backend": backend,
            "api_key_configured": api_key_configured,
            "auth_required": auth_required,
            "security_warning": "" if api_key_configured else "WMS_API_KEY is not configured.",
        }
        if backend == "firebase":
            payload["firebase_connected"] = firebase_connected
            payload["firebase_error"] = firebase_error
        return jsonify(payload), (200 if firebase_connected is not False else 503)

    @app.get("/api/auth/status")
    def auth_status():
        return jsonify(
            {
                "status": "ok",
                "auth_required": auth_required,
            }
        )

    @app.post("/api/login")
    def login():
        payload = request.get_json(silent=True) or {}
        username = normalize_username(payload.get("username", ""))
        password = str(payload.get("password", ""))
        remote_address = request.remote_addr or "unknown"
        now = time.monotonic()
        recent_attempts = [
            attempted_at
            for attempted_at in login_attempts.get(remote_address, [])
            if now - attempted_at < 300
        ]
        if len(recent_attempts) >= 8:
            return jsonify(
                {
                    "status": "error",
                    "error": "TOO_MANY_LOGIN_ATTEMPTS",
                    "message": "محاولات كثيرة غير ناجحة انتظر عدة دقائق ثم حاول مرة اخرى.",
                }
            ), 429
        user = repo.get_user(username) if username else None
        if (
            not user
            or not user.get("active", True)
            or not verify_password(password, user.get("password_hash", ""))
        ):
            recent_attempts.append(now)
            login_attempts[remote_address] = recent_attempts
            return jsonify(
                {
                    "status": "error",
                    "error": "INVALID_CREDENTIALS",
                    "message": "اسم المستخدم او كلمة المرور غير صحيح.",
                }
            ), 401
        login_attempts.pop(remote_address, None)
        token = user_serializer.dumps({"username": user["username"], "role": user["role"]})
        response = jsonify({"status": "success", "username": user["username"], "role": user["role"]})
        response.set_cookie(
            USER_SESSION_COOKIE,
            token,
            max_age=USER_SESSION_MAX_AGE,
            httponly=True,
            samesite="Strict",
            secure=request.is_secure,
            path="/",
        )
        return response

    @app.post("/api/logout")
    def logout():
        response = jsonify({"status": "success"})
        response.delete_cookie(USER_SESSION_COOKIE, path="/")
        return response

    @app.get("/api/me")
    def me():
        user = current_user()
        if not user:
            return jsonify(
                {
                    "status": "error",
                    "error": "UNAUTHENTICATED",
                    "message": "سجل الدخول للمتابعة.",
                }
            ), 401
        return jsonify({"status": "success", **user})

    @app.route("/api/users", methods=["GET", "POST"])
    def users():
        requester = current_user()
        if not requester or requester.get("role") != "admin":
            return jsonify(
                {
                    "status": "error",
                    "error": "FORBIDDEN",
                    "message": "هذه العملية تحتاج صلاحية المدير.",
                }
            ), 403
        if request.method == "GET":
            visible = [
                {
                    "username": user["username"],
                    "role": user["role"],
                    "active": user.get("active", True),
                }
                for user in repo.list_users()
            ]
            return jsonify({"users": visible})
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        username = validate_username(payload.get("username", ""))
        password = validate_password(payload.get("password", ""))
        role = validate_role(payload.get("role", "operator"))
        if repo.get_user(username):
            raise DomainError(
                "A user with this username already exists.",
                code="USER_ALREADY_EXISTS",
                status_code=409,
            )
        saved = repo.save_user(
            {
                "username": username,
                "password_hash": hash_password(password),
                "role": role,
                "active": True,
            }
        )
        return jsonify({"status": "success", "username": saved["username"], "role": saved["role"]}), 201

    @app.route("/api/settings", methods=["GET", "POST"])
    def settings():
        if request.method == "GET":
            return jsonify(service.get_settings())
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        return jsonify({"status": "success", **service.change_settings(payload)})

    @app.route("/api/products", methods=["GET", "POST"])
    def products():
        if request.method == "GET":
            return jsonify({"products": service.list_products()})
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        return jsonify({"status": "success", "product": service.save_product(payload)}), 201

    @app.route("/api/locations", methods=["GET", "POST"])
    def locations():
        if request.method == "GET":
            return jsonify({"locations": service.list_locations()})
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        return jsonify({"status": "success", "location": service.save_location(payload)}), 201

    @app.get("/api/stock-units")
    def stock_units():
        return jsonify({"stock_units": service.list_stock_units()})

    @app.route("/api/movements", methods=["GET", "POST"])
    def movements():
        if request.method == "GET":
            limit = request.args.get("limit", "50")
            try:
                parsed_limit = max(1, min(int(limit), 200))
            except ValueError:
                raise DomainError("قيمة limit يجب ان تكون رقما.", code="INVALID_LIMIT")
            return jsonify({"movements": repo.list_movements(parsed_limit)})
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        session_user = current_user()
        if session_user:
            # A logged-in dashboard user is authoritative for who performed the
            # movement; an unauthenticated caller (e.g. a robot/script using
            # only X-WMS-API-Key) may still set its own operator_id untouched.
            payload = {**payload, "operator_id": session_user["username"]}
        result = service.create_movement(payload)
        return jsonify(result), (200 if result.get("duplicate") else 201)

    @app.get("/api/inventory-history")
    def inventory_history():
        limit = request.args.get("limit", "200")
        try:
            parsed_limit = max(1, min(int(limit), 1000))
        except ValueError:
            raise DomainError("قيمة limit يجب أن تكون رقمًا.", code="INVALID_LIMIT")
        return jsonify(
            {
                "inventory_history": repo.list_inventory_history(parsed_limit),
            }
        )

    @app.post("/api/simple-operations")
    def simple_operations():
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        session_user = current_user()
        if session_user:
            payload = {**payload, "operator_id": session_user["username"]}
        return jsonify(service.execute_simple_operation(payload))

    @app.post("/api/box-relocations")
    def relocate_box():
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        session_user = current_user()
        if session_user:
            payload = {**payload, "operator_id": session_user["username"]}
        return jsonify(service.relocate_box(payload))

    @app.get("/api/dashboard")
    def dashboard_data():
        include_records = request.args.get("include_records", "").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        return jsonify(service.dashboard(include_records=include_records))

    @app.get("/api/reports/warehouse.pdf")
    def warehouse_pdf_report():
        report = io.BytesIO(build_warehouse_pdf(service.dashboard()))
        report.seek(0)
        return send_file(
            report,
            mimetype="application/pdf",
            as_attachment=True,
            download_name="Smart-Warehouse-Intelligence-Report.pdf",
        )

    @app.get("/api/reports/warehouse.csv")
    def warehouse_csv_report():
        report = io.BytesIO(build_warehouse_csv(service.dashboard()))
        report.seek(0)
        return send_file(
            report,
            mimetype="text/csv; charset=utf-8",
            as_attachment=True,
            download_name="Smart-Warehouse-Intelligence-Report.csv",
        )

    @app.get("/api/allocation/suggest")
    def allocation_suggestion():
        unit_id = request.args.get("unit_id", "")
        return jsonify({"status": "success", **service.suggest_unit_location(unit_id)})

    @app.get("/api/picking/suggest")
    def picking_suggestion():
        sku = request.args.get("sku", "")
        quantity = request.args.get("quantity", "")
        return jsonify(
            {
                "status": "success",
                **service.suggest_picking(sku, quantity),
            }
        )

    @app.get("/api/reallocation/tasks")
    def reallocation_tasks():
        status = request.args.get("status")
        return jsonify({"tasks": service.get_reallocation_tasks(status)})

    @app.post("/api/reallocation/tasks/<task_id>/complete")
    def complete_reallocation(task_id: str):
        payload = request.get_json(silent=True) or {}
        return jsonify(service.complete_reallocation_task(task_id, payload))

    @app.get("/api/qr/payload")
    def qr_payload():
        entity_type = request.args.get("entity_type", "")
        entity_id = request.args.get("entity_id", "")
        payload = service.generate_qr_payload(entity_type, entity_id)
        return jsonify({"entity_type": entity_type.upper(), "entity_id": entity_id, "qr_payload": payload})

    @app.get("/api/qr/image")
    def qr_image():
        entity_type = request.args.get("entity_type", "")
        entity_id = request.args.get("entity_id", "")
        download = request.args.get("download", "false").lower() == "true"
        payload = service.generate_qr_payload(entity_type, entity_id)
        buffer = io.BytesIO(_qr_png_bytes(payload))
        buffer.seek(0)
        filename = f"{entity_type.upper()}-{entity_id}.png"
        return send_file(
            buffer,
            mimetype="image/png",
            as_attachment=download,
            download_name=filename,
        )

    @app.post("/api/qr/batches")
    def qr_batch():
        payload = request.get_json(silent=True)
        if payload is None:
            raise DomainError("بيانات JSON مطلوبة.", code="JSON_BODY_REQUIRED")
        batch = service.generate_container_qr_batch(
            payload.get("sku", ""),
            payload.get("count"),
        )
        response = send_file(
            _build_qr_batch_zip(batch),
            mimetype="application/zip",
            as_attachment=True,
            download_name=(
                f"QR-BATCH-{_safe_filename(batch['sku'])}-"
                f"{_safe_filename(batch['batch_id'])}.zip"
            ),
        )
        response.headers["X-WMS-Batch-ID"] = batch["batch_id"]
        response.headers["X-WMS-QR-Count"] = str(batch["count"])
        response.headers["X-WMS-Total-Units"] = str(batch["total_units"])
        return response

    @app.post("/api/scan/resolve")
    def resolve_scan():
        payload = request.get_json(silent=True) or {}
        qr_value = payload.get("qr_code", "")
        return jsonify({"status": "success", **service.resolve_scan_value(qr_value)})

    @app.post("/api/scan")
    def legacy_scan():
        payload = request.get_json(silent=True) or {}
        qr_value = payload.get("qr_code", "")
        resolved = service.resolve_qr(qr_value)
        return jsonify(
            {
                "status": "resolved",
                "message": "تمت قراءة QR وارسل الحركة المطلوبة الى /api/movements.",
                "deprecated_auto_toggle": True,
                **resolved,
            }
        )

    def dashboard_response():
        response = send_from_directory(BASE_DIR / "dashboard", "index.html")
        expected = os.getenv("WMS_API_KEY", "").strip()
        # This is a same-origin dashboard bootstrap cookie, not the equipment
        # API key. It lets the public HTTPS dashboard reach the login endpoint
        # while actual write access still requires a signed-in user or the API
        # key. It is Secure when the request arrived through Cloud Run HTTPS.
        if expected:
            serializer = URLSafeTimedSerializer(expected, salt="smart-wms-dashboard")
            response.set_cookie(
                DASHBOARD_COOKIE,
                serializer.dumps("local-dashboard"),
                max_age=DASHBOARD_SESSION_MAX_AGE,
                httponly=True,
                samesite="Strict",
                secure=request.is_secure,
                path="/",
            )
        return response

    @app.get("/")
    def dashboard_page():
        return dashboard_response()

    @app.get("/api/index")
    def vercel_dashboard_entry():
        """Serve the dashboard when Vercel rewrites `/` to `/api/index`."""
        return dashboard_response()

    @app.get("/dashboard/<path:filename>")
    def dashboard_assets(filename: str):
        return send_from_directory(BASE_DIR / "dashboard", filename)

    return app


app = create_app()


if __name__ == "__main__":
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    host = os.getenv("WMS_HOST", "0.0.0.0")
    # Cloud Run supplies PORT=8080; local Windows startup keeps WMS_PORT=5000.
    port = int(os.getenv("PORT") or os.getenv("WMS_PORT", "5000"))
    threads = int(os.getenv("WMS_THREADS", "8"))
    serve(app, host=host, port=port, threads=threads)
