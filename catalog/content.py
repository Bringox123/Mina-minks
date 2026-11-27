"""
Studio policies and aftercare (IMPLEMENTATION §3.2, §3.3). SAMPLE content from
the public site, to be confirmed with Mina.

Kept as code rather than in the store: it changes rarely and is reviewed as
copy. Both the AI prompt and the frontend (via /api/services) read it from
here, so there is one source of truth.
"""
from __future__ import annotations

from decimal import Decimal

DEPOSIT_RATE = Decimal("0.5")
CHANGE_NOTICE_HOURS = 24
KEEP_DRY_HOURS = 48
REFILL_WINDOW_DAYS = (14, 21)

POLICIES = [
    {"key": "deposit", "title": "Deposit", "text": "A 50% deposit secures your booking. It is non-refundable."},
    {"key": "changes", "title": "Changes", "text": "You can change your appointment up to 24 hours before it starts."},
    {"key": "notice", "title": "Booking ahead", "text": "Please book at least 24 hours ahead."},
    {
        "key": "late",
        "title": "Running late",
        "text": "Up to 10 minutes late: GH₵ 30. 10 to 20 minutes: GH₵ 50. Over 20 minutes the appointment is cancelled and the deposit is kept.",
    },
    {
        "key": "refills",
        "title": "Refills",
        "text": "Refills are every 2 to 3 weeks and need at least 50% of your lashes still in place. No refills on another technician's work.",
    },
    {"key": "guests", "title": "Guests", "text": "No plus-ones or children unless you've told Mina in advance."},
]

AFTERCARE = [
    {"key": "dry", "icon": "droplet-off", "text": "Keep your lashes dry for the first 48 hours."},
    {"key": "touch", "icon": "hand", "text": "Don't touch or pull your lashes with unclean hands."},
    {"key": "sleep", "icon": "moon", "text": "Avoid sleeping face-down."},
    {"key": "cleanse", "icon": "brush", "text": "Cleanse every 24 to 48 hours with a lash cleanser, then fan-dry on cool."},
    {"key": "oil", "icon": "wind", "text": "Avoid oil-based products around your eyes."},
]

AFTERCARE_KIT = {
    "name": "Aftercare kit",
    "price_ghs": "130.00",
    "image": "/static/img/products/aftercare-kit.jpg",
}

# Refill service per full set (IMPLEMENTATION §12.3). Sets not listed get both
# refill options plus a note to check with Mina.
REFILL_FOR = {
    "mm-classic": ["mm-classic-refill"],
    "doll-classic": ["classic-refill"],
    "classic-refill": ["classic-refill"],
    "mm-classic-refill": ["mm-classic-refill"],
}
DEFAULT_REFILLS = ["classic-refill", "mm-classic-refill"]

SERVICE_GROUPS = {
    "Classic": "full_set",
    "Hybrid": "full_set",
    "Textured": "full_set",
    "Volume": "full_set",
    "Refill": "refill",
    "Removal": "other",
    "Consult": "other",
}
