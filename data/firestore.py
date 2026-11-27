"""
Cloud Firestore implementation of the Store contract.

>>> OWNED BY THE DATABASE AGENT. <<<
Read docs/handoff/FIREBASE_HANDOFF.md and docs/handoff/FIRESTORE_SCHEMA.md first.

Rules that must not be broken:
- Every method marked ATOMIC in data/base.py runs inside ONE Firestore
  transaction (`@firestore.transactional`). All reads happen before any writes.
- Slot blocks are documents with deterministic IDs (block_doc_id). Claiming a
  block = `transaction.create(ref, ...)` after reading it inside the
  transaction and confirming it's absent (or `transaction.set` when already
  owned by the allowed owner). Never use `set()` on a block you didn't just
  read as free or owned by the allowed owner.
- Only the Admin SDK (this server) touches Firestore. Security rules deny all
  client access (see the handoff doc).
- Return data.records types only. Never return snapshots/dicts.
- Never log client_name / client_phone / client_email.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import random
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, TypeVar

import firebase_admin
from firebase_admin import credentials, firestore
from google.api_core import exceptions as google_exceptions
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore_v1.base_query import FieldFilter

from .base import Store
from .errors import (
    BookingNotFound,
    DuplicateReference,
    HoldExpiredError,
    HoldNotFound,
    SlotConflict,
    StatusConflict,
)
from .records import BlockedTime, Booking, Hold, Look, OpeningHours, SeedData, Service

# Collection names (prefix with settings.FIRESTORE_COLLECTION_PREFIX).
SERVICES = "services"
LOOKS = "looks"
OPENING_HOURS = "openingHours"
BLOCKED_TIMES = "blockedTimes"
HOLDS = "holds"
BOOKINGS = "bookings"
SLOT_BLOCKS = "slotBlocks"
HOLD_CONFIRMATIONS = "holdConfirmations"

_BATCH_LIMIT = 450
_TX_MAX_ATTEMPTS = 15
_APP_LOCK = threading.Lock()
_T = TypeVar("_T")


def block_doc_id(day: date, block_start_min: int) -> str:
    """Deterministic slot-block document ID, e.g. 2026-12-02_0600. The uniqueness key (I1)."""
    return f"{day.isoformat()}_{block_start_min:04d}"


class _EmulatorCredentials(credentials.Base):
    """Anonymous credentials for the Firestore emulator when ADC is absent."""

    def get_credential(self) -> AnonymousCredentials:
        return AnonymousCredentials()


def _load_certificate(raw: str) -> credentials.Certificate:
    """
    Build service-account credentials from FIREBASE_CREDENTIALS, which may be inline
    JSON, base64-encoded JSON (handy for hosted env vars such as Vercel's), or a file path.
    """
    text = raw.strip()
    if text.startswith("{"):
        return credentials.Certificate(json.loads(text))
    try:
        decoded = base64.b64decode(text, validate=True).decode("utf-8").strip()
    except (ValueError, UnicodeDecodeError):
        decoded = ""
    if decoded.startswith("{"):
        return credentials.Certificate(json.loads(decoded))
    return credentials.Certificate(raw)


def _normalize_dt(value: Any) -> datetime:
    """Normalize Firestore DatetimeWithNanoseconds or datetime to UTC-aware datetime."""
    if not isinstance(value, datetime):
        raise TypeError(f"Expected datetime, got {type(value).__name__}")
    dt = value.astimezone(timezone.utc) if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return datetime(
        dt.year,
        dt.month,
        dt.day,
        dt.hour,
        dt.minute,
        dt.second,
        dt.microsecond,
        tzinfo=timezone.utc,
    )


def _to_date(value: Any) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value))


def _to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _block_owner(snap: Any) -> tuple[str | None, str | None]:
    data = snap.to_dict() or {}
    return data.get("ownerType"), data.get("ownerId")


def _slot_block_doc(day: date, minute: int, owner_type: str, owner_id: str) -> dict[str, Any]:
    return {
        "date": day.isoformat(),
        "blockStartMin": int(minute),
        "ownerType": owner_type,
        "ownerId": owner_id,
    }


def _service_to_doc(service: Service) -> dict[str, Any]:
    return {
        "slug": service.slug,
        "name": service.name,
        "category": service.category,
        "priceGhs": str(service.price_ghs) if service.price_ghs is not None else None,
        "durationMin": int(service.duration_min),
        "description": service.description,
        "tagline": service.tagline,
        "intensity": int(service.intensity),
        "bestFor": list(service.best_for),
        "maintenance": service.maintenance,
        "refillEvery": service.refill_every,
        "isRefill": bool(service.is_refill),
        "isActive": bool(service.is_active),
        "image": service.image,
        "sortOrder": int(service.sort_order),
    }


def _doc_to_service(snap: Any) -> Service:
    d = snap.to_dict() or {}
    return Service(
        slug=d.get("slug", snap.id),
        name=d["name"],
        category=d["category"],
        price_ghs=_to_decimal(d.get("priceGhs")),
        duration_min=int(d["durationMin"]),
        description=d.get("description", ""),
        tagline=d.get("tagline", ""),
        intensity=int(d.get("intensity", 1)),
        best_for=tuple(d.get("bestFor") or ()),
        maintenance=d.get("maintenance", "medium"),
        refill_every=d.get("refillEvery", ""),
        is_refill=bool(d.get("isRefill", False)),
        is_active=bool(d.get("isActive", True)),
        image=d.get("image", ""),
        sort_order=int(d.get("sortOrder", 0)),
    )


def _look_to_doc(look: Look) -> dict[str, Any]:
    return {
        "id": look.id,
        "serviceSlug": look.service_slug,
        "style": look.style,
        "caption": look.caption,
        "alt": look.alt,
        "image": look.image,
        "sortOrder": int(look.sort_order),
    }


def _doc_to_look(snap: Any) -> Look:
    d = snap.to_dict() or {}
    return Look(
        id=d.get("id", snap.id),
        service_slug=d["serviceSlug"],
        style=d["style"],
        caption=d["caption"],
        alt=d["alt"],
        image=d.get("image", ""),
        sort_order=int(d.get("sortOrder", 0)),
    )


def _hours_to_doc(hours: OpeningHours) -> dict[str, Any]:
    return {
        "weekday": int(hours.weekday),
        "openMin": int(hours.open_min),
        "closeMin": int(hours.close_min),
    }


def _doc_to_hours(snap: Any) -> OpeningHours:
    d = snap.to_dict() or {}
    return OpeningHours(
        weekday=int(d.get("weekday", snap.id)),
        open_min=int(d["openMin"]),
        close_min=int(d["closeMin"]),
    )


def _blocked_to_doc(blocked: BlockedTime) -> dict[str, Any]:
    return {
        "id": blocked.id,
        "date": blocked.date.isoformat(),
        "startMin": int(blocked.start_min),
        "endMin": int(blocked.end_min),
        "reason": blocked.reason,
    }


def _doc_to_blocked(snap: Any) -> BlockedTime:
    d = snap.to_dict() or {}
    return BlockedTime(
        id=d.get("id", snap.id),
        date=_to_date(d["date"]),
        start_min=int(d["startMin"]),
        end_min=int(d["endMin"]),
        reason=d.get("reason", ""),
    )


def _hold_to_doc(hold: Hold, blocks: list[int]) -> dict[str, Any]:
    return {
        "token": hold.token,
        "serviceSlug": hold.service_slug,
        "date": hold.date.isoformat(),
        "startMin": int(hold.start_min),
        "endMin": int(hold.end_min),
        "blocks": [int(m) for m in blocks],
        "expiresAt": _normalize_dt(hold.expires_at),
        "createdAt": _normalize_dt(hold.created_at),
    }


def _doc_to_hold(snap: Any) -> Hold:
    d = snap.to_dict() or {}
    return Hold(
        token=d.get("token", snap.id),
        service_slug=d["serviceSlug"],
        date=_to_date(d["date"]),
        start_min=int(d["startMin"]),
        end_min=int(d["endMin"]),
        expires_at=_normalize_dt(d["expiresAt"]),
        created_at=_normalize_dt(d["createdAt"]),
    )


def _booking_to_doc(booking: Booking, blocks: list[int]) -> dict[str, Any]:
    return {
        "reference": booking.reference,
        "serviceSlug": booking.service_slug,
        "serviceName": booking.service_name,
        "priceGhs": str(booking.price_ghs) if booking.price_ghs is not None else None,
        "durationMin": int(booking.duration_min),
        "date": booking.date.isoformat(),
        "startMin": int(booking.start_min),
        "endMin": int(booking.end_min),
        "clientName": booking.client_name,
        "clientPhone": booking.client_phone,
        "clientEmail": booking.client_email,
        "notes": booking.notes,
        "status": booking.status,
        "depositPaid": bool(booking.deposit_paid),
        "holdToken": booking.hold_token,
        "blocks": [int(m) for m in blocks],
        "createdAt": _normalize_dt(booking.created_at),
        "updatedAt": _normalize_dt(booking.updated_at),
    }


def _doc_to_booking(snap: Any) -> Booking:
    d = snap.to_dict() or {}
    return Booking(
        reference=d.get("reference", snap.id),
        service_slug=d["serviceSlug"],
        service_name=d["serviceName"],
        price_ghs=_to_decimal(d.get("priceGhs")),
        duration_min=int(d["durationMin"]),
        date=_to_date(d["date"]),
        start_min=int(d["startMin"]),
        end_min=int(d["endMin"]),
        client_name=d["clientName"],
        client_phone=d["clientPhone"],
        client_email=d.get("clientEmail", ""),
        notes=d.get("notes", ""),
        status=d["status"],
        deposit_paid=bool(d["depositPaid"]),
        hold_token=d["holdToken"],
        created_at=_normalize_dt(d["createdAt"]),
        updated_at=_normalize_dt(d["updatedAt"]),
    )


class FirestoreStore(Store):
    def __init__(self, project_id: str = "", credentials_path: str = "", prefix: str = "") -> None:
        """
        Initialise a deterministic named firebase_admin app and keep a Firestore client.
        - credentials_path set -> Certificate credentials.
        - credentials_path empty + FIRESTORE_EMULATOR_HOST set -> AnonymousCredentials
          so local tests run without gcloud ADC.
        - Otherwise -> Application Default Credentials.
        - prefix is prepended to every collection name.
        """
        effective_project = (
            project_id
            or os.environ.get("FIREBASE_PROJECT_ID")
            or os.environ.get("GCLOUD_PROJECT")
            or ("demo-minaminks" if os.environ.get("FIRESTORE_EMULATOR_HOST") else "")
        )
        self.project_id = effective_project
        self.credentials_path = credentials_path
        self.prefix = prefix

        # Hash the credentials value so a raw secret (inline JSON) never ends up in the app name.
        cred_tag = hashlib.sha256(credentials_path.encode()).hexdigest()[:12] if credentials_path else "default"
        app_name = f"minaminks-store:{effective_project}:{cred_tag}"
        with _APP_LOCK:
            if app_name in firebase_admin._apps:
                app = firebase_admin.get_app(app_name)
            else:
                if credentials_path:
                    cred: credentials.Base | None = _load_certificate(credentials_path)
                elif os.environ.get("FIRESTORE_EMULATOR_HOST"):
                    cred = _EmulatorCredentials()
                else:
                    cred = None
                options = {"projectId": effective_project} if effective_project else None
                app = firebase_admin.initialize_app(cred, options=options, name=app_name)

        self._app = app
        self.db = firestore.client(app=app)

    def col(self, name: str) -> str:
        return f"{self.prefix}{name}"

    def _col(self, name: str) -> Any:
        return self.db.collection(self.col(name))

    def _block_ref(self, day: date, minute: int) -> Any:
        return self._col(SLOT_BLOCKS).document(block_doc_id(day, minute))

    def _read_blocks(self, tx: Any, refs: list[Any]) -> dict[str, Any]:
        if not refs:
            return {}
        snaps = list(tx.get_all(refs))
        return {s.id: s for s in snaps}

    def _run_txn(self, fn: Callable[[Any], _T], *, max_attempts: int = _TX_MAX_ATTEMPTS) -> _T:
        """
        Execute `fn(tx)` inside a Firestore transaction, retrying on `Aborted` (409)
        whether raised during reads (`tx.get_all`/`ref.get`) or during `tx._commit()`.
        Always rolls back on `Aborted` or error and applies randomized jitter backoff
        to break pessimistic-lock contention under concurrent load.
        """
        last_exc: Exception | None = None
        for attempt in range(max_attempts):
            tx = self.db.transaction(max_attempts=max_attempts)
            try:
                tx._begin()
                result = fn(tx)
                tx._commit()
                return result
            except google_exceptions.Aborted as exc:
                last_exc = exc
                if tx.in_progress:
                    try:
                        tx._rollback()
                    except Exception:  # noqa: BLE001
                        tx._clean_up()
                base_delay = min(0.5, 0.03 * (1.6 ** min(attempt, 5)))
                time.sleep(base_delay * random.uniform(0.5, 1.5))
            except BaseException:
                if tx.in_progress:
                    try:
                        tx._rollback()
                    except Exception:  # noqa: BLE001
                        tx._clean_up()
                raise
        raise ValueError(f"Failed to commit transaction in {max_attempts} attempts.") from last_exc

    # ------------------------------------------------------------------ catalog

    def list_services(self, include_inactive: bool = False) -> list[Service]:
        query = self._col(SERVICES)
        if not include_inactive:
            query = query.where(filter=FieldFilter("isActive", "==", True))
        items = [_doc_to_service(snap) for snap in query.stream()]
        return sorted(items, key=lambda s: (s.sort_order, s.name))

    def get_service(self, slug: str) -> Service | None:
        if not slug:
            return None
        snap = self._col(SERVICES).document(slug).get()
        return _doc_to_service(snap) if snap.exists else None

    def list_looks(self, style: str | None = None) -> list[Look]:
        query = self._col(LOOKS)
        if style is not None:
            query = query.where(filter=FieldFilter("style", "==", style))
        items = [_doc_to_look(snap) for snap in query.stream()]
        return sorted(items, key=lambda l: (l.sort_order, l.id))

    # ----------------------------------------------------------------- schedule

    def get_opening_hours(self) -> dict[int, OpeningHours]:
        hours = (_doc_to_hours(snap) for snap in self._col(OPENING_HOURS).stream())
        return {h.weekday: h for h in hours}

    def list_blocked_times(self, date_from: date, date_to: date) -> list[BlockedTime]:
        if date_from > date_to:
            return []
        query = (
            self._col(BLOCKED_TIMES)
            .where(filter=FieldFilter("date", ">=", date_from.isoformat()))
            .where(filter=FieldFilter("date", "<=", date_to.isoformat()))
        )
        items = [_doc_to_blocked(snap) for snap in query.stream()]
        return sorted(items, key=lambda b: (b.date, b.start_min))

    def create_blocked_time(self, blocked: BlockedTime) -> BlockedTime:
        self._col(BLOCKED_TIMES).document(blocked.id).set(_blocked_to_doc(blocked))
        return blocked

    def delete_blocked_time(self, blocked_id: str) -> bool:
        if not blocked_id:
            return False
        ref = self._col(BLOCKED_TIMES).document(blocked_id)

        def _txn(tx: Any) -> bool:
            snap = ref.get(transaction=tx)
            if not snap.exists:
                return False
            tx.delete(ref)
            return True

        return bool(self._run_txn(_txn))

    # -------------------------------------------------------------------- holds

    def get_hold(self, token: str) -> Hold | None:
        if not token:
            return None
        snap = self._col(HOLDS).document(token).get()
        return _doc_to_hold(snap) if snap.exists else None

    def list_holds(self, date_from: date, date_to: date) -> list[Hold]:
        if date_from > date_to:
            return []
        query = (
            self._col(HOLDS)
            .where(filter=FieldFilter("date", ">=", date_from.isoformat()))
            .where(filter=FieldFilter("date", "<=", date_to.isoformat()))
        )
        items = [_doc_to_hold(snap) for snap in query.stream()]
        return sorted(items, key=lambda h: (h.date, h.start_min))

    def insert_hold(self, hold: Hold, blocks: list[int]) -> Hold:
        unique_blocks = list(dict.fromkeys(int(m) for m in blocks))
        hold_ref = self._col(HOLDS).document(hold.token)
        refs_by_id = {block_doc_id(hold.date, m): self._block_ref(hold.date, m) for m in unique_blocks}

        def _txn(tx: Any) -> Hold:
            snaps_by_id = self._read_blocks(tx, list(refs_by_id.values()))
            occupied = [m for m in blocks if snaps_by_id[block_doc_id(hold.date, int(m))].exists]
            if occupied:
                raise SlotConflict(occupied)
            tx.create(hold_ref, _hold_to_doc(hold, unique_blocks))
            for m in unique_blocks:
                ref = refs_by_id[block_doc_id(hold.date, m)]
                tx.create(ref, _slot_block_doc(hold.date, m, "hold", hold.token))
            return hold

        return self._run_txn(_txn)

    def delete_hold(self, token: str) -> bool:
        if not token:
            return False
        hold_ref = self._col(HOLDS).document(token)

        def _txn(tx: Any) -> bool:
            hold_snap = hold_ref.get(transaction=tx)
            if not hold_snap.exists:
                return False
            data = hold_snap.to_dict() or {}
            hold_day = _to_date(data["date"])
            block_mins = list(dict.fromkeys(int(m) for m in data.get("blocks", ())))
            block_refs = [self._block_ref(hold_day, m) for m in block_mins]
            snaps_by_id = self._read_blocks(tx, block_refs)

            tx.delete(hold_ref)
            for snap in snaps_by_id.values():
                if snap.exists and _block_owner(snap) == ("hold", token):
                    tx.delete(snap.reference)
            return True

        return bool(self._run_txn(_txn))

    def purge_expired_holds(self, now: datetime) -> int:
        now_utc = _normalize_dt(now)
        expired_snaps = list(
            self._col(HOLDS).where(filter=FieldFilter("expiresAt", "<=", now_utc)).stream()
        )
        if not expired_snaps:
            return 0

        def _purge_one(tx: Any, hold_token: str) -> bool:
            hold_ref = self._col(HOLDS).document(hold_token)
            hold_snap = hold_ref.get(transaction=tx)
            if not hold_snap.exists:
                return False
            data = hold_snap.to_dict() or {}
            if _normalize_dt(data["expiresAt"]) > now_utc:
                return False
            hold_day = _to_date(data["date"])
            block_mins = list(dict.fromkeys(int(m) for m in data.get("blocks", ())))
            block_refs = [self._block_ref(hold_day, m) for m in block_mins]
            snaps_by_id = self._read_blocks(tx, block_refs)

            tx.delete(hold_ref)
            for snap in snaps_by_id.values():
                if snap.exists and _block_owner(snap) == ("hold", hold_token):
                    tx.delete(snap.reference)
            return True

        purged = 0
        for candidate in expired_snaps:
            token = candidate.id
            if self._run_txn(lambda tx, hold_token=token: _purge_one(tx, hold_token)):
                purged += 1
        return purged

    # ----------------------------------------------------------------- bookings

    def get_booking(self, reference: str) -> Booking | None:
        if not reference:
            return None
        snap = self._col(BOOKINGS).document(reference).get()
        return _doc_to_booking(snap) if snap.exists else None

    def find_booking_by_hold_token(self, token: str) -> Booking | None:
        if not token:
            return None
        conf_snap = self._col(HOLD_CONFIRMATIONS).document(token).get()
        if not conf_snap.exists:
            return None
        booking_ref = (conf_snap.to_dict() or {}).get("bookingRef")
        if not booking_ref:
            return None
        return self.get_booking(booking_ref)

    def list_bookings(
        self, date_from: date, date_to: date, statuses: Iterable[str] | None = None
    ) -> list[Booking]:
        if date_from > date_to:
            return []
        wanted = set(statuses) if statuses is not None else None
        if wanted is not None and not wanted:
            return []
        query = (
            self._col(BOOKINGS)
            .where(filter=FieldFilter("date", ">=", date_from.isoformat()))
            .where(filter=FieldFilter("date", "<=", date_to.isoformat()))
        )
        items = [_doc_to_booking(snap) for snap in query.stream()]
        if wanted is not None:
            items = [b for b in items if b.status in wanted]
        return sorted(items, key=lambda b: (b.date, b.start_min))

    def confirm_hold(
        self, token: str, booking: Booking, blocks: list[int], now: datetime
    ) -> tuple[Booking, bool]:
        if not token:
            raise HoldNotFound(token)
        now_utc = _normalize_dt(now)
        unique_new_blocks = list(dict.fromkeys(int(m) for m in blocks))
        conf_ref = self._col(HOLD_CONFIRMATIONS).document(token)
        hold_ref = self._col(HOLDS).document(token)
        booking_ref = self._col(BOOKINGS).document(booking.reference)
        new_ids_map = {
            block_doc_id(booking.date, m): self._block_ref(booking.date, m) for m in unique_new_blocks
        }

        def _txn(tx: Any) -> tuple[str, Booking | None]:
            conf_snap = conf_ref.get(transaction=tx)
            if conf_snap.exists:
                existing_ref = (conf_snap.to_dict() or {}).get("bookingRef", "")
                if not existing_ref:
                    raise BookingNotFound(existing_ref)
                existing_snap = self._col(BOOKINGS).document(existing_ref).get(transaction=tx)
                if not existing_snap.exists:
                    raise BookingNotFound(existing_ref)
                return ("IDEMPOTENT", _doc_to_booking(existing_snap))

            hold_snap = hold_ref.get(transaction=tx)
            if not hold_snap.exists:
                raise HoldNotFound(token)

            hold_data = hold_snap.to_dict() or {}
            hold = _doc_to_hold(hold_snap)
            old_block_mins = list(dict.fromkeys(int(m) for m in hold_data.get("blocks", ())))
            old_ids_map = {
                block_doc_id(hold.date, m): self._block_ref(hold.date, m) for m in old_block_mins
            }

            if hold.is_expired(now_utc):
                old_snaps = self._read_blocks(tx, list(old_ids_map.values()))
                tx.delete(hold_ref)
                for snap in old_snaps.values():
                    if snap.exists and _block_owner(snap) == ("hold", token):
                        tx.delete(snap.reference)
                # Return sentinel so the transaction commits the expired hold cleanup before raising.
                return ("EXPIRED", None)

            booking_snap = booking_ref.get(transaction=tx)
            all_refs_map = {**old_ids_map, **new_ids_map}
            snaps_by_id = self._read_blocks(tx, list(all_refs_map.values()))

            occupied: list[int] = []
            for m in blocks:
                snap = snaps_by_id[block_doc_id(booking.date, int(m))]
                if snap.exists and _block_owner(snap) != ("hold", token):
                    occupied.append(int(m))
            if occupied:
                raise SlotConflict(occupied)

            if booking_snap.exists:
                raise DuplicateReference(booking.reference)

            for doc_id, ref in old_ids_map.items():
                if doc_id not in new_ids_map:
                    snap = snaps_by_id[doc_id]
                    if snap.exists and _block_owner(snap) == ("hold", token):
                        tx.delete(ref)

            for m in unique_new_blocks:
                doc_id = block_doc_id(booking.date, m)
                ref = new_ids_map[doc_id]
                snap = snaps_by_id[doc_id]
                payload = _slot_block_doc(booking.date, m, "booking", booking.reference)
                if snap.exists:
                    tx.set(ref, payload)
                else:
                    tx.create(ref, payload)

            tx.create(booking_ref, _booking_to_doc(booking, unique_new_blocks))
            tx.create(conf_ref, {"bookingRef": booking.reference, "createdAt": now_utc})
            tx.delete(hold_ref)
            return ("CREATED", booking)

        status, result = self._run_txn(_txn)
        if status == "EXPIRED":
            raise HoldExpiredError(token)
        if status == "IDEMPOTENT":
            assert result is not None
            return result, False
        assert result is not None
        return result, True

    def update_booking_status(
        self,
        reference: str,
        status: str,
        allowed_from: Iterable[str],
        release_blocks: bool,
        now: datetime,
    ) -> Booking:
        if not reference:
            raise BookingNotFound(reference)
        allowed = set(allowed_from)
        now_utc = _normalize_dt(now)
        booking_ref = self._col(BOOKINGS).document(reference)

        def _txn(tx: Any) -> Booking:
            snap = booking_ref.get(transaction=tx)
            if not snap.exists:
                raise BookingNotFound(reference)
            data = snap.to_dict() or {}
            current = _doc_to_booking(snap)
            if current.status not in allowed:
                raise StatusConflict(current.status)

            if release_blocks:
                block_mins = list(dict.fromkeys(int(m) for m in data.get("blocks", ())))
                block_refs = [self._block_ref(current.date, m) for m in block_mins]
                snaps_by_id = self._read_blocks(tx, block_refs)
                for block_snap in snaps_by_id.values():
                    if block_snap.exists and _block_owner(block_snap) == ("booking", reference):
                        tx.delete(block_snap.reference)
                tx.update(booking_ref, {"status": status, "updatedAt": now_utc, "blocks": []})
            else:
                tx.update(booking_ref, {"status": status, "updatedAt": now_utc})

            return replace(current, status=status, updated_at=now_utc)

        return self._run_txn(_txn)

    def move_booking(
        self,
        reference: str,
        new_date: date,
        start_min: int,
        end_min: int,
        blocks: list[int],
        now: datetime,
    ) -> Booking:
        if not reference:
            raise BookingNotFound(reference)
        now_utc = _normalize_dt(now)
        unique_new_blocks = list(dict.fromkeys(int(m) for m in blocks))
        booking_ref = self._col(BOOKINGS).document(reference)
        new_ids_map = {
            block_doc_id(new_date, m): self._block_ref(new_date, m) for m in unique_new_blocks
        }

        def _txn(tx: Any) -> Booking:
            snap = booking_ref.get(transaction=tx)
            if not snap.exists:
                raise BookingNotFound(reference)
            data = snap.to_dict() or {}
            current = _doc_to_booking(snap)
            old_block_mins = list(dict.fromkeys(int(m) for m in data.get("blocks", ())))
            old_ids_map = {
                block_doc_id(current.date, m): self._block_ref(current.date, m) for m in old_block_mins
            }

            all_refs_map = {**old_ids_map, **new_ids_map}
            snaps_by_id = self._read_blocks(tx, list(all_refs_map.values()))

            occupied: list[int] = []
            for m in blocks:
                block_snap = snaps_by_id[block_doc_id(new_date, int(m))]
                if block_snap.exists and _block_owner(block_snap) != ("booking", reference):
                    occupied.append(int(m))
            if occupied:
                raise SlotConflict(occupied)

            for doc_id, ref in old_ids_map.items():
                if doc_id not in new_ids_map:
                    block_snap = snaps_by_id[doc_id]
                    if block_snap.exists and _block_owner(block_snap) == ("booking", reference):
                        tx.delete(ref)

            for m in unique_new_blocks:
                doc_id = block_doc_id(new_date, m)
                ref = new_ids_map[doc_id]
                block_snap = snaps_by_id[doc_id]
                payload = _slot_block_doc(new_date, m, "booking", reference)
                if block_snap.exists:
                    tx.set(ref, payload)
                else:
                    tx.create(ref, payload)

            tx.update(
                booking_ref,
                {
                    "date": new_date.isoformat(),
                    "startMin": int(start_min),
                    "endMin": int(end_min),
                    "blocks": unique_new_blocks,
                    "updatedAt": now_utc,
                },
            )
            return replace(
                current,
                date=new_date,
                start_min=int(start_min),
                end_min=int(end_min),
                updated_at=now_utc,
            )

        return self._run_txn(_txn)

    # -------------------------------------------------------------- maintenance

    def _delete_collection(self, name: str) -> None:
        col_ref = self._col(name)
        while True:
            snaps = list(col_ref.limit(_BATCH_LIMIT).stream())
            if not snaps:
                break
            batch = self.db.batch()
            for snap in snaps:
                batch.delete(snap.reference)
            batch.commit()

    def _batch_write(self, items: list[tuple[Any, dict[str, Any]]]) -> None:
        for i in range(0, len(items), _BATCH_LIMIT):
            batch = self.db.batch()
            for ref, payload in items[i : i + _BATCH_LIMIT]:
                batch.set(ref, payload)
            batch.commit()

    def reset(self, seed: SeedData) -> None:
        for name in (
            SERVICES,
            LOOKS,
            OPENING_HOURS,
            BLOCKED_TIMES,
            HOLDS,
            BOOKINGS,
            SLOT_BLOCKS,
            HOLD_CONFIRMATIONS,
        ):
            self._delete_collection(name)

        writes: list[tuple[Any, dict[str, Any]]] = []
        for s in seed.services:
            writes.append((self._col(SERVICES).document(s.slug), _service_to_doc(s)))
        for l in seed.looks:
            writes.append((self._col(LOOKS).document(l.id), _look_to_doc(l)))
        for h in seed.hours:
            writes.append((self._col(OPENING_HOURS).document(str(h.weekday)), _hours_to_doc(h)))
        self._batch_write(writes)

    def health(self) -> str:
        try:
            list(self._col(SERVICES).limit(1).stream())
            return "ok"
        except Exception as exc:  # noqa: BLE001
            return f"error: {type(exc).__name__}"
