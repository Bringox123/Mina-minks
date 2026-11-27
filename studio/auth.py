"""
Studio authentication without Django's ORM-backed auth (ADR-010).

Sessions are signed cookies (settings.SESSION_ENGINE). Two backends:

- "dev"      : one shared password from STUDIO_PASSWORD. Local demo only.
- "firebase" : the login page signs in with Firebase Auth (JS SDK) and POSTs the
               ID token to /studio/session. verify_firebase_token() checks it with
               firebase-admin. >>> Implemented by the DB agent (FIREBASE_HANDOFF.md §6). <<<

Either way the session stores {"uid", "email", "name"} under SESSION_KEY, and
every studio view requires it (the `login_required + staff` rule, ARCH §11).
"""
from __future__ import annotations

import base64
import json
import os
import threading
from functools import wraps
from typing import Any, Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.utils.crypto import constant_time_compare

from core.http import json_error

SESSION_KEY = "studio_user"
_FIREBASE_APP_NAME = "minaminks-studio-auth"
_APP_LOCK = threading.Lock()


def current_user(request: HttpRequest) -> dict[str, Any] | None:
    user = request.session.get(SESSION_KEY)
    return user if isinstance(user, dict) and user.get("uid") else None


def _start_session(request: HttpRequest, user: dict[str, Any]) -> None:
    request.session.cycle_key()  # new session on privilege change
    request.session[SESSION_KEY] = user


def login_dev(request: HttpRequest, password: str) -> bool:
    expected = settings.STUDIO_PASSWORD
    if settings.STUDIO_AUTH_BACKEND != "dev" or not expected:
        return False
    if not constant_time_compare(password or "", expected):
        return False
    _start_session(request, {"uid": "dev-mina", "email": "", "name": "Mina"})
    return True


def _load_certificate(raw: str):
    """
    Build service-account credentials from FIREBASE_CREDENTIALS, which may be inline
    JSON, base64-encoded JSON (handy for hosted env vars such as Vercel's), or a file path.
    """
    from firebase_admin import credentials

    text = raw.strip()
    if text.startswith("{"):
        return credentials.Certificate(json.loads(text))
    try:
        decoded = base64.b64decode(text, validate=True).decode("utf-8").strip()
    except (ValueError, UnicodeDecodeError):
        decoded = ""
    if decoded.startswith("{"):
        return credentials.Certificate(json.loads(decoded))
    return credentials.Certificate(raw)


def _get_firebase_app():
    import firebase_admin
    import firebase_admin.auth  # noqa: F401 - register auth submodule on firebase_admin
    from firebase_admin import credentials

    if _FIREBASE_APP_NAME in firebase_admin._apps:
        return firebase_admin.get_app(_FIREBASE_APP_NAME)
    with _APP_LOCK:
        if _FIREBASE_APP_NAME in firebase_admin._apps:
            return firebase_admin.get_app(_FIREBASE_APP_NAME)
        if settings.FIREBASE_CREDENTIALS:
            cred = _load_certificate(settings.FIREBASE_CREDENTIALS)
        elif os.environ.get("FIREBASE_AUTH_EMULATOR_HOST"):
            from google.auth.credentials import AnonymousCredentials

            class _EmulatorCredentials(credentials.Base):
                def get_credential(self):
                    return AnonymousCredentials()

            cred = _EmulatorCredentials()
        else:
            cred = None
        options = {"projectId": settings.FIREBASE_PROJECT_ID} if settings.FIREBASE_PROJECT_ID else None
        return firebase_admin.initialize_app(cred, options=options, name=_FIREBASE_APP_NAME)


def verify_firebase_token(id_token: str) -> dict[str, Any] | None:
    """
    Verify a Firebase ID token and authorize studio staff access.

    Accepts tokens with custom claim `staff is True`, or a verified email in
    `settings.STUDIO_STAFF_EMAILS` (case-insensitive). Returns `{"uid", "email", "name"}`
    only for authorized staff, or `None` for invalid/expired/revoked tokens,
    missing UID, or non-staff users. Never raises and never logs PII.
    """
    if not isinstance(id_token, str) or not id_token.strip():
        return None
    try:
        import firebase_admin

        app = _get_firebase_app()
        decoded = firebase_admin.auth.verify_id_token(id_token, app=app, check_revoked=True)
    except Exception:
        return None
    if not isinstance(decoded, dict):
        return None
    uid = str(decoded.get("uid") or "").strip()
    if not uid:
        return None
    email = str(decoded.get("email") or "").strip().lower()
    allowed_emails = {str(e).strip().lower() for e in settings.STUDIO_STAFF_EMAILS if str(e).strip()}
    is_staff = decoded.get("staff") is True or (
        bool(decoded.get("email_verified")) and bool(email) and email in allowed_emails
    )
    if not is_staff:
        return None
    raw_name = decoded.get("name")
    fallback_name = email.split("@")[0] if email and "@" in email else email
    name = str(raw_name).strip() if raw_name and str(raw_name).strip() else (fallback_name or "Staff")
    return {"uid": uid, "email": email, "name": name}


def login_firebase(request: HttpRequest, id_token: str) -> bool:
    if settings.STUDIO_AUTH_BACKEND != "firebase" or not id_token:
        return False
    user = verify_firebase_token(id_token)
    if not user:
        return False
    _start_session(request, user)
    return True


def logout(request: HttpRequest) -> None:
    request.session.flush()


def staff_required(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """HTML views: redirect to the studio login."""

    @wraps(view)
    def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if current_user(request) is None:
            return redirect(f"/studio/login/?next={request.get_full_path()}")
        return view(request, *args, **kwargs)

    return wrapper


def staff_required_api(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """JSON views: 401 AUTH_REQUIRED in the standard envelope."""

    @wraps(view)
    def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if current_user(request) is None:
            return json_error("AUTH_REQUIRED", "Please sign in to the studio first.", 401)
        return view(request, *args, **kwargs)

    return wrapper
