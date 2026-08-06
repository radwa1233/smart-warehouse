"""Regression checks for Vercel's static dashboard files.

The Vercel function must receive the application page and API routes, while
the browser must receive CSS and JavaScript directly from ``/dashboard``.
"""

import json
from pathlib import Path

from main_server import create_app
from wms.repository import InMemoryWarehouseRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_vercel_does_not_rewrite_dashboard_assets_to_the_api_function():
    config = json.loads((PROJECT_ROOT / "vercel.json").read_text(encoding="utf-8"))

    assert config["rewrites"] == [
        {"source": "/api/(.*)", "destination": "/api/index"},
        {"source": "/", "destination": "/api/index"},
    ]


def test_dashboard_references_static_assets():
    html = (PROJECT_ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")

    for asset in (
        "/dashboard/styles.css",
        "/dashboard/vendor/html5-qrcode.min.js",
        "/dashboard/i18n.js",
        "/dashboard/app.js",
    ):
        assert asset in html


def test_vercel_entry_serves_login_page_and_bootstrap_cookie(monkeypatch):
    monkeypatch.setenv("WMS_API_KEY", "vercel-routing-test-key")
    monkeypatch.setenv("WMS_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("WMS_ADMIN_PASSWORD", "SuperSecret123")
    monkeypatch.setenv("WMS_QR_SECRET", "routing-test-secret-that-is-long")
    monkeypatch.delenv("WMS_ENV", raising=False)

    app = create_app(InMemoryWarehouseRepository())
    app.testing = True
    response = app.test_client().get(
        "/api/index",
        headers={"X-Forwarded-Proto": "https"},
    )

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b'id="login-screen"' in response.data
    cookie = response.headers.get("Set-Cookie", "")
    assert "wms_dashboard_session=" in cookie
    assert "Secure" in cookie


def test_vercel_entry_is_not_returned_as_unauthenticated(monkeypatch):
    monkeypatch.setenv("WMS_API_KEY", "vercel-routing-test-key")
    monkeypatch.setenv("WMS_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("WMS_ADMIN_PASSWORD", "SuperSecret123")
    monkeypatch.setenv("WMS_QR_SECRET", "routing-test-secret-that-is-long")
    monkeypatch.delenv("WMS_ENV", raising=False)

    app = create_app(InMemoryWarehouseRepository())
    app.testing = True
    response = app.test_client().get("/api/index")

    assert response.status_code == 200
    assert response.get_json(silent=True) is None


def test_dashboard_assets_keep_their_real_content_types(monkeypatch):
    monkeypatch.setenv("WMS_QR_SECRET", "routing-test-secret-that-is-long")
    app = create_app(InMemoryWarehouseRepository())
    app.testing = True
    client = app.test_client()

    expected_types = {
        "/dashboard/styles.css": "text/css",
        "/dashboard/app.js": "text/javascript",
        "/dashboard/i18n.js": "text/javascript",
    }
    for path, expected_type in expected_types.items():
        response = client.get(path)
        assert response.status_code == 200
        assert response.mimetype == expected_type
