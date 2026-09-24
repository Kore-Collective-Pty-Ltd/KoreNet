"""Audience resolution for Doc Vault requests.

Maps an incoming request to exactly one ``(audience, bank_id)`` pair:

* **staff**     — an authenticated portal operator session
* **regulator** — a redeemed regulator grant stored in the session
* **bank**      — a redeemed bank grant (carries the bound ``bank_id``)
* **public**    — everything else (anonymous)

The Doc Vault session payload lives under its own key (``docvault``) and never
mixes with operator or tenant session state. A bank grant's ``bank_id`` is bound
at redemption time and cannot be changed by the client.
"""
from __future__ import annotations

from typing import Optional

from starlette.requests import Request

from app.docvault import store

SESSION_KEY = "docvault"


def _is_operator(request: Request) -> bool:
    try:
        from app import portal_operators

        return bool(portal_operators.is_operator_session(request.session))
    except Exception:
        return False


def resolve(request: Request) -> tuple[str, Optional[str]]:
    """Return the caller's authoritative ``(audience, bank_id)``."""
    # Staff always wins (operator session) — full tree.
    if _is_operator(request):
        return "staff", None
    sess = request.session.get(SESSION_KEY) or {}
    audience = sess.get("audience")
    if audience == "regulator":
        return "regulator", None
    if audience == "bank":
        bank_id = sess.get("bank_id")
        if bank_id:
            return "bank", str(bank_id)
    # Default: anonymous public.
    return "public", None


def set_from_grant(request: Request, grant: "store.Grant") -> None:
    request.session[SESSION_KEY] = {
        "audience": grant.audience,
        "bank_id": grant.bank_id,
        "label": grant.label,
    }


def clear(request: Request) -> None:
    request.session.pop(SESSION_KEY, None)


def operator_email(request: Request) -> str:
    return str(request.session.get("operator_email") or "")
