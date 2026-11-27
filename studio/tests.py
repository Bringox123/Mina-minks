from __future__ import annotations

import json

from django.test import Client, override_settings

from booking import services
from booking.tests.helpers import DAY, StoreTestCase
from catalog.selectors import get_active_service

CLIENT = services.ClientDetails(name="Ama Kufuor", phone="+233241234567")


@override_settings(STUDIO_AUTH_BACKEND="dev", STUDIO_PASSWORD="letmein")
class StudioTests(StoreTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.client = Client()

    def login(self) -> None:
        res = self.client.post("/studio/login/", {"password": "letmein", "next": "/studio/"})
        self.assertEqual(res.status_code, 302)

    def book(self, start: int = 600, slug: str = "hybrid"):
        hold = services.create_hold(get_active_service(slug), DAY, start, self.now)
        return services.confirm_booking(hold.token, CLIENT, self.now, policy_accepted=True)[0]

    def post(self, path: str, body: dict):
        return self.client.post(path, json.dumps(body), content_type="application/json")

    def test_requires_login(self) -> None:
        res = self.client.get("/studio/")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/studio/login/", res["Location"])
        api = self.post("/studio/api/bookings/MM-XXXX/status", {"status": "completed"})
        self.assertEqual(api.status_code, 401)
        self.assertEqual(api.json()["error"]["code"], "AUTH_REQUIRED")

    def test_wrong_password(self) -> None:
        res = self.client.post("/studio/login/", {"password": "nope"})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "That password isn")
        self.assertContains(res, 'aria-invalid="true"')

    def test_open_redirect_blocked(self) -> None:
        res = self.client.post("/studio/login/", {"password": "letmein", "next": "https://evil.example/"})
        self.assertEqual(res["Location"], "/studio/")

    def test_day_view_lists_bookings(self) -> None:
        booking = self.book()
        self.login()
        res = self.client.get(f"/studio/?date={DAY}")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, booking.reference)
        self.assertContains(res, "Ama Kufuor")
        self.assertContains(res, "10:00–11:45")

    def test_complete_then_undo(self) -> None:
        booking = self.book()
        self.login()
        res = self.post(f"/studio/api/bookings/{booking.reference}/status", {"status": "completed"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["booking"]["status"], "completed")
        self.assertIn(f"#/aftercare/{booking.reference}?key=", body["aftercare_url"])
        self.assertTrue(body["whatsapp_url"].startswith("https://wa.me/233241234567?text="))
        undo = self.post(f"/studio/api/bookings/{booking.reference}/status", {"status": "confirmed"})
        self.assertEqual(undo.json()["booking"]["status"], "confirmed")
        bad = self.post(f"/studio/api/bookings/{booking.reference}/status", {"status": "exploded"})
        self.assertEqual(bad.status_code, 409)

    def test_cancel_frees_time_for_clients(self) -> None:
        booking = self.book()
        self.login()
        self.post(f"/studio/api/bookings/{booking.reference}/status", {"status": "cancelled"})
        services.create_hold(get_active_service("hybrid"), DAY, 600, self.now)

    def test_reschedule_respects_overlaps(self) -> None:
        a = self.book(600)
        self.book(780)
        self.login()
        clash = self.post(f"/studio/api/bookings/{a.reference}/reschedule", {"date": str(DAY), "start_min": 720})
        self.assertEqual(clash.status_code, 409)
        self.assertTrue(clash.json()["error"]["alternatives"])
        ok = self.post(f"/studio/api/bookings/{a.reference}/reschedule", {"date": str(DAY), "start_min": 630})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["booking"]["label"], "10:30")

    def test_provider_availability_shows_names_and_excludes_self(self) -> None:
        a = self.book(600)
        self.book(780)
        self.login()
        data = self.client.get(f"/studio/api/bookings/{a.reference}/availability?date={DAY}").json()
        by_start = {s["start_min"]: s for s in data["slots"]}
        self.assertEqual(by_start[630]["status"], "available")  # own booking doesn't block itself
        self.assertEqual(by_start[780]["status"], "taken")
        self.assertEqual(by_start[780]["client_name"], "Ama Kufuor")

    def test_block_time(self) -> None:
        self.login()
        res = self.post("/studio/api/blocks", {"date": str(DAY), "start_min": 780, "end_min": 840, "reason": "Lunch"})
        self.assertEqual(res.status_code, 201)
        slots = services.get_availability(get_active_service("mm-classic"), DAY, self.now)["slots"]
        self.assertEqual(next(s for s in slots if s["start_min"] == 780)["status"], "taken")
        block_id = res.json()["blocked"]["id"]
        self.assertEqual(self.client.delete(f"/studio/api/blocks/{block_id}").status_code, 204)

    def test_logout(self) -> None:
        self.login()
        self.client.post("/studio/logout/")
        self.assertEqual(self.client.get("/studio/").status_code, 302)
