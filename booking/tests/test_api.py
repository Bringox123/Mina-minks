"""API tests via the Django test client: endpoints, status codes, the error envelope."""
from __future__ import annotations

import json
from datetime import timedelta

from django.test import Client

from .helpers import DAY, MONDAY, NOW, StoreTestCase


class BookingApiTests(StoreTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/")  # sets the csrftoken cookie (ensure_csrf_cookie)
        self.csrf = self.client.cookies["csrftoken"].value

    def post(self, path: str, body: dict):
        return self.client.post(path, json.dumps(body), content_type="application/json", HTTP_X_CSRFTOKEN=self.csrf)

    def hold(self, start: int = 600, service: str = "hybrid"):
        return self.post("/api/holds", {"service": service, "date": DAY.isoformat(), "start_min": start})

    def confirm(self, token: str, **overrides):
        body = {
            "token": token,
            "client": {"name": "Ama Kufuor", "phone": "024 123 4567", "email": "", "notes": "first set"},
            "policy_accepted": True,
        }
        body.update(overrides)
        return self.post("/api/bookings", body)

    def test_shell_renders_with_config(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'data-poll-seconds="')
        self.assertNotContains(res, "LLM_API_KEY")

    def test_availability_shape(self) -> None:
        res = self.client.get(f"/api/availability?service=hybrid&date={DAY}")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["slots"][0], {"start_min": 540, "end_min": 660, "label": "09:00", "status": "available"})
        self.assertFalse(body["closed"])
        closed = self.client.get(f"/api/availability?service=hybrid&date={MONDAY}").json()
        self.assertTrue(closed["closed"])
        self.assertEqual(closed["slots"], [])

    def test_availability_errors(self) -> None:
        self.assertEqual(self.client.get("/api/availability?service=nope&date=2026-12-02").status_code, 404)
        res = self.client.get("/api/availability?service=hybrid&date=tomorrow")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "VALIDATION_ERROR")

    def test_summary(self) -> None:
        res = self.client.get(f"/api/availability/summary?service=hybrid&from={DAY}&days=14")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["days"]), 14)

    def test_full_booking_flow(self) -> None:
        res = self.hold()
        self.assertEqual(res.status_code, 201)
        hold = res.json()
        self.assertEqual((hold["start_min"], hold["end_min"], hold["ttl_seconds"]), (600, 720, 300))

        taken = {s["start_min"]: s["status"] for s in self.client.get(f"/api/availability?service=hybrid&date={DAY}").json()["slots"]}
        self.assertEqual(taken[600], "taken")
        self.assertEqual(taken[705], "taken")
        self.assertEqual(taken[720], "available")

        res = self.confirm(hold["token"])
        self.assertEqual(res.status_code, 201)
        booking = res.json()["booking"]
        self.assertEqual(booking["end_label"], "11:45")
        self.assertEqual(booking["deposit_ghs"], "175.00")
        self.assertEqual(booking["first_name"], "Ama")
        self.assertEqual(booking["phone_masked"], "+233 24 *** 4567")
        self.assertNotIn("client_phone", booking)

        # Idempotent retry -> 200 with the same booking.
        again = self.confirm(hold["token"])
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["booking"]["reference"], booking["reference"])

        # Lookup by phone (any format) or key.
        ref = booking["reference"]
        self.assertEqual(self.client.get(f"/api/bookings/{ref}?phone=%2B233241234567").status_code, 200)
        self.assertEqual(self.client.get(f"/api/bookings/{ref}?key={booking['key']}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/bookings/{ref}?phone=0200000000").status_code, 404)

    def test_overlapping_hold_returns_409_with_alternatives(self) -> None:
        self.assertEqual(self.hold(600).status_code, 201)
        res = self.hold(630)
        self.assertEqual(res.status_code, 409)
        err = res.json()["error"]
        self.assertEqual(err["code"], "SLOT_TAKEN")
        self.assertEqual(len(err["alternatives"]), 3)
        self.assertEqual(set(err["alternatives"][0]), {"date", "start_min", "label"})

    def test_expired_hold_returns_410(self) -> None:
        token = self.hold().json()["token"]
        self.now = NOW + timedelta(seconds=301)
        res = self.confirm(token)
        self.assertEqual(res.status_code, 410)
        self.assertEqual(res.json()["error"]["code"], "HOLD_EXPIRED")

    def test_release_hold(self) -> None:
        token = self.hold().json()["token"]
        res = self.client.delete(f"/api/holds/{token}", HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(res.status_code, 204)
        self.assertEqual(self.client.delete(f"/api/holds/{token}", HTTP_X_CSRFTOKEN=self.csrf).status_code, 404)
        self.assertEqual(self.hold(630).status_code, 201)

    def test_validation_errors_have_fields(self) -> None:
        token = self.hold().json()["token"]
        res = self.confirm(token, client={"name": "", "phone": "123"}, policy_accepted=False)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(set(res.json()["error"]["fields"]), {"name", "phone", "policy_accepted"})
        bad = self.post("/api/holds", {"service": "hybrid", "date": str(DAY), "start_min": "600"})
        self.assertEqual(bad.status_code, 400)

    def test_csrf_is_enforced(self) -> None:
        res = self.client.post(
            "/api/holds",
            json.dumps({"service": "hybrid", "date": str(DAY), "start_min": 600}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()["error"]["code"], "CSRF_FAILED")

    def test_health(self) -> None:
        body = self.client.get("/api/health").json()
        self.assertEqual(body["db"], "ok")
        self.assertIn(body["llm"], {"configured", "missing"})

    def test_unknown_api_path_is_json_404(self) -> None:
        res = self.client.get("/api/nope")
        self.assertEqual(res.status_code, 404)
