"""
Persistence boundary. Everything else calls `get_store()` and talks to the
Store interface (data/base.py). Nothing outside `data/` imports a backend.
"""
from __future__ import annotations

import threading

from .base import Store

_store: Store | None = None
_lock = threading.Lock()


def get_store() -> Store:
    """Process-wide store, built lazily from settings.DATA_BACKEND."""
    global _store
    if _store is None:
        with _lock:
            if _store is None:
                _store = _build_store()
    return _store


def use_store(store: Store | None) -> None:
    """Swap the process-wide store (tests, management commands). None resets to lazy build."""
    global _store
    with _lock:
        _store = store


def _build_store() -> Store:
    from django.conf import settings

    backend = settings.DATA_BACKEND
    if backend == "memory":
        from .memory import MemoryStore
        from .seed import load_seed

        return MemoryStore(load_seed())
    if backend == "firestore":
        from .firestore import FirestoreStore

        return FirestoreStore(
            project_id=settings.FIREBASE_PROJECT_ID,
            credentials_path=settings.FIREBASE_CREDENTIALS,
            prefix=settings.FIRESTORE_COLLECTION_PREFIX,
        )
    raise ValueError(f"Unknown DATA_BACKEND {backend!r}; use 'memory' or 'firestore'.")
