"""
Deterministic "quick-match" consultant (IMPLEMENTATION §10.5, DESIGN §12.2).

Used when no LLM is configured, the LLM fails or times out, or the model
output is invalid. It's also used for medical questions in every mode, as a
safety net. Pure: conversation + menu in, response dict out. Same shape as the AI
path, so the frontend never cares which brain answered.

The flow is re-derived from the whole conversation each turn (stateless):
  Q1 experience -> (refill: which set?) -> Q2 look -> Q3 occasion -> Q4 upkeep -> recommendation
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from catalog.content import POLICIES
from data.records import Service

TOTAL_STEPS = 4

# Quick-reply labels (kept in sync with static/js/copy.js chat.* chip keys).
CHIP_FIRST = "First set"
CHIP_BEFORE = "Had lashes before"
CHIP_REFILL = "Here for a refill"
CHIP_TIMETABLE = "Open the timetable"
CHIP_WHATSAPP = "WhatsApp Mina"
CHIP_LOOKS = "Show me the looks"
CHIP_DEPOSIT = "What's the deposit?"
CHIP_RESTART = "Start again"
LOOK_CHIPS = ["Natural", "Fuller but wearable", "Dramatic", "Textured", "Not sure, show me"]
OCCASION_CHIPS = ["Everyday", "An event", "A holiday"]
UPKEEP_CHIPS = ["Low upkeep", "Medium", "High is fine", "Skip"]
REFILL_SET_CHIPS = ["MM Classic", "Doll Classic", "Another set"]

MEDICAL = re.compile(
    r"\b(allerg\w*|irritat\w*|infect\w*|itch\w*|swell\w*|swollen|stye|conjunctivitis|eye condition|"
    r"burn\w*|sting\w*|red eyes?|watery eyes?|pregnan\w*|chemo\w*|glaucoma|blephar\w*|rash|reaction|patch test)\b",
    re.I,
)
AVAILABILITY = re.compile(
    r"\b(free|available|availability|opening|openings|slot|slots|today|tomorrow|this week|next week|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|what time|when can)\b",
    re.I,
)
PRICE = re.compile(r"\b(price|prices|cost|costs|how much|charge|fee for)\b", re.I)
DURATION = re.compile(r"\b(how long|duration|take long|hours?)\b", re.I)
DEPOSIT = re.compile(r"\b(deposit|pay|payment|refund)\b", re.I)
LATE = re.compile(r"\b(late|lateness)\b", re.I)
REFILL_RULES = re.compile(r"\b(refill rules?|how often.*refill|refill.*how often|other tech\w*)\b", re.I)
REMOVAL = re.compile(r"\b(remov\w*|take (them|it) off)\b", re.I)
GUESTS = re.compile(r"\b(child|children|kids?|friend|plus.?one|guest)\b", re.I)
RESTART = re.compile(r"\b(start again|restart|start over)\b", re.I)
LASH_WORDS = re.compile(r"\b(lash\w*|set|sets|classic|hybrid|volume|mega|wet|refill|book\w*|look|looks|eyes?|style)\b", re.I)


def _match(text: str, patterns: dict[str, Sequence[str]]) -> str | None:
    t = text.lower()
    for value, needles in patterns.items():
        if any(n in t for n in needles):
            return value
    return None


EXPERIENCE = {
    "refill": ("refill", "top up", "top-up", "infill"),
    "first": ("first", "never", "new to", "first time", "first-time"),
    "returning": ("before", "had lashes", "returning", "again", "used to"),
}
LOOK = {
    "unsure": ("not sure", "show me", "unsure", "don't know", "dont know", "just browsing", "browsing", "no idea"),
    "natural": ("natural", "subtle", "simple", "soft", "classic"),
    "fuller": ("fuller", "wearable", "glam", "hybrid", "a bit more", "fluffy"),
    "dramatic": ("dramatic", "bold", "mega", "full glam", "volume", "drama"),
    "textured": ("textured", "wet", "spiky", "texture"),
}
OCCASION = {
    "event": ("event", "wedding", "party", "birthday", "shoot", "photos", "graduation", "occasion"),
    "holiday": ("holiday", "vacation", "trip", "travel", "beach"),
    "everyday": ("everyday", "every day", "daily", "work", "always", "everyday wear"),
}
UPKEEP = {
    "skip": ("skip",),
    "low": ("low", "minimal", "little"),
    "high": ("high", "don't mind", "dont mind", "any"),
    "medium": ("medium", "some", "moderate"),
}
REFILL_SET = {
    "mm-classic": ("mm classic", "signature"),
    "doll-classic": ("doll",),
    "other": ("another", "other", "hybrid", "volume", "wet", "mega"),
}


def _user_texts(messages: Sequence[dict[str, str]]) -> list[str]:
    return [m["content"] for m in messages if m.get("role") == "user" and m.get("content")]


def _since_restart(texts: list[str]) -> list[str]:
    for i in range(len(texts) - 1, -1, -1):
        if RESTART.search(texts[i]):
            return texts[i + 1 :]
    return texts


def _derive(texts: list[str]) -> dict[str, str | None]:
    """Fill each answer from the first message that answers it, in conversation order."""
    state: dict[str, str | None] = {"experience": None, "refill_set": None, "look": None, "occasion": None, "upkeep": None}
    for text in texts:
        if state["experience"] is None:
            state["experience"] = _match(text, EXPERIENCE)
            if state["experience"]:
                # "first set, natural look" answers more than one question at once.
                state["look"] = state["look"] or _match(text.lower().replace("first", ""), LOOK)
                state["occasion"] = state["occasion"] or _match(text, OCCASION)
                continue
        if state["experience"] == "refill" and state["refill_set"] is None:
            state["refill_set"] = _match(text, REFILL_SET)
            if state["refill_set"]:
                continue
        if state["look"] is None:
            state["look"] = _match(text, LOOK)
            if state["look"]:
                state["occasion"] = state["occasion"] or _match(text, OCCASION)
                continue
        if state["occasion"] is None:
            state["occasion"] = _match(text, OCCASION)
            if state["occasion"]:
                continue
        if state["upkeep"] is None:
            state["upkeep"] = _match(text, UPKEEP)
    return state


def _response(reply: str, quick_replies: list[str], recommendation: dict | None = None, step: int | None = None) -> dict[str, Any]:
    return {
        "reply": reply,
        "recommendation": recommendation,
        "quick_replies": quick_replies,
        "progress": {"step": step, "total": TOTAL_STEPS} if step else None,
    }


def _price_text(s: Service) -> str:
    if s.price_ghs is None:
        return "the price is confirmed by Mina"
    if s.price_ghs == 0:
        return "it's free"
    return f"it's GH₵ {s.price_ghs:.0f}"


def _duration_text(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{h} h {m} min"
    return f"{h} h" if h else f"{m} min"


def _named_service(text: str, menu: Sequence[Service]) -> Service | None:
    t = text.lower()
    for s in sorted(menu, key=lambda s: -len(s.name)):  # "MM Classic Refill" before "MM Classic"
        if s.name.lower() in t or s.slug.replace("-", " ") in t:
            return s
    return None


def _policy(key: str) -> str:
    return next(p["text"] for p in POLICIES if p["key"] == key)


def _faq(text: str, menu: Sequence[Service]) -> dict[str, Any] | None:
    named = _named_service(text, menu)
    if named and (PRICE.search(text) or DURATION.search(text)):
        return _response(
            f"For {named.name}, {_price_text(named)} and it takes about {_duration_text(named.duration_min)}.",
            [f"Book {named.name}", "Compare sets", CHIP_RESTART],
        )
    if PRICE.search(text):
        full_sets = [s for s in menu if not s.is_refill and s.price_ghs]
        if full_sets:
            low = min(s.price_ghs for s in full_sets)
            high = max(s.price_ghs for s in full_sets)
            return _response(
                f"Full sets run from GH₵ {low:.0f} to GH₵ {high:.0f}, and refills start lower. "
                "Tell me the look you want and I'll point you to one.",
                LOOK_CHIPS[:4],
            )
    if DEPOSIT.search(text):
        return _response(_policy("deposit") + " In this prototype the deposit is simulated.", [CHIP_LOOKS, CHIP_RESTART])
    if LATE.search(text):
        return _response(_policy("late"), [CHIP_RESTART])
    if REFILL_RULES.search(text):
        return _response(_policy("refills"), [CHIP_REFILL, CHIP_RESTART])
    if REMOVAL.search(text):
        removal = next((s for s in menu if s.slug == "removal"), None)
        if removal:
            return _response(
                f"Mina offers gentle removal ({_duration_text(removal.duration_min)}). The price is confirmed by Mina.",
                ["Book Removal", CHIP_WHATSAPP],
            )
    if GUESTS.search(text):
        return _response(_policy("guests"), [CHIP_RESTART])
    return None


def _recommend(state: dict[str, str | None], by_slug: dict[str, Service]) -> tuple[str, str | None, str]:
    """(slug, alternative, reason) per IMPLEMENTATION §10.5, nudged by occasion and upkeep."""
    look, occasion, upkeep = state["look"], state["occasion"], state["upkeep"]
    if look == "natural":
        if upkeep == "low" or state["experience"] == "first":
            return "mm-classic", "doll-classic", "Natural, low upkeep, and Mina's signature set"
        return "mm-classic", "doll-classic", "Soft and natural, easy to wear every day"
    if look == "fuller":
        if upkeep == "high" and occasion == "event":
            return "volume", "hybrid", "Full and fluffy for your event, still soft enough to wear after"
        return "hybrid", "volume", "Fuller but wearable: classic and volume, blended"
    if look == "dramatic":
        if occasion == "event":
            return "mega-volume", "volume", "Our most dramatic set, made for big moments"
        if upkeep == "low":
            return "volume", "hybrid", "Glam and full, with a bit less upkeep than Mega"
        return "volume", "mega-volume", "Full, fluffy glam that still feels light"
    if look == "textured":
        return "wet-set", "hybrid", "Spiky, glossy texture that photographs beautifully"
    return "consultation", "mm-classic", "A quick chat with Mina is the best way to choose"


def recommend(messages: Sequence[dict[str, str]], menu: Sequence[Service]) -> dict[str, Any]:
    by_slug = {s.slug: s for s in menu}
    texts = _user_texts(messages)
    last = texts[-1] if texts else ""

    # Safety first, in every mode.
    if last and MEDICAL.search(last):
        return _response(
            "I can't give advice on eye health or allergies. Mina can talk it through with you before your "
            "appointment, and she may suggest a patch test.",
            [CHIP_WHATSAPP, "Book a free consultation", CHIP_RESTART],
        )
    if last and AVAILABILITY.search(last) and not _match(last, EXPERIENCE):
        return _response(
            "I can't see the diary, but the timetable shows live openings. Pick a set and you'll see every free time.",
            [CHIP_TIMETABLE, CHIP_LOOKS],
        )
    if last and not RESTART.search(last):
        faq = _faq(last, menu)
        if faq:
            return faq

    state = _derive(_since_restart(texts))

    if state["experience"] is None:
        if state["look"] is not None:
            state["experience"] = "returning"  # she skipped straight to a look: carry on from there
        elif last and not LASH_WORDS.search(last):
            return _response(
                "I'm best at lashes. Want help choosing a set? Is this your first time?",
                [CHIP_FIRST, CHIP_BEFORE, CHIP_REFILL],
                step=1,
            )
        else:
            return _response(
                "Hi! I'll help you find a set that suits you. Is this your first time? ✨",
                [CHIP_FIRST, CHIP_BEFORE, CHIP_REFILL],
                step=1,
            )

    if state["experience"] == "refill":
        if state["refill_set"] is None:
            return _response("Lovely. Which set do you have at the moment?", REFILL_SET_CHIPS, step=2)
        slug = {"mm-classic": "mm-classic-refill", "doll-classic": "classic-refill"}.get(state["refill_set"], "classic-refill")
        reason = "Keeps your set full between appointments"
        reply = (
            "A refill keeps your set looking fresh. Book it 2 to 3 weeks after your last appointment, with at "
            "least half your lashes still in place."
        )
        if state["refill_set"] == "other":
            reply += " For Hybrid, Volume or Wet sets, Mina will confirm the right refill with you."
        return _build(by_slug, slug, None, reason, reply)

    if state["look"] is None:
        opener = "Exciting, your first set! " if state["experience"] == "first" else "Good to have you back. "
        return _response(opener + "What kind of look do you have in mind?", LOOK_CHIPS, step=2)

    if state["look"] == "unsure":
        return _build(
            by_slug,
            "consultation",
            "mm-classic",
            "A quick chat with Mina is the best way to choose",
            "No problem. Have a look through real sets for ideas, or book a free consultation with Mina. "
            "If you'd like somewhere to start, the MM Classic is the gentlest first set.",
            extra_chips=[CHIP_LOOKS],
        )

    if state["occasion"] is None:
        return _response("Nice choice. What's it for?", OCCASION_CHIPS, step=3)

    if state["upkeep"] is None:
        return _response("Last one: how much upkeep is OK for you?", UPKEEP_CHIPS, step=4)

    slug, alternative, reason = _recommend(state, by_slug)
    name = by_slug[slug].name if slug in by_slug else slug
    reply = f"I'd suggest the {name}. {reason}."
    if alternative and alternative in by_slug:
        reply += f" If you'd like to compare, the {by_slug[alternative].name} is a close alternative."
    return _build(by_slug, slug, alternative, reason, reply)


def _build(
    by_slug: dict[str, Service],
    slug: str,
    alternative: str | None,
    reason: str,
    reply: str,
    extra_chips: list[str] | None = None,
) -> dict[str, Any]:
    if slug not in by_slug:
        return _response(reply, [CHIP_LOOKS, CHIP_WHATSAPP])
    service = by_slug[slug]
    chips = [f"Book {service.name}"] + (extra_chips or [CHIP_LOOKS]) + [CHIP_DEPOSIT]
    return _response(
        reply,
        chips[:4],
        recommendation={
            "slug": slug,
            "alternative": alternative if alternative in by_slug else None,
            "reason": reason,
        },
    )
