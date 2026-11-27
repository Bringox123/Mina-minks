"""Booking references and signed access keys."""
from __future__ import annotations

import secrets

from django.core import signing

# Base32-style alphabet without ambiguous characters (0/O, 1/I/L).
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_SALT = "minaminks.booking-access"


def new_reference() -> str:
    """Random, non-sequential reference like MM-7K3Q (≈ 923k combinations; uniqueness enforced by the store)."""
    return "MM-" + "".join(secrets.choice(ALPHABET) for _ in range(4))


def normalise_reference(raw: str) -> str:
    ref = (raw or "").strip().upper().replace(" ", "")
    if ref and not ref.startswith("MM-"):
        ref = "MM-" + ref.removeprefix("MM")
    return ref


def access_key(reference: str) -> str:
    """
    A signed key that lets a link (confirmation, aftercare) open a booking without
    the phone number. Stateless (Django signing), so no storage is needed.
    """
    return signing.Signer(salt=_SALT).sign(reference).split(":", 1)[1]


def check_access_key(reference: str, key: str) -> bool:
    if not key:
        return False
    try:
        return signing.Signer(salt=_SALT).unsign(f"{reference}:{key}") == reference
    except signing.BadSignature:
        return False
