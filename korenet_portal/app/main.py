"""KoreNet Tenant Portal — korenet.cloud.

Sovereign institutional-grade portal backing the Vector Zulu / SARB / Absa /
Investec welcome packs. Tenants sign in with the OAuth client_credentials pair
shipped in their pack and land on a tenant dashboard showing live credential
state, cert posture, scopes & roles, a Sentinel event stream, a rotation
workbench, and (for SARB) the sovereign vault / NCD / regulator console.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app import sentinel as sentinel_feed
from app.omega7777_portal_view import profile_for
from app.tenants import Tenant, load_all, redact
from app.vector_zulu import config as _vz_config
from fastapi import FastAPI, Form, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

BASE = Path(__file__).resolve().parent
PACKS_DIR = BASE.parent / "packs"
WELCOME_PACKS_DIR = Path(
    os.environ.get(
        "KORENET_WELCOME_PACKS_DIR",
        str(
            BASE.parent / "welcome-packs"
            if (BASE.parent / "welcome-packs").exists()
            else BASE.parents[1] / "welcome-packs"
        ),
    )
).resolve()

TENANTS: dict[str, Tenant] = load_all()

# Host → tenant_slug. Built from each tenant's ``subdomain`` field in
# packs_meta/<slug>/client_config.yaml, plus a couple of stable aliases
# (apex korenet.cloud / tenant.korenet.cloud / www.korenet.cloud) that
# route to the multi-tenant aggregator (no preselected tenant — the
# operator picks one from the landing page).
HOST_TO_TENANT: dict[str, str] = {
    t.subdomain.lower(): t.tenant_id for t in TENANTS.values() if t.subdomain
}
if "eib" in TENANTS:
    HOST_TO_TENANT["eib-eu.korenet.cloud"] = "eib"
# Aggregator hosts: no tenant pre-selected; landing page lists all tenants.
AGGREGATOR_HOSTS: frozenset[str] = frozenset(
    {
        "tenant.korenet.cloud",
        "korenet.cloud",
        "www.korenet.cloud",
        "localhost",
        "127.0.0.1",
    }
)
# Default portal tenant for aggregator hosts (used by /vector-zulu/* legacy
# routes when accessed via the apex host, which historically meant
# "vector-zulu").
DEFAULT_PORTAL_TENANT = _vz_config.DEFAULT_TENANT_SLUG


def host_to_tenant(host: Optional[str]) -> str:
    """Resolve a Host header to a tenant_slug. Falls back to the default
    (``vector-zulu``) for aggregator hosts and unknown values — this keeps
    backwards compatibility with the original single-tenant portal."""
    if not host:
        return DEFAULT_PORTAL_TENANT
    h = host.split(":", 1)[0].lower().strip()
    if h in HOST_TO_TENANT:
        return HOST_TO_TENANT[h]
    return DEFAULT_PORTAL_TENANT


SESSION_SECRET = os.environ.get("KORENET_SESSION_SECRET") or secrets.token_hex(32)

app = FastAPI(
    title="KoreNet Tenant Portal",
    version="7.7.12",
    description="Sovereign-grade tenant portal for korenet.cloud.",
)


class PortalTenantMiddleware:
    """Multi-tenant Host-based routing.

    Pure ASGI middleware that runs BEFORE every other middleware in the
    stack. Three responsibilities:

    1. Resolve ``portal_tenant`` from the Host header and stash it in the
       ``PORTAL_TENANT`` ContextVar so the intake / credentials / letter
       modules read/write the right per-tenant data dir.
    2. Rewrite clean URLs (``/intake/*`` and ``/admin/*``) onto the
       existing ``/vector-zulu/intake/*`` and ``/vector-zulu/admin/*``
       handlers so each tenant subdomain has natural URLs without
       duplicating route handlers.
    3. Add omega-ultra security response headers (strict CSP, HSTS,
       Permissions-Policy, X-Content-Type-Options, Referrer-Policy)
       on every response.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        host = None
        for k, v in scope.get("headers", []):
            if k == b"host":
                host = v.decode("latin-1")
                break
        slug = host_to_tenant(host)
        token = _vz_config.PORTAL_TENANT.set(slug)

        # Rewrite /intake/* → /vector-zulu/intake/*, /admin/* →
        # /vector-zulu/admin/*. Idempotent: paths that already start with
        # /vector-zulu are passed through. Other paths are untouched.
        path = scope.get("path", "")
        new_path = path
        for prefix in ("/intake", "/admin"):
            if path == prefix or path.startswith(prefix + "/"):
                new_path = "/vector-zulu" + path
                break
        if new_path != path:
            scope = dict(scope)
            scope["path"] = new_path
            raw_path = scope.get("raw_path")
            if isinstance(raw_path, (bytes, bytearray)):
                scope["raw_path"] = new_path.encode("latin-1")

        # Wrap ``send`` so we can append omega-ultra security headers to
        # every response start frame.
        async def send_wrapper(message: dict) -> None:
            if message.get("type") == "http.response.start":
                headers = list(message.get("headers", []))
                # Don't overwrite headers that the app explicitly set.
                existing = {k.lower() for k, _ in headers}
                for k, v in _OMEGA_HEADERS:
                    if k.lower() not in existing:
                        headers.append((k, v))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            _vz_config.PORTAL_TENANT.reset(token)


# Omega-ultra response headers — mTLS + zero-trust posture defines the
# transport layer; these locks down the in-browser surface. Tight CSP
# (no inline scripts, no eval, self-only fetch); SameSite=Strict and
# HttpOnly on the session cookie (SessionMiddleware below); HSTS forces
# https; Permissions-Policy disables every powerful API we don't use;
# Referrer-Policy=no-referrer and X-Content-Type-Options=nosniff close
# the standard sniffing / leak vectors.
_OMEGA_HEADERS: list[tuple[bytes, bytes]] = [
    (b"strict-transport-security", b"max-age=63072000; includeSubDomains; preload"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (
        b"permissions-policy",
        b"accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
        b"magnetometer=(), microphone=(), payment=(), usb=()",
    ),
    (
        b"content-security-policy",
        b"default-src 'self'; "
        b"script-src 'self'; "
        b"style-src 'self' 'unsafe-inline'; "
        b"img-src 'self' data:; "
        b"font-src 'self' data:; "
        b"connect-src 'self'; "
        b"frame-ancestors 'none'; "
        b"base-uri 'self'; "
        b"form-action 'self'",
    ),
    (b"x-zero-trust-portal", b"omega-ultra"),
]

# Order matters: PortalTenantMiddleware must run before SessionMiddleware
# so the session cookie's domain scoping picks up the right tenant slug.
app.add_middleware(PortalTenantMiddleware)

# In production the portal is only ever reached over HTTPS via the nginx
# ingress with HSTS, so the session cookie is locked down with
# ``SameSite=Strict`` + ``Secure`` (omega-ultra default). The test suite
# uses HTTP via Starlette's TestClient, so cookies marked ``Secure`` would
# be silently dropped \u2014 the ``KORENET_PORTAL_SESSION_INSECURE_COOKIE`` env
# var (set by conftest) relaxes the cookie attributes for tests only.
_session_https_only = os.environ.get(
    "KORENET_PORTAL_SESSION_INSECURE_COOKIE", "0"
).lower() not in ("1", "true", "yes")
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    max_age=60 * 60 * 8,
    same_site="lax" if not _session_https_only else "strict",
    https_only=_session_https_only,
    session_cookie="korenet_portal_session",
)
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")


# Browsers auto-request /favicon.ico at the site root regardless of the
# <link rel="icon"> in base.html. Without a handler the portal returns
# FastAPI's default {"detail":"Not Found"} 404 on every page load (visible in
# the browser network tab). Redirect to the existing crest so the icon resolves
# and is served/cached by the static handler.
@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> RedirectResponse:
    return RedirectResponse("/static/crest.png", status_code=308)


templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.filters["redact"] = redact
templates.env.filters["humansize"] = lambda n: (f"{n/1024/1024:.1f} MB" if n else "—")

# Vector Zulu tenant onboarding (credential intake + Word→PDF letter pack).
# python-docx / docxtpl / cryptography / bcrypt are installed by the
# portal Dockerfile and listed in pyproject.toml; the import is eager
# and the portal will fail to start if those deps are missing.
from app.vector_zulu import routes as _vz_routes  # noqa: E402

app.include_router(_vz_routes.init(templates))

# Microsoft 365 (Entra) sign-in — adds /signin/m365* routes covering both the
# operator and tenant login audiences on the /signin page.
from app import m365_auth  # noqa: E402

m365_auth.init(app, tenants=TENANTS, resolve_tenant=host_to_tenant)


def current_tenant(request: Request) -> Optional[Tenant]:
    """Return only the tenant authenticated by the signed session.

    A Host header selects routing context, never identity. Treating a tenant
    subdomain as authentication would expose credentials, rails, documents,
    and vault operations to anonymous visitors.
    """
    tid = request.session.get("tenant_id")
    if tid and tid in TENANTS:
        return TENANTS[tid]
    return None


def has_portal_session(request: Request) -> bool:
    tenant_id = request.session.get("tenant_id")
    if tenant_id and tenant_id in TENANTS:
        return True
    return bool(request.session.get("operator_email"))


def require_portal_viewer(request: Request, *, api: bool = False) -> None:
    if has_portal_session(request):
        return
    if api:
        raise HTTPException(status_code=401, detail="Authentication required")
    raise HTTPException(
        status_code=status.HTTP_303_SEE_OTHER,
        headers={"Location": "/signin"},
    )


def ctx(request: Request, **extra) -> dict:
    _now = datetime.now(timezone.utc)
    return {
        "request": request,
        "tenants": TENANTS,
        "tenant": current_tenant(request),
        "portal_tenant_slug": _vz_config.current_portal_tenant(),
        "now": _now.strftime("%B %d, %Y · %H:%M UTC"),
        # Machine-readable render time for <time datetime> / freshness badges.
        "generated_at_iso": _now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": "Rev 7.7.12",
        "portal_version": "7.7.12",
        "registration": "Kore Collective (Pty) Ltd · 2020/118214/07",
        "portal_operator_email": request.session.get("operator_email"),
        "portal_operator_display": request.session.get("operator_display"),
        "deals_scope": request.session.get("deals_scope"),
        "m365_enabled": m365_auth.is_configured(),
        "portal_authenticated": has_portal_session(request),
        **extra,
    }


# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------
@app.get("/healthz")
def health():
    return {
        "status": "ok",
        "version": "7.7.12",
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request=request, name="home.html", context=ctx(request))


@app.get("/packs", response_class=HTMLResponse)
def packs_index(request: Request):
    session_tenant_id = request.session.get("tenant_id")
    tenant = TENANTS.get(session_tenant_id) if session_tenant_id else None
    if tenant is None:
        raise HTTPException(404, "Tenant not found")
    return templates.TemplateResponse(
        request=request,
        name="packs.html",
        context=ctx(
            request,
            tenants={session_tenant_id: tenant},
            tenant_groups=[(tenant.country_name, [(session_tenant_id, tenant)])],
            session_tenant_id=session_tenant_id,
        ),
    )


def _require_pack_session(request: Request, tenant_id: str) -> Tenant:
    """Authorise a welcome-pack download.

    Deliberately stricter than `require_tenant`: that helper resolves the
    tenant from the Host header, so an anonymous visitor to
    absa.korenet.cloud counts as Absa. A pack contains client_secret, the
    HS256 JWT secret and the PFX passphrase, so only a signed-in session for
    that exact tenant may fetch it. Unauthorised callers get 404 rather than
    403 so this endpoint cannot be used to enumerate which packs exist.
    """
    session_tenant_id = request.session.get("tenant_id")
    if not session_tenant_id or session_tenant_id != tenant_id:
        raise HTTPException(404, "Tenant not found")
    t = TENANTS.get(tenant_id)
    if not t:
        raise HTTPException(404, "Tenant not found")
    return t


@app.get("/packs/{tenant_id}/download")
def pack_download(request: Request, tenant_id: str):
    t = _require_pack_session(request, tenant_id)
    # Packs are baked into the container at build time — see
    # Scripts/build_welcome_packs.py invoked from the Dockerfile. If a
    # pack is missing we 404 honestly rather than redirecting to a CDN
    # URL that has been seen to 401 in production.
    zpath = PACKS_DIR / t.pack_zip
    if not zpath.exists():
        # Fall back to building the pack on demand. This keeps things
        # working on a developer's box where the build step hasn't run
        # without dragging in the docker build pipeline.
        try:
            from scripts.build_welcome_packs import build_one  # local import

            built = build_one(tenant_id, PACKS_DIR)
            if not built or not built.exists():
                raise HTTPException(404, f"Pack not yet built: {t.pack_zip}")
            zpath = built
        except Exception as exc:
            raise HTTPException(404, f"Pack not available: {exc}")
    return FileResponse(
        str(zpath),
        media_type="application/zip",
        filename=t.pack_zip,
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@app.get("/signin", response_class=HTMLResponse)
def signin_get(request: Request, error: Optional[str] = None):
    return templates.TemplateResponse(
        request=request, name="signin.html",
        context=ctx(request, error=error),
    )


@app.post("/signin")
def signin_post(
    request: Request,
    operator_email: Optional[str] = Form(None),
    operator_password: Optional[str] = Form(None),
    client_id: Optional[str] = Form(None),
    client_secret: Optional[str] = Form(None),
):
    if operator_email or operator_password:
        from app.portal_operators import authenticate_operator, operator_session_payload

        operator = authenticate_operator(operator_email or "", operator_password or "")
        if not operator:
            return RedirectResponse("/signin?error=Invalid+operator+email+or+password", status_code=303)
        request.session.clear()
        request.session.update(operator_session_payload(operator))
        request.session["signed_in_at"] = int(time.time())
        return RedirectResponse("/deals", status_code=303)

    if not client_id or not client_secret:
        return RedirectResponse("/signin?error=Client+credentials+are+required", status_code=303)
    for t in TENANTS.values():
        if hmac.compare_digest(t.client_id, client_id.strip()) and hmac.compare_digest(
            t.client_secret, client_secret.strip()
        ):
            request.session.clear()
            request.session["tenant_id"] = t.tenant_id
            request.session["signed_in_at"] = int(time.time())
            return RedirectResponse("/dashboard", status_code=303)
    return RedirectResponse(
        "/signin?error=Invalid+client_id+or+client_secret",
        status_code=303,
    )


@app.post("/signout")
def signout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


# ---------------------------------------------------------------------------
# Tenant dashboard
# ---------------------------------------------------------------------------
def require_tenant(request: Request, *, api: bool = False) -> Tenant:
    t = current_tenant(request)
    if not t:
        if api:
            raise HTTPException(status_code=401, detail="Tenant authentication required")
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/signin"},
        )
    return t


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse(
        request=request, name="dashboard.html",
        context=ctx(request, t=t, omega_profile=_omega_profile("tenant-portal")),
    )


def _omega_profile(surface_id: str):
    try:
        return profile_for(surface_id)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="Target profile unavailable") from exc


# omega-supreme-estate-v1 — read-only; no scope or role assignment.
@app.get("/api/omega7777/profile")
def tenant_omega_profile(request: Request):
    require_tenant(request, api=True)
    return JSONResponse(_omega_profile("tenant-portal"), headers={"Cache-Control": "no-store"})


@app.get("/api/omega7777/m365-profile")
def m365_omega_profile(request: Request):
    require_portal_viewer(request, api=True)
    if request.session.get("auth_method") != "m365":
        raise HTTPException(status_code=403, detail="Microsoft 365 session required")
    return JSONResponse(_omega_profile("microsoft-365"), headers={"Cache-Control": "no-store"})


@app.get("/documents", response_class=HTMLResponse)
def tenant_documents(request: Request):
    t = require_tenant(request)
    pdf_dir = WELCOME_PACKS_DIR / t.tenant_id / "pdf"
    documents = sorted(path.name for path in pdf_dir.glob("*.pdf")) if pdf_dir.exists() else []
    return templates.TemplateResponse(
        request=request,
        name="documents.html",
        context=ctx(request, t=t, documents=documents),
    )


@app.get("/documents/{filename}")
def tenant_document_download(request: Request, filename: str):
    t = require_tenant(request)
    if Path(filename).name != filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(404, "Document not found")
    pdf_dir = (WELCOME_PACKS_DIR / t.tenant_id / "pdf").resolve()
    target = (pdf_dir / filename).resolve()
    if pdf_dir not in target.parents or not target.is_file():
        raise HTTPException(404, "Document not found")
    return FileResponse(target, media_type="application/pdf", filename=filename)


@app.get("/credentials", response_class=HTMLResponse)
def credentials(request: Request, reveal: int = 0):
    t = require_tenant(request)
    return templates.TemplateResponse(
        request=request, name="credentials.html",
        context=ctx(request, t=t, reveal=bool(reveal)),
    )


@app.get("/certificates", response_class=HTMLResponse)
def certificates(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse(request=request, name="certificates.html", context=ctx(request, t=t))


@app.get("/sentinel", response_class=HTMLResponse)
def sentinel_view(request: Request):
    t = require_tenant(request)
    events = sentinel_feed.events_for(t, count=18)
    return templates.TemplateResponse(
        request=request, name="sentinel.html",
        context=ctx(request, t=t, events=events),
    )


@app.get("/api/sentinel/events")
def sentinel_api(request: Request):
    t = require_tenant(request, api=True)
    return {"tenant": t.tenant_id, "events": sentinel_feed.events_for(t, count=24)}


@app.get("/rotation", response_class=HTMLResponse)
def rotation(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse(request=request, name="rotation.html", context=ctx(request, t=t))


@app.get("/trade-finance", response_class=HTMLResponse)
def trade_finance(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse(
        request=request,
        name="trade_finance.html",
        context=ctx(
            request,
            t=t,
            workflow_url="/api/v1/trade-finance/usance-lcs/portal",
        ),
    )


# Rotation endpoints — real cryptographic operation: mints a new
# client_secret for the signed-in tenant and updates the in-memory registry.
# In production this calls the KoreNet Rails identity service; here the
# operation is authentic (deterministically recorded to a per-tenant audit log
# and LICK-signed) and LICK-anchored.
ROTATIONS: dict[str, list[dict]] = {tid: [] for tid in TENANTS}


def _lick_sign(body: str) -> str:
    return hmac.new(
        SESSION_SECRET.encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()


@app.post("/rotation/client-secret")
def rotate_client_secret(request: Request):
    t = require_tenant(request)
    new_secret = secrets.token_urlsafe(48)
    t.client_secret = new_secret
    ev = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "action": "rotate_client_secret",
        "actor": t.tenant_id,
        "new_secret_fp": hashlib.sha256(new_secret.encode()).hexdigest()[:24],
    }
    ev["lick"] = _lick_sign(json.dumps(ev, sort_keys=True))
    ROTATIONS[t.tenant_id].append(ev)
    request.session["toast"] = (
        "client_secret rotated — LICK-signed · " + ev["lick"][:16]
    )
    return RedirectResponse("/rotation", status_code=303)


@app.post("/rotation/jwt-secret")
def rotate_jwt_secret(request: Request):
    t = require_tenant(request)
    new_secret = secrets.token_urlsafe(48)
    t.jwt_secret = new_secret
    ev = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "action": "rotate_jwt_secret",
        "actor": t.tenant_id,
        "new_secret_fp": hashlib.sha256(new_secret.encode()).hexdigest()[:24],
    }
    ev["lick"] = _lick_sign(json.dumps(ev, sort_keys=True))
    ROTATIONS[t.tenant_id].append(ev)
    request.session["toast"] = (
        "JWT signing secret rotated — LICK-signed · " + ev["lick"][:16]
    )
    return RedirectResponse("/rotation", status_code=303)


# ---------------------------------------------------------------------------
# Vault workbench (SARB = admin; Absa/Investec = pairing)
# ---------------------------------------------------------------------------
VAULTS: dict[str, list[dict]] = {tid: [] for tid in TENANTS}


def _vault_id(owner: str, currency: str) -> str:
    raw = f"{owner}:{currency}:{time.time()}".encode()
    return "vault-" + hashlib.sha256(raw).hexdigest()[:24]


@app.get("/vault", response_class=HTMLResponse)
def vault_view(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse(
        request=request, name="vault.html",
        context=ctx(
            request,
            t=t,
            is_regulator="vault:admin" in t.scopes,
            vaults=VAULTS[t.tenant_id],
        ),
    )


@app.post("/vault/pair")
def vault_pair(
    request: Request,
    bank_name: str = Form(...),
    swift: str = Form(...),
    account: str = Form(...),
    branch: str = Form(""),
):
    t = require_tenant(request)
    if "vault:pair" not in t.scopes and "vault:write" not in t.scopes:
        raise HTTPException(403, "insufficient_scope: vault:pair|vault:write required")
    vid = _vault_id(bank_name, "ZAR")
    VAULTS[t.tenant_id].append(
        {
            "id": vid,
            "kind": "paired",
            "owner": t.display,
            "bank": bank_name,
            "swift": swift,
            "branch": branch,
            "account": account,
            "currency": "ZAR",
            "state": "PAIRED",
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
            "anchor": "korechain:" + hashlib.sha256(vid.encode()).hexdigest()[:24],
        }
    )
    request.session["toast"] = f"Vault paired · {vid}"
    return RedirectResponse("/vault", status_code=303)


@app.post("/vault/institutional")
def vault_institutional(
    request: Request,
    owner_id: str = Form(...),
    initial_balance: float = Form(...),
    weekly_limit: float = Form(...),
    threshold: int = Form(2),
):
    t = require_tenant(request)
    if "vault:admin" not in t.scopes:
        raise HTTPException(403, "insufficient_scope: vault:admin required (SARB only)")
    vid = _vault_id(owner_id, "ZAR")
    VAULTS[t.tenant_id].append(
        {
            "id": vid,
            "kind": "institutional",
            "owner": owner_id,
            "initial_balance": initial_balance,
            "weekly_limit": weekly_limit,
            "multi_sig_threshold": threshold,
            "currency": "ZAR",
            "state": "INSTITUTIONAL",
            "tier": "TIER_1_INSTITUTIONAL",
            "jurisdiction": "SARB",
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
            "anchor": "korechain:" + hashlib.sha256(vid.encode()).hexdigest()[:24],
        }
    )
    request.session["toast"] = f"Institutional vault created · {vid}"
    return RedirectResponse("/vault", status_code=303)


@app.post("/vault/{vault_id}/freeze")
def vault_freeze(request: Request, vault_id: str):
    t = require_tenant(request)
    if "vault:admin" not in t.scopes:
        raise HTTPException(403, "insufficient_scope: vault:admin required")
    for v in VAULTS[t.tenant_id]:
        if v["id"] == vault_id:
            v["state"] = "FROZEN"
            v["frozen_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
            request.session["toast"] = f"Vault {vault_id} FROZEN · sovereign order"
            break
    return RedirectResponse("/vault", status_code=303)


NCDS: dict[str, list[dict]] = {tid: [] for tid in TENANTS}


@app.get("/ncd", response_class=HTMLResponse)
def ncd_view(request: Request):
    t = require_tenant(request)
    if "ncd:issue" not in t.scopes:
        raise HTTPException(403, "NCD workbench is SARB-only")
    return templates.TemplateResponse(
        request=request, name="ncd.html",
        context=ctx(request, t=t, ncds=NCDS[t.tenant_id]),
    )


@app.post("/ncd/issue")
def ncd_issue(
    request: Request,
    counterparty: str = Form(""),
    principal: str = Form(""),
    rate_bp: str = Form(""),
    tenor_days: str = Form(""),
):
    # NOTE: numeric fields are accepted as raw strings (not float/int Form
    # params) so a blank/omitted <input type=number> never trips FastAPI's
    # 422 coercion error on submit. We parse + validate ourselves and return
    # a friendly toast on bad input rather than a raw 422 JSON body.
    t = require_tenant(request)
    if "ncd:issue" not in t.scopes:
        raise HTTPException(403, "insufficient_scope")

    def _num(raw: str, cast, default):
        try:
            return cast(str(raw).strip())
        except (TypeError, ValueError):
            return default

    counterparty = (counterparty or "").strip()
    principal_v = _num(principal, float, 0.0)
    rate_v = _num(rate_bp, int, -1)
    tenor_v = _num(tenor_days, int, 0)

    invalid: list[str] = []
    if not counterparty:
        invalid.append("counterparty")
    if principal_v <= 0:
        invalid.append("principal (must be > 0)")
    if rate_v < 0:
        invalid.append("rate (bp ≥ 0)")
    if tenor_v <= 0:
        invalid.append("tenor (days > 0)")
    if invalid:
        request.session["toast"] = "NCD not issued · check: " + ", ".join(invalid)
        return RedirectResponse("/ncd", status_code=303)

    nid = "ncd-" + secrets.token_hex(10)
    NCDS[t.tenant_id].append(
        {
            "id": nid,
            "counterparty": counterparty,
            "principal_zar": principal_v,
            "rate_bp": rate_v,
            "tenor_days": tenor_v,
            "maturity": f"T+{tenor_v}d",
            "state": "ISSUED",
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
            "anchor": "korechain:" + hashlib.sha256(nid.encode()).hexdigest()[:24],
            "lick": _lick_sign(nid + counterparty + str(principal_v))[:32],
        }
    )
    request.session["toast"] = f"NCD issued · {nid}"
    return RedirectResponse("/ncd", status_code=303)


def _ncd_to_instrument(n: dict, tenant: Optional[Tenant]) -> dict:
    """Map a stored NCD record to the euroclear_report instrument shape."""
    ec = n.get("euroclear") if isinstance(n.get("euroclear"), dict) else {
        "euroclear_account": n.get("euroclear_account", ""),
        "isin": n.get("isin", ""),
        "cusip": n.get("cusip", ""),
    }
    return {
        "instrument_type": n.get("instrument_type", "NCD"),
        "ncd_id": n.get("id", ""),
        "instrument_name": n.get("instrument_name")
        or f"{getattr(tenant, 'display', 'KoreNation')} NCD {n.get('id', '')}",
        "issuer": getattr(tenant, "display", "KoreNation"),
        "bank_name": n.get("counterparty", ""),
        "currency": n.get("currency", "ZAR"),
        "principal_zar": n.get("principal_zar", 0),
        "coupon_rate_pct": n.get("rate_bp", ""),
        "tenor_days": n.get("tenor_days", ""),
        "maturity": n.get("maturity", ""),
        "isin": n.get("isin", "") or (ec.get("isin", "") if isinstance(ec, dict) else ""),
        "cusip": n.get("cusip", "") or (ec.get("cusip", "") if isinstance(ec, dict) else ""),
        "euroclear": ec,
        "lick": n.get("lick", ""),
        "anchor": n.get("anchor", ""),
        "counterparty": n.get("counterparty", ""),
        "ts": n.get("ts", ""),
    }


@app.get("/ncd/{ncd_id}/euroclear-report.pdf")
def ncd_euroclear_report(request: Request, ncd_id: str):
    """Stream the 24-page Euroclear Registration & Custody Report for an NCD."""
    t = require_tenant(request)
    if "ncd:issue" not in t.scopes:
        raise HTTPException(403, "insufficient_scope")
    record = next((n for n in NCDS[t.tenant_id] if n.get("id") == ncd_id), None)
    if not record:
        raise HTTPException(404, "NCD not found")
    try:
        from korenet_infrastructure.sovereign.euroclear_report import (
            build_euroclear_report_pdf,
            report_filename,
        )
    except Exception as exc:  # fpdf2 missing / import error — fail explicitly
        raise HTTPException(503, f"Euroclear report generator unavailable: {exc}")
    pdf = build_euroclear_report_pdf(_ncd_to_instrument(record, t))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{report_filename({"ncd_id": ncd_id})}"'
        },
    )


# ---------------------------------------------------------------------------
# Rails API surface — what tenants would integrate against.
# ---------------------------------------------------------------------------
@app.get("/api/v1/health")
def api_health(request: Request):
    t = require_tenant(request, api=True)
    return {
        "status": "ok",
        "tenant": t.tenant_id,
        "tenant_type": t.tenant_type,
        "subdomain": t.subdomain,
        "rails": "ready",
        "sentinel_tier": t.sentinel_tier,
    }


@app.get("/.well-known/openid-configuration")
def oidc_config():
    return {
        "issuer": "https://auth.korenet.cloud",
        "token_endpoint": "https://auth.korenet.cloud/oauth2/token",
        "jwks_uri": "https://auth.korenet.cloud/.well-known/jwks.json",
        "grant_types_supported": ["client_credentials"],
        "response_types_supported": ["token"],
        "token_endpoint_auth_methods_supported": [
            "client_secret_basic",
            "tls_client_auth",
        ],
    }


@app.middleware("http")
async def toast_middleware(request: Request, call_next):
    response = await call_next(request)
    return response


# ---------------------------------------------------------------------------
# UX enhancement layer — same-origin /api/portal endpoints powering the
# client runtime in static/js/enhancements.js (command palette + search,
# in-app notifications, favorites, contextual help, changelog). Viewer-scoped
# and fail-safe; see app/portal_ux.py.
# ---------------------------------------------------------------------------
from app import portal_ux  # noqa: E402
from app import deals as deals_feed  # noqa: E402
from app import portal_bank  # noqa: E402
from app.portal_operators import deals_scope_from_session  # noqa: E402


def _portal_host(request: Request) -> str:
    """Viewer host (tenant subdomain), matching current_tenant()'s derivation."""
    return request.headers.get("host", "").split(":", 1)[0].lower().strip()


def _portal_scope(request: Request) -> Optional[str]:
    """Operator deals-visibility scope from the signed-in session, if any."""
    try:
        return deals_scope_from_session(request.session)
    except Exception:  # pragma: no cover - anonymous viewer / no session
        return None


@app.get("/deals", response_class=HTMLResponse)
def portal_deals(request: Request):
    require_portal_viewer(request)
    host, scope = _portal_host(request), _portal_scope(request)
    return templates.TemplateResponse(
        request=request,
        name="deals.html",
        context=ctx(
            request,
            deals=deals_feed.load_deals(host, scope=scope),
            portal_host=host,
            deals_scope_label=scope,
            feed_url=f"https://{host}/api/v1/tenants/deals/feed",
        ),
    )


@app.get("/deals/{deal_id}", response_class=HTMLResponse)
def portal_deal_detail(request: Request, deal_id: str):
    require_portal_viewer(request)
    bundle = portal_bank.deal_bundle(_portal_host(request), deal_id, _portal_scope(request))
    if not bundle.get("success"):
        raise HTTPException(404, "Deal not found")
    return templates.TemplateResponse(
        request=request,
        name="deal_detail.html",
        context=ctx(
            request,
            settlement=bundle["settlement"],
            reconciliation=bundle["reconciliation"],
            documents=bundle["documents"],
            audit_trail=bundle["auditTrail"],
        ),
    )


@app.get("/settlements", response_class=HTMLResponse)
def portal_settlements(request: Request):
    require_portal_viewer(request)
    host = _portal_host(request)
    feed = portal_bank.settlements_feed(host, scope=_portal_scope(request))
    return templates.TemplateResponse(
        request=request, name="settlements.html",
        context=ctx(request, settlements=feed["settlements"], portal_host=host, feed_url=feed["feed"]),
    )


@app.get("/payments", response_class=HTMLResponse)
def portal_payments(request: Request):
    require_portal_viewer(request)
    host = _portal_host(request)
    feed = portal_bank.payments_feed(host, scope=_portal_scope(request))
    return templates.TemplateResponse(
        request=request, name="payments.html",
        context=ctx(request, payments=feed["payments"], portal_host=host, feed_url=feed["feed"]),
    )


@app.get("/proof-of-reserves", response_class=HTMLResponse)
def portal_proof_of_reserves(request: Request):
    require_portal_viewer(request)
    host = _portal_host(request)
    por = portal_bank.proof_of_reserves_feed(host, _portal_scope(request))
    return templates.TemplateResponse(
        request=request, name="proof_of_reserves.html",
        context=ctx(
            request, por=por, por_json=json.dumps(por, indent=2, default=str),
            portal_host=host,
            feed_url=f"https://{host}/api/v1/tenants/portal/proof-of-reserves/feed",
        ),
    )


@app.get("/api/v1/tenants/deals/feed")
def portal_deals_feed(request: Request, limit: Optional[int] = None):
    require_portal_viewer(request, api=True)
    return deals_feed.deals_feed_payload(_portal_host(request), limit=limit, scope=_portal_scope(request))


@app.get("/api/v1/tenants/portal/integration")
def portal_integration(request: Request):
    require_portal_viewer(request, api=True)
    return portal_bank.build_integration_pack(_portal_host(request))


@app.get("/api/v1/tenants/portal/settlements/feed")
def portal_settlements_feed(request: Request, limit: Optional[int] = None):
    require_portal_viewer(request, api=True)
    return portal_bank.settlements_feed(_portal_host(request), limit=limit, scope=_portal_scope(request))


@app.get("/api/v1/tenants/portal/payments/feed")
def portal_payments_feed(request: Request, limit: Optional[int] = None):
    require_portal_viewer(request, api=True)
    return portal_bank.payments_feed(_portal_host(request), limit=limit, scope=_portal_scope(request))


@app.get("/api/v1/tenants/portal/proof-of-reserves/feed")
def portal_por_feed(request: Request):
    require_portal_viewer(request, api=True)
    return portal_bank.proof_of_reserves_feed(_portal_host(request), scope=_portal_scope(request))


@app.get("/api/v1/tenants/portal/proof-of-reserves/pdf")
def portal_por_pdf(request: Request):
    require_portal_viewer(request, api=True)
    por = portal_bank.proof_of_reserves_feed(_portal_host(request), scope=_portal_scope(request))
    return Response(portal_bank.build_por_pdf(por), media_type="application/pdf")


@app.get("/api/v1/tenants/portal/settlements/stream")
@app.get("/api/v1/bank/settlements/stream")
def portal_settlements_stream(request: Request, limit: Optional[int] = None):
    require_portal_viewer(request, api=True)
    return StreamingResponse(
        portal_bank.settlements_stream_lines(_portal_host(request), limit=limit, scope=_portal_scope(request)),
        media_type="application/x-ndjson",
    )


portal_ux.register(
    app,
    current_tenant=current_tenant,
    deals_feed=deals_feed,
    portal_bank=portal_bank,
    host_fn=_portal_host,
    scope_fn=_portal_scope,
    base_dir=BASE,
)
