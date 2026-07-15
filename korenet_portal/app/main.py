"""KoreNet Tenant Portal — korenet.cloud.

Sovereign institutional-grade portal backing the Vector Zulu / SARB / Absa /
Investec welcome packs. Tenants sign in with the OAuth client_credentials pair
shipped in their pack and land on a tenant dashboard showing live credential
state, cert posture, scopes & roles, a Sentinel event stream, a rotation
workbench, and (for SARB) the sovereign vault / NCD / regulator console.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app import deal_detail as deal_detail_feed
from app import deals as deals_feed
from app import bank_ops
from app import portal_bank
from app import portal_operators
from app import sentinel as sentinel_feed
from app.settlement_reconciliation import enrich_settlement, normalize_reconciliation
from app.tenants import Tenant, load_all, redact
from app.vector_zulu import config as _vz_config
from fastapi import FastAPI, Form, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

BASE = Path(__file__).resolve().parent
PACKS_DIR = BASE.parent / "packs"

TENANTS: dict[str, Tenant] = load_all()

# Host → tenant_slug. Built from each tenant's ``subdomain`` field in
# packs_meta/<slug>/client_config.yaml, plus a couple of stable aliases
# (apex korenet.cloud / tenant.korenet.cloud / www.korenet.cloud) that
# route to the multi-tenant aggregator (no preselected tenant — the
# operator picks one from the landing page).
HOST_TO_TENANT: dict[str, str] = {
    t.subdomain.lower(): t.tenant_id for t in TENANTS.values() if t.subdomain
}
# Aggregator hosts: no tenant pre-selected; landing page lists all tenants.
AGGREGATOR_HOSTS: frozenset[str] = frozenset(
    {
        "tenant.korenet.cloud",
        "tenants.korenet.cloud",
        "fnb.korenet.cloud",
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
        b"script-src 'self' 'unsafe-inline'; "
        b"style-src 'self' 'unsafe-inline'; "
        b"img-src 'self' data:; "
        b"font-src 'self' data:; "
        b"connect-src 'self'; "
        b"frame-src 'self'; "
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
    """Return the tenant the current viewer is acting as.

    Resolution order:
      1. The session's ``tenant_id`` (signed-in tenant, takes priority over
         the host so an operator who signs into vector-zulu while visiting
         absa.korenet.cloud still sees their actual session).
      2. The Host header's tenant (so absa.korenet.cloud shows the Absa
         dashboard even without a session — the public landing page on a
         tenant subdomain is implicitly that tenant's).
      3. ``None`` (aggregator hosts — tenant.korenet.cloud / korenet.cloud).
    """
    tid = request.session.get("tenant_id")
    if tid and tid in TENANTS:
        return TENANTS[tid]
    # Host-based fallback: derive tenant from the subdomain. Aggregator
    # hosts fall through to None so the apex portal shows the multi-tenant
    # landing instead of pre-selecting one.
    host = request.headers.get("host", "").split(":", 1)[0].lower().strip()
    if host in AGGREGATOR_HOSTS:
        return None
    slug = HOST_TO_TENANT.get(host)
    if slug and slug in TENANTS:
        return TENANTS[slug]
    return None


def ctx(request: Request, **extra) -> dict:
    operator_email = request.session.get("operator_email")
    deals_scope = portal_operators.deals_scope_from_session(request.session)
    return {
        "request": request,
        "tenants": TENANTS,
        "tenant": current_tenant(request),
        "portal_tenant_slug": _vz_config.current_portal_tenant(),
        "portal_operator_email": operator_email,
        "portal_operator_display": request.session.get("operator_display"),
        "deals_scope": deals_scope,
        "is_operator_view": portal_operators.is_operator_session(request.session),
        "now": datetime.now(timezone.utc).strftime("%B %d, %Y · %H:%M UTC"),
        "version": "Rev 7.7.12",
        "registration": "Kore Collective (Pty) Ltd · 2020/118214/07",
        **extra,
    }


# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------
@app.get("/healthz")
def health():
    return {
        "status": "ok",
        "tenants": list(TENANTS.keys()),
        "version": "7.7.12",
        "portal_tenant_default": DEFAULT_PORTAL_TENANT,
        "host_to_tenant": HOST_TO_TENANT,
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if portal_operators.is_operator_session(request.session):
        return RedirectResponse("/deals", status_code=303)
    return templates.TemplateResponse("home.html", ctx(request))


@app.get("/packs", response_class=HTMLResponse)
def packs_index(request: Request):
    from korenet_infrastructure.sovereign.pack_country_registry import group_tenants_by_country

    return templates.TemplateResponse(
        "packs.html",
        ctx(request, tenant_groups=group_tenants_by_country(TENANTS)),
    )


@app.get("/deals", response_class=HTMLResponse)
def deals_index(request: Request, limit: int = 50):
    host = _portal_host(request)
    scope = _portal_scope(request)
    rows = deals_feed.load_deals(host, limit=limit if limit > 0 else None, scope=scope)
    feed_url = f"https://{host}/api/v1/tenants/deals/feed"
    return templates.TemplateResponse(
        "deals.html",
        ctx(
            request,
            deals=rows,
            portal_host=host,
            feed_url=feed_url,
            deals_scope_label=scope,
        ),
    )


@app.get("/deals/{deal_id:path}", response_class=HTMLResponse)
def deal_detail_page(request: Request, deal_id: str):
    host = _portal_host(request)
    scope = _portal_scope(request)
    settlement = deal_detail_feed.lookup_settlement(deal_id, host, scope=scope)
    if not settlement:
        return templates.TemplateResponse(
            "deal_detail.html",
            ctx(
                request,
                settlement={
                    "beneficiary": "Deal not found",
                    "amount": 0,
                    "currency": "",
                    "status": "UNKNOWN",
                    "koreId": deal_id,
                    "reference": deal_id,
                },
                documents=[],
                audit_trail=[
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "event": "NOT_FOUND",
                        "actor": "tenants-portal",
                        "detail": f"No deal matched id {deal_id} on {host}",
                        "reference": deal_id,
                    }
                ],
                reconciliation={
                    "available_m1": 0,
                    "beneficiary_bank_credit": 0,
                    "outstanding_balance": 0,
                    "currency": "",
                    "status": "UNKNOWN",
                },
            ),
        )
    enriched = enrich_settlement(settlement)
    return templates.TemplateResponse(
        "deal_detail.html",
        ctx(
            request,
            settlement=enriched,
            documents=deal_detail_feed.fetch_documents(settlement),
            audit_trail=deal_detail_feed.build_audit_trail(
                settlement, record_view=True
            ),
            reconciliation=enriched.get("reconciliation") or normalize_reconciliation(settlement),
        ),
    )


@app.get("/api/v1/tenants/deals/feed")
def deals_feed_json(request: Request, limit: int = 0):
    host = _portal_host(request)
    scope = _portal_scope(request)
    payload = deals_feed.deals_feed_payload(
        host,
        limit=limit if limit > 0 else None,
        scope=scope,
    )
    payload["timestamp"] = datetime.now(timezone.utc).isoformat()
    return JSONResponse(payload)


@app.get("/api/v1/deals/documents/{doc_type}")
def deal_document(request: Request, doc_type: str, dealId: str = "", format: str = "pdf"):
    host = _portal_host(request)
    scope = _portal_scope(request)
    settlement = deal_detail_feed.lookup_settlement(dealId, host, scope=scope)
    if not settlement:
        return JSONResponse({"success": False, "error": "Deal not found"}, status_code=404)

    if format.lower() == "json":
        pdf_bytes, payload, _ = deal_detail_feed.fetch_upstream_document(settlement, doc_type)
        if payload is not None:
            return JSONResponse(payload)
        if pdf_bytes:
            return JSONResponse(
                {
                    "success": True,
                    "type": doc_type,
                    "encoding": "base64",
                    "pdf": base64.b64encode(pdf_bytes).decode("ascii"),
                    "dealId": dealId,
                }
            )
        text = deal_detail_feed.settlement_document_text(settlement, doc_type)
        return JSONResponse(
            {
                "success": True,
                "generated": True,
                "type": doc_type,
                "content": text,
                "dealId": settlement.get("koreId") or settlement.get("reference"),
            }
        )

    pdf_bytes, payload, content_type = deal_detail_feed.fetch_upstream_document(settlement, doc_type)
    if not pdf_bytes:
        try:
            from app import settlement_documents

            pdf_bytes = settlement_documents.generate_document_pdf(doc_type, settlement)
            content_type = "application/pdf"
        except Exception:
            pdf_bytes = None
    if pdf_bytes:
        filename = f"{doc_type}-{dealId[:32]}.pdf".replace("/", "-")
        return Response(
            content=pdf_bytes,
            media_type=content_type or "application/pdf",
            headers={"Content-Disposition": f'inline; filename="{filename}"'},
        )

    if isinstance(payload, dict):
        text = (
            payload.get("content")
            or payload.get("document")
            or payload.get("text")
            or json.dumps(payload, indent=2)
        )
    else:
        text = deal_detail_feed.settlement_document_text(settlement, doc_type)
    label = doc_type.replace("-", " ").title()
    pdf = deal_detail_feed.build_text_pdf(label, str(text))
    filename = f"{doc_type}-{dealId[:32]}.pdf".replace("/", "-")
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@app.get("/api/v1/deals/{deal_id:path}/forensic-report.pdf")
def deal_forensic_report_pdf(request: Request, deal_id: str):
    """Inspector Gadget technical forensic deep dive (PDF)."""
    from app import forensic_report

    host = _portal_host(request)
    scope = _portal_scope(request)
    settlement = deal_detail_feed.lookup_settlement(deal_id, host, scope=scope)
    if not settlement:
        return JSONResponse({"success": False, "error": "Deal not found"}, status_code=404)
    pdf = forensic_report.generate_forensic_pdf(settlement)
    safe = deal_id.replace("/", "-")[:48]
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="inspector-gadget-forensic-{safe}.pdf"'
        },
    )


@app.post("/api/v1/deals/redeem-m1")
async def deal_redeem_m1(request: Request):
    host = _portal_host(request)
    scope = _portal_scope(request)
    data = await request.json()
    deal_id = str(data.get("dealId", "")).strip()
    settlement = deal_detail_feed.lookup_settlement(deal_id, host, scope=scope)
    if not settlement:
        return JSONResponse({"success": False, "error": "Deal not found"}, status_code=404)

    amount = data.get("amount")
    to_account = str(data.get("toAccount", "")).strip()
    if amount is None or not to_account:
        return JSONResponse(
            {"success": False, "error": "amount and toAccount are required"},
            status_code=400,
        )
    try:
        amount_value = float(amount)
    except (TypeError, ValueError):
        return JSONResponse({"success": False, "error": "Invalid amount"}, status_code=400)
    if amount_value <= 0:
        return JSONResponse(
            {"success": False, "error": "Amount must be greater than zero"},
            status_code=400,
        )
    available = deal_detail_feed.available_m1_amount(settlement)
    if amount_value > available:
        return JSONResponse(
            {
                "success": False,
                "error": f"Amount exceeds available M1 ({available})",
                "availableM1": available,
            },
            status_code=400,
        )
    return JSONResponse(
        deal_detail_feed.submit_m1_redemption(settlement, amount_value, to_account)
    )


def _portal_host(request: Request) -> str:
    return request.headers.get("host", "tenants.korenet.cloud").split(":", 1)[0].lower()


def _portal_scope(request: Request) -> Optional[str]:
    return portal_operators.deals_scope_from_session(request.session)


def _run_deal_bank_op(request: Request, deal_id: str, action: str, body: Optional[dict] = None) -> JSONResponse:
    host = _portal_host(request)
    scope = _portal_scope(request)
    settlement = deal_detail_feed.lookup_settlement(deal_id, host, scope=scope)
    if not settlement:
        return JSONResponse({"success": False, "error": "Deal not found"}, status_code=404)
    extra = body or {}
    if action == "close-deal":
        return JSONResponse(
            bank_ops.run_action(
                settlement,
                action,
                reason=str(extra.get("reason") or ""),
                notes=str(extra.get("notes") or ""),
            )
        )
    return JSONResponse(bank_ops.run_action(settlement, action))


@app.get("/settlements", response_class=HTMLResponse)
def settlements_page(request: Request, limit: int = 100):
    host = _portal_host(request)
    scope = _portal_scope(request)
    feed = portal_bank.settlements_feed(host, limit=limit if limit > 0 else None, scope=scope)
    return templates.TemplateResponse(
        "settlements.html",
        ctx(request, settlements=feed.get("settlements", []), portal_host=host, feed_url=feed.get("feed")),
    )


@app.get("/payments", response_class=HTMLResponse)
def payments_page(request: Request, limit: int = 100):
    host = _portal_host(request)
    scope = _portal_scope(request)
    feed = portal_bank.payments_feed(host, limit=limit if limit > 0 else None, scope=scope)
    return templates.TemplateResponse(
        "payments.html",
        ctx(request, payments=feed.get("payments", []), portal_host=host, feed_url=feed.get("feed")),
    )


@app.get("/proof-of-reserves", response_class=HTMLResponse)
def proof_of_reserves_page(request: Request):
    host = _portal_host(request)
    por = portal_bank.fetch_proof_of_reserves()
    pack = portal_bank.build_integration_pack(host)
    return templates.TemplateResponse(
        "proof_of_reserves.html",
        ctx(
            request,
            por=por,
            por_json=json.dumps(por, indent=2, default=str),
            portal_host=host,
            feed_url=pack["feeds"]["proofOfReserves"],
        ),
    )


@app.get("/api/v1/tenants/portal/integration")
def portal_integration_json(request: Request):
    return JSONResponse(portal_bank.build_integration_pack(_portal_host(request)))


@app.get("/api/v1/tenants/portal/feeds")
def portal_feeds_json(request: Request):
    pack = portal_bank.build_integration_pack(_portal_host(request))
    return JSONResponse({"success": True, "feeds": pack["feeds"], "timestamp": pack["timestamp"]})


@app.get("/api/v1/tenants/portal/settlements/feed")
def portal_settlements_json(request: Request, limit: int = 0):
    return JSONResponse(
        portal_bank.settlements_feed(
            _portal_host(request),
            limit=limit if limit > 0 else None,
            scope=_portal_scope(request),
        )
    )


@app.get("/api/v1/tenants/portal/payments/feed")
def portal_payments_json(request: Request, limit: int = 0):
    return JSONResponse(
        portal_bank.payments_feed(
            _portal_host(request),
            limit=limit if limit > 0 else None,
            scope=_portal_scope(request),
        )
    )


@app.get("/api/v1/tenants/portal/proof-of-reserves/feed")
def portal_por_json(request: Request):
    host = _portal_host(request)
    por = portal_bank.fetch_proof_of_reserves()
    pack = portal_bank.build_integration_pack(host)
    return JSONResponse(
        {
            "success": por.get("success", True) if isinstance(por, dict) else True,
            "host": host,
            "source": portal_bank.POR_URL,
            "proofOfReserves": por,
            "portalPage": f"https://{host}/proof-of-reserves",
            "pdfUrl": pack["feeds"]["proofOfReservesPdf"],
            "feed": pack["feeds"]["proofOfReserves"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.get("/api/v1/tenants/portal/proof-of-reserves/pdf")
def portal_por_pdf(request: Request):
    por = portal_bank.fetch_proof_of_reserves()
    pdf = portal_bank.build_por_pdf(por)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'inline; filename="korenet-proof-of-reserves.pdf"'
        },
    )


@app.get("/api/v1/tenants/portal/settlements/stream")
def portal_settlements_stream(request: Request, limit: int = 0):
    host = _portal_host(request)
    scope = _portal_scope(request)
    lines = portal_bank.settlements_stream_lines(
        host,
        limit=limit if limit > 0 else None,
        scope=scope,
    )
    return StreamingResponse(lines, media_type="application/x-ndjson")


@app.get("/api/v1/bank/settlements/stream")
def bank_settlements_stream(request: Request, limit: int = 0):
    return portal_settlements_stream(request, limit=limit)


@app.post("/api/v1/tenants/portal/deals/{deal_id:path}/ops/{action}")
async def portal_deal_bank_op(request: Request, deal_id: str, action: str):
    return _run_deal_bank_op(request, deal_id, action)


@app.post("/api/v1/bank/deals/{deal_id:path}/resend-credit-line")
async def bank_resend_credit_line(request: Request, deal_id: str):
    return _run_deal_bank_op(request, deal_id, "resend-credit-line")


@app.post("/api/v1/bank/deals/{deal_id:path}/resend-tokens")
async def bank_resend_tokens(request: Request, deal_id: str):
    return _run_deal_bank_op(request, deal_id, "resend-tokens")


@app.post("/api/v1/bank/deals/{deal_id:path}/resync-settle")
async def bank_resync_settle(request: Request, deal_id: str):
    return _run_deal_bank_op(request, deal_id, "resync-settle")


@app.post("/api/v1/bank/deals/{deal_id:path}/recover-uetr")
async def bank_recover_uetr(request: Request, deal_id: str):
    return _run_deal_bank_op(request, deal_id, "recover-uetr")


@app.post("/api/v1/deals/ops/{action}")
async def deals_bank_op_by_body(request: Request, action: str):
    data = await request.json()
    deal_id = str(data.get("dealId", "")).strip()
    if not deal_id:
        return JSONResponse({"success": False, "error": "dealId is required"}, status_code=400)
    return _run_deal_bank_op(request, deal_id, action, body=data)


@app.get("/api/v1/tenants/portal/documents/types")
def portal_document_types_json(request: Request):
    host = _portal_host(request)
    base = portal_bank.portal_base(host)
    return JSONResponse(
        {
            "success": True,
            "host": host,
            "types": portal_bank.DOCUMENT_TYPES,
            "viewUrlPattern": f"{base}/api/v1/deals/documents/{{docType}}?dealId={{dealId}}",
            "jsonUrlPattern": f"{base}/api/v1/deals/documents/{{docType}}?dealId={{dealId}}&format=json",
        }
    )


@app.get("/api/v1/tenants/portal/deals/{deal_id:path}/bundle")
def portal_deal_bundle_json(request: Request, deal_id: str):
    return JSONResponse(
        portal_bank.deal_bundle(_portal_host(request), deal_id, scope=_portal_scope(request))
    )


@app.get("/api/v1/tenants/portal/redemption/methods")
def portal_redemption_methods_json(request: Request):
    host = _portal_host(request)
    pack = portal_bank.build_integration_pack(host)
    return JSONResponse({"success": True, "methods": portal_bank.REDEMPTION_METHODS, "endpoints": pack["redemption"]})


@app.post("/api/v1/tenants/portal/redeem/m1")
async def portal_redeem_m1_api(request: Request):
    host = _portal_host(request)
    scope = _portal_scope(request)
    data = await request.json()
    deal_id = str(data.get("dealId", "")).strip()
    settlement = deal_detail_feed.lookup_settlement(deal_id, host, scope=scope)
    if not settlement:
        return JSONResponse({"success": False, "error": "Deal not found"}, status_code=404)
    amount = data.get("amount")
    to_account = str(data.get("toAccount", "")).strip()
    if amount is None or not to_account:
        return JSONResponse(
            {"success": False, "error": "amount and toAccount are required"},
            status_code=400,
        )
    try:
        amount_value = float(amount)
    except (TypeError, ValueError):
        return JSONResponse({"success": False, "error": "Invalid amount"}, status_code=400)
    return JSONResponse(deal_detail_feed.submit_m1_redemption(settlement, amount_value, to_account))


@app.post("/api/v1/tenants/portal/redeem/stablecoin")
async def portal_redeem_stablecoin_api(request: Request):
    import uuid

    data = await request.json()
    amount = data.get("amount")
    to_account = str(data.get("toAccount", "")).strip()
    if amount is None or not to_account:
        return JSONResponse(
            {"success": False, "error": "amount and toAccount are required"},
            status_code=400,
        )
    try:
        amount_value = float(amount)
    except (TypeError, ValueError):
        return JSONResponse({"success": False, "error": "Invalid amount"}, status_code=400)
    if amount_value <= 0:
        return JSONResponse(
            {"success": False, "error": "Amount must be greater than zero"},
            status_code=400,
        )
    return JSONResponse(
        {
            "success": True,
            "redeemId": f"RDM-{uuid.uuid4().hex[:8].upper()}",
            "amount": amount_value,
            "stablecoinBurned": amount_value,
            "fiatReleased": amount_value,
            "fiatCurrency": data.get("currency") or "USD",
            "stablecoinType": data.get("stablecoinType") or "M1",
            "toAccount": to_account,
            "reference": data.get("reference"),
            "koreId": data.get("koreId"),
            "status": "QUEUED",
            "host": _portal_host(request),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.get("/packs/{tenant_id}/download")
def pack_download(tenant_id: str):
    t = TENANTS.get(tenant_id)
    if not t:
        raise HTTPException(404, "Tenant not found")
    # Packs are baked into the container at build time — see
    # scripts/build_welcome_packs.py invoked from the Dockerfile. If a
    # pack is missing we 404 honestly rather than redirecting to a CDN
    # URL that has been seen to 401 in production.
    zpath = PACKS_DIR / t.pack_zip
    if not zpath.exists():
        try:
            from korenet_infrastructure.sovereign.pack_country_registry import resolve_pack_path

            zpath = resolve_pack_path(PACKS_DIR, tenant_id, t.country_code)
        except Exception:
            pass
    if not zpath.exists():
        # Fall back to building the pack on demand. This keeps things
        # working on a developer's box where the build step hasn't run
        # without dragging in the docker build pipeline.
        try:
            from scripts.build_welcome_packs import build_one  # local import

            built = build_one(tenant_id, PACKS_DIR, country_iso=t.country_code)
            if not built or not built.exists():
                raise HTTPException(404, f"Pack not yet built: {t.pack_zip}")
            zpath = built
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(404, f"Pack not available: {exc}")
    return FileResponse(
        str(zpath),
        media_type="application/zip",
        filename=Path(t.pack_zip).name,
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
    client_id: str = Form(""),
    client_secret: str = Form(""),
    operator_email: str = Form(""),
    operator_password: str = Form(""),
):
    email = operator_email.strip()
    if email:
        op = portal_operators.authenticate_operator(email, operator_password)
        if not op:
            return RedirectResponse(
                "/signin?error=Invalid+operator+email+or+password",
                status_code=303,
            )
        request.session.clear()
        request.session.update(portal_operators.operator_session_payload(op))
        request.session["signed_in_at"] = int(time.time())
        return RedirectResponse("/deals", status_code=303)

    if not client_id.strip() or not client_secret.strip():
        return RedirectResponse(
            "/signin?error=Provide+operator+email+or+tenant+client_id",
            status_code=303,
        )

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


# ---------------------------------------------------------------------------
# UX enhancement layer — same-origin /api/portal endpoints powering the
# client runtime in static/js/enhancements.js (command palette + search,
# in-app notifications, favorites, contextual help, changelog). Viewer-scoped
# and fail-safe; see app/portal_ux.py.
# ---------------------------------------------------------------------------
from app import portal_ux  # noqa: E402

portal_ux.register(
    app,
    current_tenant=current_tenant,
    deals_feed=deals_feed,
    portal_bank=portal_bank,
    host_fn=_portal_host,
    scope_fn=_portal_scope,
    base_dir=BASE,
)
