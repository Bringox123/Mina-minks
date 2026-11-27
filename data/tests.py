"""
Runs the Store contract against every backend.

    python manage.py test data                                   # memory only
    FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 python manage.py test data   # + Firestore
"""
from __future__ import annotations

import os
import unittest

from django.test import SimpleTestCase

from .base import Store
from .contract import StoreContract
from .memory import MemoryStore
from .seed import load_seed


class MemoryStoreContractTests(StoreContract, SimpleTestCase):
    def make_store(self) -> Store:
        return MemoryStore(load_seed())


@unittest.skipUnless(
    os.environ.get("FIRESTORE_EMULATOR_HOST"),
    "Set FIRESTORE_EMULATOR_HOST to run the contract against the Firestore emulator.",
)
class FirestoreStoreContractTests(StoreContract, SimpleTestCase):
    """The DB agent's definition of done: all of these pass against the emulator."""

    def make_store(self) -> Store:
        from .firestore import FirestoreStore

        store = FirestoreStore(
            project_id=os.environ.get("FIREBASE_PROJECT_ID", "demo-minaminks"),
            prefix="test_",
        )
        store.reset(load_seed())
        return store


class SeedTests(SimpleTestCase):
    def test_seed_matches_menu(self) -> None:
        seed = load_seed()
        slugs = {s.slug for s in seed.services}
        self.assertIn("mm-classic", slugs)
        self.assertEqual(len(seed.services), 10)
        for look in seed.looks:
            self.assertIn(look.service_slug, slugs)
        self.assertEqual(sorted(h.weekday for h in seed.hours), [1, 2, 3, 4, 5])
