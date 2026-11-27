# Mina Minks: lash booking prototype

Clients discover lash styles, get matched by an AI consultant, and book on a timetable that **cannot be double-booked**. Mina manages bookings from a dashboard. Django backend + vanilla HTML/CSS/JS (no build step). Data: **Firebase / Firestore** (being built, see `docs/handoff/`), with an in-memory store that runs everything today.

> Sample prototype: services, prices, policies, contact details and photos are placeholders, to be confirmed with Mina. The 50% deposit is **simulated**.

## Run it

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # macOS/Linux: .venv/bin/python
cp .env.example .env                                         # optional; add LLM_API_KEY + LLM_MODEL for AI mode
.venv/Scripts/python manage.py runserver
```

- Client site: http://127.0.0.1:8000/
- Mina's studio: http://127.0.0.1:8000/studio/ (password set via `STUDIO_PASSWORD` in your `.env`)
- Health check: http://127.0.0.1:8000/api/health
- JS helper tests: http://127.0.0.1:8000/static/tests.html
- Backend tests: `.venv/Scripts/python manage.py test`

There is no `migrate` step: there's no SQL database (ADR-009). With the default `DATA_BACKEND=memory`, the server seeds the sample menu and a few demo bookings on start, and **resets on restart**.

Demo bookings (phone `024 123 4567`):
- `MM-NEXT`: an upcoming MM Classic.
- `MM-DEMO`: a completed Hybrid. Open `#/my-booking`, then its aftercare page.

## Double-booking demo (judges)

1. Open `/?as=A#/book/hybrid` and `/?as=B#/book/hybrid` side by side, on the same day.
2. Tab A taps a time. It turns gold, the hold timer starts, and the ghost band shows the duration.
3. Tab B: that time **and every overlapping time** shake and turn *Booked* instantly (BroadcastChannel). Other devices catch up by polling.
4. Force it: a stale Tab B request for an overlapping time gets **409** with the three nearest alternatives.
5. Tab A → Continue → details → Confirm → reference + summary.
6. Studio → that day → booking → **Mark completed** → copy/WhatsApp the aftercare link → keep-dry deadline and refill window.

Set `HOLD_TTL_SECONDS=60` to show a hold expiring.

**Why it's safe:** the browser checks are UX layers. The guarantee is in the store: every booking/hold claims one *slot block* per 15 minutes, and a block can only have one owner. Two simultaneous requests can both pass a check, but only one can claim the block (in-memory: a lock; Firestore: a transaction over deterministic block documents). See `data/base.py` and `docs/handoff/FIREBASE_HANDOFF.md` §3.

## Layout

```
core/        SPA shell, /api/health, error envelope, phone normaliser
data/        Store interface (base.py), MemoryStore, FirestoreStore (skeleton), seed JSON, contract tests
catalog/     /api/services, /api/looks, policies & aftercare content
booking/     availability.py (pure), services.py (all writes), API views, reset_demo, tests
assistant/   /api/assistant: prompt, LLM client, validation, rules fallback (quick-match)
studio/      Mina's dashboard + auth (dev password or Firebase Auth)
static/      css/ (tokens → base → layout → components → utilities → dashboard), js/ (ES modules)
docs/        ARCHITECTURE, IMPLEMENTATION, DESIGN, handoff/ (Firebase handoff + ADR addendum)
```

## AI consultant

Set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` (any OpenAI-compatible provider). Without a key, or when the model fails, it runs in **quick-match mode**: a deterministic decision tree with the same response shape, labelled in the chat header. Prices and durations always come from the store, never from the model. Medical questions never reach the model.

## Firebase

Persistence uses Cloud Firestore (`data/firestore.py::FirestoreStore`) via the Firebase Admin SDK (`DATA_BACKEND=firestore`; ADR-009). Browsers never access Firestore directly—`firestore.rules` denies all direct client reads and writes—while `firestore.indexes.json` defines composite indexes and `firebase.json` configures Firestore rules/indexes, Email/Password Auth, and the local emulators. See **`docs/handoff/FIREBASE_HANDOFF.md`** and **`docs/handoff/FIRESTORE_SCHEMA.md`**.

### Local Firestore & Auth Emulators

Prerequisites: Node.js (`npx`) and Java 21+ (`JAVA_HOME` / `java` on `PATH`) for the Firestore Emulator.

1. Start the Firestore (`127.0.0.1:8080`) and Auth (`127.0.0.1:9099`) emulators from the repo root:

```powershell
npx -y firebase-tools@latest emulators:start --only firestore,auth --project demo-minaminks
```

2. Run the store contract test suite against the Firestore Emulator (0 skipped, 0 failures):

```powershell
$env:FIRESTORE_EMULATOR_HOST="127.0.0.1:8080"
$env:FIREBASE_PROJECT_ID="demo-minaminks"
.venv\Scripts\python.exe manage.py test data -v 2
```

3. Seed demo data and run the app against the emulators:

```powershell
$env:DATA_BACKEND="firestore"
$env:FIRESTORE_EMULATOR_HOST="127.0.0.1:8080"
$env:FIREBASE_PROJECT_ID="demo-minaminks"
.venv\Scripts\python.exe manage.py reset_demo --yes
.venv\Scripts\python.exe manage.py runserver
```

To test Studio Firebase Auth against the Auth Emulator, also set `$env:STUDIO_AUTH_BACKEND="firebase"`, `$env:FIREBASE_AUTH_EMULATOR_HOST="127.0.0.1:9099"`, `$env:FIREBASE_WEB_API_KEY="demo-key"`, and `$env:FIREBASE_AUTH_DOMAIN="demo-minaminks.firebaseapp.com"`, then sign in at `/studio/login/`.

### Live Firebase Project & Studio Auth

1. Create a Firebase project with **Cloud Firestore** and **Authentication (Email/Password)** enabled, then deploy security rules and composite indexes:

```bash
npx -y firebase-tools@latest deploy --only firestore:rules,firestore:indexes --project <your-project-id>
```

2. Configure `.env` (never commit `.env` or service-account JSON files):

```env
DATA_BACKEND=firestore
FIREBASE_PROJECT_ID=<your-project-id>
FIREBASE_CREDENTIALS=/path/to/serviceAccountKey.json   # leave empty for Google Cloud ADC
FIRESTORE_COLLECTION_PREFIX=                           # optional prefix, e.g. dev_
```

3. Seed the catalog and opening hours into Firestore (add `--empty` to skip sample demo bookings):

```bash
.venv/Scripts/python manage.py reset_demo --yes
```

4. Configure Studio Firebase Auth (`STUDIO_AUTH_BACKEND=firebase`):
   - Set `FIREBASE_WEB_API_KEY` and `FIREBASE_AUTH_DOMAIN` from your Firebase Web App settings (these are public client config values; restrict the API key to your site's domains in Google Cloud).
   - Create Mina's account in Firebase Console → **Authentication → Users** (never commit passwords to the repo), and authorize staff access either by setting the custom claim `staff: true` via the Admin SDK or by adding her verified email to `STUDIO_STAFF_EMAILS` (comma-separated).
