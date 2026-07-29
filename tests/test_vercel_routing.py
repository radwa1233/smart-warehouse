"""Regression checks for Vercel's static dashboard files.

The Vercel function must receive the application page and API routes, while
the browser must receive CSS and JavaScript directly from ``/dashboard``.
"""

import json
from pathlib import Path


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
