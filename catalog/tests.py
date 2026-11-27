from __future__ import annotations

from django.conf import settings
from django.test import SimpleTestCase

from data import use_store
from data.memory import MemoryStore
from data.seed import load_seed


class CatalogApiTests(SimpleTestCase):
    def setUp(self) -> None:
        use_store(MemoryStore(load_seed()))

    def tearDown(self) -> None:
        use_store(None)

    def test_services_list(self) -> None:
        res = self.client.get("/api/services")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        slugs = [s["slug"] for s in body["services"]]
        self.assertEqual(slugs[0], "doll-classic")
        hybrid = next(s for s in body["services"] if s["slug"] == "hybrid")
        self.assertEqual(hybrid["price_ghs"], "350.00")
        self.assertEqual(hybrid["group"], "full_set")
        removal = next(s for s in body["services"] if s["slug"] == "removal")
        self.assertIsNone(removal["price_ghs"])
        self.assertTrue(body["policies"])
        self.assertEqual(len(body["hours"]), 7)
        self.assertIsNone(body["hours"][0]["open_min"])  # Monday closed

    def test_service_detail_and_404(self) -> None:
        self.assertEqual(self.client.get("/api/services/mm-classic").json()["service"]["name"], "MM Classic")
        res = self.client.get("/api/services/nope")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["error"]["code"], "NOT_FOUND")

    def test_looks_filter(self) -> None:
        all_looks = self.client.get("/api/looks").json()["looks"]
        volume = self.client.get("/api/looks?category=volume").json()["looks"]
        self.assertEqual(len(all_looks), 12)
        self.assertTrue(volume and all(l["style"] == "volume" for l in volume))

    def test_method_not_allowed_uses_envelope(self) -> None:
        res = self.client.post("/api/services")
        self.assertEqual(res.status_code, 405)
        self.assertEqual(res.json()["error"]["code"], "METHOD_NOT_ALLOWED")

    def test_catalog_images_exist_on_disk(self) -> None:
        services_body = self.client.get("/api/services").json()
        for service in services_body["services"]:
            self.assertTrue(service["image"].startswith("/static/img/"), service["slug"])
            self.assertTrue((settings.BASE_DIR / service["image"].lstrip("/")).is_file(), service["image"])

        kit_image = services_body["aftercare_kit"]["image"]
        self.assertTrue(kit_image.startswith("/static/img/"))
        self.assertTrue((settings.BASE_DIR / kit_image.lstrip("/")).is_file(), kit_image)

        looks_body = self.client.get("/api/looks").json()
        for look in looks_body["looks"]:
            self.assertTrue(look["image"].startswith("/static/img/"), look["id"])
            self.assertTrue((settings.BASE_DIR / look["image"].lstrip("/")).is_file(), look["image"])
