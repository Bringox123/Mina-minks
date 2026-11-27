# Mina Minks: Architecture

> Third doc in the set:
> - `IMPLEMENTATION.md`: features, data, API, build plan (**what** to build)
> - `DESIGN.md`: visual system, components, screens, copy (**how it looks**)
> - `ARCHITECTURE.md` (this file): system structure, boundaries, flows, decisions (**how it fits together**)
>
> If two docs disagree: **ARCHITECTURE wins on structure, DESIGN wins on visuals/copy, IMPLEMENTATION wins on feature scope.**

---

## Table of Contents

1. [Architectural drivers](#1-architectural-drivers)
2. [System context](#2-system-context)
3. [Containers](#3-containers)
4. [Backend: Django apps and boundaries](#4-backend-django-apps--boundaries)
5. [Frontend: module architecture](#5-frontend-module-architecture)
6. [Data architecture](#6-data-architecture)
7. [Key runtime flows](#7-key-runtime-flows)
8. [Concurrency and consistency model](#8-concurrency--consistency-model)
9. [AI subsystem](#9-ai-subsystem)
10. [API contract conventions](#10-api-contract-conventions)
11. [Security architecture](#11-security-architecture)
12. [Configuration](#12-configuration)
13. [Error handling and resilience](#13-error-handling--resilience)
14. [Observability](#14-observability)
15. [Testing architecture](#15-testing-architecture)
16. [Deployment](#16-deployment)
17. [Architecture decision records](#17-architecture-decision-records)
18. [Evolution path](#18-evolution-path)

---

## 1. Architectural Drivers

| Driver | Source | Architectural consequence |
|---|---|---|
| **No double-booking, ever** | Brief: "prevent a second client from taking the same slot" | Database-enforced invariant (SlotBlock unique constraint) + transactional writes; the client-side check is a UX layer only |
| **Client-side prevention must be visible** | Project goal | Availability returns *taken* slots too; cross-tab sync via BroadcastChannel; polling for other devices |
| **Conversational AI replaces static menu** | Project goal | Server-side AI proxy with structured JSON output, validation against the DB menu, deterministic fallback |
| **Vanilla HTML/CSS/JS** | Hackathon constraint | No framework, no bundler; native ES modules served as Django static files |
| **Django backend** | Team choice | Django serves the SPA shell, JSON API, admin and provider dashboard from one origin |
| **Demo reliability** | Live judging, unreliable Wi-Fi | Offline AI fallback, fixture reset, SQLite, minimal dependencies |
| **Speed of build** | Hackathon timeline | Plain Django views + `JsonResponse`; DRF optional; Django admin as back-office fallback |

**Quality attribute priorities:** Correctness (bookings) > Demo reliability > UX polish > Extensibility > Performance.

---

## 2. System Context

```mermaid
flowchart LR
    client([Client<br/>first-timer / returning<br/>phone browser])
    mina([Mina<br/>service provider])
    sys[[Mina Minks<br/>Booking Prototype]]
    llm[(LLM API<br/>e.g. Groq, OpenAI-compatible)]
    wa[(WhatsApp<br/>deep links only)]

    client -- browses, chats, books --> sys
    mina -- views / updates bookings --> sys
    sys -- chat completion (server-side) --> llm
    sys -. wa.me links .-> wa
```

**Out of scope (simulated):** payments (50% deposit is mocked), SMS/email delivery (confirmation shown on screen), maps API (static link).

---

## 3. Containers

```mermaid
flowchart TB
    subgraph Browser
        spa["SPA shell (index.html)<br/>ES modules: router, views, components,<br/>api, store, sync"]
        bc(("BroadcastChannel<br/>'minaminks-slots'"))
        ls[("localStorage<br/>draft + last booking ref")]
        spa <--> bc
        spa <--> ls
    end

    subgraph Django["Django process (single origin)"]
        core["core<br/>SPA shell + static"]
        catalog["catalog<br/>Service, Look"]
        booking["booking<br/>availability, holds, bookings"]
        assistant["assistant<br/>LLM proxy + fallback"]
        studio["studio<br/>provider dashboard"]
        admin["django.contrib.admin"]
    end

    db[("SQLite<br/>(Postgres-ready)")]
    llm[(LLM API)]

    spa -- "JSON /api/*" --> catalog & booking & assistant
    spa -- "GET /" --> core
    studio --> booking
    catalog & booking & studio & admin --> db
    assistant --> catalog
    assistant -- HTTPS --> llm
```

One Django process, one database, one origin. No message broker, no background workers, no separate frontend server.

---

## 4. Backend: Django Apps and Boundaries

### 4.1 App responsibilities

| App | Owns | Exposes | Depends on |
|---|---|---|---|
| `core` | SPA shell template, static config, shared utilities (`json_error`, phone normaliser) | `GET /` | none |
| `catalog` | `Service`, `Look` models; menu fixture | `/api/services`, `/api/looks`; Python: `get_active_menu()` | `core` |
| `booking` | `Booking`, `Hold`, `SlotBlock`, `StudioHours`, `BlockedTime`; availability algorithm; booking transactions | `/api/availability*`, `/api/holds*`, `/api/bookings*`; Python: `services.py` functions | `catalog`, `core` |
| `assistant` | Prompt building, LLM client, rule-based fallback, output validation | `POST /api/assistant` | `catalog` (read-only), `core` |
| `studio` | Provider dashboard templates/views | `/studio/*` (login required) | `booking`, `catalog` |

### 4.2 Dependency rules (enforce in code review)

```
core  ←  catalog  ←  booking  ←  studio
              ↑
          assistant
```

- Arrows point to what a module may import. **No cycles.**
- `assistant` must **never** import from `booking` (the AI does not see or claim availability).
- `studio` must **not** write booking rows directly; it calls `booking.services` so the same invariants apply to Mina's edits.

### 4.3 Layering inside each app

| Layer | File | Rule |
|---|---|---|
| HTTP | `views.py` | Parse/validate input, call a service, shape JSON. No business logic, no ORM writes |
| Domain logic (pure) | `availability.py`, `assistant/rules.py`, `assistant/validate.py` | No ORM, no request. Plain data in → plain data out. Fully unit-testable |
| Application services | `booking/services.py` | The **only** place that creates/changes bookings, holds and SlotBlocks. Owns transactions |
| Persistence | `models.py` | Fields, constraints, simple properties. No cross-model workflows |
| Integration | `assistant/llm.py` | The only module that makes outbound HTTP calls |

### 4.4 `booking.services` public surface

| Function | Purpose | Transaction | Raises |
|---|---|---|---|
| `purge_expired_holds(now)` | Lazy cleanup | yes | none |
| `get_availability(service, date, now)` | Gather busy intervals → call pure algorithm | read | `ValidationError` |
| `create_hold(service, date, start_min, now)` | Occupy blocks temporarily | **atomic** | `SlotTaken` |
| `release_hold(token)` | Free blocks | atomic | `NotFound` |
| `confirm_booking(token, client, now)` | Hold → Booking | **atomic** | `HoldExpired`, `SlotTaken`, `ValidationError` |
| `cancel_booking(booking, by)` | Status → cancelled, free blocks | atomic | none |
| `reschedule_booking(booking, date, start_min, now)` | Swap blocks | **atomic** | `SlotTaken` |
| `set_status(booking, status)` | Completed / no-show | atomic | `InvalidTransition` |

Domain exceptions live in `booking/exceptions.py`; views map them to HTTP codes (§10.3).

---

## 5. Frontend: Module Architecture

### 5.1 Layers

```mermaid
flowchart TB
    main[main.js<br/>bootstrap] --> router
    router[router.js<br/>hash routes → views] --> views
    views[views/*.js<br/>page controllers] --> components
    views --> store
    views --> api
    views --> sync
    components[components/*.js<br/>pure DOM builders] --> utils
    store[store.js<br/>state + pub/sub] --> ls[(localStorage)]
    api[api.js<br/>fetch, CSRF, errors] --> server[(Django /api)]
    sync[sync.js<br/>BroadcastChannel + polling] --> api
    utils[utils/time.js, utils/dom.js<br/>pure helpers]
    copy[copy.js<br/>all UI strings]
    views --> copy
    components --> copy
```

### 5.2 Rules

| Rule | Why |
|---|---|
| **Components never call `api` or `store`.** They take data + callbacks and return DOM nodes | Reusable (service card used in menu *and* chat), testable |
| **Views own lifecycle.** Each exports `render(root, params)` and `destroy()`; `destroy` clears timers, polling, subscriptions | Prevents duplicate polls / leaks when navigating |
| **All network goes through `api.js`** | One place for CSRF, timeouts, error normalisation |
| **All user/AI text inserted with `textContent`** | XSS safety |
| **All strings come from `copy.js`** | Consistent voice (DESIGN §16) |
| **Pure logic in `utils/`** (overlap, time formatting) mirrors backend `availability.py` | Same maths on both sides; easy to test |
| **No build step.** `<script type="module" src="{% static 'js/main.js' %}">` | Hackathon simplicity |

### 5.3 Routes

| Hash | View module | Notes |
|---|---|---|
| `#/` | `views/home.js` | |
| `#/looks` | `views/looks.js` | `?style=` filter |
| `#/services` · `#/services/:slug` | `views/services.js` | compare drawer lives here |
| `#/consult` | `views/consult.js` | chat panel can also float on any view |
| `#/book/:slug` | `views/timetable.js` | |
| `#/book/details` | `views/details.js` | guard: requires active hold, else redirect to timetable |
| `#/booking/:ref` | `views/confirm.js` | |
| `#/aftercare/:ref` | `views/aftercare.js` | |
| `#/my-booking` | `views/lookup.js` | |
| anything else | `views/notFound.js` | |

### 5.4 State ownership

| State | Owner | Persisted? |
|---|---|---|
| Menu, looks | store (cached after first fetch) | no |
| Availability | store, keyed `date|slug`, with `fetchedAt` | no, **never trust stale cache for writes** |
| Active hold | store | no (server is truth; expiry re-checked) |
| Draft details | store → localStorage | yes |
| Last booking ref | store → localStorage | yes |
| Chat transcript | store | session only |

---

## 6. Data Architecture

### 6.1 Entity-relationship diagram

```mermaid
erDiagram
    SERVICE ||--o{ LOOK : "illustrated by"
    SERVICE ||--o{ BOOKING : "booked as"
    SERVICE ||--o{ HOLD : "held as"
    BOOKING ||--o{ SLOTBLOCK : occupies
    HOLD    ||--o{ SLOTBLOCK : occupies
    STUDIOHOURS }o--|| WEEKDAY : "per"
    BLOCKEDTIME }o--|| DATE : "on"

    SERVICE {
        slug slug PK
        string name
        string category
        decimal price_ghs "nullable = Ask Mina"
        int duration_min
        int intensity "1-5"
        bool is_refill
        bool is_active
    }
    BOOKING {
        int id PK
        string reference UK
        date date
        int start_min
        int end_min "incl. buffer"
        string client_name
        string client_phone "E.164"
        string status
        bool deposit_paid
    }
    HOLD {
        uuid token PK
        date date
        int start_min
        int end_min
        datetime expires_at
    }
    SLOTBLOCK {
        int id PK
        date date
        int block_start_min "multiple of SLOT_STEP_MIN"
        fk booking "nullable"
        fk hold "nullable"
    }
```

### 6.2 Invariants

| # | Invariant | Enforced by |
|---|---|---|
| I1 | No two active bookings/holds occupy the same 15-min block on the same date | `UniqueConstraint(date, block_start_min)` on SlotBlock |
| I2 | A SlotBlock belongs to exactly one of booking **or** hold | `CheckConstraint`: exactly one FK not null |
| I3 | Booking's blocks exactly cover `[start_min, end_min)` | Created only by `booking.services` inside the same transaction |
| I4 | Cancelled / no-show bookings occupy no blocks | `cancel_booking` / `set_status` delete blocks in-transaction |
| I5 | `end_min = start_min + duration + BUFFER_MIN` | Computed in services, never accepted from the client |
| I6 | Booking `reference` unique | `unique=True` + retry on collision |
| I7 | `start_min` aligned to `SLOT_STEP_MIN` | Validated in services |

### 6.3 Time representation

- Dates: `DateField` (local studio date).
- Times: integer **minutes after midnight** (`600` = 10:00). Intervals are half-open `[start, end)`.
- `TIME_ZONE = "Africa/Accra"`, `USE_TZ = True`. `now` is injected into services (parameter), which makes tests deterministic.

### 6.4 Seed data

`catalog/fixtures/sample_menu.json` and `booking/fixtures/sample_hours.json`, plus a management command `reset_demo` that flushes bookings/holds, loads fixtures and optionally pre-books a few slots so the grid doesn't look empty.

---

## 7. Key Runtime Flows

### 7.1 Discover → Choose with AI → Book

```mermaid
sequenceDiagram
    actor C as Client
    participant UI as Browser (views)
    participant API as Django API
    participant AS as assistant
    participant LLM as LLM API

    C->>UI: Open site, tap "Find my look"
    UI->>API: GET /api/services
    API-->>UI: menu JSON (cached in store)
    C->>UI: Answers quick replies
    UI->>API: POST /api/assistant {messages}
    API->>AS: build prompt (menu from DB)
    AS->>LLM: chat completion (timeout 8s)
    alt LLM ok
        LLM-->>AS: JSON text
    else timeout / error
        AS->>AS: rules.recommend()
    end
    AS->>AS: validate slug, enrich price/duration from DB
    AS-->>UI: {reply, recommendation, quick_replies, mode}
    C->>UI: Tap "Book this"
    UI->>UI: navigate #/book/mm-classic
```

### 7.2 Hold → Confirm (happy path + cross-tab sync)

```mermaid
sequenceDiagram
    actor A as Client A (tab 1)
    participant TA as Tab 1
    participant BC as BroadcastChannel
    participant TB as Tab 2 (Client B)
    participant API as Django
    participant DB as SQLite

    TA->>API: GET /api/availability?service&date
    API->>DB: purge expired holds; read busy intervals
    API-->>TA: slots[] with status
    A->>TA: tap 10:00
    TA->>TA: local overlap re-check (utils/time)
    TA->>API: POST /api/holds {service,date,start_min}
    API->>DB: BEGIN; insert Hold + SlotBlocks; COMMIT
    API-->>TA: 201 {token, expires_at, start_min, end_min}
    TA->>BC: {type:"slot-taken", date, start_min, end_min}
    BC-->>TB: message
    TB->>TB: mark overlapping slots Booked (shake animation)
    A->>TA: fill details, Confirm
    TA->>API: POST /api/bookings {token, client, policy_accepted}
    API->>DB: BEGIN; delete hold blocks; insert Booking + SlotBlocks; delete Hold; COMMIT
    API-->>TA: 201 booking
    TA->>BC: {type:"slot-booked", ...}
```

### 7.3 Race: two clients, same moment

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Django
    participant DB as SQLite

    par simultaneous
        A->>API: POST /api/holds 10:00
    and
        B->>API: POST /api/holds 10:30 (overlaps)
    end
    API->>DB: txn A: insert blocks 600..720
    API->>DB: txn B: insert blocks 630..750
    DB-->>API: A commits ✅
    DB-->>API: B IntegrityError on block 630 ❌ → rollback
    API-->>A: 201 hold
    API-->>B: 409 SLOT_TAKEN + alternatives
```

SQLite serialises writers, so the second transaction sees the first's rows; on Postgres the unique index gives the same outcome under concurrency.

### 7.4 Provider: complete → aftercare

```mermaid
sequenceDiagram
    actor M as Mina
    participant S as studio views
    participant BS as booking.services
    actor C as Client

    M->>S: Mark booking Completed
    S->>BS: set_status(booking, "completed")
    BS-->>S: ok
    S-->>M: toast + aftercare link (/#/aftercare/REF) + WhatsApp share
    M-->>C: shares link (simulated)
    C->>C: opens aftercare: keep-dry deadline, refill window, Book refill
```

---

## 8. Concurrency and Consistency Model

| Layer | Mechanism | Guarantees | Does **not** guarantee |
|---|---|---|---|
| L1 Render | Booked slots disabled | Can't click a slot known to be taken | Freshness |
| L2 Selection | Local overlap re-check against latest store | No request for a locally-known conflict | Other devices' recent changes |
| L3 Sync | BroadcastChannel (same browser); polling 5–10 s (other devices) | Near-real-time UI convergence | Atomicity |
| L4 Hold | Server-side hold occupying SlotBlocks, TTL 5 min | Slot reserved while she fills the form | Permanent reservation |
| **L5 Commit** | `transaction.atomic()` + unique constraint | **No overlapping bookings: correctness boundary** | none (this is the guarantee) |

**Consistency stance:** the client is *eventually consistent* (it may briefly show a slot as available that isn't); the server is *strongly consistent*. Any write that conflicts gets 409 plus alternatives, and the UI recovers gracefully (DESIGN §13).

**Hold expiry:** lazy. `purge_expired_holds(now)` runs at the start of every availability/hold/booking request. There is no scheduler, so nothing can silently stop working during the demo.

**Idempotency:** `POST /api/bookings` is keyed by hold token. Confirming the same token twice returns the existing booking (200) instead of creating a duplicate. This protects against double-clicks and retries.

---

## 9. AI Subsystem

### 9.1 Pipeline

```mermaid
flowchart LR
    req[POST /api/assistant<br/>last ≤10 messages] --> guard[rate limit +<br/>input length check]
    guard --> prompt[prompts.build<br/>menu + policies + aftercare<br/>from DB]
    prompt --> llm{llm.call<br/>timeout 8s}
    llm -- ok --> parse[parse JSON]
    llm -- fail --> rules[rules.recommend<br/>deterministic tree]
    parse -- invalid --> rules
    parse -- valid --> validate
    rules --> validate[validate.py<br/>slug ∈ active menu?<br/>trim length, plain text]
    validate --> enrich[enrich from DB<br/>price, duration, image]
    enrich --> resp[{reply, recommendation,<br/>quick_replies, mode}]
```

### 9.2 Boundaries

- **Read-only.** The assistant can read the menu, policies and aftercare. It cannot read bookings or availability and cannot write anything.
- **Model output is untrusted input.** It's parsed, validated and enriched. Prices and durations shown to the client always come from the database.
- **Provider-agnostic.** `llm.py` speaks the OpenAI-compatible chat-completions format; base URL, model and key come from settings, so you can swap Groq for another provider with zero code changes.
- **`mode` field** (`"ai"` | `"quick-match"`) lets the UI show the offline indicator (DESIGN §12.3).

### 9.3 Response contract

```json
{
  "reply": "string, ≤ 600 chars, plain text",
  "recommendation": {
    "slug": "mm-classic",
    "alternative": "hybrid",
    "reason": "string",
    "service": { "name": "MM Classic", "price_ghs": "280.00", "duration_min": 90, "image": "/static/..." }
  },
  "quick_replies": ["Book MM Classic", "Show me the looks"],
  "mode": "ai"
}
```

`recommendation` may be `null`. `service` is always server-filled.

---

## 10. API Contract Conventions

### 10.1 General

- Base path `/api/`. JSON request/response bodies, `Content-Type: application/json`.
- Field names `snake_case`. Dates `YYYY-MM-DD`. Times as `start_min` integers **plus** a display `label` (`"10:00"`).
- Money as decimal strings (`"280.00"`) to avoid float issues.
- Lists returned as objects with a named key (`{"slots": [...]}`), so fields can be added later.

### 10.2 Endpoints

Exactly as listed in `IMPLEMENTATION.md` §8. That table is the source of truth for paths.

### 10.3 Error envelope and mapping

```json
{ "error": { "code": "SLOT_TAKEN", "message": "Human-friendly text", "alternatives": [{"start_min": 630, "label": "10:30"}] } }
```

| Domain exception / condition | HTTP | `code` |
|---|---|---|
| Invalid input / form | 400 | `VALIDATION_ERROR` (+ `fields: {name: "..."}`) |
| Not logged in (studio JSON) | 401/302 | `AUTH_REQUIRED` |
| CSRF failure | 403 | `CSRF_FAILED` |
| Unknown service / booking | 404 | `NOT_FOUND` |
| `SlotTaken` | 409 | `SLOT_TAKEN` (+ `alternatives`) |
| `HoldExpired` | 410 | `HOLD_EXPIRED` |
| Rate limited | 429 | `RATE_LIMITED` |
| Unexpected | 500 | `SERVER_ERROR` (no stack traces in body) |

The frontend `api.js` normalises every failure (including network errors and timeouts → `code: "NETWORK"`) into this shape, so views only ever handle one error format.

---

## 11. Security Architecture

| Threat | Control | Location |
|---|---|---|
| Overlapping bookings via direct API calls | DB constraint + services layer | `booking` |
| CSRF on state-changing requests | Django CSRF middleware; `ensure_csrf_cookie` on shell; `X-CSRFToken` header | `core`, `api.js` |
| XSS via names, notes, AI replies | `textContent` only; Django autoescape in studio templates; AI output plain-text-stripped | frontend, `assistant/validate.py` |
| Leaking LLM key | Key only in env; never in templates/JS; `.env` git-ignored | `settings` |
| Prompt injection | AI has no tools/writes; output validated; prices from DB | `assistant` |
| Booking enumeration | Lookup requires reference **and** phone; references non-sequential (random base32) | `booking` |
| Dashboard access | `login_required` + `is_staff`; Django session auth | `studio` |
| Abuse / cost of AI endpoint | Per-IP/session rate limit via Django cache; message length cap; history cap (10) | `assistant` |
| PII exposure | Minimal fields; no PII in logs (log reference, not phone) | everywhere |
| Clickjacking | `XFrameOptionsMiddleware` (DENY) | settings |

Production-only switches (documented, not needed for local demo): `DEBUG=False`, `SECURE_*` cookies, `ALLOWED_HOSTS`, HTTPS.

---

## 12. Configuration

All via environment variables (read once in `settings.py`, with safe defaults). Provide `.env.example`.

| Setting | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | (dev value) | Django secret |
| `DJANGO_DEBUG` | `True` | |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | |
| `SLOT_STEP_MIN` | `15` | Grid granularity & SlotBlock size |
| `BUFFER_MIN` | `15` | Cleanup gap after each appointment |
| `HOLD_TTL_SECONDS` | `300` | Hold duration (set `60` for live demo) |
| `BOOKING_MIN_NOTICE_MIN` | `60` | Earliest bookable time from now (real policy: 1440) |
| `BOOKING_HORIZON_DAYS` | `60` | Furthest bookable date |
| `AVAILABILITY_POLL_SECONDS` | `8` | Sent to frontend via shell template data attribute |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | OpenAI-compatible endpoint |
| `LLM_MODEL` | *(set to a current model on your provider)* | Don't hard-code; models get retired |
| `LLM_API_KEY` | *(empty → fallback mode)* | Empty key = always quick-match mode |
| `LLM_TIMEOUT_SECONDS` | `8` | |
| `ASSISTANT_RATE_LIMIT_PER_MIN` | `20` | |

Frontend receives non-secret config through `data-*` attributes on `<body>` in `index.html` (e.g. `data-poll-seconds`, `data-hold-ttl`). It never gets secrets.

---

## 13. Error Handling and Resilience

| Failure | Behaviour |
|---|---|
| LLM down / slow / bad JSON | Fallback rules; `mode: "quick-match"`; UI shows pill |
| No `LLM_API_KEY` | Same as above (useful for offline rehearsal) |
| Network drop in browser | `offline` event → banner; confirm buttons disabled; polling paused; resumes on `online` |
| Availability fetch fails | Retry button + WhatsApp fallback (DESIGN §15) |
| 409 on hold/confirm | Alternatives returned and rendered as chips |
| 410 hold expired | Back to timetable with message; slot re-fetched |
| Duplicate confirm click | Button disabled + idempotent endpoint |
| Unhandled server error | Generic message to user; full trace in server log only |
| BroadcastChannel unsupported | Feature-detect; polling alone still works |

---

## 14. Observability

Hackathon-sized but useful when something breaks mid-demo:

- Python `logging` with a `minaminks` logger; INFO for: hold created/expired, booking confirmed/cancelled, **conflict (409) with dates/blocks**, assistant mode used + latency. Log **booking reference, never phone/name**.
- Console-level frontend logging behind a `?debug=1` flag (prints sync events and API timings).
- Optional `/api/health` → `{db: "ok", llm: "configured"|"missing"}` for a pre-demo check.

---

## 15. Testing Architecture

```
          ▲  few   Manual demo run-through (DESIGN §20, IMPLEMENTATION §15.2)
         ▲▲▲       API tests (Django test client): endpoints, status codes, error envelope
       ▲▲▲▲▲▲▲     Service tests: transactions, constraints, idempotency, expiry
    ▲▲▲▲▲▲▲▲▲▲▲▲   Pure unit tests: availability.py, rules.py, validate.py, utils/time.js
```

- **Must-have tests** (they protect the judged feature): overlap edge cases; hold conflict → 409; confirm with expired hold → 410; rollback leaves no orphan Booking; cancel frees blocks; reschedule into a conflict fails atomically; double confirm is idempotent.
- Inject `now` everywhere, so there's no flaky time-based tests.
- Assistant tests mock `llm.call`: valid JSON, invalid JSON, unknown slug, timeout → fallback.
- Frontend pure helpers can be tested with a tiny in-browser test page (`/static/tests.html`) that runs assertions, so you don't need a Node toolchain.

---

## 16. Deployment

### 16.1 Local (primary demo mode)

```
python -m venv .venv && activate
pip install -r requirements.txt        # Django (+ requests/httpx, python-dotenv)
cp .env.example .env                   # add LLM_API_KEY if available
python manage.py migrate
python manage.py reset_demo            # fixtures + sample bookings
python manage.py createsuperuser       # Mina's login
python manage.py runserver
```

### 16.2 Hosted (optional, for judges' phones)

Any simple Python host (e.g. Render, Railway, PythonAnywhere): `DEBUG=False`, `collectstatic` (WhiteNoise for static files), env vars set in the host dashboard, SQLite acceptable for a demo or switch `DATABASES` to Postgres via `DATABASE_URL`.

### 16.3 Demo-day runbook

1. `reset_demo` → fresh data with a few pre-booked slots.
2. Check `/api/health`.
3. Open Tab A (`?as=A`), Tab B (`?as=B`), dashboard tab.
4. Set `HOLD_TTL_SECONDS=60` if showing expiry.
5. Backup: recorded video + LLM key removed = quick-match mode still works.

---

## 17. Architecture Decision Records

### ADR-001: Single Django origin serving SPA + API
**Context:** vanilla JS frontend; Django backend; short timeline.
**Decision:** Django serves `index.html`, static ES modules and `/api/*`.
**Consequences:** ✅ no CORS, CSRF works natively, one deploy. ❌ no hot-reload tooling (acceptable).

### ADR-002: Hash-based routing
**Decision:** `#/route` with `hashchange`.
**Why:** works without any Django URL catch-all configuration; refresh-safe; trivial to implement.
**Trade-off:** less pretty URLs. Can move to History API + Django catch-all later.

### ADR-003: SlotBlock table with unique constraint for overlap prevention
**Options:** (a) check-then-insert in Python (race-prone); (b) Postgres exclusion constraint on ranges (needs Postgres); (c) **discrete blocks + unique constraint** (works on SQLite).
**Decision:** (c).
**Consequences:** ✅ DB-guaranteed, simple to explain to judges. ❌ more rows (≈ 10 per booking, negligible); capacity fixed at 1 technician (see §18).

### ADR-004: Server-side holds with lazy expiry
**Decision:** holds occupy blocks; expire after TTL; purged at the start of relevant requests.
**Why:** good UX (no last-step disappointment) without background workers.

### ADR-005: Minutes-after-midnight integers for time
**Decision:** store/compute `start_min`/`end_min` as ints; format at the edges.
**Why:** identical maths in Python and JS; no timezone pitfalls (Accra is UTC+0, no DST).

### ADR-006: AI behind a server proxy with structured output + deterministic fallback
**Decision:** `/api/assistant` builds the prompt from DB data, calls an OpenAI-compatible API, validates JSON, falls back to rules.
**Why:** keeps the key secret, prevents hallucinated services/prices, survives network failure on demo day.

### ADR-007: Plain Django views over DRF
**Decision:** `JsonResponse` + small helpers.
**Why:** fewer dependencies and less boilerplate for ~10 endpoints. Revisit if the API grows.

### ADR-008: No frontend framework or bundler
**Decision:** native ES modules, BEM-style CSS with custom-property tokens.
**Why:** hackathon constraint; zero build step; judges can read the source.

---

## 18. Evolution Path

| Need | Change | Impact |
|---|---|---|
| Multiple technicians | Add `Technician` model; SlotBlock unique on `(technician, date, block_start_min)`; availability = union across technicians | Contained in `booking` |
| Real-time across devices | Server-Sent Events endpoint streaming slot changes; keep polling as fallback | `booking` + `sync.js` |
| Postgres | `DATABASE_URL`; optionally replace SlotBlocks with an exclusion constraint on `tstzrange` | `booking` models + migration |
| Real payments (e.g. MoMo) | `payments` app; booking status `pending` until deposit webhook confirms; hold TTL extended during payment | new app; services gain `mark_deposit_paid` |
| Notifications | `notifications` app + task queue (e.g. Celery/RQ) for SMS/WhatsApp reminders and refill nudges | new app + worker |
| Client accounts | Phone-OTP login; booking history; one-tap rebook | `accounts` app |
| Richer AI | Photo upload → vision model suggests closest set; tool-calling to *read* availability (still never write) | `assistant` |
