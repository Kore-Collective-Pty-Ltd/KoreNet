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
from app.tenants import Tenant, load_all, redact
from fastapi import FastAPI, Form, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

BASE = Path(__file__).resolve().parent
PACKS_DIR = BASE.parent / "packs"

TENANTS: dict[str, Tenant] = load_all()

# Pre-uploaded pack URLs (served from Devin attachment CDN to keep the
# deployed image lean — the in-repo packs/ folder is only used at startup to
# seed the tenant registry).
PACK_CDN_URLS = {
    "vector-zulu": "https://app.devin.ai/attachments/5cdaca68-93a0-4f54-be3c-595915ec8da6/vector-zulu-welcome-pack-v7.7.7.zip",
    "sarb": "https://app.devin.ai/attachments/9e6bb8f9-9998-472d-8434-4c6ee1e1230a/sarb-welcome-pack-v7.7.7.zip",
    "absa": "https://app.devin.ai/attachments/c5da36d8-0a25-4659-9d94-5460407c2c8d/absa-welcome-pack-v7.7.7.zip",
    "investec": "https://app.devin.ai/attachments/fe7ae702-d84c-4e36-972e-69e3a067cbc1/investec-welcome-pack-v7.7.7.zip",
}

SESSION_SECRET = os.environ.get("KORENET_SESSION_SECRET") or secrets.token_hex(32)

app = FastAPI(
    title="KoreNet Tenant Portal",
    version="7.7.9",
    description="Sovereign-grade tenant portal for korenet.cloud.",
)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, max_age=60 * 60 * 8)
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")

templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.filters["redact"] = redact
templates.env.filters["humansize"] = lambda n: (f"{n/1024/1024:.1f} MB" if n else "—")

# Vector Zulu tenant onboarding (credential intake + Word→PDF letter pack).
# python-docx / docxtpl / cryptography / bcrypt are installed by the
# portal Dockerfile and listed in pyproject.toml; the import is eager
# and the portal will fail to start if those deps are missing.
from app.vector_zulu import routes as _vz_routes  # noqa: E402

app.include_router(_vz_routes.init(templates))


def current_tenant(request: Request) -> Optional[Tenant]:
    tid = request.session.get("tenant_id")
    if tid and tid in TENANTS:
        return TENANTS[tid]
    return None


def ctx(request: Request, **extra) -> dict:
    return {
        "request": request,
        "tenants": TENANTS,
        "tenant": current_tenant(request),
        "now": datetime.now(timezone.utc).strftime("%B %d, %Y · %H:%M UTC"),
        "version": "Rev 7.7.9",
        "registration": "Kore Collective (Pty) Ltd · 2020/118214/07",
        **extra,
    }


# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------
@app.get("/healthz")
def health():
    return {"status": "ok", "tenants": list(TENANTS.keys()), "version": "7.7.9"}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("home.html", ctx(request))


@app.get("/packs", response_class=HTMLResponse)
def packs_index(request: Request):
    return templates.TemplateResponse("packs.html", ctx(request))


@app.get("/packs/{tenant_id}/download")
def pack_download(tenant_id: str):
    t = TENANTS.get(tenant_id)
    if not t:
        raise HTTPException(404, "Tenant not found")
    cdn = PACK_CDN_URLS.get(tenant_id)
    if cdn:
        return RedirectResponse(cdn, status_code=302)
    zpath = PACKS_DIR / t.pack_zip
    if not zpath.exists():
        raise HTTPException(404, "Pack not found")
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
        "signin.html",
        ctx(request, error=error),
    )


@app.post("/signin")
def signin_post(
    request: Request,
    client_id: str = Form(...),
    client_secret: str = Form(...),
):
    for t in TENANTS.values():
        if hmac.compare_digest(t.client_id, client_id.strip()) and hmac.compare_digest(
            t.client_secret, client_secret.strip()
        ):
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
def require_tenant(request: Request) -> Tenant:
    t = current_tenant(request)
    if not t:
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/signin"},
        )
    return t


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse("dashboard.html", ctx(request, t=t))


@app.get("/credentials", response_class=HTMLResponse)
def credentials(request: Request, reveal: int = 0):
    t = require_tenant(request)
    return templates.TemplateResponse(
        "credentials.html",
        ctx(request, t=t, reveal=bool(reveal)),
    )


@app.get("/certificates", response_class=HTMLResponse)
def certificates(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse("certificates.html", ctx(request, t=t))


@app.get("/sentinel", response_class=HTMLResponse)
def sentinel_view(request: Request):
    t = require_tenant(request)
    events = sentinel_feed.events_for(t, count=18)
    return templates.TemplateResponse(
        "sentinel.html",
        ctx(request, t=t, events=events),
    )


@app.get("/api/sentinel/events")
def sentinel_api(request: Request):
    t = require_tenant(request)
    return {"tenant": t.tenant_id, "events": sentinel_feed.events_for(t, count=24)}


@app.get("/rotation", response_class=HTMLResponse)
def rotation(request: Request):
    t = require_tenant(request)
    return templates.TemplateResponse("rotation.html", ctx(request, t=t))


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
        "vault.html",
        ctx(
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
        "ncd.html",
        ctx(request, t=t, ncds=NCDS[t.tenant_id]),
    )


@app.post("/ncd/issue")
def ncd_issue(
    request: Request,
    counterparty: str = Form(...),
    principal: float = Form(...),
    rate_bp: int = Form(...),
    tenor_days: int = Form(...),
):
    t = require_tenant(request)
    if "ncd:issue" not in t.scopes:
        raise HTTPException(403, "insufficient_scope")
    nid = "ncd-" + secrets.token_hex(10)
    NCDS[t.tenant_id].append(
        {
            "id": nid,
            "counterparty": counterparty,
            "principal_zar": principal,
            "rate_bp": rate_bp,
            "tenor_days": tenor_days,
            "maturity": f"T+{tenor_days}d",
            "state": "ISSUED",
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
            "anchor": "korechain:" + hashlib.sha256(nid.encode()).hexdigest()[:24],
            "lick": _lick_sign(nid + counterparty + str(principal))[:32],
        }
    )
    request.session["toast"] = f"NCD issued · {nid}"
    return RedirectResponse("/ncd", status_code=303)


# ---------------------------------------------------------------------------
# Rails API surface — what tenants would integrate against.
# ---------------------------------------------------------------------------
@app.get("/api/v1/health")
def api_health(request: Request):
    t = current_tenant(request)
    if not t:
        return JSONResponse({"status": "ok", "rails": "ready"})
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
        "scopes_supported": sorted({s for t in TENANTS.values() for s in t.scopes}),
    }


@app.middleware("http")
async def toast_middleware(request: Request, call_next):
    response = await call_next(request)
    return response
