# Handoff: Firebase / Firestore database layer

> **Audience:** the AI agent (or developer) building the database for Mina Minks.
> **Your job:** implement `data/firestore.py::FirestoreStore` and Firebase studio sign-in, so the app runs on Cloud Firestore instead of the in-memory store, **without changing any other app code**.
> **Read with:** `docs/handoff/FIRESTORE_SCHEMA.md` (collections and fields) and `docs/handoff/ADR-ADDENDUM.md` (why it's built this way).

---

## 0. TL;DR

| | |
|---|---|
| Decision | Firebase is the only database. **No SQLite, no Postgres, no Django ORM models.** |
| The boundary | `data/base.py::Store`, an abstract class with 20 methods. Everything above it (booking rules, API, AI, studio) is done and tested. |
| Reference implementation | `data/memory.py::MemoryStore`. Reproduce its behaviour exactly. |
| Definition of done | `python manage.py test data` passes with `FIRESTORE_EMULATOR_HOST` set: all 27 `FirestoreStoreContractTests` run and pass (they are skipped today). Then the full `python manage.py test` stays green and the manual checklist in §9 passes with `DATA_BACKEND=firestore`. |
| Files you own | `data/firestore.py`, `studio/auth.py::verify_firebase_token`, `static/js/studio-login.js`, `firebase.json`, `firestore.rules`, `firestore.indexes.json`, `requirements.txt` (add `firebase-admin`), README section on Firebase setup. |
| Files you must NOT change | `data/base.py` signatures, `data/contract.py` tests, `data/records.py` field names, anything in `booking/`, `catalog/`, `assistant/`, `core/`, `static/js` (except `studio-login.js`). If you think one must change, **stop and ask**. |

---

## 1. Current state (what's already built)

- Django 5.2 app, vanilla JS frontend, all features from `docs/IMPLEMENTATION.md` phases 0–8.
- `DATABASES = {}`: Django has **no** SQL database. Sessions are signed cookies; the studio uses its own auth (`studio/auth.py`). Django admin is not installed (the Firebase console is the back-office fallback).
- `settings.DATA_BACKEND` chooses the store: `"memory"` (default) or `"firestore"`. `data/__init__.py::get_store()` builds it once per process.
- `MemoryStore` is thread-safe and passes the full contract (`python manage.py test data`).
- `FirestoreStore` is a **skeleton**: correct class, signatures, collection-name constants and `block_doc_id()`. Every method raises `NotImplementedError`.
- Test count today: 142 tests, 115 run and pass, 27 skipped (your Firestore contract run).

## 2. Architecture you're plugging into

```
browser ──JSON──► Django views ──► booking/services.py (business rules) ──► data.get_store() ──► Store
                                   catalog/selectors.py (read-only)        │
                                   studio/views.py ─► booking/services.py   ├── MemoryStore   (today)
                                                                            └── FirestoreStore (you)
```

- **Business rules live in `booking/services.py`**: durations, the 15-min buffer, opening hours, minimum notice, horizon, slot alignment, status transitions and reference generation. The services compute the exact list of slot blocks to claim and pass it to the store.
- **The store guarantees only three things:**
  1. **Atomicity**: each method marked *ATOMIC* is all-or-nothing.
  2. **Block uniqueness (invariant I1/I2)**: a `(date, block_start_min)` slot block has exactly one owner, a hold *or* a booking. Claiming an occupied block raises `SlotConflict` and the whole call rolls back.
  3. **Idempotent confirm**: confirming the same hold token twice returns the first booking (`created=False`).
- Only the Django server (Admin SDK) talks to Firestore. **Browsers never touch Firestore directly.**

## 3. The no-double-booking guarantee in Firestore (read carefully)

This is the judged feature. The original design used a SQL `UNIQUE(date, block_start_min)` constraint. In Firestore the equivalent is:

> **One document per 15-minute slot block, with a deterministic document ID**, `slotBlocks/{YYYY-MM-DD}_{MMMM}` (e.g. `slotBlocks/2026-12-02_0600`). Use `data.firestore.block_doc_id(day, minute)`.
> All claims happen **inside a Firestore transaction** that first **reads** every target block doc, aborts with `SlotConflict` if any exists (and isn't owned by the allowed owner), then **creates** them.

Why it works: Firestore transactions use optimistic concurrency on every document read. If two transactions read the same (absent) block doc and both try to create it, at most one commits; the other is retried, then sees the doc exists and raises `SlotConflict`. Using `transaction.create()` (which fails if the doc exists) on top is an extra belt-and-braces precondition.

Rules:
- ✅ `@firestore.transactional`, **all reads before any writes** (a Firestore requirement).
- ✅ Read the block docs with `transaction.get_all([...refs])` or `ref.get(transaction=tx)`.
- ❌ Never `set()` a block doc you haven't just read as free inside the same transaction.
- ❌ Never do check-then-write outside a transaction.
- ❌ Don't use a single "day" document holding an array of blocks: it serialises the whole day and hits contention limits. One doc per block is the design.
- A transaction can write at most 500 docs. The largest booking (Mega Volume, 150 + 15 min) is 11 blocks, so you're far below the limit.
- Raise `SlotConflict(blocks=[...occupied minutes...])` from **inside** the transaction function. Raising aborts the transaction, so nothing is written.

## 4. Method-by-method recipes

Types are in `data/records.py`; conversion rules are in `FIRESTORE_SCHEMA.md` §3. "Owner" means the `ownerType`/`ownerId` fields on a slot-block doc.

| Method | Recipe |
|---|---|
| `__init__(project_id, credentials_path, prefix)` | `firebase_admin.initialize_app()` **once per process** (check `firebase_admin._apps`, or use a named app). Credentials: `credentials.Certificate(path)` if a path is given, else Application Default Credentials. With `FIRESTORE_EMULATOR_HOST` set, the SDK talks to the emulator automatically (project id may be `demo-minaminks`). Keep `self.db = firestore.client()`. |
| `list_services(include_inactive)` | Query `services` (filter `isActive == True` unless include_inactive), sort by `(sortOrder, name)` in Python or with an index. |
| `get_service(slug)` | `services/{slug}`. Return `None` if missing. |
| `list_looks(style)` | `looks` optionally `where style == style`, sorted `(sortOrder, id)`. |
| `get_opening_hours()` | `openingHours/{weekday}` docs → `{weekday: OpeningHours}`. |
| `list_blocked_times(from, to)` | `blockedTimes where date >= from and date <= to`, sorted `(date, startMin)`. |
| `create_blocked_time(bt)` / `delete_blocked_time(id)` | Doc id = `bt.id`. Delete returns whether it existed. Blocked times do **not** create slot blocks (by design: they are busy intervals checked in services). |
| `get_hold(token)` | `holds/{token}`, even if expired. |
| `list_holds(from, to)` | Range query on `date`. **Include expired holds** (services filter by `now`). |
| `insert_hold(hold, blocks)` **ATOMIC** | Txn: read all block docs → if any exists → `SlotConflict(occupied)`. Else create `holds/{token}` + one block doc per minute `{ownerType: "hold", ownerId: token, ...}`. |
| `delete_hold(token)` **ATOMIC** | Txn: read hold; if missing → `False`. Delete hold + its block docs (the hold doc stores its `blocks` list, so you don't need a query inside the txn). |
| `purge_expired_holds(now)` | Query `holds where expiresAt <= now` (outside a txn), then for each: run a small txn that re-reads the hold, confirms it's still expired, deletes hold + blocks. Return the count deleted. Must be cheap: it runs at the start of most booking requests. |
| `get_booking(ref)` | `bookings/{ref}`. |
| `find_booking_by_hold_token(token)` | `holdConfirmations/{token}` → `bookingRef` → booking. |
| `list_bookings(from, to, statuses)` | Range on `date`; optional `status in [...]` (≤ 10 values, fine). Sort `(date, startMin)`. |
| `confirm_hold(token, booking, blocks, now)` **ATOMIC** | See §4.1. |
| `update_booking_status(ref, status, allowed_from, release_blocks, now)` **ATOMIC** | Txn: read booking (missing → `BookingNotFound`); if status ∉ allowed_from → `StatusConflict(current)`. Update `status`, `updatedAt`. If `release_blocks`: delete the booking's block docs (stored as `blocks` list on the booking) and set `blocks: []`. |
| `move_booking(ref, new_date, start, end, blocks, now)` **ATOMIC** | Txn: read booking (missing → `BookingNotFound`); read every NEW block doc; a block is a conflict if it exists **and** isn't owned by `("booking", ref)` → `SlotConflict`. Then delete old block docs that aren't in the new set, create new ones that don't exist yet, update booking `date/startMin/endMin/blocks/updatedAt`. |
| `reset(seed)` | Demo only. Batch-delete every doc in all collections (in chunks of ≤ 500), then write services, looks and openingHours from `seed`. Not transactional, that's fine. |
| `health()` | e.g. read `services` limit 1; return `"ok"`; on exception return `"error: <type>"` (never raise). |

### 4.1 `confirm_hold`, step by step (one transaction)

```
@transactional
def txn(tx):
    conf = tx.get(holdConfirmations/{token})
    if conf.exists:                          # idempotent retry / double-click
        return (read bookings/{conf.bookingRef}), False
    hold = tx.get(holds/{token})
    if not hold.exists: raise HoldNotFound
    if hold.expiresAt <= now:
        tx.delete(hold); delete its blocks   # side effect allowed, then:
        raise HoldExpiredError               # NOTE: raising aborts the txn, so do the
                                             # delete in a separate small txn before raising
    new_block_snaps = tx.get_all(new block refs)
    occupied = [b for b in new_block_snaps if b.exists and owner != ("hold", token)]
    if occupied: raise SlotConflict(occupied)
    booking_snap = tx.get(bookings/{booking.reference})
    if booking_snap.exists: raise DuplicateReference
    --- writes ---
    delete hold block docs (the hold's `blocks` list)
    create block docs for `blocks` with owner ("booking", ref)
    create bookings/{ref} (with blocks list)
    create holdConfirmations/{token} {bookingRef: ref, createdAt: now}
    delete holds/{token}
    return booking, True
```

Careful: in Firestore, **raising inside a transactional function aborts the whole transaction**, including the "delete expired hold" side effect. The contract test `test_confirm_expired_hold` requires the expired hold and its blocks to be gone afterwards, so do the deletion in a separate transaction (or call `delete_hold`) before raising `HoldExpiredError`.

The hold's blocks and the booking's blocks are the same minutes in normal use, so "delete then create" on the same doc ID inside one transaction is allowed in Firestore. Alternatively, `update` the existing doc's owner fields: either is fine as long as the end state matches.

## 5. Indexes and security rules

**`firestore.rules`**: deny everything to clients. The server uses the Admin SDK, which bypasses rules.

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /{document=**} {
      allow read, write: if false;
    }
  }
}
```

**`firestore.indexes.json`**: composite indexes needed by the queries above:

| Collection | Fields | Used by |
|---|---|---|
| `bookings` | `status` ASC, `date` ASC | `list_bookings(..., statuses=...)` |
| `bookings` | `date` ASC, `startMin` ASC | optional (if you sort in the query) |
| `blockedTimes` | `date` ASC, `startMin` ASC | optional |
| `looks` | `style` ASC, `sortOrder` ASC | optional (if you sort in the query) |

Single-field range queries (`date`, `expiresAt`) need no composite index. If you sort in Python instead, you only need the first one.

## 6. Studio sign-in with Firebase Auth

Today the studio uses `STUDIO_AUTH_BACKEND=dev` (one shared password from `.env`). Implement `firebase` mode:

1. **Server, `studio/auth.py::verify_firebase_token(id_token)`:** `firebase_admin.auth.verify_id_token(id_token, check_revoked=True)`. Accept only if the custom claim `staff == True` **or** (`email_verified` and the email lower-cased is in `settings.STUDIO_STAFF_EMAILS`). Return `{"uid", "email", "name"}`, else `None`. Never raise; catch every `firebase_admin` error.
2. **Client, `static/js/studio-login.js`:** load the modular Firebase JS SDK from the gstatic CDN as ES modules (no npm, no bundler; ADR-008). Use the public config from `#firebase-login` data attributes. Email + password sign-in form. Then `user.getIdToken()` → `POST /studio/session {id_token}` with the `X-CSRFToken` header (read the `csrftoken` cookie). On 200, redirect to `data-next`; on 401, show the `[data-error]` message.
3. **Mina's account:** create it in the Firebase console (Authentication → Users), and either set the custom claim `staff: true` with a one-off Admin SDK script, or put her email in `STUDIO_STAFF_EMAILS`. **Don't put any password in the repo.**
4. The web API key is public by design, but restrict it in Google Cloud to the site's domains.

The `/studio/session` endpoint, the session cookie, `staff_required` decorators and the login template are already done.

## 7. Configuration

| Env var | Meaning |
|---|---|
| `DATA_BACKEND=firestore` | switch the app to your store |
| `FIREBASE_PROJECT_ID` | Firebase project id (`demo-minaminks` works with the emulator) |
| `FIREBASE_CREDENTIALS` | path to a service-account JSON; empty = ADC / emulator. **Never commit it** (`.gitignore` already covers `serviceAccount*.json` and `*-firebase-adminsdk-*.json`) |
| `FIRESTORE_COLLECTION_PREFIX` | prefix every collection (`dev_`, `test_`). Contract tests use `test_` |
| `FIRESTORE_EMULATOR_HOST` | e.g. `127.0.0.1:8080`, picked up automatically by the SDK |
| `STUDIO_AUTH_BACKEND=firebase`, `STUDIO_STAFF_EMAILS`, `FIREBASE_WEB_API_KEY`, `FIREBASE_AUTH_DOMAIN` | studio sign-in (§6) |
| `DEMO_AUTOSEED` | memory store only; with Firestore run `python manage.py reset_demo --yes` |

## 8. How to work

```bash
# 1. deps
.venv/Scripts/python -m pip install firebase-admin      # then add it to requirements.txt

# 2. emulator (needs Java + firebase-tools; Node is available on this machine)
npx firebase-tools emulators:start --only firestore,auth --project demo-minaminks

# 3. contract tests against the emulator (bash)
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 FIREBASE_PROJECT_ID=demo-minaminks .venv/Scripts/python manage.py test data -v 2
#    PowerShell: $env:FIRESTORE_EMULATOR_HOST="127.0.0.1:8080"; $env:FIREBASE_PROJECT_ID="demo-minaminks"; .venv\Scripts\python manage.py test data -v 2

# 4. whole suite still green (memory store is used by the app tests)
.venv/Scripts/python manage.py test

# 5. run the app on Firestore
DATA_BACKEND=firestore FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 FIREBASE_PROJECT_ID=demo-minaminks \
  .venv/Scripts/python manage.py reset_demo --yes
DATA_BACKEND=firestore ... .venv/Scripts/python manage.py runserver
```

Work order: `__init__` + `reset` + catalog reads → `insert_hold`/`delete_hold`/`purge` → `confirm_hold` → status/move → `health`. Run `test data` after each step. Read `data/contract.py`: each test name says the behaviour it pins.

## 9. Acceptance checklist

- [ ] `test data` with the emulator: **0 skipped, 0 failures** (both concurrency tests included).
- [ ] `python manage.py test` (no emulator): still 115 pass / 27 skipped.
- [ ] `/api/health` → `{"db": "ok", "backend": "firestore", ...}`.
- [ ] `reset_demo --yes` then the **double-booking demo** (`README.md` → Demo): Tab A holds 10:00 Hybrid → Tab B shows overlapping slots Booked instantly → a forced overlapping request gets 409 with alternatives → Tab A confirms → exactly one booking in the Firestore console, with its slot-block docs.
- [ ] Restarting `runserver` keeps bookings (that's the point of Firestore).
- [ ] Studio: sign in with Firebase Auth as Mina; a non-staff account is refused; complete/cancel/reschedule work; a cancelled booking's `slotBlocks` docs are gone.
- [ ] No client name/phone/email in logs. No credentials in the repo. `firestore.rules` denies all client access.
- [ ] Latency sanity: availability for one day = 3 queries; summary for 14 days = 3 queries (already true in `booking/services.py`; keep your reads to simple range queries).

## 10. Gotchas

- **Dates:** store `date` as an ISO string `"YYYY-MM-DD"`. Strings sort correctly, so range queries work, and there's no timezone drift. Convert to `datetime.date` on read.
- **Datetimes** (`expiresAt`, `createdAt`, `updatedAt`): Firestore timestamps, timezone-aware UTC in Python (`datetime` with `tzinfo=UTC`). The contract compares `expires_at` for equality, so round-trip microseconds faithfully (Firestore keeps microseconds).
- **Money:** store `priceGhs` as a **string** (`"350.00"`) or `null`, never a float; convert to `Decimal` on read.
- **Tuples:** `Service.best_for` is a `tuple` in the record. Firestore returns lists, so convert.
- **Frozen dataclasses:** build records with keyword arguments; use `dataclasses.replace` to change them.
- **Transactions retry** the function on contention (default 5 attempts), so keep the function free of side effects other than the transaction's own writes. Don't log inside it.
- **Emulator `reset`:** you can also call `DELETE http://localhost:8080/emulator/v1/projects/{project}/databases/(default)/documents` in test setup, but `reset()` must work against real Firestore too.
- **Prefix:** every collection name goes through `self.col(name)`, including `slotBlocks` and `holdConfirmations`.
