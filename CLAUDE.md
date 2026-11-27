# Mina Minks: Lash Booking Prototype

Hackathon prototype: Django backend + vanilla HTML/CSS/JS frontend. Clients discover lash styles, get matched by an AI consultant, and book on a timetable that cannot be double-booked; Mina manages bookings from a dashboard.

**For any coding task in this repo, use the `minaminks-build` skill** (`.claude/skills/minaminks-build/SKILL.md`). It defines the build order, non-negotiables, conventions and verification steps.

Docs (read before coding):
- `docs/ARCHITECTURE.md`: structure, boundaries, flows, invariants (wins on structure)
- `docs/IMPLEMENTATION.md`: features, data, API, phases (wins on scope/API)
- `docs/DESIGN.md`: visual system, components, screens, copy (wins on visuals/copy)
- `docs/handoff/ADR-ADDENDUM.md`: decisions taken during the build (**wins over the three above where they conflict**)

**Database = Firebase / Firestore only (ADR-009). No SQLite, no Postgres, no Django ORM models, no `migrate`.**
All persistence goes through `data/base.py::Store`. `DATA_BACKEND=memory` (default) or `firestore`.
The Firestore layer is owned by a separate database agent: see `docs/handoff/FIREBASE_HANDOFF.md`. Don't edit `data/firestore.py` or the `Store` contract unless you are that agent.

Quick commands:
```
.venv/Scripts/python manage.py runserver
.venv/Scripts/python manage.py test
.venv/Scripts/python manage.py reset_demo        # mainly for Firestore (add --yes)
```
Studio password: set `STUDIO_PASSWORD` in `.env` (no default; never commit it). JS helper tests: `/static/tests.html`.
