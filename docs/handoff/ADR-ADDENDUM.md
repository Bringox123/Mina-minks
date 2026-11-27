# ADR addendum: decisions made during the build

These extend `docs/ARCHITECTURE.md` §17. Where they conflict with the original docs, **these win** (they record decisions taken after the docs were written). The original docs are left unchanged on purpose, as the build skill requires.

## ADR-009: Firebase (Cloud Firestore) is the only database; no SQL
**Context:** The team chose Firebase. No SQLite or Postgres. A separate agent builds the database layer.
**Decision:** Replace the Django ORM models (`IMPLEMENTATION.md` §6) with a persistence interface, `data/base.py::Store`, returning immutable records (`data/records.py`). Two implementations: `MemoryStore` (dev/tests/demo, built) and `FirestoreStore` (built by the DB agent). `DATABASES = {}`.
**The overlap guarantee (replaces ADR-003's SQL constraint):** one Firestore document per 15-minute slot block with a deterministic ID (`{date}_{minute}`), claimed with read-then-create inside a transaction. That's the same "the database is the referee" property, and it's still easy to explain to judges.
**Consequences:** ✅ the app was fully built and tested before Firebase existed; the backend can be swapped through one setting; a shared contract test-suite (`data/contract.py`) defines "correct". ❌ No Django admin (the Firebase console is the back-office fallback). ❌ No `migrate` command. ❌ The in-memory store loses data on restart (fine for a demo, not for production).
**Supersedes:** "SQLite" in ARCHITECTURE §1/§3/§6, IMPLEMENTATION §4/§6, ADR-003's option (c) on SQLite, and the skill's "SQLite" stack line.

## ADR-010: Studio auth without django.contrib.auth
**Context:** `login_required` + `is_staff` need the ORM.
**Decision:** Signed-cookie sessions + `studio/auth.py`. Backend `dev` = one shared password from `.env` (local demo). Backend `firebase` = Firebase Auth ID token verified server-side; staff via custom claim `staff: true` or an email allow-list.
**Consequences:** Same protection rule (every `/studio/*` view requires a staff session; JSON endpoints return 401 `AUTH_REQUIRED`). No user table to manage.

## ADR-011: Client access to a booking uses phone OR a signed link key
**Context:** The aftercare link Mina sends must open on the client's phone without asking for anything, but bookings must not be enumerable (ARCH §11).
**Decision:** `GET /api/bookings/<ref>` accepts `?phone=` (as designed) **or** `?key=`, an HMAC of the reference (`django.core.signing`, no storage). The confirmation response and the studio's aftercare link carry the key.
**Consequences:** Links are shareable but unguessable; the API path is unchanged (one optional query parameter added).

## ADR-012: Small additive API fields (no path changes)
- `/api/services` also returns `policies`, `aftercare`, `aftercare_kit`, `deposit_rate`, `hours` (one source of truth for copy that the AI also uses).
- `/api/availability` accepts optional `&hold=<token>` so a client's own hold doesn't block her own grid. Slots include `end_min` (for the ghost band).
- `/api/assistant` responses include optional `progress: {step, total}` ("2 of 4", DESIGN §12.2) and `recommendation.alternative_service`.
- Booking JSON includes computed aftercare dates (`keep_dry_until`, `refill_window`, …) so the client never does date maths on her own clock.
- Provider-only endpoints under `/studio/api/*` (status, reschedule, provider availability, blocks), all of which call `booking.services`.

## ADR-013: Client self-service change/cancel goes through WhatsApp
**Context:** DESIGN §11.10 shows "Change time" and "Cancel" on the lookup screen, but `IMPLEMENTATION.md` §8 (source of truth for paths) defines no client endpoint for them.
**Decision:** Those buttons open WhatsApp to Mina with the reference pre-filled (shown only while > 24 h away). Mina makes the change in the studio, where the overlap rules apply.
**Revisit:** add `POST /api/bookings/<ref>/cancel` if Mina wants self-service.
