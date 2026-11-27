# Firestore schema: Mina Minks

Companion to `FIREBASE_HANDOFF.md`. Field names in Firestore are `camelCase`; record fields in `data/records.py` are `snake_case`. Every collection name is prefixed with `FIRESTORE_COLLECTION_PREFIX`.

## 1. Collections at a glance

| Collection | Doc ID | Record | Written by | Notes |
|---|---|---|---|---|
| `services` | `slug` | `Service` | `reset()` (seed) | Mina's menu. Editable in the console. |
| `looks` | `id` | `Look` | `reset()` | Lookbook entries. |
| `openingHours` | weekday `"0"`…`"6"` (Mon=0) | `OpeningHours` | `reset()` | Missing doc = closed that day. |
| `blockedTimes` | `id` (12 hex chars from services) | `BlockedTime` | studio | Busy intervals; **no slot blocks**. |
| `holds` | `token` (uuid hex) | `Hold` | booking flow | Temporary; purged lazily. |
| `bookings` | `reference` (`MM-7K3Q`) | `Booking` | booking flow, studio | Uniqueness of the reference = doc ID. |
| `slotBlocks` | `{date}_{minute:04d}`, e.g. `2026-12-02_0600` | (internal) | holds/bookings | **The double-booking guarantee.** |
| `holdConfirmations` | hold `token` | (internal) | `confirm_hold` | Idempotency: token → booking reference. |

## 2. Documents

### `services/{slug}`
```json
{
  "slug": "hybrid", "name": "Hybrid", "category": "Hybrid",
  "priceGhs": "350.00",            // string or null ("Ask Mina")
  "durationMin": 105,
  "description": "…", "tagline": "Classic and volume, blended",
  "intensity": 3, "bestFor": ["fuller but wearable", "everyday", "events"],
  "maintenance": "medium", "refillEvery": "2–3 weeks",
  "isRefill": false, "isActive": true, "image": "", "sortOrder": 2
}
```
`category` ∈ Classic, Hybrid, Textured, Volume, Refill, Removal, Consult.

### `looks/{id}`
```json
{ "id": "look-03", "serviceSlug": "hybrid", "style": "hybrid", "caption": "Hybrid",
  "alt": "Hybrid lash set, fluffy, medium length", "image": "", "sortOrder": 2 }
```
`style` ∈ classic, hybrid, wet, volume, mega.

### `openingHours/{weekday}`
```json
{ "weekday": 2, "openMin": 540, "closeMin": 1080 }
```

### `blockedTimes/{id}`
```json
{ "id": "a1b2c3d4e5f6", "date": "2026-12-02", "startMin": 780, "endMin": 840, "reason": "Lunch" }
```

### `holds/{token}`
```json
{ "token": "9f…", "serviceSlug": "hybrid", "date": "2026-12-02",
  "startMin": 600, "endMin": 720,
  "blocks": [600, 615, 630, 645, 660, 675, 690, 705],   // so deletes need no query
  "expiresAt": <timestamp>, "createdAt": <timestamp> }
```

### `bookings/{reference}`
```json
{ "reference": "MM-7K3Q", "serviceSlug": "hybrid",
  "serviceName": "Hybrid", "priceGhs": "350.00", "durationMin": 105,   // snapshots at booking time
  "date": "2026-12-02", "startMin": 600, "endMin": 720,                // endMin includes the buffer
  "clientName": "Ama Kufuor", "clientPhone": "+233241234567", "clientEmail": "", "notes": "",
  "status": "confirmed",            // pending | confirmed | completed | cancelled | no_show
  "depositPaid": true,              // simulated
  "holdToken": "9f…",
  "blocks": [600, 615, …, 705],     // [] once cancelled / no-show
  "createdAt": <timestamp>, "updatedAt": <timestamp> }
```
PII lives only here (`clientName`, `clientPhone`, `clientEmail`, `notes`). It's server-readable only; rules deny all clients.

### `slotBlocks/{date}_{minute}`
```json
{ "date": "2026-12-02", "blockStartMin": 600, "ownerType": "booking", "ownerId": "MM-7K3Q" }
```
- `ownerType` ∈ `hold` | `booking` (invariant I2: exactly one owner).
- Exists ⇔ that 15-minute block is occupied (I1). Cancelled / no-show bookings and expired or released holds have **no** block docs (I4).
- Completed bookings **keep** their blocks.

### `holdConfirmations/{token}`
```json
{ "bookingRef": "MM-7K3Q", "createdAt": <timestamp> }
```

## 3. Conversion rules (Firestore ↔ records)

| Record type | Firestore | Read back as |
|---|---|---|
| `date` | string `YYYY-MM-DD` | `date.fromisoformat()` |
| `datetime` (aware UTC) | timestamp | aware `datetime` (UTC) |
| `Decimal \| None` | string `"350.00"` \| null | `Decimal(s)` \| `None` |
| `tuple[str, ...]` | array | `tuple(list)` |
| `int`, `bool`, `str` | same | same |

The contract tests check round-trips: `price_ghs == Decimal("350.00")`, `created_at == NOW`, `best_for` as a tuple, `expires_at` equality.

## 4. Invariants to preserve

| # | Invariant | How Firestore enforces it |
|---|---|---|
| I1 | No two active holds/bookings occupy the same 15-min block on a date | Deterministic `slotBlocks` doc IDs + read-then-create inside transactions |
| I2 | A block has exactly one owner | Single `ownerType`/`ownerId` per block doc |
| I3 | A booking's blocks exactly cover `[startMin, endMin)` | Services compute `blocks`; store writes them in the same transaction as the booking |
| I4 | Cancelled / no-show bookings occupy no blocks | `update_booking_status(release_blocks=True)` deletes them in the same transaction |
| I5 | `endMin = startMin + durationMin + BUFFER_MIN` | Computed in `booking/services.py`, never by the store or client |
| I6 | Booking reference unique | Doc ID = reference; `confirm_hold` raises `DuplicateReference` if it exists |
| I7 | `startMin` aligned to 15 min | Validated in services |
| (new) | Confirm is idempotent per hold token | `holdConfirmations/{token}` written in the confirm transaction |

## 5. Sizing (for the record)

~10 block docs per booking. Even 20 bookings a day for a year is ~73k tiny docs, well inside the free tier for reads/writes at this volume. Holds are short-lived and deleted.
