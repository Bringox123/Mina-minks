"""Ghana phone number normalisation to E.164 (+233XXXXXXXXX)."""
from __future__ import annotations

import re

_NON_DIGITS = re.compile(r"\D+")
# Ghana national significant numbers are 9 digits; mobile/fixed ranges start with 2, 3 or 5.
_NSN = re.compile(r"^[235]\d{8}$")


def normalise_ghana_phone(raw: str) -> str | None:
    """
    Return `+233XXXXXXXXX` or None if the number isn't a plausible Ghana number.

    Accepts: "024 123 4567", "0241234567", "+233 24 123 4567", "233241234567",
    "00233241234567", "241234567".
    """
    if not raw:
        return None
    digits = _NON_DIGITS.sub("", str(raw))
    if digits.startswith("00233"):
        digits = digits[5:]
    elif digits.startswith("233") and len(digits) == 12:
        digits = digits[3:]
    elif digits.startswith("0") and len(digits) == 10:
        digits = digits[1:]
    if not _NSN.match(digits):
        return None
    return "+233" + digits


def mask_phone(e164: str) -> str:
    """`+233241234567` -> `+233 24 *** 4567` (safe to show back to a client)."""
    if not e164 or len(e164) < 8:
        return ""
    nsn = e164[4:]
    return f"+233 {nsn[:2]} *** {nsn[-4:]}"
