"""Microsoft 365 (Entra ID) sign-in for the KoreNet Tenant Portal.

Adds a "Sign in with Microsoft 365" option to /signin for both login
audiences on that page:

  * operator — Kore Collective staff. The M365 UPN is mapped through the
    same OPERATORS registry + fleet-domain rule the password flow uses,
    so per-operator deals scoping is preserved.
  * tenant   — users whose UPN has been explicitly linked to a tenant via
    ``KORENET_PORTAL_M365_TENANT_MAP`` (JSON ``{"upn": "tenant_id"}`` or
    ``upn=tenant_id`` pairs separated by commas/semicolons). Fleet-staff
    UPNs (operator domains) may also sign in as the tenant resolved from
    the request Host header — staff can work any tenant subdomain.

Mirrors the hardened flow in ``services/shared/korenet_auth.py``:

  * The MSAL auth-code flow is persisted server-side keyed by ``state``.
    The portal session cookie is SameSite=Strict in production, so it is
    NOT sent back on the cross-site return from login.microsoftonline.com —
    the ``state`` query parameter is the only reliable carrier.
  * The established identity crosses the cross-site hop inside a single-use,
    short-lived login ticket and is committed to the session by a first-party
    /signin/m365/finalize navigation, so browsers with bounce-tracking /
    third-party-cookie protection cannot strand the session cookie set on
    the OAuth callback response.

Configuration (environment variables):
  AZURE_TENANT_ID / AzureAd__TenantId / MicrosoftGraph__TenantId /
      GRAPH_TENANT_ID / M365_TENANT_ID      AAD tenant for M365 OAuth
  AZURE_CLIENT_ID                           App registration client ID.
      Ignored for sign-in when AZURE_FEDERATED_TOKEN_FILE is also set,
      because the AKS Workload Identity webhook injects a managed identity
      into that name. Use M365_CLIENT_ID on Workload Identity pods.
  AzureAd__ClientId / MicrosoftGraph__ClientId / GRAPH_CLIENT_ID /
      M365_CLIENT_ID                        Explicit sign-in client overrides
  AZURE_CLIENT_SECRET / AzureAd__ClientSecret / MicrosoftGraph__ClientSecret /
      GRAPH_CLIENT_SECRET / M365_CLIENT_SECRET   App registration client secret
  KORENET_PORTAL_M365_TENANT_MAP            Optional UPN -> tenant_id map for
      the tenant-audience M365 sign-in.
"""

from __future__ import annotations

import glob
import html
import json
import logging
import os
import re
import secrets
import tempfile
import time
from typing import Any, Optional
from urllib.parse import quote, urlparse

import msal
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse

log = logging.getLogger("korenet.portal.m365")

# ── Server-side OAuth flow store ─────────────────────────────────────────────
# See services/shared/korenet_auth.py for the full rationale: browsers drop
# cross-site cookies, and this portal's session cookie is SameSite=Strict in
# production, so the MSAL flow cannot ride the session back from Microsoft.
_FLOW_DIR = os.path.join(tempfile.gettempdir(), "korenet_portal_oauth_flows")
_FLOW_TTL = 900  # seconds (15 min) — MSAL auth codes expire well before

_TICKET_DIR = os.path.join(tempfile.gettempdir(), "korenet_portal_login_tickets")
_TICKET_TTL = 120  # seconds — the first-party finalize hop is immediate


def _safe_key(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", value or "")[:128]


def _store_record(directory: str, ttl: int, key_value: str, record: dict) -> None:
    key = _safe_key(key_value)
    if not key:
        return
    try:
        os.makedirs(directory, exist_ok=True)
        cutoff = time.time() - ttl
        for stale in glob.glob(os.path.join(directory, "*.json")):
            try:
                if os.path.getmtime(stale) < cutoff:
                    os.remove(stale)
            except OSError:
                pass
        path = os.path.join(directory, key + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(record, fh)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:  # noqa: BLE001 — session cookie remains the fallback path
        log.warning("could not persist M365 auth record server-side")


def _load_record(directory: str, ttl: int, key_value: str) -> Optional[dict]:
    key = _safe_key(key_value)
    if not key:
        return None
    path = os.path.join(directory, key + ".json")
    try:
        if not os.path.exists(path):
            return None
        if os.path.getmtime(path) < time.time() - ttl:
            os.remove(path)
            return None
        with open(path, "r", encoding="utf-8") as fh:
            record = json.load(fh)
        try:
            os.remove(path)  # single use
        except OSError:
            pass
        return record
    except Exception:  # noqa: BLE001
        return None


# ── Configuration ────────────────────────────────────────────────────────────


def _env_first(*names: str) -> str:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def _workload_identity_active() -> bool:
    """True when the AKS Workload Identity webhook has mutated this pod.

    The webhook sets AZURE_CLIENT_ID (alongside AZURE_FEDERATED_TOKEN_FILE) on
    every pod whose ServiceAccount carries the
    ``azure.workload.identity/client-id`` annotation. That value is a managed
    identity: it has a service principal but no app registration, so it has no
    redirect URIs and cannot complete an interactive authorization-code flow.
    Using it as the sign-in client yields AADSTS650051.
    """
    return bool(os.environ.get("AZURE_FEDERATED_TOKEN_FILE", "").strip())


def _signin_client_id() -> str:
    """Resolve the client ID for the interactive M365 authorization-code flow.

    AZURE_CLIENT_ID normally wins. Under Workload Identity it is demoted to
    last place because the webhook may have overwritten it with a managed
    identity; an explicitly configured sign-in client is preferred.
    """
    explicit = (
        "AzureAd__ClientId",
        "MicrosoftGraph__ClientId",
        "GRAPH_CLIENT_ID",
        "M365_CLIENT_ID",
    )
    if _workload_identity_active():
        return _env_first(*explicit, "AZURE_CLIENT_ID")
    return _env_first("AZURE_CLIENT_ID", *explicit)


def _tenant_id() -> str:
    return _env_first(
        "AZURE_TENANT_ID",
        "AzureAd__TenantId",
        "MicrosoftGraph__TenantId",
        "GRAPH_TENANT_ID",
        "M365_TENANT_ID",
    )


def _client_secret() -> str:
    return _env_first(
        "AZURE_CLIENT_SECRET",
        "AzureAd__ClientSecret",
        "MicrosoftGraph__ClientSecret",
        "GRAPH_CLIENT_SECRET",
        "M365_CLIENT_SECRET",
    )


def is_configured() -> bool:
    """True when all three M365 inputs are present (button visible)."""
    return bool(_tenant_id() and _signin_client_id() and _client_secret())


def _msal_app() -> msal.ConfidentialClientApplication:
    return msal.ConfidentialClientApplication(
        _signin_client_id(),
        authority=f"https://login.microsoftonline.com/{_tenant_id()}",
        client_credential=_client_secret(),
    )


def _m365_scopes() -> list[str]:
    # MSAL adds openid/profile/offline_access automatically. Do not pass them
    # explicitly — Microsoft rejects reserved scopes in the user-provided list.
    return ["https://graph.microsoft.com/User.Read"]


def _m365_tenant_map() -> dict[str, str]:
    """UPN -> tenant_id for the tenant-audience M365 sign-in.

    Accepts a JSON object (``{"ops@bank.example": "absa"}``) or flat
    ``upn=tenant`` pairs separated by commas/semicolons.
    """
    raw = os.environ.get("KORENET_PORTAL_M365_TENANT_MAP", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return {str(k).strip().lower(): str(v).strip() for k, v in data.items()}
    except (TypeError, ValueError):
        pass
    mapping: dict[str, str] = {}
    for pair in re.split(r"[;,]", raw):
        upn, sep, tenant = pair.partition("=")
        if sep and upn.strip() and tenant.strip():
            mapping[upn.strip().lower()] = tenant.strip()
    return mapping


# ── Identity mapping ─────────────────────────────────────────────────────────


def _is_fleet_upn(upn: str) -> bool:
    from app.portal_operators import FLEET_OPERATOR_DOMAINS, normalize_email

    domain = normalize_email(upn).rsplit("@", 1)[-1]
    return domain in FLEET_OPERATOR_DOMAINS


def _operator_session_for(upn: str, display_name: str) -> Optional[dict]:
    """Map an M365 UPN to a portal-operator session payload.

    Mirrors authenticate_operator(): named operators keep their registry
    display + deals scope; any other fleet-domain UPN gets a full-scope
    operator session. Returns None when the UPN is not fleet staff.
    """
    from app.portal_operators import FLEET_OPERATOR_DOMAINS, OPERATORS, normalize_email

    normalized = normalize_email(upn)
    op = OPERATORS.get(normalized)
    if op:
        return {
            "operator_email": op.email,
            "operator_display": op.display,
            "deals_scope": op.deals_scope,
            "auth_method": "m365",
        }
    domain = normalized.rsplit("@", 1)[-1] if "@" in normalized else ""
    if domain in FLEET_OPERATOR_DOMAINS:
        local = normalized.split("@", 1)[0].replace(".", " ").title()
        return {
            "operator_email": normalized,
            "operator_display": display_name or local or normalized,
            "deals_scope": "",
            "auth_method": "m365",
        }
    return None


def _tenant_session_for(upn: str, tenants: dict) -> Optional[dict]:
    tenant_id = _m365_tenant_map().get((upn or "").strip().lower())
    if tenant_id and tenant_id in tenants:
        return {"tenant_id": tenant_id, "auth_method": "m365", "m365_upn": upn}
    return None


def _tenant_session_for_request(
    upn: str, host: Optional[str], tenants: dict, resolve_tenant
) -> Optional[dict]:
    """Resolve a tenant-audience M365 sign-in to a tenant session.

    An explicit ``KORENET_PORTAL_M365_TENANT_MAP`` entry wins. Otherwise a
    fleet-staff UPN signs in as the tenant the request Host resolves to —
    staff working absa.korenet.cloud land in the absa tenant context.
    """
    session = _tenant_session_for(upn, tenants)
    if session:
        return session
    if resolve_tenant and _is_fleet_upn(upn):
        slug = resolve_tenant(host)
        if slug in tenants:
            return {"tenant_id": slug, "auth_method": "m365", "m365_upn": upn}
    return None


# ── URL helpers ──────────────────────────────────────────────────────────────


def _base_url(request: Request) -> str:
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = (
        request.headers.get("x-forwarded-host")
        or request.headers.get("host")
        or request.url.hostname
    )
    return f"{scheme}://{host}"


def _callback_url(request: Request) -> str:
    return f"{_base_url(request)}/signin/m365/callback"


def _safe_next(raw_next: Optional[str]) -> str:
    """Return a safe local redirect target; never allow external redirects."""
    if not raw_next:
        return ""
    candidate = raw_next.strip()
    parsed = urlparse(candidate)
    if parsed.scheme or parsed.netloc or not candidate.startswith("/"):
        return ""
    return candidate


def _signin_error(message: str) -> RedirectResponse:
    return RedirectResponse(f"/signin?error={quote(message)}", status_code=303)


_FINALIZE_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="same-origin">
<meta http-equiv="refresh" content="0; url={finalize_href}">
<title>Completing sign-in...</title>
<style>body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#0b1020;color:#cbd5e1;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}}.c{{text-align:center}}a{{color:#60a5fa;text-decoration:none}}</style>
</head><body><div class="c"><p>Completing sign-in...</p>
<p><a href="{finalize_href}">Continue &rarr;</a></p></div></body></html>"""


def _finalize_interstitial(finalize_url: str) -> HTMLResponse:
    # The portal CSP is script-src 'self' — no inline JS. The meta refresh and
    # the manual link carry the first-party hop on their own.
    href = html.escape(finalize_url, quote=True)
    return HTMLResponse(_FINALIZE_HTML.format(finalize_href=href))


# ── Routes ───────────────────────────────────────────────────────────────────


def init(app: FastAPI, *, tenants: dict, resolve_tenant=None) -> None:
    """Register the M365 sign-in routes on the portal app.

    ``resolve_tenant(host) -> tenant_slug`` lets a fleet-staff M365 UPN take
    the tenant context of whichever portal host they signed in on.
    """

    @app.get("/signin/m365")
    def m365_signin(request: Request, audience: str = "operator", next: str = ""):
        audience = "tenant" if audience == "tenant" else "operator"
        if not is_configured():
            return _signin_error("Microsoft sign-in is not configured")

        try:
            record = {
                "flow": _msal_app().initiate_auth_code_flow(
                    scopes=_m365_scopes(),
                    redirect_uri=_callback_url(request),
                    prompt=(
                        "select_account"
                        if request.query_params.get("switch") == "1"
                        else None
                    ),
                ),
                "audience": audience,
                "next": _safe_next(next),
            }
            state = record["flow"].get("state", "")
            # Server-side copy keyed by state — the SameSite=Strict session
            # cookie does not return on the cross-site callback.
            _store_record(_FLOW_DIR, _FLOW_TTL, state, record)
            request.session["m365_flow_state"] = state
            return RedirectResponse(record["flow"]["auth_uri"], status_code=303)
        except Exception as exc:  # noqa: BLE001
            log.exception("M365 sign-in initialization failed: %s", exc)
            return _signin_error("Microsoft sign-in is temporarily unavailable")

    @app.get("/signin/m365/callback")
    def m365_callback(request: Request):
        params = dict(request.query_params)
        if params.get("error"):
            desc = params.get("error_description", params["error"])
            log.warning("M365 callback error: %s", desc)
            return _signin_error(desc[:120])

        # The session cookie is SameSite=Strict in production, so it is not
        # sent on this cross-site return — the server-side flow store keyed by
        # `state` is the primary recovery path.
        state = params.get("state", "")
        record = _load_record(_FLOW_DIR, _FLOW_TTL, state)
        if not record:
            return _signin_error("OAuth session expired — please sign in again")

        try:
            result = _msal_app().acquire_token_by_auth_code_flow(record["flow"], params)
        except ValueError as exc:
            log.warning("M365 callback validation failed: %s", exc)
            return _signin_error("State mismatch — possible CSRF")
        except Exception as exc:  # noqa: BLE001
            log.exception("M365 token exchange failed: %s", exc)
            return _signin_error("Microsoft token exchange failed")

        if "error" in result:
            desc = result.get("error_description", result["error"])
            log.warning("M365 token exchange failed: %s", desc)
            return _signin_error(str(desc)[:120])

        claims = result.get("id_token_claims", {})
        upn = claims.get("preferred_username", "") or claims.get("email", "")
        name = claims.get("name", "")

        audience = record.get("audience", "operator")
        next_url = _safe_next(record.get("next", ""))
        if audience == "tenant":
            host = request.headers.get("x-forwarded-host") or request.headers.get(
                "host"
            )
            session_payload = _tenant_session_for_request(
                upn, host, tenants, resolve_tenant
            )
            if not session_payload:
                log.warning("M365 tenant sign-in rejected — no tenant map for %s", upn)
                return _signin_error("No tenant is linked to this Microsoft account")
            default_next = "/dashboard"
        else:
            session_payload = _operator_session_for(upn, name)
            if not session_payload:
                log.warning("M365 operator sign-in rejected — %s", upn)
                return _signin_error(
                    "This Microsoft account is not authorised for operator access"
                )
            default_next = "/deals"

        log.info("M365 %s sign-in OK — %s", audience, upn)

        # Browsers with bounce-tracking protection purge cookies set during a
        # cross-site OAuth redirect, so the session is committed by a
        # first-party /signin/m365/finalize navigation carrying a single-use
        # ticket — never by the callback response itself.
        ticket = secrets.token_urlsafe(32)
        _store_record(
            _TICKET_DIR,
            _TICKET_TTL,
            ticket,
            {"session": session_payload, "next": next_url or default_next},
        )
        return _finalize_interstitial(f"/signin/m365/finalize?t={ticket}")

    @app.get("/signin/m365/finalize")
    def m365_finalize(request: Request, t: str = ""):
        record = _load_record(_TICKET_DIR, _TICKET_TTL, t)
        if not record:
            return _signin_error("Sign-in link expired — please sign in again")
        request.session.clear()
        request.session.update(record["session"])
        request.session["signed_in_at"] = int(time.time())
        return RedirectResponse(_safe_next(record.get("next")) or "/", status_code=303)
