---
name: minaminks-build
description: Build, extend, debug or review the Mina Minks lash-booking prototype (Django backend + vanilla HTML/CSS/JS frontend, AI consultant, no-double-booking timetable). Use for any coding task in this repo.
---

# Mina Minks Prototype: Build Skill

You are building a hackathon prototype for **Mina Minks**, a lash studio in Accra. A client discovers lash styles, chooses a service with help from an AI consultant, books a time on an interactive timetable that **cannot be double-booked**, and later receives aftercare and rebooking guidance. Mina (the provider) can view and update bookings.

## 1. Sources of truth (read before coding)

| Doc | Read it for | Wins conflicts on |
|---|---|---|
| `docs/ARCHITECTURE.md` | App boundaries, layering, flows, invariants, config, ADRs | **Structure** |
| `docs/IMPLEMENTATION.md` | Features, sample data, models, API table, build phases, tests | **Feature scope & API paths** |
| `docs/DESIGN.md` | Tokens, typography, components, screens, states, copy, a11y | **Visuals & copy** |

Read all three at the start of a session. Re-read the relevant section before starting each phase. If the docs are ambiguous or contradict each other in a way the precedence above doesn't settle, **stop and ask** rather than guessing.

## 2. Stack and hard constraints

- **Backend:** Django (latest stable 5.x), SQLite, plain function/class views returning `JsonResponse`. DRF is **not** used (ADR-007).
- **Frontend:** HTML + CSS + **vanilla JavaScript ES modules**. **No** React/Vue/jQuery/Tailwind/bundler/npm build step (ADR-008). Served as Django static files from one origin (ADR-001).
- **Routing:** hash-based (`#/route`) (ADR-002).
- **AI:** server-side proxy to an OpenAI-compatible chat API; base URL, model and key from env vars. Never hard-code a model name; read `LLM_MODEL`.
- **Python deps:** keep minimal: `Django`, `python-dotenv`, one HTTP client (`httpx` or `requests`), `whitenoise` (only for hosted deploy). Ask before adding anything else.

## 3. Non-negotiables

These protect the judged features. Never trade them away for speed.

1. **No overlapping bookings, enforced by the database.** `SlotBlock` has `UniqueConstraint(date, block_start_min)` and a check constraint that exactly one of `booking`/`hold` is set. All writes to bookings, holds and blocks go through `booking/services.py` inside `transaction.atomic()`. Views and the studio dashboard **never** write these models directly.
2. **Half-open intervals** `[start, end)` in **minutes after midnight**; `end_min = start_min + duration_min + BUFFER_MIN`, computed server-side only. Touching intervals do not overlap.
3. **Client-side prevention is visible:** availability returns taken slots too; booked slots render disabled, struck through and labelled; selection re-checks overlap locally; `BroadcastChannel("minaminks-slots")` syncs tabs; polling covers other devices.
4. **Holds** occupy blocks with a TTL (`HOLD_TTL_SECONDS`), purged lazily at the start of availability/hold/booking requests. No background workers or cron.
5. **Confirm is idempotent** per hold token.
6. **`now` is injected** into services and pure functions (never call `timezone.now()` deep inside logic), so tests are deterministic.
7. **AI is read-only and untrusted:** `assistant` never imports `booking`; model output is parsed, validated (slug must be an active service), plain-text-stripped, and price/duration are filled **from the DB**. Any failure falls back to `assistant/rules.py` with the same response shape and `mode: "quick-match"`.
8. **Secrets stay server-side.** `LLM_API_KEY` only in env/`.env` (git-ignored). Frontend gets non-secret config via `data-*` attributes on `<body>`.
9. **Security basics:** CSRF on (send `X-CSRFToken` from `api.js`; `ensure_csrf_cookie` on the shell view; never `csrf_exempt` booking endpoints). Insert user and AI text with `textContent`, never `innerHTML`. Studio views require `login_required` + staff.
10. **Design tokens only:** no raw hex values outside `static/css/tokens.css`. Gold `#b8925a` is never text on cream; use `--color-gold-deep`. All UI strings come from `static/js/copy.js` using DESIGN §16 wording.
11. **Sample data is labelled** as "to be confirmed with Mina" (footer). The deposit is clearly **simulated**. Never build a real-looking payment form.
12. **Images:** only placeholder/illustrative images or ones provided in the repo. Never download photos from Instagram or the live site.

## 4. Repository layout

Follow `docs/IMPLEMENTATION.md` §5 exactly. Key additions from ARCHITECTURE:
- `core/` shared helpers: `json_error()`, phone normaliser (`+233` E.164).
- `booking/exceptions.py`: `SlotTaken`, `HoldExpired`, `InvalidTransition`, `NotFound`.
- `booking/management/commands/reset_demo.py`.
- `assistant/validate.py`.
- `static/js/copy.js`, `static/js/utils/dom.js`, `static/tests.html` (browser test runner for pure JS helpers).
- `.env.example`, `requirements.txt`, `README.md`.

## 5. Build order

Work in **vertical slices**. Finish and verify each phase before starting the next. After each phase: run tests, run the server, click through, then summarise (§8).

| Phase | Build | Done when |
|---|---|---|
| **0 Setup** | Project, apps, settings from env (ARCH §12), `TIME_ZONE="Africa/Accra"`, static config, shell template with token CSS + `main.js` + router + `notFound` view | `runserver` shows branded shell; unknown hash shows 404 view |
| **1 Catalog** | `Service`, `Look`, fixture from IMPLEMENTATION §3.1, `/api/services`, `/api/looks`, Home + Lookbook + Services views, service card, chips | Menu & looks render from API; filters work |
| **2 Availability** | `StudioHours`, `BlockedTime`, `Booking`, `SlotBlock`, `availability.py` (pure) + tests, `/api/availability` + `/summary`, timetable view, date strip, slot grid | Grid shows available/taken/too-soon correctly for seeded bookings |
| **3 Hold & confirm** | `Hold`, `services.py` (all functions in ARCH §4.4), exceptions → error envelope (ARCH §10.3), `/api/holds`, `/api/bookings`, details form, confirmation, hold timer | First booking end-to-end; 409/410 handled with alternatives |
| **4 Live sync** | `sync.js` BroadcastChannel + polling with `visibilitychange` pause; remote-taken shake animation; duration ghost band | Two tabs: holding in A instantly blocks overlapping slots in B |
| **5 AI consultant** | Chat panel + launcher, `/api/assistant`, prompt builder (menu from DB), `llm.py` with timeout, `validate.py`, `rules.py` fallback, rate limit, "Book this" → timetable | Recommends real menu items; works with key removed (quick-match) |
| **6 Studio** | Admin registrations; `/studio/` day timeline, drawer, status/cancel/reschedule via services, block time, toasts | Mina can complete/cancel/reschedule; overlaps still impossible |
| **7 Return** | Aftercare view (keep-dry deadline, refill window, rebook CTA), my-booking lookup (ref + phone) | Completed booking's aftercare link shows correct computed dates |
| **8 Polish** | All states (DESIGN §15), motion + reduced-motion, responsive pass (360/768/1280), a11y pass (DESIGN §17), `reset_demo`, `/api/health`, README | DESIGN §20 checklist passes |

Phases 0–4 are the stated demo requirement. If time is short, protect them first, then 5.

## 6. Coding conventions

**Python**
- Views thin; logic in `services.py` or pure modules (ARCH §4.3). Type hints on service and pure functions. Docstrings state invariants and raised exceptions.
- Use `select_related` for booking lists; `bulk_create` for SlotBlocks.
- Booking references: random, non-sequential (e.g. `MM-` + 4 chars base32 without ambiguous letters), unique with retry.
- Settings read from env with defaults; never commit `.env`.

**JavaScript**
- ES modules, `const`/`let`, no globals except a single `window.__MM_DEBUG` when `?debug=1`.
- Views export `{ render(root, params), destroy() }`; `destroy` clears timers, polling and subscriptions.
- Components are pure DOM builders: data + callbacks in, element out. They never import `api` or `store`.
- One delegated listener per grid/list; JS hooks via `data-*`; state styling via ARIA attributes (`aria-pressed`, `disabled`).
- `api.js` handles JSON, CSRF, `AbortController` timeout, and normalises all errors to `{code, message, ...}` (network → `NETWORK`).
- On route change: focus the view's `<h1>` (`tabindex="-1"`) and update `document.title`.

**CSS**
- Files layered per DESIGN §19.1; BEM-style names; tokens only; mobile-first media queries at 640/1024 px; `:focus-visible` rings; `prefers-reduced-motion` respected.

## 7. Verification (run before saying a phase is done)

1. `python manage.py test`: all green. Must-have tests listed in ARCH §15 exist once their phase is built.
2. `python manage.py check` passes with no warnings you introduced.
3. Open `/static/tests.html`: all JS helper assertions pass.
4. Manual: the phase's "Done when" behaviour in two browser tabs at 360 px and 1280 px widths.
5. From Phase 4 on, re-run the **double-booking demo**: Tab A holds 10:00 Hybrid → Tab B shows 10:00 to 11:45 blocked instantly; Tab B forced request for 10:30 → 409 with alternatives; Tab A confirms → one booking only.
6. No raw hex outside `tokens.css`; no `innerHTML` with dynamic text; no secrets in templates/JS (grep for these).

Report any check you could not run, and why. Never claim it passed.

## 8. Working with Moses

Moses (team lead, LucidLabs) wants to **understand** the code, not just receive it.

- Before each phase, state in 3–5 bullets what you'll build and which doc sections you're following.
- After each phase, summarise: files created/changed, the **key concepts** in plain language (e.g. *why* the unique constraint stops races, *how* BroadcastChannel works), how to verify it yourself, and anything deferred.
- Keep code readable over clever. Comment the **why** (invariants, trade-offs), not the obvious what.
- Point out one or two places per phase that are good to study or extend himself.
- Ask before: adding a dependency, changing a data model or API shape from the docs, renaming routes, or deviating from a non-negotiable.

## 9. Don'ts

- Don't add a frontend framework, CSS framework, bundler, or Node tooling.
- Don't check overlaps only in Python with check-then-insert; the DB constraint is the guarantee.
- Don't let the AI state availability, invent services/prices, or give medical advice (allergies/eye conditions → suggest consulting Mina).
- Don't hide booked slots; they must be visible and disabled.
- Don't build real payment, SMS or email integrations; simulate them and label them.
- Don't write PII (phone, name) to logs.
- Don't delete or rewrite the docs in `docs/`. If a decision changes, propose an edit to the relevant doc and the ADR list.
