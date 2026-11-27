from __future__ import annotations

import json
import os
from unittest import mock

import firebase_admin
from django.test import Client, override_settings
from firebase_admin import auth as firebase_auth
from google.auth.credentials import AnonymousCredentials

from booking import services
from booking.tests.helpers import DAY, StoreTestCase
from catalog.selectors import get_active_service
from studio import auth as studio_auth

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


@override_settings(
    STUDIO_AUTH_BACKEND="firebase",
    STUDIO_STAFF_EMAILS=["mina@minaminks.com"],
    FIREBASE_PROJECT_ID="demo-minaminks",
    FIREBASE_CREDENTIALS="",
    FIREBASE_WEB_API_KEY="demo-key",
    FIREBASE_AUTH_DOMAIN="demo-minaminks.firebaseapp.com",
)
class StudioFirebaseAuthTests(StoreTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.client = Client()
        self._cleanup_firebase_app()

    def tearDown(self) -> None:
        self._cleanup_firebase_app()
        super().tearDown()

    def _cleanup_firebase_app(self) -> None:
        if studio_auth._FIREBASE_APP_NAME in firebase_admin._apps:
            firebase_admin.delete_app(firebase_admin.get_app(studio_auth._FIREBASE_APP_NAME))

    def _post_session(self, id_token: str):
        return self.client.post("/studio/session", json.dumps({"id_token": id_token}), content_type="application/json")

    def test_custom_staff_claim_accepted(self) -> None:
        decoded = {"uid": "uid-staff-1", "email": "Staff@Example.com", "name": "Mina Mensah", "staff": True}
        with mock.patch("firebase_admin.auth.verify_id_token", return_value=decoded) as mocked:
            res = self._post_session("tok-staff")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"ok": True})
        mocked.assert_called_once()
        self.assertEqual(mocked.call_args.args[0], "tok-staff")
        self.assertTrue(mocked.call_args.kwargs["check_revoked"])
        self.assertEqual(mocked.call_args.kwargs["app"].name, "minaminks-studio-auth")
        self.assertEqual(self.client.get("/studio/").status_code, 200)

    def test_allowlisted_verified_email_accepted(self) -> None:
        decoded = {"uid": "uid-mina", "email": "Mina@MinaMinks.COM", "email_verified": True}
        with mock.patch("firebase_admin.auth.verify_id_token", return_value=decoded):
            user = studio_auth.verify_firebase_token("tok-allow")
            self.assertEqual(user, {"uid": "uid-mina", "email": "mina@minaminks.com", "name": "mina"})
            res = self._post_session("tok-allow")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.client.get("/studio/").status_code, 200)

    def test_unverified_allowlisted_email_rejected(self) -> None:
        decoded = {"uid": "uid-unverified", "email": "mina@minaminks.com", "email_verified": False}
        with mock.patch("firebase_admin.auth.verify_id_token", return_value=decoded):
            self.assertIsNone(studio_auth.verify_firebase_token("tok-unverified"))
            res = self._post_session("tok-unverified")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "AUTH_REQUIRED")
        self.assertEqual(self.client.get("/studio/").status_code, 302)

    def test_non_staff_user_rejected(self) -> None:
        decoded = {"uid": "uid-client", "email": "client@example.com", "email_verified": True}
        with mock.patch("firebase_admin.auth.verify_id_token", return_value=decoded):
            res = self._post_session("tok-client")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "AUTH_REQUIRED")
        self.assertEqual(self.client.get("/studio/").status_code, 302)

        non_bool_claim = {"uid": "uid-str", "email": "client@example.com", "email_verified": True, "staff": "true"}
        with mock.patch("firebase_admin.auth.verify_id_token", return_value=non_bool_claim):
            self.assertIsNone(studio_auth.verify_firebase_token("tok-str"))

    def test_invalid_revoked_or_missing_uid_returns_none_without_raising(self) -> None:
        for exc in (
            firebase_auth.InvalidIdTokenError("bad token"),
            firebase_auth.ExpiredIdTokenError("expired token", None),
            firebase_auth.RevokedIdTokenError("revoked token"),
            RuntimeError("unexpected failure"),
        ):
            with self.subTest(exc=type(exc).__name__):
                with mock.patch("firebase_admin.auth.verify_id_token", side_effect=exc):
                    self.assertIsNone(studio_auth.verify_firebase_token("tok-err"))

        with mock.patch("firebase_admin.auth.verify_id_token", return_value={"staff": True, "email": "mina@minaminks.com", "email_verified": True}):
            self.assertIsNone(studio_auth.verify_firebase_token("tok-no-uid"))

        with mock.patch("firebase_admin.auth.verify_id_token") as mocked:
            self.assertIsNone(studio_auth.verify_firebase_token(""))
            mocked.assert_not_called()

    def test_emulator_app_uses_anonymous_credentials(self) -> None:
        with mock.patch.dict(os.environ, {"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}):
            app = studio_auth._get_firebase_app()
        self.assertEqual(app.name, "minaminks-studio-auth")
        self.assertEqual(app.project_id, "demo-minaminks")
        self.assertIsInstance(app.credential.get_credential(), AnonymousCredentials)

    def test_login_page_renders_firebase_login_in_firebase_mode(self) -> None:
        res = self.client.get("/studio/login/?next=/studio/?date=2026-12-02")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'id="firebase-login"')
        self.assertContains(res, 'data-api-key="demo-key"')
        self.assertContains(res, 'data-auth-domain="demo-minaminks.firebaseapp.com"')
        self.assertContains(res, 'data-project-id="demo-minaminks"')
        self.assertContains(res, 'data-next="/studio/?date=2026-12-02"')
        self.assertContains(res, "studio-login.js")
        self.assertContains(res, 'name="csrfmiddlewaretoken"')

        evil = self.client.get("/studio/login/?next=https://evil.example/")
        self.assertContains(evil, 'data-next="/studio/"')
