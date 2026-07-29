from __future__ import annotations

import io
import os
import unittest
import zipfile

os.environ.setdefault("WMS_QR_SECRET", "integration-test-secret-that-is-long")

from main_server import create_app
from wms.repository import InMemoryWarehouseRepository


class WarehouseApiTests(unittest.TestCase):
    def setUp(self) -> None:
        os.environ.pop("WMS_API_KEY", None)
        os.environ.pop("WMS_ENV", None)
        os.environ.pop("WMS_BACKEND", None)
        os.environ.pop("WMS_ADMIN_USERNAME", None)
        os.environ.pop("WMS_ADMIN_PASSWORD", None)
        os.environ.pop("WMS_SESSION_SECRET", None)
        self.repository = InMemoryWarehouseRepository()
        self.app = create_app(self.repository)
        self.app.testing = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        os.environ.pop("WMS_API_KEY", None)
        os.environ.pop("WMS_ENV", None)
        os.environ.pop("WMS_BACKEND", None)
        os.environ.pop("WMS_ADMIN_USERNAME", None)
        os.environ.pop("WMS_ADMIN_PASSWORD", None)
        os.environ.pop("WMS_SESSION_SECRET", None)

    def test_production_without_api_key_refuses_to_start(self) -> None:
        os.environ["WMS_ENV"] = "production"
        os.environ["WMS_API_KEY"] = ""
        with self.assertRaises(RuntimeError):
            create_app(InMemoryWarehouseRepository())

    def test_production_without_admin_refuses_to_start(self) -> None:
        os.environ["WMS_ENV"] = "production"
        os.environ["WMS_API_KEY"] = "production-api-key"
        with self.assertRaises(RuntimeError):
            create_app(InMemoryWarehouseRepository())

    def test_login_flow_and_admin_only_user_management(self) -> None:
        os.environ["WMS_ADMIN_USERNAME"] = "admin"
        os.environ["WMS_ADMIN_PASSWORD"] = "SuperSecret123"
        repo = InMemoryWarehouseRepository()
        app = create_app(repo)
        app.testing = True
        client = app.test_client()

        self.assertTrue(client.get("/api/auth/status").get_json()["auth_required"])
        self.assertEqual(client.get("/api/dashboard").status_code, 401)

        bad_login = client.post("/api/login", json={"username": "admin", "password": "nope"})
        self.assertEqual(bad_login.status_code, 401)

        good_login = client.post(
            "/api/login", json={"username": "admin", "password": "SuperSecret123"}
        )
        self.assertEqual(good_login.status_code, 200)
        self.assertEqual(good_login.get_json()["role"], "admin")

        me_response = client.get("/api/me")
        self.assertEqual(me_response.get_json()["username"], "admin")

        create_user = client.post(
            "/api/users",
            json={"username": "operator1", "password": "opPass1234", "role": "operator"},
        )
        self.assertEqual(create_user.status_code, 201)
        duplicate_user = client.post(
            "/api/users",
            json={"username": "operator1", "password": "anotherPass1", "role": "operator"},
        )
        self.assertEqual(duplicate_user.status_code, 409)
        visible_users = client.get("/api/users").get_json()["users"]
        self.assertNotIn("password_hash", visible_users[0])

        self.assertEqual(
            client.post(
                "/api/products",
                json={
                    "sku": "AUTH-ITEM",
                    "name": "Authenticated item",
                    "tracking_type": "CONTAINER",
                    "units_per_box": 4,
                },
            ).status_code,
            201,
        )
        self.assertEqual(
            client.post(
                "/api/qr/batches",
                json={"sku": "AUTH-ITEM", "count": 1},
            ).status_code,
            200,
        )

        client.post("/api/logout")
        self.assertEqual(client.get("/api/me").status_code, 401)

        client.post("/api/login", json={"username": "operator1", "password": "opPass1234"})
        self.assertEqual(client.get("/api/users").status_code, 403)
        self.assertEqual(
            client.post(
                "/api/settings",
                json={"warehouse_name": "Operator cannot change this"},
            ).status_code,
            403,
        )
        simple_operation = client.post(
            "/api/simple-operations",
            json={
                "operation_type": "IN",
                "unit_id": "AUTH-ITEM-SN000001",
                "operation_id": "AUTH-OP-IN",
            },
        )
        self.assertEqual(simple_operation.status_code, 200)
        self.assertTrue(
            all(
                movement["operator_id"] == "operator1"
                for movement in simple_operation.get_json()["movements"]
            )
        )

    def test_movement_operator_id_comes_from_session_not_client_payload(self) -> None:
        os.environ["WMS_ADMIN_USERNAME"] = "admin"
        os.environ["WMS_ADMIN_PASSWORD"] = "SuperSecret123"
        os.environ["WMS_API_KEY"] = "equipment-test-api-key"
        repo = InMemoryWarehouseRepository()
        app = create_app(repo)
        app.testing = True
        client = app.test_client()
        equipment_headers = {"X-WMS-API-Key": "equipment-test-api-key"}
        client.post(
            "/api/products",
            json={"sku": "SKU-OP", "name": "Op Test", "units_per_box": 1},
            headers=equipment_headers,
        )

        # Unauthenticated (robot-style, API-key-only) callers keep their own operator_id.
        robot_response = client.post(
            "/api/movements",
            json={"movement_type": "RECEIVE", "sku": "SKU-OP", "quantity": 1, "operator_id": "ROBOT-1"},
            headers=equipment_headers,
        )
        self.assertEqual(robot_response.get_json()["movement"]["operator_id"], "ROBOT-1")

        # A logged-in dashboard user overrides any client-supplied operator_id.
        with client.get(
            "/",
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ):
            pass
        client.post("/api/login", json={"username": "admin", "password": "SuperSecret123"})
        session_response = client.post(
            "/api/movements",
            json={"movement_type": "RECEIVE", "sku": "SKU-OP", "quantity": 1, "operator_id": "SPOOFED"},
        )
        self.assertEqual(session_response.get_json()["movement"]["operator_id"], "admin")

    def test_robot_api_key_scan_and_simple_operation_flow(self) -> None:
        os.environ["WMS_API_KEY"] = "equipment-test-api-key"
        repo = InMemoryWarehouseRepository()
        app = create_app(repo)
        app.testing = True
        client = app.test_client()
        equipment_headers = {"X-WMS-API-Key": "equipment-test-api-key"}

        product_response = client.post(
            "/api/products",
            json={"sku": "ROBOT-SKU", "name": "Robot item", "units_per_box": 6},
            headers=equipment_headers,
        )
        self.assertEqual(product_response.status_code, 201)
        batch = app.extensions["warehouse_service"].generate_container_qr_batch("ROBOT-SKU", 1)
        label = batch["labels"][0]

        resolved = client.post(
            "/api/scan/resolve",
            json={"qr_code": label["qr_payload"]},
            headers=equipment_headers,
        )
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.get_json()["entity_id"], label["container_id"])

        operation = client.post(
            "/api/simple-operations",
            json={
                "operation_type": "IN",
                "operation_id": "ROBOT-SCAN-IN-1",
                "unit_id": label["container_id"],
                "source": "ROBOT_API",
                "operator_id": "ROBOT-01",
            },
            headers=equipment_headers,
        )
        self.assertEqual(operation.status_code, 200)
        movements = operation.get_json()["movements"]
        self.assertGreaterEqual(len(movements), 1)
        self.assertTrue(all(item["operator_id"] == "ROBOT-01" for item in movements))
        self.assertEqual(movements[0]["source"], "ROBOT_API")
        self.assertEqual(movements[0]["operation_type"], "IN")
        self.assertEqual(movements[0]["movement_type"], "IN")
        self.assertEqual(movements[0]["wms_movement_type"], "RECEIVE")

    def create_product_and_receive(self) -> None:
        product_response = self.client.post(
            "/api/products",
            json={
                "sku": "ITEM-API-1",
                "name": "API Item",
                "tracking_type": "CONTAINER",
            },
        )
        self.assertEqual(product_response.status_code, 201)
        receive_response = self.client.post(
            "/api/movements",
            json={
                "event_id": "API-EVT-1",
                "movement_type": "RECEIVE",
                "sku": "ITEM-API-1",
                "tracking_type": "CONTAINER",
                "unit_id": "BOX-API-1",
                "quantity": 5,
            },
        )
        self.assertEqual(receive_response.status_code, 201)

    def test_dashboard_page_and_local_assets_are_served(self) -> None:
        with self.client.get("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"Smart Warehouse", response.data)
            self.assertIn("اعدادات المخزن".encode("utf-8"), response.data)
        for path in (
            "/dashboard/app.js",
            "/dashboard/styles.css",
            "/dashboard/vendor/html5-qrcode.min.js",
        ):
            with self.client.get(path) as asset_response:
                self.assertEqual(asset_response.status_code, 200)

    def test_vercel_entrypoint_serves_login_page_before_user_authentication(self) -> None:
        """`vercel.json` rewrites the public URL to `/api/index`."""
        response = self.client.get("/api/index")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Smart Warehouse", response.data)
        self.assertIn(b"login-screen", response.data)

    def test_health_and_dashboard_schema(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "ok")
        dashboard = self.client.get("/api/dashboard").get_json()
        self.assertIn("settings", dashboard)
        self.assertIn("stats", dashboard)
        self.assertIn("recent_movements", dashboard)
        self.assertIn("financials", dashboard["analytics"])
        self.assertIn("recent_inventory_history", dashboard)
        bundled = self.client.get("/api/dashboard?include_records=1").get_json()
        self.assertIn("records", bundled)
        self.assertIn("products", bundled["records"])
        self.assertIn("locations", bundled["records"])
        self.assertIn("stock_units", bundled["records"])
        self.assertIn("inventory_history", bundled["records"])

    def test_firebase_health_fails_when_the_repository_read_fails(self) -> None:
        os.environ["WMS_BACKEND"] = "firebase"
        failing_repository = InMemoryWarehouseRepository()
        failing_app = create_app(failing_repository)

        def fail_config_read():
            raise RuntimeError("sensitive credential detail must stay in logs")

        failing_repository.get_config = fail_config_read
        failing_app.testing = True
        with self.assertLogs("smart_warehouse", level="ERROR"):
            response = failing_app.test_client().get("/api/health")
        self.assertEqual(response.status_code, 503)
        payload = response.get_json()
        self.assertFalse(payload["firebase_connected"])
        self.assertNotIn("sensitive credential detail", payload["firebase_error"])

    def test_explicit_movement_and_idempotent_retry(self) -> None:
        self.create_product_and_receive()
        retry = self.client.post(
            "/api/movements",
            json={
                "event_id": "API-EVT-1",
                "movement_type": "RECEIVE",
                "sku": "ITEM-API-1",
                "tracking_type": "CONTAINER",
                "unit_id": "BOX-API-1",
                "quantity": 5,
            },
        )
        self.assertEqual(retry.status_code, 200)
        self.assertTrue(retry.get_json()["duplicate"])
        dashboard = self.client.get("/api/dashboard").get_json()
        self.assertEqual(dashboard["stats"]["on_hand"], 5)
        history_response = self.client.get("/api/inventory-history")
        self.assertEqual(history_response.status_code, 200)
        history = history_response.get_json()["inventory_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["operation_type"], "IN")
        self.assertEqual(history[0]["balance_after"], 5)

    def test_qr_image_and_resolve_flow(self) -> None:
        self.create_product_and_receive()
        query = "entity_type=CONTAINER&entity_id=BOX-API-1"
        qr_payload = self.client.get(f"/api/qr/payload?{query}")
        self.assertEqual(qr_payload.status_code, 200)
        encoded = qr_payload.get_json()["qr_payload"]
        qr_image = self.client.get(f"/api/qr/image?{query}")
        self.assertEqual(qr_image.status_code, 200)
        self.assertEqual(qr_image.content_type, "image/png")
        self.assertGreater(len(qr_image.data), 100)
        resolved = self.client.post("/api/scan/resolve", json={"qr_code": encoded})
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.get_json()["entity"]["unit_id"], "BOX-API-1")

    def test_box_relocation_api_changes_only_the_box_location(self) -> None:
        self.create_product_and_receive()
        putaway = self.client.post(
            "/api/movements",
            json={
                "event_id": "API-RELOCATION-PUTAWAY",
                "movement_type": "PUTAWAY",
                "unit_id": "BOX-API-1",
                "quantity": 5,
                "to_location_id": "LOC-A01-R01-L01-B01",
            },
        )
        self.assertEqual(putaway.status_code, 201)
        response = self.client.post(
            "/api/box-relocations",
            json={
                "operation_id": "API-RELOCATION-1",
                "unit_id": "BOX-API-1",
                "to_location_id": "LOC-B01-R01-L01-B01",
                "reason": "Shelf reorganization",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["movement"]["movement_type"], "MOVE")
        self.assertEqual(payload["unit"]["location_id"], "LOC-B01-R01-L01-B01")
        dashboard = self.client.get("/api/dashboard").get_json()
        self.assertEqual(dashboard["stats"]["on_hand"], 5)
        self.assertEqual(dashboard["stats"]["available"], 5)
        history = self.client.get("/api/inventory-history").get_json()["inventory_history"]
        self.assertIn("MOVE", {item["operation_type"] for item in history})

    def test_qr_batch_download_contains_unique_labels_and_manifest(self) -> None:
        product_response = self.client.post(
            "/api/products",
            json={
                "sku": "BATCH-API-1",
                "name": "Batch API Item",
                "tracking_type": "CONTAINER",
                "units_per_box": 24,
            },
        )
        self.assertEqual(product_response.status_code, 201)

        response = self.client.post(
            "/api/qr/batches",
            json={"sku": "BATCH-API-1", "count": 3},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content_type, "application/zip")
        self.assertEqual(response.headers["X-WMS-QR-Count"], "3")
        self.assertEqual(response.headers["X-WMS-Total-Units"], "72")

        with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
            names = archive.namelist()
            qr_names = [name for name in names if name.startswith("qrs/")]
            self.assertEqual(len(qr_names), 3)
            self.assertIn("manifest.csv", names)
            self.assertIn("labels.html", names)
            manifest = archive.read("manifest.csv").decode("utf-8-sig")
            self.assertIn("BATCH-API-1-SN000001", manifest)
            self.assertIn("BATCH-API-1-SN000003", manifest)
            self.assertIn(",24,", manifest)
            self.assertIn("BATCH-API-1-SN000002", archive.read("labels.html").decode())
            for qr_name in qr_names:
                self.assertTrue(archive.read(qr_name).startswith(b"\x89PNG\r\n\x1a\n"))

    def test_qr_batch_count_is_validated(self) -> None:
        self.client.post(
            "/api/products",
            json={
                "sku": "BATCH-LIMIT",
                "name": "Batch Limit",
                "tracking_type": "CONTAINER",
            },
        )
        for invalid_count in (0, 1.5, 5001):
            response = self.client.post(
                "/api/qr/batches",
                json={"sku": "BATCH-LIMIT", "count": invalid_count},
            )
            self.assertEqual(response.status_code, 400)

    def test_legacy_scan_does_not_toggle_stock(self) -> None:
        self.create_product_and_receive()
        payload = self.client.get(
            "/api/qr/payload?entity_type=CONTAINER&entity_id=BOX-API-1"
        ).get_json()["qr_payload"]
        response = self.client.post("/api/scan", json={"qr_code": payload})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["deprecated_auto_toggle"])
        self.assertEqual(
            self.client.get("/api/dashboard").get_json()["stats"]["on_hand"],
            5,
        )

    def test_invalid_setting_returns_structured_400(self) -> None:
        response = self.client.post(
            "/api/settings",
            json={"allocation_strategy": "UNKNOWN"},
        )
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload["error"], "INVALID_SETTINGS_VALUE")

    def test_settings_page_api_loads_and_saves_current_configuration(self) -> None:
        current = self.client.get("/api/settings")
        self.assertEqual(current.status_code, 200)
        before_version = current.get_json()["config_version"]
        response = self.client.post(
            "/api/settings",
            json={
                "warehouse_name": "مخزن API",
                "layout_type": "AISLE_RACK_LEVEL_BIN",
                "allocation_strategy": "NEAREST_AVAILABLE",
                "default_tracking_type": "CONTAINER",
                "picking_strategy": "FIFO",
                "capacity_rules": {
                    "enforce_units": True,
                    "enforce_weight": False,
                    "enforce_volume": False,
                },
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["settings"]["warehouse_name"], "مخزن API")
        self.assertEqual(payload["settings"]["config_version"], before_version + 1)
        self.assertEqual(
            self.client.get("/api/settings").get_json()["allocation_strategy"],
            "NEAREST_AVAILABLE",
        )

    def test_settings_api_builds_custom_warehouse_locations(self) -> None:
        response = self.client.post(
            "/api/settings",
            json={
                "warehouse_name": "مخزن مرن",
                "layout_type": "CUSTOM",
                "allocation_strategy": "NEAREST_AVAILABLE",
                "default_location_capacity": 75,
                "location_structure": [
                    {"label": "دور", "count": 2},
                    {"label": "غرفة", "count": 2},
                    {"label": "مكان", "count": 3},
                ],
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["location_generation"]["total"], 12)
        locations = self.client.get("/api/locations").get_json()["locations"]
        generated = [
            location
            for location in locations
            if location.get("generated_by_structure") and location.get("active")
        ]
        self.assertEqual(len(generated), 12)
        self.assertTrue(
            any(
                location["name"] == "دور 02 / غرفة 02 / مكان 03"
                for location in generated
            )
        )

    def test_mutation_requires_api_key_when_configured(self) -> None:
        os.environ["WMS_API_KEY"] = "test-api-key"
        denied = self.client.post(
            "/api/products",
            json={"sku": "SEC-1", "name": "Secured", "tracking_type": "CONTAINER"},
        )
        self.assertEqual(denied.status_code, 401)
        accepted = self.client.post(
            "/api/products",
            json={"sku": "SEC-1", "name": "Secured", "tracking_type": "CONTAINER"},
            headers={"X-WMS-API-Key": "test-api-key"},
        )
        self.assertEqual(accepted.status_code, 201)

    def test_local_dashboard_session_hides_api_key_from_daily_work(self) -> None:
        os.environ["WMS_API_KEY"] = "test-local-dashboard-key"
        local_app = create_app(InMemoryWarehouseRepository())
        local_app.testing = True
        local_client = local_app.test_client()

        with local_client.get(
            "/",
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ) as dashboard:
            self.assertEqual(dashboard.status_code, 200)
            self.assertIn(
                "wms_dashboard_session=",
                dashboard.headers.get("Set-Cookie", ""),
            )
        response = local_client.post(
            "/api/products",
            json={
                "sku": "LOCAL-1",
                "name": "Local dashboard product",
                "tracking_type": "CONTAINER",
            },
        )
        self.assertEqual(response.status_code, 201)

    def test_remote_dashboard_receives_safe_bootstrap_but_direct_write_is_denied(self) -> None:
        os.environ["WMS_API_KEY"] = "test-remote-dashboard-key"
        remote_app = create_app(InMemoryWarehouseRepository())
        remote_app.testing = True
        remote_client = remote_app.test_client()

        with remote_client.get(
            "/",
            environ_base={"REMOTE_ADDR": "8.8.8.8"},
        ) as dashboard:
            self.assertIn(
                "wms_dashboard_session=",
                dashboard.headers.get("Set-Cookie", ""),
            )
        direct_client = remote_app.test_client()
        denied = direct_client.post(
            "/api/products",
            json={
                "sku": "REMOTE-1",
                "name": "Remote product",
                "tracking_type": "CONTAINER",
            },
            environ_base={"REMOTE_ADDR": "8.8.8.8"},
        )
        self.assertEqual(denied.status_code, 401)

    def test_simple_operation_api_runs_full_box_workflow(self) -> None:
        self.client.post(
            "/api/products",
            json={
                "sku": "FLOW-API",
                "name": "Flow item",
                "tracking_type": "CONTAINER",
                "units_per_box": 12,
            },
        )
        batch = self.app.extensions["warehouse_service"].generate_container_qr_batch(
            "FLOW-API",
            1,
        )
        box_id = batch["first_container_id"]

        for operation in ("IN", "OUT", "RETURN"):
            payload = {
                "operation_type": operation,
                "unit_id": box_id,
                "operation_id": f"API-FLOW-{operation}",
            }
            if operation == "RETURN":
                payload["reason"] = "Customer return"
            response = self.client.post(
                "/api/simple-operations",
                json=payload,
            )
            self.assertEqual(response.status_code, 200)
            expected = "RETRIEVE" if operation == "RETURN" else operation
            self.assertTrue(
                all(
                    movement["movement_type"] == expected
                    for movement in response.get_json()["movements"]
                )
            )

        counted = self.client.post(
            "/api/simple-operations",
            json={
                "operation_type": "COUNT",
                "unit_id": box_id,
                "operation_id": "API-FLOW-COUNT",
                "actual_quantity": 9,
            },
        )
        self.assertEqual(counted.status_code, 400)
        self.assertEqual(counted.get_json()["error"], "INVALID_SIMPLE_OPERATION")
        self.assertEqual(
            self.client.get("/api/dashboard").get_json()["stats"]["on_hand"],
            12,
        )

    def test_warehouse_intelligence_reports_download_as_pdf_and_csv(self) -> None:
        pdf_response = self.client.get("/api/reports/warehouse.pdf")
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response.mimetype, "application/pdf")
        self.assertTrue(pdf_response.data.startswith(b"%PDF"))
        self.assertIn(
            "Smart-Warehouse-Intelligence-Report.pdf",
            pdf_response.headers.get("Content-Disposition", ""),
        )

        csv_response = self.client.get("/api/reports/warehouse.csv")
        self.assertEqual(csv_response.status_code, 200)
        self.assertEqual(csv_response.mimetype, "text/csv")
        self.assertTrue(csv_response.data.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"SMART WAREHOUSE INTELLIGENCE REPORT", csv_response.data)
        self.assertIn(b"RECOMMENDATIONS", csv_response.data)

    def test_missing_json_and_unknown_api_have_correct_status(self) -> None:
        missing = self.client.post("/api/products", content_type="application/json")
        self.assertEqual(missing.status_code, 400)
        unknown = self.client.get("/api/does-not-exist")
        self.assertEqual(unknown.status_code, 404)


if __name__ == "__main__":
    unittest.main()
