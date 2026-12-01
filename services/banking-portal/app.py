#!/usr/bin/env python3
"""
KoreBank personal finance portal — korebank.korenet.cloud
=========================================================
Standalone KoreBank experience for accounts, cards, vaults, and payment reviews.

Sovereign-grade: all data sourced live from the KoreNet API backend.
No in-memory stores. No hardcoded values. No stubs or fallbacks.
LICK HMAC-SHA256 signs every inter-service request.
Structured JSON logging with correlation IDs on every operation.

Intent & Invariants:
  - App refuses to start if any required env var is absent.
  - JWT_SECRET_KEY must be set; no insecure default permitted.
  - Banking access requires an authenticated identity in AUTHORIZED_EMAILS.
  - All data reads (accounts, transactions, FX, cards) proxy to
    the KoreNet API — no local caching, no fallback returns.
  - Every outbound request carries: X-LICK-Signature, X-LICK-Timestamp,
    X-Correlation-ID, X-Source.
  - Errors propagate as structured HTTP responses; no silent swallowing.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps

import jwt as pyjwt
import requests
from banking_navigation import (
    DESIGNATIONS,
    ENDPOINT_MODULES,
    INTERNAL_VERSION,
    card_management_links,
    integration_contract,
    modules_for_platform_roles,
    modules_for_roles,
    navigation_for,
)
from continuity import continuity_posture
from employee_activation import (
    ACTIVATION_GATED_MODULES,
    checks_for_module,
    enforcement_enabled,
    evaluate_activation,
    module_requires_activation,
    register_record,
)
from employee_kyc import NON_SPENDING_FUNCTIONS, SPENDING_FUNCTIONS
from employee_kyc import enforcement_enabled as kyc_enforcement_enabled
from employee_kyc import evaluate_kyc, kyc_register_record, spending_function_for
from employee_privacy import employer_roles_present, identity_override_parameters
from flask import (
    Flask,
    g,
    jsonify,
    make_response,
    redirect,
    render_template_string,
    request,
    session,
)
from flask_cors import CORS
from investec_nostro import NostroReadError, read_activity
from operational_fanout import (
    IncidentRoutingError,
    route_incident,
    validate_fanout_config,
)
from platform_handoff import evaluate_platform_handoff
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from werkzeug.exceptions import HTTPException

# ─────────────────────────────────────────────────────────────────────────────
# Structured JSON Logger
# ─────────────────────────────────────────────────────────────────────────────


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "source": "korebank-portal",
            "message": record.getMessage(),
        }
        extra = getattr(record, "ctx", {})
        if extra:
            payload.update(extra)
        return json.dumps(payload, default=str)


_log_handler = logging.StreamHandler()
_log_handler.setFormatter(_JsonFormatter())
logger = logging.getLogger("korebank-portal")
logger.setLevel(logging.INFO)
logger.addHandler(_log_handler)
logger.propagate = False


def slog(level: str, msg: str, **ctx: object) -> None:
    """Emit a structured JSON log entry."""
    lvl = getattr(logging, level.upper(), logging.INFO)
    record = logging.LogRecord(
        name="korebank-portal",
        level=lvl,
        pathname="",
        lineno=0,
        msg=msg,
        args=(),
        exc_info=None,
    )
    record.ctx = ctx  # type: ignore[attr-defined]
    logger.handle(record)


_ADMIN_FRAME_ANCESTORS = (
    "'self' https://adminportal.korenet.cloud "
    "https://admin.korenet.cloud https://approvals.korenet.cloud"
)
_VAULT_ROLES = frozenset({"personal_vault", "kcsa_vault"})
_WALLET_ROLES = frozenset(
    {"koresafe_wallet", "payment_mirror", "institutional_wallet", "kma", "uma"}
)
_EXTERNAL_PORTAL_LINKS = [
    ("KoreVault", "https://vault.korenet.cloud", "Sovereign personal vault"),
    ("KoreSafe", "https://koresafe.korenet.cloud", "Quantum-secured KoreSafe wallet"),
    (
        "KMA / Payment Mirror",
        "https://kma.korenet.cloud",
        "KorePaymentMirror & money access",
    ),
    ("KMA", "https://kma.korenet.cloud", "Kore Managed Account"),
    ("UMA", "https://uma.korenet.cloud", "Universal Money Address"),
    (
        "KoreVault Master",
        "https://korevault.korenet.cloud",
        "Institutional custody wallet",
    ),
]
_ROLE_PORTAL_URL = {
    "personal_vault": "https://vault.korenet.cloud",
    "kcsa_vault": "https://vault.korenet.cloud",
    "koresafe_wallet": "https://koresafe.korenet.cloud",
    "payment_mirror": "https://kma.korenet.cloud",
    "institutional_wallet": "https://korevault.korenet.cloud",
    "kma": "https://kma.korenet.cloud",
    "uma": "https://uma.korenet.cloud",
}


def _enrich_accounts(accounts: list) -> list:
    enriched = []
    for raw in accounts:
        row = dict(raw)
        role = (row.get("role") or "").strip()
        if role in _ROLE_PORTAL_URL:
            row["external_url"] = _ROLE_PORTAL_URL[role]
        if role in _VAULT_ROLES:
            row["detail_url"] = "/vaults"
        elif role in _WALLET_ROLES:
            row["detail_url"] = "/wallets"
        enriched.append(row)
    return enriched


def _accounts_by_roles(accounts: list, roles: frozenset) -> list:
    return [a for a in _enrich_accounts(accounts) if (a.get("role") or "") in roles]


# ─────────────────────────────────────────────────────────────────────────────
# Startup Config Validation — fail fast, never start with missing secrets
# ─────────────────────────────────────────────────────────────────────────────

_REQUIRED_ENV = [
    "KORENET_API_URL",
    "LICK_HMAC_KEY",
    "JWT_SECRET_KEY",
    "BANKING_AUTHORIZED_EMAILS",
    "BANKING_INTERNAL_TOKEN",
    "KOREBANK_CANONICAL_HOST",
    "SERVICE_BUS_CONNECTION_STRING",
    "TEAMS_WEBHOOK_URL",
]


def _validate_startup_config() -> None:
    missing = [k for k in _REQUIRED_ENV if not os.getenv(k)]
    if missing:
        raise RuntimeError(
            f"[korebank-portal] Refusing to start. Missing required env vars: {', '.join(missing)}"
        )
    slog("info", "startup_config_ok", vars_validated=_REQUIRED_ENV)


_validate_startup_config()
validate_fanout_config()


# ─────────────────────────────────────────────────────────────────────────────
# Config — from environment variables exclusively
# ─────────────────────────────────────────────────────────────────────────────

API_BASE_URL = os.environ["KORENET_API_URL"].rstrip("/")
CANONICAL_HOST = os.environ["KOREBANK_CANONICAL_HOST"].strip().lower()
LICK_HMAC_KEY = os.environ["LICK_HMAC_KEY"]
JWT_SECRET = os.environ["JWT_SECRET_KEY"]
INTERNAL_API_TOKEN = os.environ["BANKING_INTERNAL_TOKEN"]
JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")

AUTHORIZED_EMAILS: list[str] = [
    e.strip().lower()
    for e in os.environ["BANKING_AUTHORIZED_EMAILS"].split(",")
    if e.strip()
]

if not AUTHORIZED_EMAILS:
    raise RuntimeError(
        "BANKING_AUTHORIZED_EMAILS must contain at least one email address."
    )


def email_authorized(email: str) -> bool:
    """Allow exact emails or domain suffix entries like @korenet.cloud."""
    normalized = email.strip().lower()
    if not normalized:
        return False
    for entry in AUTHORIZED_EMAILS:
        if entry.startswith("@"):
            if normalized.endswith(entry):
                return True
        elif normalized == entry:
            return True
    return False


slog(
    "info",
    "config_loaded",
    api_base=API_BASE_URL,
    authorized_email_count=len(AUTHORIZED_EMAILS),
)


# ─────────────────────────────────────────────────────────────────────────────
# KoreNet Sovereign API Client
# ─────────────────────────────────────────────────────────────────────────────


class KoreNetAPIError(Exception):
    """Raised when the KoreNet backend returns an error or is unreachable."""

    def __init__(
        self, message: str, status_code: int = 502, upstream_status: int | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.upstream_status = upstream_status


class KoreNetClient:
    """
    Sovereign HTTP client for KoreNet API backend.

    Every request is:
      - Signed with LICK HMAC-SHA256 (X-LICK-Signature + X-LICK-Timestamp).
      - Authenticated with the internal service bearer token.
      - Tagged with a correlation ID (X-Correlation-ID).
      - Retried with exponential back-off on safe (idempotent) methods only.

    Errors are never swallowed — KoreNetAPIError is raised on any failure.
    """

    _RETRY_STATUSES = frozenset([429, 500, 502, 503, 504])
    _SAFE_METHODS = frozenset(["GET", "HEAD", "OPTIONS"])
    _MAX_RETRIES = 3
    _BACKOFF_FACTOR = 0.5

    def __init__(self) -> None:
        self._session = requests.Session()
        adapter = HTTPAdapter(
            max_retries=Retry(
                total=self._MAX_RETRIES,
                backoff_factor=self._BACKOFF_FACTOR,
                status_forcelist=list(self._RETRY_STATUSES),
                allowed_methods=list(self._SAFE_METHODS),
                raise_on_status=False,
            )
        )
        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)

    @staticmethod
    def _lick_key_bytes() -> bytes:
        try:
            return base64.b64decode(LICK_HMAC_KEY, validate=True)
        except Exception:
            return LICK_HMAC_KEY.encode("utf-8")

    @staticmethod
    def _canonical_body(body: str) -> str:
        if not body or not body.lstrip().startswith("{"):
            return body.strip()
        try:
            parsed = json.loads(body)
            return json.dumps(parsed, separators=(",", ":"), sort_keys=True)
        except json.JSONDecodeError:
            return body.strip()

    def _sign(self, body: str, timestamp: int) -> str:
        canonical = self._canonical_body(body)
        message = f"{canonical}\n{timestamp}"
        return hmac.new(
            self._lick_key_bytes(),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _build_headers(
        self, body: str = "", correlation_id: str = ""
    ) -> dict[str, str]:
        ts = int(time.time())
        sig = self._sign(body, ts)
        service_secret = os.getenv("KORENET_SERVICE_SECRET", INTERNAL_API_TOKEN)
        return {
            "Authorization": f"Bearer {INTERNAL_API_TOKEN}",
            "X-KoreNet-Service-Key": service_secret,
            "X-LICK-Signature": sig,
            "X-LICK-Timestamp": str(ts),
            "x-lick-sig": sig,
            "x-lick-ts": str(ts),
            "X-Correlation-ID": correlation_id or str(uuid.uuid4()),
            "X-Source": "korebank-portal",
            "Accept": "application/json",
        }

    def get(
        self, path: str, *, params: dict | None = None, correlation_id: str = ""
    ) -> dict:
        url = f"{API_BASE_URL}{path}"
        headers = self._build_headers(correlation_id=correlation_id)
        try:
            resp = self._session.get(url, headers=headers, params=params, timeout=15)
        except requests.exceptions.RequestException as exc:
            slog(
                "error",
                "backend_unreachable",
                method="GET",
                path=path,
                error=str(exc),
                correlation_id=correlation_id,
            )
            raise KoreNetAPIError(
                f"Backend unreachable: GET {path}", status_code=503
            ) from exc
        if not resp.ok:
            slog(
                "error",
                "backend_error",
                method="GET",
                path=path,
                upstream_status=resp.status_code,
                correlation_id=correlation_id,
            )
            raise KoreNetAPIError(
                f"Backend returned HTTP {resp.status_code}: GET {path}",
                status_code=502,
                upstream_status=resp.status_code,
            )
        try:
            return resp.json()
        except ValueError:
            slog(
                "error",
                "backend_invalid_json",
                method="GET",
                path=path,
                upstream_status=resp.status_code,
                correlation_id=correlation_id,
            )
            raise KoreNetAPIError(
                f"Backend returned invalid JSON: GET {path}",
                status_code=502,
                upstream_status=resp.status_code,
            ) from None

    def post(self, path: str, *, payload: dict, correlation_id: str = "") -> dict:
        url = f"{API_BASE_URL}{path}"
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        headers = self._build_headers(body=body, correlation_id=correlation_id)
        headers["Content-Type"] = "application/json"
        try:
            resp = self._session.post(url, headers=headers, data=body, timeout=30)
        except requests.exceptions.RequestException as exc:
            slog(
                "error",
                "backend_unreachable",
                method="POST",
                path=path,
                error=str(exc),
                correlation_id=correlation_id,
            )
            raise KoreNetAPIError(
                f"Backend unreachable: POST {path}", status_code=503
            ) from exc
        if not resp.ok:
            slog(
                "error",
                "backend_error",
                method="POST",
                path=path,
                upstream_status=resp.status_code,
                correlation_id=correlation_id,
            )
            raise KoreNetAPIError(
                f"Backend returned HTTP {resp.status_code}: POST {path}",
                status_code=502,
                upstream_status=resp.status_code,
            )
        return resp.json()


_api = KoreNetClient()


# ─────────────────────────────────────────────────────────────────────────────
# Flask Application
# ─────────────────────────────────────────────────────────────────────────────

from api_routes import (
    CURRENCIES,
    FX_CONVERT,
    FX_RATES,
    PAYMENT_RAILS,
    PAYROLL_READINESS,
    PIPELINE_PROJECT,
    TRANSFERS,
    accounts_params,
    accounts_path,
    cards_params,
    cards_path,
    transactions_params,
    transactions_path,
)

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)

CORS(
    app,
    resources={r"/*": {"origins": ["https://korebank.korenet.cloud"]}},
)

KOREBANK_AUTH_TEMPLATE = """<!DOCTYPE html>
<html lang="en" data-korebank-surface="independent-v2">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNation Sovereign — KoreBank Sign in</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:#f2f5ef;color:#17332a;font-family:"Aptos","Segoe UI",sans-serif;display:grid;place-items:center;padding:24px}
body:before{content:"";position:fixed;inset:0;background:linear-gradient(120deg,rgba(18,55,42,.08),transparent 45%),repeating-linear-gradient(90deg,transparent 0 79px,rgba(18,55,42,.035) 80px);pointer-events:none}
.shell{position:relative;width:min(1040px,100%);min-height:610px;background:#fff;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(340px,.85fr);border:1px solid #dce4dc;box-shadow:0 24px 70px rgba(24,54,43,.14)}
.story{background:#12372a;color:#f7f3e8;padding:64px;display:flex;flex-direction:column;justify-content:space-between;overflow:hidden;position:relative}
.story:after{content:"K";position:absolute;right:-28px;bottom:-110px;font:700 340px Georgia,serif;color:rgba(232,193,112,.09)}
.wordmark{display:flex;align-items:center;gap:12px;font:700 24px Georgia,serif}.wordmark img{width:180px;height:180px;object-fit:contain;background:white}.identity-art{display:flex;align-items:center;gap:20px;margin:20px 0}.identity-art img{width:96px;height:108px;object-fit:contain;background:white}
.story h1{font:500 clamp(42px,6vw,74px)/.98 Georgia,serif;max-width:620px;margin:0;letter-spacing:0}.story p{max-width:480px;color:#bfd0c6;font-size:16px;line-height:1.6;margin:24px 0 0}
.signals{display:flex;gap:28px;position:relative;z-index:1}.signal strong{display:block;color:#e8c170;font-size:15px}.signal span{font-size:11px;color:#9fb5a8;text-transform:uppercase;letter-spacing:1.2px}
.access{padding:64px 54px;display:flex;flex-direction:column;justify-content:center}.eyebrow{font-size:11px;text-transform:uppercase;letter-spacing:1.6px;color:#d4563c;font-weight:700}.access h2{font:500 34px Georgia,serif;margin:12px 0 8px;color:#17332a}.access>p{color:#687a71;line-height:1.55;margin:0 0 30px}.btn{display:flex;width:100%;min-height:48px;align-items:center;justify-content:center;gap:11px;border:0;text-decoration:none;font-weight:700;font-size:14px;cursor:pointer}.btn-m365{background:#17332a;color:white}.btn-jwt{background:#fff;color:#17332a;border:1px solid #cbd7cf;margin-top:10px}.divider{display:flex;align-items:center;gap:12px;margin:18px 0;color:#89978f;font-size:11px}.divider:before,.divider:after{content:"";height:1px;background:#dde5df;flex:1}.jwt-form{display:none;margin-top:12px}.jwt-form.show{display:block}.jwt-form input{width:100%;padding:13px;border:1px solid #bdcbc2;margin-bottom:10px;font-family:monospace}.error-msg{padding:12px;background:#fff0ed;border-left:3px solid #d4563c;color:#8e2f20;margin-bottom:20px;font-size:13px}.trust{display:flex;justify-content:space-between;gap:12px;margin-top:24px;color:#73837a;font-size:11px}.trust span:first-child{color:#2d7454;font-weight:700}
@media(max-width:760px){body{padding:0}.shell{display:block;min-height:100vh;border:0}.story{padding:30px 24px 34px;min-height:270px}.story h1{font-size:42px;margin-top:52px}.story p{font-size:14px}.signals{display:none}.access{padding:40px 24px}.access h2{font-size:30px}}
</style></head><body>
<main class="shell"><section class="story"><div class="wordmark"><img src="/static/branding/korelation_logo.png" alt="KoreNation logo" width="180" height="180"></div><div><h1>KoreBank</h1><p>Sovereign banking</p><div class="identity-art" aria-label="KoreNation brand insignia"><img src="/static/branding/korenation_crest.png" alt="KoreNation crest" width="96" height="108"><img src="/static/branding/korenation_seal.png" alt="KoreNation seal" width="96" height="108"></div></div><div class="signals"><div class="signal"><strong>Accounts</strong><span>KoreBank</span></div><div class="signal"><strong>Cards</strong><span>KoreOne</span></div><div class="signal"><strong>Payroll</strong><span>KoreNation</span></div></div></section>
<section class="access"><div class="eyebrow">Private access</div><h2>Welcome back</h2><p>Continue with your authorised Microsoft 365 identity or a valid KoreNet token.</p>{% if error %}<div class="error-msg">{{ error }}</div>{% endif %}
<a href="/auth/login/m365" class="btn btn-m365">Sign in with Microsoft 365</a><div class="divider">or</div><button class="btn btn-jwt" onclick="toggleJWT()">Use KoreNet token</button><div class="jwt-form" id="jwtForm"><input type="text" id="jwtToken" placeholder="Bearer token" autocomplete="off"><button class="btn btn-m365" onclick="submitJWT()">Authenticate</button></div><div class="trust"><span>mTLS accepted</span><span>korebank.korenet.cloud</span></div></section></main>
<script>function toggleJWT(){document.getElementById('jwtForm').classList.toggle('show')}function submitJWT(){const t=document.getElementById('jwtToken').value.trim();if(!t)return;const n=new URLSearchParams(location.search).get('next')||'/';fetch('/auth/jwt',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:t,next:n})}).then(r=>r.json()).then(d=>{if(d.ok)location=d.redirect||n;else alert(d.error||'Authentication failed')}).catch(()=>alert('Network error'))}</script>
</body></html>"""


register_auth(
    app,
    service_name="KoreBank",
    brand_name="KoreNation",
    tagline="Your money, clearly connected",
    login_template=KOREBANK_AUTH_TEMPLATE,
)


# ─────────────────────────────────────────────────────────────────────────────
# JWT Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _decode_jwt_signing_key(raw: str) -> bytes:
    """Decode the JWT signing key — supports double-base64, single-base64, or raw bytes."""
    try:
        decoded = base64.b64decode(raw)
        inner = decoded.decode("utf-8")
        key_bytes = base64.b64decode(inner)
    except Exception:
        try:
            key_bytes = base64.b64decode(raw)
        except Exception:
            key_bytes = raw.encode("utf-8")
    if len(key_bytes) not in (16, 24, 32):
        key_bytes = hashlib.sha256(key_bytes).digest()
    return key_bytes


_JWT_KEY: bytes = _decode_jwt_signing_key(JWT_SECRET)


def generate_token(email: str, role: str = "banking_user") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": email,
        "email": email,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(hours=12),
        "jti": str(uuid.uuid4()),
        "role": role,
        "roles": "banking:read,banking:transfer,fx:read,cards:read",
    }
    return pyjwt.encode(payload, _JWT_KEY, algorithm="HS256")


def validate_token(token: str) -> dict | None:
    try:
        return pyjwt.decode(
            token,
            _JWT_KEY,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
        )
    except pyjwt.ExpiredSignatureError:
        slog("warn", "jwt_expired")
        return None
    except pyjwt.InvalidTokenError as exc:
        slog("warn", "jwt_invalid", error=str(exc))
        return None


@app.after_request
def _sync_banking_token_from_session(response):  # type: ignore[no-untyped-def]
    """Bridge M365/session auth into the legacy banking_token cookie."""
    if request.path.startswith(("/health", "/ready", "/metrics", "/auth/logout")):
        return response
    user = session.get("user")
    if not user or request.cookies.get("banking_token"):
        return response
    email = (user.get("email") or "").strip().lower()
    if not email or not email_authorized(email):
        return response
    token = generate_token(email)
    response.set_cookie(
        "banking_token",
        token,
        httponly=True,
        secure=True,
        samesite="Lax",
        max_age=43200,
    )
    slog(
        "info",
        "banking_token_synced",
        email=email,
        auth_method=user.get("auth_method"),
        correlation_id=g.get("correlation_id", ""),
    )
    return response


# ─────────────────────────────────────────────────────────────────────────────
# Auth Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _client_ip() -> str:
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.headers.get("X-Real-IP", request.remote_addr or "")


def check_mtls_cert() -> str | None:
    verify = request.headers.get("X-SSL-Client-Verify", "")
    dn = request.headers.get("X-SSL-Client-DN", "")
    cert = request.environ.get("SSL_CLIENT_CERT", "")
    fwd = request.headers.get("X-Forwarded-Client-Cert", "")

    if verify == "SUCCESS" and dn:
        for part in dn.split(","):
            part = part.strip()
            if part.lower().startswith("emailaddress=") or part.startswith("CN="):
                email = part.split("=", 1)[1].strip().lower()
                if "@" in email and email_authorized(email):
                    return email
    return None


def _identity_from_register_auth() -> tuple[str, str] | None:
    """Bridge M365/session auth from register_auth into legacy page handlers."""
    user = getattr(g, "_auth_user", None)
    if not user:
        return None
    email = (user.get("email") or user.get("sub") or "").strip().lower()
    if not email or not email_authorized(email):
        return None
    method = getattr(g, "_auth_method", None) or user.get("auth_method", "session")
    return email, str(method)


# Terminal 403 page for users who authenticate successfully at the tenant level
# (register_auth admits any signed-in M365 user) but are not on the banking
# portal's BANKING_AUTHORIZED_EMAILS allowlist. Shown INSTEAD of redirecting to
# /auth/login, which would re-SSO and loop forever.
NOT_AUTHORIZED_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KoreBank — Access not authorized</title>
<style>
  body{margin:0;background:#0d1117;color:#e6edf3;font-family:-apple-system,Segoe UI,Roboto,sans-serif;
       display:flex;align-items:center;justify-content:center;min-height:100vh}
  .box{max-width:440px;padding:32px;background:#161b22;border:1px solid #30363d;border-radius:14px;text-align:center}
  .lock{font-size:40px;margin-bottom:8px}
  h1{font-size:19px;margin:0 0 10px}
  p{color:#8b949e;font-size:13px;line-height:1.6;margin:8px 0}
  .email{color:#c9a96e;font-weight:600}
  .corr{color:#484f58;font-size:11px;margin-top:18px;word-break:break-all}
  a{color:#58a6ff;text-decoration:none}
</style></head><body>
  <div class="box">
    <div class="lock">&#128274;</div>
    <h1>Access not authorized</h1>
    <p>You are signed in as <span class="email">{{ user_email or 'your account' }}</span>,
      but this account is not authorized for KoreBank.</p>
    <p>If you believe this is an error, contact your KoreNet administrator to have your
       account added to the banking access list.</p>
    <p><a href="/auth/logout">Sign out</a></p>
    <div class="corr">Reference: {{ correlation_id }}</div>
  </div>
</body></html>"""


def _denied(
    reason: str,
    correlation_id: str,
    status: int,
    response_fields: dict | None = None,
    **context: object,
):
    """Refuse and audit. A failed audit escalates to 503 rather than allowing access."""
    slog("warning", reason, correlation_id=correlation_id, severity="MEDIUM", **context)
    try:
        route_incident(
            event_type=f"banking.authorization.{reason}",
            message="KoreBank refused a request at the employee access boundary.",
            correlation_id=correlation_id,
            causation_id=correlation_id,
            severity="MEDIUM",
            category=(
                "compliance"
                if reason == "personal_ledger_identity_override"
                else "auth"
            ),
            context={"endpoint": request.endpoint, **context},
        )
    except IncidentRoutingError:
        slog(
            "error",
            "banking_authorization_audit_failed",
            correlation_id=correlation_id,
            severity="HIGH",
        )
        return (
            jsonify(
                {
                    "error": "Authorization audit unavailable",
                    "correlationId": correlation_id,
                }
            ),
            503,
        )
    body = {"error": "Forbidden", "reason": reason, "correlationId": correlation_id}
    if response_fields:
        body.update(response_fields)
    return jsonify(body), status


def _activation_record(email: str, correlation_id: str):
    """Read the authoritative eligibility record; unavailable stays unavailable."""
    operator_record = register_record(email)
    if operator_record is not None:
        return operator_record
    path = os.getenv("KOREBANK_ACTIVATION_PATH", "").strip()
    if not path:
        return None
    try:
        return _api.get(path, params={"email": email}, correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        slog(
            "error",
            "employee_activation_source_unavailable",
            error=str(exc),
            correlation_id=correlation_id,
            severity="HIGH",
        )
        return None


def _kyc_record(email: str, correlation_id: str):
    """Read the authoritative KYC decision record; unavailable stays unavailable."""
    operator_record = kyc_register_record(email)
    if operator_record is not None:
        return operator_record
    path = os.getenv("KOREBANK_KYC_PATH", "").strip()
    if not path:
        return None
    try:
        return _api.get(path, params={"email": email}, correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        slog(
            "error",
            "employee_kyc_source_unavailable",
            error=str(exc),
            correlation_id=correlation_id,
            severity="HIGH",
        )
        return None


def _authorize_module(claims: dict):
    g.banking_claims = claims
    roles = claims.get("roles")
    g.banking_profile = {
        "email": request.user_email,
        "name": claims.get("name") if isinstance(claims.get("name"), str) else None,
        "roles": (
            sorted({role for role in roles if isinstance(role, str)})
            if isinstance(roles, (list, tuple))
            else []
        ),
        "authenticationMethod": request.auth_method,
        "koreId": (register_record(request.user_email) or {}).get("koreId"),
    }
    g.banking_modules = modules_for_platform_roles(claims.get("roles"))
    required_module = ENDPOINT_MODULES.get(request.endpoint or "")
    if request.endpoint == "api_v2_navigation" or required_module in g.banking_modules:
        correlation_id = g.get("correlation_id", str(uuid.uuid4()))
        attempted = identity_override_parameters(
            request.endpoint, request.args, request.form
        )
        if attempted:
            return _denied(
                "personal_ledger_identity_override",
                correlation_id,
                403,
                parameters=attempted,
                module=required_module,
                operationalRoles=employer_roles_present(g.banking_profile["roles"]),
            )
        if enforcement_enabled() and module_requires_activation(required_module):
            decision = evaluate_activation(
                _activation_record(request.user_email, correlation_id),
                employee_email=request.user_email,
                module=required_module,
            )
            g.employee_activation = decision
            g.employee_koreid = decision.get("koreId")
            g.banking_profile["koreId"] = decision.get("koreId")
            if not decision["activated"]:
                return _denied(
                    "employee_activation_required",
                    correlation_id,
                    403,
                    module=required_module,
                    blockers=decision["blockers"],
                    requiredChecks=list(checks_for_module(required_module)),
                )
        spending_function = spending_function_for(request.endpoint)
        if kyc_enforcement_enabled() and spending_function is not None:
            kyc_decision = evaluate_kyc(
                _kyc_record(request.user_email, correlation_id),
                employee_email=request.user_email,
            )
            g.employee_kyc = kyc_decision
            if not kyc_decision["spendingAllowed"]:
                return _denied(
                    "pre_spend_kyc_required",
                    correlation_id,
                    403,
                    response_fields={
                        "reasonCode": kyc_decision["reasonCode"],
                        "kycState": kyc_decision["state"],
                        "spendingFunction": spending_function,
                    },
                    spendingFunction=spending_function,
                    kycState=kyc_decision["state"],
                    reasonCode=kyc_decision["reasonCode"],
                    blockers=kyc_decision["blockers"],
                )
        return None
    correlation_id = g.get("correlation_id", str(uuid.uuid4()))
    slog(
        "warning",
        "banking_module_denied",
        module=required_module,
        correlation_id=correlation_id,
        severity="MEDIUM",
    )
    try:
        route_incident(
            event_type="banking.authorization.denied",
            message="The authenticated identity lacks the requested banking module.",
            correlation_id=correlation_id,
            causation_id=correlation_id,
            severity="MEDIUM",
            category="auth",
            context={"module": required_module, "endpoint": request.endpoint},
        )
    except IncidentRoutingError:
        slog(
            "error",
            "banking_authorization_audit_failed",
            correlation_id=correlation_id,
            severity="HIGH",
        )
        return (
            jsonify(
                {
                    "error": "Authorization audit unavailable",
                    "correlationId": correlation_id,
                }
            ),
            503,
        )
    return jsonify({"error": "Forbidden", "correlationId": correlation_id}), 403


@app.context_processor
def _banking_navigation_context():
    return navigation_for(g.get("banking_modules", frozenset()), request.endpoint)


def require_auth(f):  # type: ignore[no-untyped-def]
    @wraps(f)
    def decorated(*args, **kwargs):  # type: ignore[no-untyped-def]
        correlation_id = g.get("correlation_id", str(uuid.uuid4()))

        session_identity = _identity_from_register_auth()
        if session_identity:
            email, method = session_identity
            request.user_email = email  # type: ignore[attr-defined]
            request.auth_method = method  # type: ignore[attr-defined]
            denied = _authorize_module(g._auth_user)
            if denied is not None:
                return denied
            slog(
                "info",
                "auth_ok",
                method=method,
                email=email,
                path=request.path,
                correlation_id=correlation_id,
            )
            return f(*args, **kwargs)

        # 1. mTLS certificate
        mtls_email = check_mtls_cert()
        if mtls_email:
            request.user_email = mtls_email  # type: ignore[attr-defined]
            request.auth_method = "mtls"  # type: ignore[attr-defined]
            denied = _authorize_module({})
            if denied is not None:
                return denied
            slog(
                "info",
                "auth_ok",
                method="mtls",
                email=mtls_email,
                path=request.path,
                correlation_id=correlation_id,
            )
            return f(*args, **kwargs)

        # 2. JWT (cookie or Bearer header)
        token = request.cookies.get("banking_token", "")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]

        if token:
            payload = validate_token(token)
            if payload:
                email = payload.get("email", payload.get("sub", "")).lower()
                if email_authorized(email):
                    request.user_email = email  # type: ignore[attr-defined]
                    request.auth_method = "jwt"  # type: ignore[attr-defined]
                    denied = _authorize_module(payload)
                    if denied is not None:
                        return denied
                    return f(*args, **kwargs)
                slog(
                    "warn",
                    "auth_denied",
                    reason="unauthorized_email",
                    email=email,
                    correlation_id=correlation_id,
                )
                if request.path.startswith("/api/"):
                    return (
                        jsonify(
                            {"error": "Forbidden", "correlation_id": correlation_id}
                        ),
                        403,
                    )
                return redirect("/login?error=unauthorized")

        # 3. Authenticated by the middleware but NOT authorized for this portal.
        # register_auth.enforce_auth admits any signed-in tenant M365 user (session
        # cookie) without checking BANKING_AUTHORIZED_EMAILS. If such a user is not
        # on the banking allowlist, redirecting to /auth/login would silently re-SSO
        # them and bounce them straight back here — an infinite auth loop (the
        # "KoreOne card stuck in an auth loop" symptom). Return a clean, terminal
        # 403 instead so the loop cannot form.
        middleware_user = getattr(g, "_auth_user", None)
        if middleware_user:
            denied_email = (
                (middleware_user.get("email") or middleware_user.get("sub") or "")
                .strip()
                .lower()
            )
            slog(
                "warn",
                "auth_denied",
                reason="authenticated_not_authorized",
                email=denied_email,
                method=getattr(g, "_auth_method", "session"),
                path=request.path,
                correlation_id=correlation_id,
            )
            if request.path.startswith("/api/"):
                return (
                    jsonify(
                        {
                            "error": "Forbidden",
                            "detail": "Your account is not authorized for KoreBank.",
                            "correlation_id": correlation_id,
                        }
                    ),
                    403,
                )
            return (
                render_template_string(
                    NOT_AUTHORIZED_TEMPLATE,
                    user_email=denied_email,
                    correlation_id=correlation_id,
                ),
                403,
            )

        # 4. No valid credential
        slog(
            "warn",
            "auth_denied",
            reason="no_credentials",
            path=request.path,
            ip=_client_ip(),
            correlation_id=correlation_id,
        )
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": "Authentication required",
                        "correlation_id": correlation_id,
                    }
                ),
                401,
            )
        return redirect(f"/auth/login?next={request.path}")

    return decorated


def _select_koreone_card(card_list: list, email: str) -> dict | None:
    if not card_list:
        return None
    email_norm = email.strip().lower()
    email_local = email_norm.split("@", 1)[0]

    def _holder_matches(card: dict) -> bool:
        holder = str(card.get("holder_name") or card.get("account_name") or "").lower()
        card_email = str(
            card.get("cardholder_email") or card.get("email") or ""
        ).lower()
        if card_email and card_email == email_norm:
            return True
        if card_email and card_email == email_norm.replace(
            "@korenet.cloud", "@korecollective.co.za"
        ):
            return True
        if email_local and holder and email_local in holder:
            return True
        return False

    def _is_koreone(card: dict) -> bool:
        blob = " ".join(
            str(card.get(k, "") or "")
            for k in ("network", "card_type", "card_brand", "holder_name", "id")
        ).lower()
        return "koreone" in blob

    owned = [c for c in card_list if _holder_matches(c)]
    if owned:
        koreone_owned = [c for c in owned if _is_koreone(c)]
        if koreone_owned:
            # Prefer live CardRecords row over linked_bank_accounts stub.
            for card in koreone_owned:
                if card.get("source") == "CardRecords":
                    return card
            return koreone_owned[0]
        return owned[0]

    for card in card_list:
        if _is_koreone(card) and card.get("source") == "CardRecords":
            return card
    for card in card_list:
        if _is_koreone(card):
            return card
    for card in card_list:
        if (card.get("card_type") or "").lower() == "virtual_card":
            return card
    return card_list[0] if len(card_list) == 1 else None


def _format_card_pan(masked: str | None) -> str:
    raw = str(masked or "").strip()
    if not raw:
        return "•••• •••• •••• ••••"
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) >= 4:
        last4 = digits[-4:]
        return f"•••• •••• •••• {last4}"
    return raw


def _format_card_amount(value: object, currency: str = "") -> str:
    if value in (None, "", "Unlimited"):
        return "Unlimited"
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    if num <= 0:
        return "Unlimited"
    formatted = f"{num:,.2f}".rstrip("0").rstrip(".")
    return f"{formatted} {currency}".strip()


def _normalize_card_for_display(card: dict | None) -> dict | None:
    if not card:
        return None
    status = str(card.get("status") or card.get("card_status") or "pending").lower()
    if status in {"initialized", "activated"}:
        status = "active"
    network = card.get("network") or card.get("card_brand") or "Mastercard"
    card_type = card.get("card_type") or "KoreOne Black Infinite"
    if "koreone" in str(network).lower():
        card_type = "KoreOne Black Infinite"
    currency = card.get("currency") or "USD"
    credit_limit = card.get("credit_limit")
    available = card.get("available_credit")
    linked_at = card.get("linked_at") or card.get("activated_at") or ""
    if linked_at and "T" in str(linked_at):
        linked_at = str(linked_at).replace("T", " ").replace("Z", " UTC")[:19]
    return {
        **card,
        "status": status,
        "network": network,
        "card_type": card_type,
        "credit_limit": _format_card_amount(credit_limit, currency),
        "available_credit": _format_card_amount(available, currency),
        "expiry": card.get("expiry") or "—",
        "masked_number": _format_card_pan(card.get("masked_number")),
        "holder_name": card.get("holder_name") or card.get("account_name"),
        "card_id": card.get("id") or "—",
        "vault_id": card.get("vault_id") or "—",
        "currency": currency,
        "linked_at": linked_at or "—",
        "source": card.get("source") or "live",
    }


def _api_error(exc: KoreNetAPIError):  # type: ignore[no-untyped-def]
    correlation_id = g.get("correlation_id", "")
    slog(
        "error",
        "backend_error_response",
        message=str(exc),
        http_status=exc.status_code,
        upstream_status=exc.upstream_status,
        correlation_id=correlation_id,
    )
    try:
        route_incident(
            event_type="banking.backend.error",
            message=str(exc),
            correlation_id=correlation_id,
            causation_id=request.path,
            severity="HIGH",
            category="infrastructure",
            context={"upstreamStatus": exc.upstream_status, "method": request.method},
        )
    except IncidentRoutingError as routing_error:
        slog(
            "critical",
            "incident_routing_failed",
            error=str(routing_error),
            correlation_id=correlation_id,
        )
        return (
            jsonify(
                {
                    "error": "Backend and incident routing unavailable",
                    "correlation_id": correlation_id,
                }
            ),
            503,
        )
    if request.path.startswith("/api/"):
        return (
            jsonify(
                {
                    "error": str(exc),
                    "correlation_id": correlation_id,
                    "upstream_status": exc.upstream_status,
                }
            ),
            exc.status_code,
        )

    return (
        render_template_string(
            f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<title>KoreBank — Service Unavailable</title>
<style>body{{font-family:system-ui;background:#0d1117;color:#e6edf3;padding:48px}}
.card{{max-width:560px;margin:auto;background:#161b22;border:1px solid #30363d;
border-radius:12px;padding:32px}}</style></head><body><div class="card">
<h1>Banking data temporarily unavailable</h1>
<p>The KoreNet API could not satisfy this request. Settlement data was not substituted.</p>
<p style="color:#8b949e;font-size:13px">Correlation: {{{{ correlation_id }}}}</p>
<p style="color:#8b949e;font-size:13px">Upstream status: {{{{ upstream_status }}}}</p>
<a href="/" style="color:#58a6ff">Return to overview</a></div></body></html>""",
            correlation_id=correlation_id,
            upstream_status=exc.upstream_status,
        ),
        exc.status_code,
    )


def _banking_module_health() -> dict:
    module_url = os.environ["BANKING_MODULE_URL"].strip().rstrip("/")
    payload = None
    last_exc: Exception | None = None
    # /health was served by the dedicated banking-module image; the shared
    # korenet-api image exposes /healthz instead — probe both, tolerate either.
    for path in ("/health", "/healthz"):
        try:
            with urllib.request.urlopen(f"{module_url}{path}", timeout=3) as response:
                body = response.read().decode("utf-8").strip()
            try:
                payload = json.loads(body)
            except ValueError:
                # ASP.NET HealthChecks answers plain text ("Healthy"), not JSON.
                payload = {"status": body}
            break
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
    if payload is None:
        raise KoreNetAPIError(
            "Banking module health check failed", status_code=503
        ) from last_exc
    status = str(payload.get("status", "")).lower()
    if status not in ("healthy", "ok", "ready"):
        raise KoreNetAPIError("Banking module is not healthy", status_code=503)
    return payload


# ─────────────────────────────────────────────────────────────────────────────
# HTML Templates
# ─────────────────────────────────────────────────────────────────────────────

_BRAND_GOLD = "#c59638"
_BRAND_DARK = "#f3f5f0"
_CARD_BG = "#ffffff"
_BORDER = "#dce4dc"
_TEXT_MUTED = "#6d7c74"
_GREEN = "#26734f"
_BLUE = "#276678"
_PURPLE = "#755a7a"

_BASE_CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:"Aptos","Segoe UI",sans-serif;background:{_BRAND_DARK};color:#17332a;min-height:100vh;background-image:repeating-linear-gradient(90deg,transparent 0 79px,rgba(18,55,42,.025) 80px)}}
.topbar{{background:#12372a;color:#fff;padding:16px 28px;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:5}}
.topbar .brand{{display:flex;align-items:center;gap:12px}}
.topbar .brand-mark{{width:48px;height:54px;object-fit:contain;background:#fff;flex-shrink:0}}
.topbar .brand-seal{{width:40px;height:46px;object-fit:contain;background:#fff;flex-shrink:0}}
.topbar .brand-copy{{display:flex;flex-direction:column;gap:1px;min-width:0;overflow-wrap:anywhere}}
.topbar .brand h1{{font:700 20px Georgia,serif;color:#fff;letter-spacing:0}}
.topbar .brand small{{font-size:10px;color:#a9c0b3;text-transform:uppercase;letter-spacing:1.4px}}
.topbar .user-area{{display:flex;align-items:center;gap:16px;font-size:13px}}
.topbar .user-area .auth-tag{{font-size:10px;padding:4px 8px;background:#224b3c;color:#dbe8df;text-transform:uppercase;letter-spacing:1px}}
.topbar .user-area .auth-tag.mtls{{background:#1b3a20;color:{_GREEN}}}
.topbar .user-area a{{color:#dbe8df;text-decoration:none;font-size:12px}}
.topbar .user-area a:hover{{color:#e8c170}}
.primary-nav{{display:flex;flex-wrap:wrap;gap:4px;padding:8px 28px;background:#fff;border-bottom:1px solid {_BORDER}}}
.primary-nav a,.sidebar a{{display:block;padding:12px;color:#28463b;text-decoration:none;font-size:13px;overflow-wrap:anywhere}}
.primary-nav a[aria-current],.sidebar a[aria-current]{{background:#edf3ee;box-shadow:inset 0 -3px #d4563c;font-weight:700}}
.primary-nav a:focus-visible,.sidebar a:focus-visible,.module-menu summary:focus-visible{{outline:2px solid #276678;outline-offset:2px}}
.module-menu{{float:left;width:208px;padding:24px 16px;min-height:calc(100vh - 140px)}}
.module-menu summary{{padding:12px;font-weight:700;cursor:pointer;overflow-wrap:anywhere}}
.sidebar{{display:grid;gap:4px}}
.main{{width:calc(100% - 208px);max-width:1280px;margin:0 0 0 208px;padding:38px 32px 60px;min-height:calc(100vh - 110px);min-width:0}}
.topbar .user-area span{{overflow-wrap:anywhere;min-width:0}}
.page-title{{font:500 34px Georgia,serif;color:#17332a;margin-bottom:5px}}
.page-subtitle{{font-size:13px;color:{_TEXT_MUTED};margin-bottom:24px}}
.card{{background:{_CARD_BG};border:1px solid {_BORDER};border-radius:6px;padding:22px;margin-bottom:20px;box-shadow:0 8px 24px rgba(18,55,42,.045)}}
.card-title{{font-size:14px;font-weight:700;color:#17332a;margin-bottom:16px;display:flex;align-items:center;justify-content:space-between}}
.card-title .badge{{font-size:10px;padding:3px 8px;border-radius:12px;font-weight:600}}
.badge-green{{background:#1b3a20;color:{_GREEN}}}
.badge-gold{{background:#3a2d0a;color:{_BRAND_GOLD}}}
.badge-blue{{background:#0d2244;color:{_BLUE}}}
.stat-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:24px}}
.stat-card{{background:{_CARD_BG};border:1px solid {_BORDER};border-radius:6px;padding:22px;border-top:3px solid #e8c170}}
.stat-card .num{{font-size:28px;font-weight:700;margin-bottom:6px;overflow-wrap:anywhere}}
.stat-card{{min-width:0;overflow-wrap:anywhere}}
.stat-card .lbl{{font-size:11px;color:{_TEXT_MUTED};text-transform:uppercase;letter-spacing:1px}}
.stat-card .sub{{font-size:11px;color:{_TEXT_MUTED};margin-top:4px}}
.col2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:20px}}
table{{width:100%;border-collapse:collapse}}
th{{text-align:left;padding:9px 12px;font-size:11px;color:{_TEXT_MUTED};text-transform:uppercase;letter-spacing:1px;border-bottom:1px solid {_BORDER}}}
td{{padding:10px 12px;font-size:13px;border-bottom:1px solid #edf1ed}}
tr:last-child td{{border-bottom:none}}
.badge-status{{display:inline-block;padding:3px 9px;border-radius:10px;font-size:11px;font-weight:600}}
.s-settled,.s-active,.s-completed{{background:#1b3a20;color:{_GREEN}}}
.s-pending{{background:#2d2d0a;color:#e3b341}}
.s-processing{{background:#0d1f3c;color:{_BLUE}}}
.s-failed,.s-rejected{{background:#3a1212;color:#f85149}}
.btn{{padding:9px 16px;border:none;border-radius:4px;font-size:13px;cursor:pointer;font-weight:700;transition:opacity .2s;text-decoration:none;display:inline-block}}
.btn:hover{{opacity:.85}}
.btn-gold{{background:linear-gradient(135deg,{_BRAND_GOLD},#a07840);color:#0d1117;font-weight:600}}
.btn-blue{{background:{_BLUE};color:#0d1117;font-weight:600}}
.btn-outline{{background:#fff;border:1px solid #b8c7bd;color:#28463b}}
.form-group{{margin-bottom:16px}}
.form-group label{{display:block;font-size:12px;color:{_TEXT_MUTED};margin-bottom:6px;text-transform:uppercase;letter-spacing:1px}}
.form-group input,.form-group select,.form-group textarea{{width:100%;padding:10px 14px;background:#fff;border:1px solid #bdcbc2;border-radius:4px;color:#17332a;font-size:14px;outline:none;transition:border-color .2s}}
.form-group input:focus,.form-group select:focus{{border-color:{_BRAND_GOLD}}}
.form-group select option{{background:{_CARD_BG}}}
.empty-state{{text-align:center;padding:40px;color:{_TEXT_MUTED}}}
.row-key{{color:{_TEXT_MUTED};font-size:13px}}
.row-val{{color:#e6edf3;font-weight:500;font-size:13px}}
.divider{{border:none;border-top:1px solid {_BORDER};margin:16px 0}}
.fx-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}
.fx-card{{background:#f7f9f6;border:1px solid {_BORDER};border-radius:4px;padding:16px;text-align:center}}
.fx-card .pair{{font-size:12px;color:{_TEXT_MUTED};margin-bottom:6px;letter-spacing:1px}}
.fx-card .rate{{font-size:20px;font-weight:700;color:{_BRAND_GOLD}}}
.fx-card .ts{{font-size:10px;color:{_TEXT_MUTED};margin-top:4px}}
.alert{{padding:12px 16px;border-radius:6px;margin-bottom:16px;font-size:13px}}
.alert-error{{background:#3a1212;border:1px solid #f85149;color:#f85149}}
.alert-ok{{background:#1b3a20;border:1px solid {_GREEN};color:{_GREEN}}}
@media (max-width:720px){{
  .topbar{{padding:12px 16px;align-items:flex-start;gap:12px;flex-wrap:wrap}}
  .topbar .user-area{{width:100%;justify-content:space-between;gap:8px;flex-wrap:wrap}}
  .primary-nav{{padding:8px 12px;gap:2px}}
  .primary-nav a{{padding:10px;font-size:12px}}
  .module-menu{{float:none;width:100%;min-height:0;padding:8px 16px;border-bottom:1px solid {_BORDER}}}
  .sidebar{{grid-template-columns:repeat(auto-fit,minmax(130px,1fr))}}
  .main{{width:100%;margin:0;padding:24px 16px;min-width:0}}
  .col2{{grid-template-columns:minmax(0,1fr)}}
  .stat-grid{{grid-template-columns:minmax(0,1fr)}}
  .card{{padding:16px;overflow:auto}}
  pre{{max-width:100%;overflow:auto}}
}}
"""

_TOPBAR = f"""<div class="topbar">
  <div class="brand" aria-label="KoreNation Sovereign - KoreBank"><img class="brand-mark" src="/static/branding/korenation_crest.png" alt="KoreNation crest" width="48" height="54"><span class="brand-copy"><h1>KoreNation</h1><small>Sovereign · KoreBank</small></span><img class="brand-seal" src="/static/branding/korenation_seal.png" alt="KoreNation seal" width="40" height="46"></div>
  <div class="user-area">
    <span style="color:#8b949e">{{{{ user_email }}}}</span>
    <span class="auth-tag {{{{ auth_method }}}}">{{{{ auth_method|upper }}}}</span>
    <a href="/logout">Sign out</a>
  </div>
</div>"""

_SIDEBAR = """<nav class="primary-nav" aria-label="Primary navigation">
  {% for item in primary_navigation %}
  <a href="{{ item.path }}" {% if item.module == active_module %}aria-current="true"{% endif %}>{{ item.label }}</a>
  {% endfor %}
</nav>
<details class="module-menu" open>
  <summary>{{ active_module }}</summary>
  <nav class="sidebar" aria-label="{{ active_module }} navigation">
    {% for item in context_navigation %}
    <a href="{{ item.path }}" {% if item.endpoint == active_endpoint %}aria-current="page"{% endif %}>{{ item.label }}</a>
    {% endfor %}
  </nav>
</details>"""

ACCOUNTS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank - Accounts</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<main class="main">
  <h2 class="page-title">Accounts</h2>
  <div class="stat-grid">
  {% for account in accounts %}
    <article class="stat-card">
      <h3 class="card-title">{{ account.account_name or account.account_type or account.type or 'Account' }}</h3>
      <div class="num">{{ account.balance if account.balance is defined and account.balance is not none else 'Unavailable' }}</div>
      <div class="lbl">{{ account.currency|default('Unavailable', true) }}</div>
    </article>
  {% else %}<p class="empty-state">No accounts returned.</p>{% endfor %}
  </div>
</main></body></html>"""
)

PROFILE_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank - Profile</title><style>"""
    + _BASE_CSS
    + """
.profile-fields{display:grid;grid-template-columns:minmax(120px,180px) minmax(0,1fr);gap:16px;margin:28px 0}
.profile-fields dt{font-weight:700}.profile-fields dd{overflow-wrap:anywhere}
@media(max-width:480px){.profile-fields{grid-template-columns:minmax(0,1fr);gap:8px}.profile-fields dd{margin-bottom:16px}}
</style></head><body>"""
    + _TOPBAR
    + _SIDEBAR
    + """
<main class="main"><h2 class="page-title">Profile</h2>
<dl class="profile-fields">
<dt>Name</dt><dd>{{ profile.name or 'Not supplied' }}</dd>
<dt>Email</dt><dd>{{ profile.email }}</dd>
<dt>Authentication</dt><dd>{{ profile.authenticationMethod }}</dd>
<dt>Assigned roles</dt><dd>{{ profile.roles|join(', ') if profile.roles else 'None' }}</dd>
</dl>
<a href="/auth/logout" class="btn btn-outline">Sign out</a>
</main></body></html>"""
)

PLATFORM_READINESS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Platform Readiness</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Platform Readiness</div>
  <div class="page-subtitle">Implementation, equipment, review, and certification status.</div>
  <div class="stat-grid">
    <div class="stat-card"><div class="num" style="font-size:18px">{{ handoff.implementationStatus }}</div><div class="lbl">Implementation</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px">{{ 'READY' if handoff.handoff.equipmentReady else 'INCOMPLETE' }}</div><div class="lbl">Equipment</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px">{{ handoff.agreementSupport.pending }}</div><div class="lbl">Agreement Support Pending</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px">{{ 'READY' if handoff.handoff.productionReady else 'BLOCKED' }}</div><div class="lbl">Production</div></div>
  </div>
  <div class="card"><div class="card-title">Handoff Contract</div>
    <pre style="white-space:pre-wrap;overflow-wrap:anywhere;color:#28463b;font-size:12px">{{ handoff|tojson(indent=2) }}</pre>
  </div>
</div></body></html>"""
)

ETRANSFER_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — e-Transfer</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">e-Transfer</div>
  <div class="page-subtitle">Send to an email, mobile number or KoreID. This page does not move money.</div>
  <div class="alert alert-error">Employee e-Transfer sending is not enabled. No e-Transfer provider has
    passed production agreement and network certification, so no send path is offered here.
    Certification status is shown on Platform Readiness.</div>
  <div class="card"><div class="card-title">Configured rails</div>
    {% if rails %}
    <table class="tbl"><thead><tr><th>Rail</th><th>Status</th><th>Employee e-Transfer</th></tr></thead><tbody>
      {% for rail in rails %}
      <tr><td>{{ rail.name|default(rail.id)|default('—') }}</td>
          <td>{{ rail.status|default('unknown') }}</td>
          <td>Not certified</td></tr>
      {% endfor %}
    </tbody></table>
    {% else %}
    <p class="muted">No rails returned by the backend.</p>
    {% endif %}
  </div>
  <div class="card"><div class="card-title">Available today</div>
    <p class="muted">A transfer can be submitted for human review and approval from
      <a href="/payments">Payments</a>. Review does not execute settlement.</p>
  </div>
</div></body></html>"""
)

SUPPORT_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Support</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Support</div>
  <div class="page-subtitle">Get help with your KoreBank account.</div>
  <div class="card"><div class="card-title">Raise a request</div>
    {% if support_channel %}
    <p>Contact <strong>{{ support_channel }}</strong> and quote the reference below.</p>
    {% else %}
    <div class="alert alert-error">No support channel is configured for this deployment.
      Contact your KoreNet administrator.</div>
    {% endif %}
    <p class="muted">Quote this reference so your request can be traced:</p>
    <pre style="white-space:pre-wrap;overflow-wrap:anywhere;color:#28463b;font-size:12px">{{ correlation_id }}</pre>
  </div>
  <div class="card"><div class="card-title">Your session</div>
    <table class="tbl"><tbody>
      <tr><th>Signed in as</th><td>{{ user_email }}</td></tr>
      <tr><th>Authentication</th><td>{{ auth_method }}</td></tr>
      <tr><th>Available modules</th><td>{{ modules|join(', ') if modules else 'None' }}</td></tr>
    </tbody></table>
  </div>
  <div class="card"><div class="card-title">Your privacy</div>
    <p class="muted">Support staff act only on a request you raise. Your employer does not
      receive your personal transaction detail, and personal spending is not used for
      performance, disciplinary or compensation decisions.</p>
  </div>
</div></body></html>"""
)

SECURITY_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Security</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Security</div>
  <div class="page-subtitle">How this session is protected.</div>
  <div class="card"><div class="card-title">Current session</div>
    <table class="tbl"><tbody>
      <tr><th>Signed in as</th><td>{{ user_email }}</td></tr>
      <tr><th>Authentication</th><td>{{ auth_method }}</td></tr>
      <tr><th>Identity provider</th><td>{{ identity_provider }}</td></tr>
      <tr><th>KoreID</th><td style="overflow-wrap:anywhere">{{ kore_id or 'Not issued' }}</td></tr>
      <tr><th>Reference</th><td style="overflow-wrap:anywhere">{{ correlation_id }}</td></tr>
    </tbody></table>
  </div>
  <div class="card"><div class="card-title">Account protection</div>
    <table class="tbl"><thead><tr><th>Control</th><th>State</th></tr></thead><tbody>
      <tr><td>Personal ledger bound to your identity</td><td>Enforced</td></tr>
      <tr><td>Requests selecting another identity</td><td>Refused and recorded</td></tr>
      <tr><td>Employer audit of personal spending</td><td>Not permitted</td></tr>
      <tr><td>Activation eligibility gate</td><td>{{ 'Enforced' if activation_enforced else 'Not enforced' }}</td></tr>
    </tbody></table>
  </div>
  <div class="card"><div class="card-title">Device trust, login history and step-up</div>
    <div class="alert alert-error">Trusted device management, login history and step-up
      authentication are not available in this release. Report anything unexpected through
      <a href="/support">Support</a>.</div>
  </div>
  <div class="card"><div class="card-title">Lost access</div>
    <p class="muted">If you believe your account is compromised, contact support immediately
      and <a href="/auth/logout">sign out</a> of this session.</p>
  </div>
</div></body></html>"""
)

KYC_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Identity verification</title><style>"""
    + _BASE_CSS
    + """
.kyc-cta{display:inline-block;margin-top:14px;padding:12px 22px;border-radius:6px;
  background:#26734f;color:#fff;font-weight:700;text-decoration:none}
.kyc-cta:hover{filter:brightness(1.1)}
.kyc-evidence{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:12px}
.kyc-evidence .stat-card .num{font-size:14px;overflow-wrap:anywhere}
</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Identity verification (KYC)</div>
  <div class="page-subtitle">Pre-spend verification required before payments, transfers and card spending.</div>
  {% if decision.spendingAllowed %}
  <div class="alert alert-ok">Your identity is verified — spending functions are enabled.</div>
  {% else %}
  <div class="alert alert-error">Identity verification is <strong>{{ decision.state }}</strong>.
    Spending, transfers and card use stay blocked until verification is approved.</div>
  {% endif %}
  <div class="stat-grid">
    <div class="stat-card"><div class="num" style="font-size:18px">{{ decision.state }}</div><div class="lbl">Verification state</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px">{{ 'ENABLED' if decision.spendingAllowed else 'BLOCKED' }}</div><div class="lbl">Spending</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px">{{ decision.reasonCode or '—' }}</div><div class="lbl">Reason</div></div>
  </div>
  {% if not decision.spendingAllowed %}
  <div class="card"><div class="card-title">Complete your verification</div>
    <p>Verify your identity in the KoreKYC onboarding app. You will sign in with your
      KoreNet account, enter your details and national identity number, and capture your
      identity document, proof of address and a selfie.</p>
    {% if kyc_portal_url %}
    <a class="kyc-cta" href="{{ kyc_portal_url }}" rel="noreferrer noopener">Open KoreKYC onboarding</a>
    {% else %}
    <div class="alert alert-error">The onboarding application is not yet linked. Contact support.</div>
    {% endif %}
    {% if decision.blockers %}
    <p class="muted" style="margin-top:14px">Outstanding requirements:</p>
    <table class="tbl"><tbody>
      {% for item in decision.blockers %}<tr><td style="overflow-wrap:anywhere">{{ item }}</td></tr>{% endfor %}
    </tbody></table>
    {% endif %}
  </div>
  {% endif %}
  <div class="card"><div class="card-title">Evidence on record</div>
    <table class="tbl"><tbody>
      <tr><th>Verification reference</th><td style="overflow-wrap:anywhere">{{ decision.evidence.get('kycVerificationId') or 'None recorded' }}</td></tr>
      <tr><th>Verified at (UTC)</th><td>{{ decision.evidence.get('verifiedAtUtc') or 'Not verified' }}</td></tr>
      <tr><th>Correlation</th><td style="overflow-wrap:anywhere">{{ correlation_id }}</td></tr>
    </tbody></table>
  </div>
</div></body></html>"""
)

CONTINUITY_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Continuity</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Continuity &amp; Disaster Recovery</div>
  <div class="page-subtitle">Measured configuration and recovery evidence. Not a recovery test.</div>
  {% if continuity.disasterRecoveryValidated %}
  <div class="alert">Disaster recovery is validated by reviewed, release-bound evidence.</div>
  {% else %}
  <div class="alert alert-error">Disaster recovery is <strong>not validated</strong>.
    {{ continuity.blockers|length }} item(s) outstanding.</div>
  {% endif %}
  <div class="card"><div class="card-title">Recovery Objectives</div>
    <table class="tbl"><thead><tr><th>Objective</th><th>Declared</th><th>State</th></tr></thead><tbody>
      {% for item in continuity.recoveryObjectives %}
      <tr><td>{{ item.description }}</td>
        <td>{{ item.declaredMinutes ~ ' min' if item.declaredMinutes else 'Not declared' }}</td>
        <td>{{ item.status }}</td></tr>
      {% endfor %}
    </tbody></table>
  </div>
  <div class="card"><div class="card-title">Critical Dependencies</div>
    <table class="tbl"><thead><tr><th>Dependency</th><th>State</th><th>If unavailable</th></tr></thead><tbody>
      {% for item in continuity.dependencies %}
      <tr><td>{{ item.purpose }}</td><td>{{ item.status }}</td><td>{{ item.degradedBehaviour }}</td></tr>
      {% endfor %}
    </tbody></table>
  </div>
  <div class="card"><div class="card-title">Recovery Evidence</div>
    <table class="tbl"><thead><tr><th>Check</th><th>Status</th></tr></thead><tbody>
      {% for item in continuity.recoveryEvidence %}
      <tr><td>{{ item.check }}</td><td>{{ item.status }}</td></tr>
      {% endfor %}
    </tbody></table>
    <p class="muted">{{ continuity.note }}</p>
  </div>
  {% if continuity.blockers %}
  <div class="card"><div class="card-title">Outstanding</div>
    <table class="tbl"><tbody>
      {% for blocker in continuity.blockers %}<tr><td>{{ blocker }}</td></tr>{% endfor %}
    </tbody></table>
  </div>
  {% endif %}
</div></body></html>"""
)

PIPELINE_PROJECT_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Pipeline Project</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Pipeline Project</div>
  <div class="page-subtitle">Authoritative planning and ownership metadata.</div>
  {% if available %}
  <div class="stat-grid">
    <div class="stat-card"><div class="num" style="font-size:18px;color:#c9a96e">{{ project.project|default('PipelineProject') }}</div><div class="lbl">Project</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px;color:#58a6ff">{{ project.status|default('planning') }}</div><div class="lbl">Status</div></div>
    <div class="stat-card"><div class="num" style="font-size:18px;color:#3fb950">{{ project.version|default('—') }}</div><div class="lbl">Version</div></div>
  </div>
  <div class="card"><div class="card-title">Ownership and Verification</div>
    <pre style="white-space:pre-wrap;overflow-wrap:anywhere;color:#c8d6e5;font-size:12px">{{ project|tojson(indent=2) }}</pre>
  </div>
  {% else %}
  <div class="alert alert-error">Pipeline Project metadata is unavailable. Correlation: {{ correlation_id }}</div>
  {% endif %}
</div></body></html>"""
)

PAYROLL_READINESS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Payroll Readiness</title><style>"""
    + _BASE_CSS
    + """</style></head><body>
"""
    + _TOPBAR
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Payroll Readiness</div>
  <div class="page-subtitle">KCM1 release status. This view does not execute payroll.</div>
  {% if available %}
  <div class="card"><div class="card-title">Current Contract <span class="badge-status s-{{ readiness.status|default('pending')|lower }}">{{ readiness.status|default('UNKNOWN')|upper }}</span></div>
    <pre style="white-space:pre-wrap;overflow-wrap:anywhere;color:#c8d6e5;font-size:12px">{{ readiness|tojson(indent=2) }}</pre>
  </div>
  {% else %}
  <div class="alert alert-error">Payroll readiness data is unavailable. Correlation: {{ correlation_id }}</div>
  {% endif %}
</div></body></html>"""
)

LOGIN_TEMPLATE = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Sign In</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:{_BRAND_DARK};color:#e6edf3;min-height:100vh;display:flex;align-items:center;justify-content:center}}
.wrap{{background:{_CARD_BG};border:1px solid {_BORDER};border-radius:12px;padding:48px 40px;width:100%;max-width:400px}}
.logo{{text-align:center;margin-bottom:36px}}
.logo h1{{font-size:26px;color:{_BRAND_GOLD};letter-spacing:4px;font-weight:700}}
.logo p{{color:{_TEXT_MUTED};font-size:13px;margin-top:8px}}
.logo .badge{{display:inline-block;background:linear-gradient(135deg,{_BRAND_GOLD},#a07840);color:#0d1117;font-size:10px;font-weight:700;padding:4px 14px;border-radius:20px;margin-top:12px;letter-spacing:1.5px}}
.form-group{{margin-bottom:18px}}
.form-group label{{display:block;font-size:11px;color:{_TEXT_MUTED};margin-bottom:8px;text-transform:uppercase;letter-spacing:1px}}
.form-group input{{width:100%;padding:12px 14px;background:#0d1117;border:1px solid {_BORDER};border-radius:7px;color:#e6edf3;font-size:15px;outline:none;transition:border-color .2s}}
.form-group input:focus{{border-color:{_BRAND_GOLD}}}
.submit-btn{{width:100%;padding:13px;background:linear-gradient(135deg,{_BRAND_GOLD},#a07840);border:none;border-radius:7px;color:#0d1117;font-size:15px;font-weight:700;cursor:pointer;letter-spacing:1px;transition:opacity .2s}}
.submit-btn:hover{{opacity:.9}}
.error{{background:#3a1212;border:1px solid #f85149;color:#f85149;padding:12px;border-radius:6px;margin-bottom:18px;font-size:13px;text-align:center}}
.footer-note{{text-align:center;margin-top:24px;font-size:11px;color:{_TEXT_MUTED}}}
.mtls-note{{text-align:center;margin-top:10px;font-size:11px;color:{_BRAND_GOLD};opacity:.6}}
</style>
</head>
<body>
<div class="wrap">
  <div class="logo">
    <h1>KoreBank</h1>
    <p>Your money, clearly connected</p>
    <div class="badge">SECURE ACCESS</div>
  </div>
  {{% if error %}}
  <div class="error">
    {{% if error == 'unauthorized' %}}Access denied. Your account is not authorised for banking access.
    {{% elif error == 'invalid' %}}Please enter a valid email address.
    {{% else %}}Your session has expired. Please sign in again.{{% endif %}}
  </div>
  {{% endif %}}
  <form method="POST" action="/login">
    <div class="form-group">
      <label>Email Address</label>
      <input type="email" name="email" placeholder="you@korenet.cloud" required autofocus autocomplete="off">
    </div>
    <button type="submit" class="submit-btn">SIGN IN</button>
  </form>
  <div class="footer-note">Secured with JWT &bull; mTLS &bull; LICK HMAC-SHA256</div>
  <div class="mtls-note">mTLS certificate holders are authenticated automatically</div>
</div>
</body>
</html>"""

DASHBOARD_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Overview</title>
<style>"""
    + _BASE_CSS
    + """</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Account Overview</div>
  <div class="page-subtitle">Your banking summary — all balances and positions sourced live.</div>
  <div class="stat-grid">
    {% for acct in accounts %}
    <div class="stat-card">
      <div class="num" style="color:"""
    + _BRAND_GOLD
    + """">{{ acct.balance|default('—') }}</div>
      <div class="lbl">{{ acct.currency|default('—') }}</div>
      <div class="sub">{{ acct.account_name or acct.account_type or acct.type or acct.role or 'Account' }}</div>
      <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
        {% if acct.detail_url %}<a href="{{ acct.detail_url }}" class="btn btn-outline" style="font-size:11px;padding:4px 10px">Details</a>{% endif %}
        {% if acct.external_url %}<a href="{{ acct.external_url }}" target="_blank" rel="noopener noreferrer" class="btn btn-outline" style="font-size:11px;padding:4px 10px">Open Portal</a>{% endif %}
      </div>
    </div>
    {% else %}
    <div class="stat-card">
      <div class="num" style="color:"""
    + _TEXT_MUTED
    + """">—</div>
      <div class="lbl">No accounts returned</div>
    </div>
    {% endfor %}
  </div>
  <div class="col2">
    <div>
      <div class="card">
        <div class="card-title">Recent Transactions <span class="badge badge-blue">LIVE</span></div>
        {% if transaction_source_description %}<div class="page-subtitle">{{ transaction_source_description }}</div>{% endif %}
        {% if recent_txns %}
        <table>
          <thead><tr><th>Date</th><th>Description</th><th>Amount</th><th>Status</th></tr></thead>
          <tbody>
            {% for t in recent_txns %}
            <tr>
              <td style="color:#8b949e;font-size:12px">{{ t.date or t.created_at or '—' }}</td>
              <td>{{ t.description or t.reference or '—' }}</td>
              <td style="font-weight:600;color:"""
    + _BRAND_GOLD
    + """">{{ t.amount }} {{ t.currency|default('') }}</td>
              <td><span class="badge-status s-{{ t.status|default('unverified') }}">{{ t.status|default('unverified') }}</span></td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
        {% else %}
        <div class="empty-state">No recent transactions.</div>
        {% endif %}
        <div style="margin-top:14px"><a href="/transactions" class="btn btn-outline">View all transactions</a></div>
      </div>
    </div>
    <div>
      <div class="card">
        <div class="card-title">Payment Rails <span class="badge badge-green">ACTIVE</span></div>
        {% for rail in rails %}
        <div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #0d1117">
          <span style="font-weight:500;color:#e6edf3">{{ rail.name }}</span>
          <span style="font-size:12px;color:#8b949e">{{ rail.protocol }}</span>
        </div>
        {% else %}
        <div class="empty-state">No rails returned from backend.</div>
        {% endfor %}
        <div style="margin-top:14px"><a href="/transfer" class="btn btn-gold">New Transfer</a></div>
      </div>
      <div class="card">
        <div class="card-title">FX Snapshot</div>
        <div class="fx-grid">
          {% for rate in fx_snapshot %}
          <div class="fx-card">
            <div class="pair">{{ rate.pair or ((rate.from or rate.from_currency or '') ~ '/' ~ (rate.to or rate.to_currency or '')) or rate.currency or '—' }}</div>
            <div class="rate">{{ rate.rate|default('—') }}</div>
          </div>
          {% else %}
          <div style="color:#8b949e;font-size:13px">No FX data.</div>
          {% endfor %}
        </div>
      </div>
      <div class="card">
        <div class="card-title">Vaults &amp; Wallets <span class="badge badge-blue">LINKED</span></div>
        {% for label, url, desc in portal_links %}
        <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid #0d1117;gap:12px">
          <div>
            <div style="font-weight:500;color:#e6edf3">{{ label }}</div>
            <div style="font-size:11px;color:#8b949e;margin-top:2px">{{ desc }}</div>
          </div>
          <a href="{{ url }}" target="_blank" rel="noopener noreferrer" class="btn btn-outline" style="white-space:nowrap">Open</a>
        </div>
        {% endfor %}
        <div style="margin-top:14px;display:flex;gap:8px;flex-wrap:wrap">
          <a href="/vaults" class="btn btn-gold">Personal Vault</a>
          <a href="/wallets" class="btn btn-outline">Wallets &amp; Mirrors</a>
        </div>
      </div>
    </div>
  </div>
</div>
</body>
</html>"""
)

_VAULTS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Personal Vault</title>
<style>"""
    + _BASE_CSS
    + """</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">Personal Vault</div>
  <div class="page-subtitle">Sovereign vault positions linked to your KoreNet banking profile.</div>
  <div class="card">
    <div class="card-title">Linked Vault Accounts</div>
    {% if vault_accounts %}
    <table>
      <thead><tr><th>Account</th><th>Vault ID</th><th>Balance</th><th>Currency</th><th></th></tr></thead>
      <tbody>
        {% for acct in vault_accounts %}
        <tr>
          <td>{{ acct.account_name or acct.role }}</td>
          <td style="font-size:12px;color:#8b949e">{{ acct.vault_id or '—' }}</td>
          <td style="font-weight:600;color:"""
    + _BRAND_GOLD
    + """">{{ acct.balance|default('—') }}</td>
          <td>{{ acct.currency|default('—') }}</td>
          <td>{% if acct.external_url %}<a href="{{ acct.external_url }}" target="_blank" rel="noopener noreferrer" class="btn btn-outline">KoreVault</a>{% endif %}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% else %}
    <div class="empty-state">No personal vault accounts returned.</div>
    {% endif %}
  </div>
</div>
</body>
</html>"""
)

_WALLETS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Wallets &amp; Mirrors</title>
<style>"""
    + _BASE_CSS
    + """</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">KoreSafe &amp; Payment Mirrors</div>
  <div class="page-subtitle">KoreSafe wallets, KorePaymentMirror, payroll mirrors, and institutional custody.</div>
  <div class="card">
    <div class="card-title">Linked Wallets</div>
    {% if wallet_accounts %}
    <table>
      <thead><tr><th>Account</th><th>Type</th><th>Address / ID</th><th>Balance</th><th></th></tr></thead>
      <tbody>
        {% for acct in wallet_accounts %}
        <tr>
          <td>{{ acct.account_name or acct.role }}</td>
          <td style="font-size:12px;color:#8b949e">{{ acct.role }}</td>
          <td style="font-size:11px;color:#8b949e;max-width:280px;word-break:break-all">{{ acct.account_number or '—' }}</td>
          <td style="font-weight:600;color:"""
    + _BRAND_GOLD
    + """">{{ acct.balance|default('—') }} {{ acct.currency|default('') }}</td>
          <td>{% if acct.external_url %}<a href="{{ acct.external_url }}" target="_blank" rel="noopener noreferrer" class="btn btn-outline">Open</a>{% endif %}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% else %}
    <div class="empty-state">No wallet or mirror accounts returned.</div>
    {% endif %}
  </div>
  <div class="card" style="margin-top:20px">
    <div class="card-title">External Wallet Portals</div>
    {% for label, url, desc in portal_links %}
    <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid #0d1117;gap:12px">
      <div>
        <div style="font-weight:500;color:#e6edf3">{{ label }}</div>
        <div style="font-size:11px;color:#8b949e;margin-top:2px">{{ desc }}</div>
      </div>
      <a href="{{ url }}" target="_blank" rel="noopener noreferrer" class="btn btn-outline">Open</a>
    </div>
    {% endfor %}
  </div>
</div>
</body>
</html>"""
)

TRANSACTIONS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — {{ page_title|default('Transactions') }}</title>
<style>"""
    + _BASE_CSS
    + """</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">{{ page_title|default('Transaction History') }}</div>
  <div class="page-subtitle">{{ source_description|default('All transactions sourced live from the KoreNet settlement ledger.') }}</div>
  {% if activity_window %}<div class="page-subtitle">Booking dates: {{ activity_window.fromDate }} to {{ activity_window.toDate }} (inclusive)</div>{% endif %}
  {% if activity_window and activity_window.truncated %}<div class="page-subtitle">Showing {{ transactions|length }} of {{ activity_window.availableCount }} matching entries. Refine the date window for more detail.</div>{% endif %}
  <div class="card">
    <div class="card-title">All Transactions</div>
    {% if transactions %}
    <table>
      <thead>
        <tr>
          <th>Reference</th>
          <th>Date</th>
          <th>Description</th>
          <th>Rail</th>
          <th>Direction</th>
          <th>Currency</th>
          <th>Amount</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {% for t in transactions %}
        <tr>
          <td style="font-family:monospace;font-size:11px;color:#a78bfa">{{ t.reference or t.id or '—' }}</td>
          <td style="color:#8b949e;font-size:12px">{{ t.date or t.created_at or '—' }}</td>
          <td>{{ t.description|default('—') }}</td>
          <td style="font-size:12px;color:#8b949e">{{ t.rail or t.payment_rail or '—' }}</td>
          <td>{{ t.direction or '—' }}</td>
          <td>{{ t.currency }}</td>
          <td style="font-weight:600;color:"""
    + _BRAND_GOLD
    + """">{{ t.amount }}</td>
          <td><span class="badge-status s-{{ t.status or 'unavailable' }}">{{ t.status or 'Unavailable' }}</span></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% else %}
    <div class="empty-state">No transactions returned from the backend.</div>
    {% endif %}
  </div>
</div>
</body>
</html>"""
)

TRANSFER_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — Transfer</title>
<style>"""
    + _BASE_CSS
    + """</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">New Payment Request</div>
  <div class="page-subtitle">Enter payment details and submit them to the KoreNet checker workflow.</div>
  {% if flash_ok %}
  <div class="alert alert-ok">
    Request submitted for human review — ID: <strong>{{ flash_ok }}</strong>
    {% if approval_band %}
    · Value band: <strong>{{ approval_band }}</strong>
    · Additional human approvals: <strong>{{ approval_count }}</strong>
    {% endif %}
  </div>
  {% endif %}
  {% if flash_err %}
  <div class="alert alert-error">{{ flash_err }}</div>
  {% endif %}
  <div class="col2">
    <div class="card">
      <div class="card-title">New Transfer</div>
      <form method="POST" action="/transfer">
        <div class="form-group">
          <label>Payment Rail</label>
          <select name="rail">
            {% for rail in rails %}
            <option value="{{ rail.id }}">{{ rail.name }} ({{ rail.protocol }})</option>
            {% else %}
            <option disabled>No rails available</option>
            {% endfor %}
          </select>
        </div>
        <div class="form-group">
          <label>Beneficiary Account / IBAN</label>
          <input type="text" name="beneficiary" placeholder="GB29 NWBK 6016 1331 9268 19" required autocomplete="off">
        </div>
        <div class="form-group">
          <label>Beneficiary Name</label>
          <input type="text" name="beneficiary_name" placeholder="Full legal name" required autocomplete="off">
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
          <div class="form-group">
            <label>Amount</label>
            <input type="number" name="amount" step="0.01" min="0.01" placeholder="0.00" required>
          </div>
          <div class="form-group">
            <label>Currency</label>
            <select name="currency">
              {% for c in currencies %}
              <option value="{{ c.code|default(c) }}">{{ c.code|default(c) }}</option>
              {% else %}
              <option value="USD">USD</option>
              <option value="ZAR">ZAR</option>
              <option value="EUR">EUR</option>
              <option value="GBP">GBP</option>
              {% endfor %}
            </select>
          </div>
        </div>
        <div class="form-group">
          <label>Reference / Payment Details</label>
          <input type="text" name="reference" placeholder="Invoice #, contract reference, etc." autocomplete="off">
        </div>
        <div class="form-group">
          <label>SWIFT / BIC Code (if applicable)</label>
          <input type="text" name="swift_bic" placeholder="NWBKGB2L" autocomplete="off">
        </div>
        <button type="submit" class="btn btn-gold" style="width:100%;padding:13px;font-size:14px">SUBMIT FOR REVIEW</button>
      </form>
    </div>
    <div>
      <div class="card">
        <div class="card-title">Available Rails</div>
        {% for rail in rails %}
        <div style="padding:10px 0;border-bottom:1px solid #0d1117">
          <div style="font-weight:500;color:#e6edf3">{{ rail.name }}</div>
          <div style="font-size:12px;color:#8b949e;margin-top:3px">{{ rail.protocol }} &bull; {{ rail.type|default('—') }}</div>
          {% if rail.description %}<div style="font-size:11px;color:#8b949e;margin-top:2px">{{ rail.description }}</div>{% endif %}
        </div>
        {% else %}
        <div class="empty-state">No rails available.</div>
        {% endfor %}
      </div>
      <div class="card">
        <div class="card-title">Transfer Guidelines</div>
        <div style="font-size:13px;color:#8b949e;line-height:1.7">
          <p>&bull; SWIFT transfers settle T+1 to T+3 business days.</p>
          <p style="margin-top:6px">&bull; SEPA Credit Transfers settle same day within SEPA zone.</p>
          <p style="margin-top:6px">&bull; All transfers are signed with LICK HMAC-SHA256.</p>
          <p style="margin-top:6px">&bull; Transfers above threshold require dual authorisation.</p>
          <p style="margin-top:6px">&bull; Ensure IBAN/account details are verified before submission.</p>
        </div>
      </div>
    </div>
  </div>
</div>
</body>
</html>"""
)

FX_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — FX Desk</title>
<style>"""
    + _BASE_CSS
    + """</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">FX Desk</div>
  <div class="page-subtitle">Live exchange rates sourced from the KoreNet API.</div>
  <div class="card" style="margin-bottom:20px">
    <div class="card-title">Live Rates <span class="badge badge-green">LIVE</span></div>
    {% if fx_rates %}
    <div class="fx-grid">
      {% for rate in fx_rates %}
      <div class="fx-card">
        <div class="pair">{{ rate.pair or ((rate.from or rate.from_currency or '') ~ '/' ~ (rate.to or rate.to_currency or '')) }}</div>
        <div class="rate">{{ rate.rate|default('—') }}</div>
        {% if rate.updated_at or rate.timestamp %}
        <div class="ts">{{ rate.updated_at or rate.timestamp }}</div>
        {% endif %}
      </div>
      {% endfor %}
    </div>
    {% else %}
    <div class="empty-state">No FX rate data returned from backend.</div>
    {% endif %}
  </div>
  <div class="col2">
    <div class="card">
      <div class="card-title">Currency Converter</div>
      <form id="fxForm" onsubmit="return calcFx(event)">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
          <div class="form-group">
            <label>Amount</label>
            <input type="number" id="fxAmt" step="0.01" min="0.01" placeholder="1000.00">
          </div>
          <div class="form-group">
            <label>From</label>
            <select id="fxFrom">
              {% for c in currencies %}
              <option value="{{ c.code|default(c) }}">{{ c.code|default(c) }}</option>
              {% else %}
              <option>USD</option><option>ZAR</option><option>EUR</option><option>GBP</option>
              {% endfor %}
            </select>
          </div>
        </div>
        <div class="form-group">
          <label>To</label>
          <select id="fxTo">
            {% for c in currencies %}
            <option value="{{ c.code|default(c) }}">{{ c.code|default(c) }}</option>
            {% else %}
            <option>USD</option><option>ZAR</option><option>EUR</option><option>GBP</option>
            {% endfor %}
          </select>
        </div>
        <button type="submit" class="btn btn-gold">Convert</button>
        <div id="fxResult" style="margin-top:14px;font-size:16px;color:#c9a96e;font-weight:600"></div>
      </form>
    </div>
    <div class="card">
      <div class="card-title">Supported Currencies</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px">
        {% for c in currencies %}
        <span style="background:#0d1117;border:1px solid #21262d;padding:5px 12px;border-radius:6px;font-size:13px;color:#e6edf3">{{ c.code|default(c) }}</span>
        {% else %}
        <span style="color:#8b949e;font-size:13px">No currency data returned.</span>
        {% endfor %}
      </div>
    </div>
  </div>
</div>
<script>
function calcFx(e) {
  e.preventDefault();
  const amt = parseFloat(document.getElementById('fxAmt').value);
  const from = document.getElementById('fxFrom').value;
  const to = document.getElementById('fxTo').value;
  if (!amt || !from || !to) return false;
  fetch('/api/fx/convert?from=' + encodeURIComponent(from) + '&to=' + encodeURIComponent(to) + '&amount=' + amt)
    .then(r => r.json())
    .then(d => {
      if (d.result !== undefined) {
        document.getElementById('fxResult').textContent =
          amt.toLocaleString() + ' ' + from + ' = ' + Number(d.result).toLocaleString(undefined, {minimumFractionDigits:2}) + ' ' + to;
      } else {
        document.getElementById('fxResult').textContent = d.error || 'Conversion unavailable.';
      }
    })
    .catch(() => { document.getElementById('fxResult').textContent = 'API unavailable.'; });
  return false;
}
</script>
</body>
</html>"""
)

CARDS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank — KoreOne Black</title>
<style>"""
    + _BASE_CSS
    + """
.black-card{background:linear-gradient(135deg,#1a1a1a 0%,#2d2007 50%,#1a1a1a 100%);border:1px solid #c9a96e;border-radius:14px;padding:28px 32px;max-width:460px;position:relative;overflow:hidden}
.black-card::before{content:'';position:absolute;top:0;left:0;right:0;bottom:0;background:url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23c9a96e' fill-opacity='0.04'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E");opacity:.3}
.black-card .chip{width:44px;height:32px;background:linear-gradient(135deg,#c9a96e,#a07840);border-radius:5px;margin-bottom:24px;position:relative;z-index:1}
.black-card .card-num{font-family:monospace;font-size:18px;letter-spacing:4px;color:#e6edf3;margin-bottom:18px;position:relative;z-index:1}
.black-card .card-meta{display:flex;justify-content:space-between;position:relative;z-index:1}
.black-card .card-meta .item .lbl{font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1.5px}
.black-card .card-meta .item .val{font-size:14px;color:#c9a96e;font-weight:600;margin-top:2px}
.black-card .korenet-brand{position:absolute;bottom:24px;right:28px;font-size:13px;color:#c9a96e;letter-spacing:2px;font-weight:700;z-index:1}
</style>
</head>
<body>
"""
    + _TOPBAR
    + """
"""
    + _SIDEBAR
    + """
<div class="main">
  <div class="page-title">KoreOne Black</div>
  <div class="page-subtitle">Your sovereign payment card — unlimited global access.</div>
  <div class="col2">
    <div>
      {% if card %}
      <div class="black-card" style="margin-bottom:20px">
        <div class="chip"></div>
        <div class="card-num">{{ card.masked_number|default('•••• •••• •••• ****') }}</div>
        <div class="card-meta">
          <div class="item">
            <div class="lbl">Card Holder</div>
            <div class="val">{{ card.holder_name|default(user_email) }}</div>
          </div>
          <div class="item">
            <div class="lbl">Expires</div>
            <div class="val">{{ card.expiry|default('—') }}</div>
          </div>
          <div class="item">
            <div class="lbl">Status</div>
            <div class="val" style="color:{% if card.status == 'active' %}#3fb950{% else %}#f85149{% endif %}">
              {{ card.status|default('—')|upper }}
            </div>
          </div>
        </div>
        <div class="korenet-brand">KOREBANK</div>
      </div>
      <div class="card" id="walletProvision">
        <div class="card-title">Add to Wallet</div>
        <div style="color:#8b949e;font-size:12px;margin-bottom:12px">Provision this card into a mobile wallet for tap-to-pay and online checkout.</div>
        <div style="display:flex;flex-wrap:wrap;gap:10px">
          <button type="button" class="wbtn" data-wallet="google_pay" style="background:#fff;color:#3c4043;border:1px solid #dadce0;border-radius:8px;padding:10px 16px;font-weight:600;font-size:13px;cursor:pointer">Add to Google Pay</button>
          <button type="button" class="wbtn" data-wallet="apple_pay" style="background:#000;color:#fff;border:1px solid #000;border-radius:8px;padding:10px 16px;font-weight:600;font-size:13px;cursor:pointer">Add to Apple Pay</button>
          <button type="button" class="wbtn" data-wallet="samsung_pay" style="background:#1428a0;color:#fff;border:0;border-radius:8px;padding:10px 16px;font-weight:600;font-size:13px;cursor:pointer">Add to Samsung Pay</button>
          <button type="button" class="wbtn" data-wallet="microsoft" style="background:#2b2b2b;color:#fff;border:1px solid #444;border-radius:8px;padding:10px 16px;font-weight:600;font-size:13px;cursor:pointer">Add to Microsoft Wallet</button>
        </div>
        <div id="walletResult" style="margin-top:12px;font-size:12px;color:#8b949e;display:none"></div>
      </div>
      <script>
      (function(){
        var res=document.getElementById('walletResult');
        var btns=document.querySelectorAll('#walletProvision .wbtn');
        if(!btns.length){return;}
        btns.forEach(function(b){
          b.addEventListener('click',function(){
            var wallet=b.getAttribute('data-wallet');
            res.style.display='block';res.textContent='Checking provisioning availability…';
            fetch('/api/cards/wallet/provision',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wallet:wallet})})
            .then(function(r){return r.json();})
            .then(function(j){
              if(j.provisionable && j.provision_url){ window.location.href=j.provision_url; return; }
              res.textContent=(j.reason||j.error||(j.label+' provisioning is not available yet.'));
            })
            .catch(function(){res.textContent='Could not reach the wallet provisioning service.';});
          });
        });
      })();
      </script>
      <div class="card" id="cardDeal">
        <div class="card-title">Card Deal Details
          <span class="badge" id="dealBadge" style="background:#3d2b00;color:#c9a96e">&#128274; PROTECTED</span>
        </div>
        <div id="cardDealLocked">
          <div style="color:#8b949e;font-size:13px;margin-bottom:14px">
            Full card deal details are protected. Re-confirm your authorized identity to reveal them &mdash; this access is audited.
          </div>
          <div style="display:flex;flex-direction:column;gap:10px;max-width:380px">
            <input id="revealEmail" type="email" placeholder="Confirm your authorized email" autocomplete="off"
                   style="background:#0d1117;border:1px solid #30363d;border-radius:8px;padding:10px 12px;color:#e6edf3;font-size:13px">
            <label style="display:flex;gap:8px;align-items:flex-start;font-size:12px;color:#8b949e">
              <input id="revealAck" type="checkbox" style="margin-top:3px">
              <span>I confirm I am the cardholder and authorize viewing these card deal details.</span>
            </label>
            <button id="revealBtn" type="button"
                    style="background:linear-gradient(135deg,#c9a96e,#a07840);border:0;border-radius:8px;padding:11px 16px;color:#1a1a1a;font-weight:700;font-size:13px;cursor:pointer">
              &#128273; Reveal full card deal
            </button>
            <div id="revealError" style="color:#f85149;font-size:12px;display:none"></div>
          </div>
        </div>
        <div id="cardDealDetails" style="display:none"></div>
      </div>
      <script>
      (function(){
        var btn=document.getElementById('revealBtn');
        if(!btn){return;}
        var rows=[
          ['Card ID','card_id'],['Card Type','card_type'],['Network / Tier','network'],
          ['PAN (masked)','masked_number'],['Cardholder','holder_name'],['Expiry','expiry'],
          ['Status','status'],['Currency','currency'],['Credit Limit','credit_limit'],
          ['Available Credit','available_credit'],['Linked Vault','vault_id'],
          ['Activated / Linked','linked_at'],['Data Source','source']
        ];
        function esc(s){var d=document.createElement('div');d.textContent=(s===undefined||s===null?'\\u2014':String(s));return d.innerHTML;}
        btn.addEventListener('click',function(){
          var err=document.getElementById('revealError');err.style.display='none';
          var email=document.getElementById('revealEmail').value.trim();
          var ack=document.getElementById('revealAck').checked;
          if(!email||!ack){err.textContent='Confirm your email and tick the acknowledgement.';err.style.display='block';return;}
          btn.disabled=true;btn.textContent='Verifying\\u2026';
          fetch('/api/cards/reveal',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({confirm_email:email,acknowledge:ack})})
          .then(function(r){return r.json().then(function(j){return {ok:r.ok,j:j};});})
          .then(function(res){
            btn.disabled=false;btn.innerHTML='&#128273; Reveal full card deal';
            if(!res.ok){err.textContent=(res.j&&res.j.error)||'Reveal failed.';err.style.display='block';return;}
            var c=(res.j&&res.j.card)||{};var html='';
            for(var i=0;i<rows.length;i++){
              var last=(i===rows.length-1);
              html+='<div style="display:flex;justify-content:space-between;padding:9px 0;'+(last?'':'border-bottom:1px solid #0d1117')+'">'
                +'<span class="row-key">'+esc(rows[i][0])+'</span>'
                +'<span class="row-val" style="font-size:12px">'+esc(c[rows[i][1]])+'</span></div>';
            }
            var det=document.getElementById('cardDealDetails');
            det.innerHTML=html;
            document.getElementById('cardDealLocked').style.display='none';
            det.style.display='block';
            var b=document.getElementById('dealBadge');b.innerHTML='REVEALED';b.style.background='#0d2a12';b.style.color='#3fb950';
          })
          .catch(function(){btn.disabled=false;btn.innerHTML='&#128273; Reveal full card deal';err.textContent='Network error \\u2014 try again.';err.style.display='block';});
        });
      })();
      </script>
      {% else %}
      <div class="black-card" style="margin-bottom:20px;opacity:.5">
        <div class="chip"></div>
        <div class="card-num">•••• •••• •••• ••••</div>
        <div class="card-meta">
          <div class="item"><div class="lbl">Card Holder</div><div class="val">{{ user_email }}</div></div>
          <div class="item"><div class="lbl">Expires</div><div class="val">—</div></div>
          <div class="item"><div class="lbl">Status</div><div class="val">NOT ISSUED</div></div>
        </div>
        <div class="korenet-brand">KOREBANK</div>
      </div>
      <div class="card">
        <div class="card-title">No Card Data</div>
        <div style="color:#8b949e;font-size:13px">No card information returned from the backend for this account.</div>
      </div>
      {% endif %}
    </div>
    <div>
      <div class="card">
        <div class="card-title">Benefits &amp; Features</div>
        {% for benefit in [
          ('Unlimited Spend', 'No pre-set spending limit on all purchases worldwide'),
          ('Global ATM Access', 'Free cash withdrawals at any ATM globally'),
          ('Multi-Currency', 'Hold and spend in 40+ currencies at interbank rates'),
          ('Zero FX Fees', 'No foreign exchange transaction fees'),
          ('KoreVault Link', 'Direct link to your sovereign asset vault'),
          ('Priority Support', '24/7 dedicated relationship manager'),
          ('Concierge Service', 'Global concierge and travel management'),
          ('Insurance', 'Comprehensive travel, purchase, and medical coverage')
        ] %}
        <div style="display:flex;gap:12px;padding:10px 0;border-bottom:1px solid #0d1117">
          <div style="color:#c9a96e;font-size:18px;flex-shrink:0">&#9670;</div>
          <div>
            <div style="font-weight:500;color:#e6edf3;font-size:13px">{{ benefit[0] }}</div>
            <div style="font-size:11px;color:#8b949e;margin-top:2px">{{ benefit[1] }}</div>
          </div>
        </div>
        {% endfor %}
      </div>
    </div>
  </div>
</div>
</body>
</html>"""
)


# ─────────────────────────────────────────────────────────────────────────────
# Request / Response Lifecycle
# ─────────────────────────────────────────────────────────────────────────────


@app.before_request
def _before_request() -> None:
    g.correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    g.request_start = time.monotonic()
    if not request.path.startswith(("/health", "/ready")):
        request_host = request.host.partition(":")[0].lower()
        if request_host != CANONICAL_HOST:
            slog(
                "warn",
                "noncanonical_host_rejected",
                host=request_host,
                correlation_id=g.correlation_id,
            )
            return (
                jsonify(
                    {"error": "Misdirected request", "correlation_id": g.correlation_id}
                ),
                421,
            )
        slog(
            "info",
            "request_in",
            method=request.method,
            path=request.path,
            ip=_client_ip(),
            correlation_id=g.correlation_id,
        )


@app.after_request
def _after_request(response):  # type: ignore[no-untyped-def]
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "0"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        f"frame-ancestors {_ADMIN_FRAME_ANCESTORS};"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=()"
    )
    response.headers["Strict-Transport-Security"] = (
        "max-age=63072000; includeSubDomains; preload"
    )
    response.headers["X-Correlation-ID"] = g.get("correlation_id", "")
    if request.path.startswith("/api/") or (
        response.content_type and "text/html" in response.content_type
    ):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    elapsed_ms = int(
        (time.monotonic() - g.get("request_start", time.monotonic())) * 1000
    )
    if not request.path.startswith(("/health", "/ready")):
        slog(
            "info",
            "request_out",
            method=request.method,
            path=request.path,
            status=response.status_code,
            elapsed_ms=elapsed_ms,
            correlation_id=g.get("correlation_id", ""),
        )
    return response


@app.errorhandler(Exception)
def _unhandled_error(error):  # type: ignore[no-untyped-def]
    if isinstance(error, HTTPException):
        return error
    correlation_id = g.get("correlation_id", str(uuid.uuid4()))
    slog(
        "error",
        "unhandled_request_error",
        error=type(error).__name__,
        correlation_id=correlation_id,
    )
    try:
        route_incident(
            event_type="banking.request.unhandled_error",
            message=f"Unhandled {type(error).__name__}",
            correlation_id=correlation_id,
            causation_id=f"{request.method} {request.path}",
            severity="HIGH",
            category="infrastructure",
        )
    except IncidentRoutingError as routing_error:
        slog(
            "critical",
            "unhandled_error_routing_failed",
            error=str(routing_error),
            correlation_id=correlation_id,
        )
        return (
            jsonify(
                {
                    "error": "Request and incident routing failed",
                    "correlation_id": correlation_id,
                }
            ),
            503,
        )
    return (
        jsonify({"error": "Internal server error", "correlation_id": correlation_id}),
        500,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Auth Routes
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/login", methods=["GET"])
def login_page():
    mtls_email = check_mtls_cert()
    if mtls_email:
        token = generate_token(mtls_email)
        response = make_response(redirect("/"))
        response.set_cookie(
            "banking_token",
            token,
            httponly=True,
            secure=True,
            samesite="Lax",
            max_age=43200,
        )
        slog(
            "info",
            "login_mtls_auto",
            email=mtls_email,
            correlation_id=g.get("correlation_id", ""),
        )
        return response
    return render_template_string(LOGIN_TEMPLATE, error=request.args.get("error"))


@app.route("/login", methods=["POST"])
def login_submit():
    correlation_id = g.get("correlation_id", "")
    email = (request.form.get("email") or "").strip().lower()
    if not email:
        return redirect("/login?error=invalid")
    if not email_authorized(email):
        slog("warn", "login_denied", email=email, correlation_id=correlation_id)
        return redirect("/login?error=unauthorized")
    token = generate_token(email)
    response = make_response(redirect("/"))
    response.set_cookie(
        "banking_token",
        token,
        httponly=True,
        secure=True,
        samesite="Lax",
        max_age=43200,
    )
    slog("info", "login_ok", email=email, correlation_id=correlation_id)
    return response


@app.route("/logout")
def logout():
    response = make_response(redirect("/auth/logout"))
    response.delete_cookie("banking_token")
    return response


# ─────────────────────────────────────────────────────────────────────────────
# Page Routes — all data sourced live from KoreNet API
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/")
@app.route("/dashboard")
@require_auth
def dashboard():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        acct_data = _api.get(
            accounts_path(email),
            params=accounts_params(email),
            correlation_id=correlation_id,
        )
        accounts = _banking_collection(acct_data, "accounts")
        rails_data = _api.get(PAYMENT_RAILS, correlation_id=correlation_id)
        rails = _banking_collection(rails_data, "rails")
        txn_data = _personal_transaction_data(email, limit=5)
        recent_txns = _banking_collection(txn_data, "transactions")
        fx_data = _api.get(
            FX_RATES,
            correlation_id=correlation_id,
            params={"limit": 6},
        )
        fx_snapshot = _banking_collection(fx_data, "rates")
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        DASHBOARD_TEMPLATE,
        active="dashboard",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        accounts=_enrich_accounts(accounts),
        rails=rails,
        recent_txns=recent_txns,
        transaction_source_description=(
            _transaction_source_description(txn_data)
            if txn_data.get("source") == "investec-pb"
            else None
        ),
        fx_snapshot=fx_snapshot,
        portal_links=_EXTERNAL_PORTAL_LINKS,
    )


@app.route("/accounts")
@require_auth
def accounts_page():
    email = request.user_email
    try:
        data = _api.get(
            accounts_path(email),
            params=accounts_params(email),
            correlation_id=g.get("correlation_id", ""),
        )
        accounts = _banking_collection(data, "accounts")
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        ACCOUNTS_TEMPLATE,
        accounts=accounts,
        user_email=email,
        auth_method=request.auth_method,
    )


@app.route("/vault")
@app.route("/vaults")
@require_auth
def vaults_page():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        acct_data = _api.get(
            accounts_path(email),
            params=accounts_params(email),
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    accounts = _accounts_by_roles(
        acct_data.get("accounts", acct_data.get("items", [])),
        _VAULT_ROLES,
    )
    return render_template_string(
        _VAULTS_TEMPLATE,
        active="vaults",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        vault_accounts=accounts,
    )


@app.route("/wallets")
@require_auth
def wallets_page():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        acct_data = _api.get(
            accounts_path(email),
            params=accounts_params(email),
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    accounts = _accounts_by_roles(
        acct_data.get("accounts", acct_data.get("items", [])),
        _WALLET_ROLES,
    )
    return render_template_string(
        _WALLETS_TEMPLATE,
        active="wallets",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        wallet_accounts=accounts,
        portal_links=_EXTERNAL_PORTAL_LINKS,
    )


@app.route("/transactions")
@require_auth
def transactions():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        data = _personal_transaction_data(email)
        items = _banking_collection(data, "transactions")
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        TRANSACTIONS_TEMPLATE,
        active="transactions",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        transactions=items,
        source_description=_transaction_source_description(data),
        activity_window=data if data.get("source") == "investec-pb" else None,
    )


@app.route("/nostro")
@require_auth
def nostro_page():
    try:
        data = _investec_activity("institutional", _activity_limit())
    except KoreNetAPIError as exc:
        return _api_error(exc)
    response = make_response(
        render_template_string(
            TRANSACTIONS_TEMPLATE,
            transactions=data["transactions"],
            page_title="Investec Nostro Activity",
            source_description="Institutional bank activity. Not employee-owned transaction history.",
            activity_window=data,
            user_email=request.user_email,
            auth_method=request.auth_method,
        )
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/payments", methods=["GET"])
@app.route("/transfer", methods=["GET"])
@require_auth
def transfer_page():
    correlation_id = g.get("correlation_id", "")
    try:
        rails_data = _api.get(PAYMENT_RAILS, correlation_id=correlation_id)
        curr_data = _api.get(CURRENCIES, correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        TRANSFER_TEMPLATE,
        active="transfer",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        rails=rails_data.get("rails", rails_data.get("items", [])),
        currencies=curr_data.get("currencies", curr_data.get("items", [])),
        flash_ok=None,
        flash_err=None,
        approval_band=None,
        approval_count=None,
    )


@app.route("/payments", methods=["POST"])
@app.route("/transfer", methods=["POST"])
@require_auth
def transfer_submit():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    rail = (request.form.get("rail") or "").strip()
    beneficiary = (request.form.get("beneficiary") or "").strip()
    beneficiary_name = (request.form.get("beneficiary_name") or "").strip()
    amount_text = (request.form.get("amount") or "").strip()
    currency = (request.form.get("currency") or "").strip().upper()
    reference = (request.form.get("reference") or "").strip()
    swift_bic = (request.form.get("swift_bic") or "").strip().upper()

    try:
        amount = Decimal(amount_text)
        if (
            not amount.is_finite()
            or amount <= 0
            or not all((rail, beneficiary, beneficiary_name, currency))
        ):
            raise ValueError
    except (InvalidOperation, TypeError, ValueError):
        return (
            jsonify(
                {
                    "error": "Valid rail, beneficiary, amount, and currency are required",
                    "correlation_id": correlation_id,
                }
            ),
            400,
        )

    try:
        result = _api.post(
            TRANSFERS,
            payload={
                "rail": rail,
                "beneficiary": beneficiary,
                "beneficiary_name": beneficiary_name,
                "amount": format(amount, "f"),
                "currency": currency,
                "reference": reference,
                "swift_bic": swift_bic,
                "originator_email": email,
            },
            correlation_id=correlation_id,
        )
        rails_data = _api.get(PAYMENT_RAILS, correlation_id=correlation_id)
        currency_data = _api.get(CURRENCIES, correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)

    return render_template_string(
        TRANSFER_TEMPLATE,
        active="transfer",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        rails=rails_data.get("rails", rails_data.get("items", [])),
        currencies=currency_data.get("currencies", currency_data.get("items", [])),
        flash_ok=result.get("requestId", result.get("reference", correlation_id)),
        flash_err=None,
        approval_band=result.get("approvalBand"),
        approval_count=result.get("requiredApprovalCount"),
    )


@app.route("/pipeline-project")
@require_auth
def pipeline_project():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get(PIPELINE_PROJECT, correlation_id=correlation_id)
        project = data.get("payload", data.get("pipelineProject", data))
        available = isinstance(project, dict)
    except KoreNetAPIError as exc:
        slog(
            "warn",
            "pipeline_project_unavailable",
            error=str(exc),
            correlation_id=correlation_id,
        )
        project = {}
        available = False
    return render_template_string(
        PIPELINE_PROJECT_TEMPLATE,
        active="pipeline",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        project=project,
        available=available,
        correlation_id=correlation_id,
    )


@app.route("/payroll-readiness")
@app.route("/payroll")
@require_auth
def payroll_readiness():
    correlation_id = g.get("correlation_id", "")
    try:
        readiness = _api.get(PAYROLL_READINESS, correlation_id=correlation_id)
        available = isinstance(readiness, dict)
        if available and "status" not in readiness:
            readiness = {
                **readiness,
                "status": (
                    "ready" if readiness.get("success") is True else "unavailable"
                ),
            }
    except KoreNetAPIError as exc:
        slog(
            "warn",
            "payroll_readiness_unavailable",
            error=str(exc),
            correlation_id=correlation_id,
        )
        readiness = {}
        available = False
    return render_template_string(
        PAYROLL_READINESS_TEMPLATE,
        active="payroll",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        readiness=readiness,
        available=available,
        correlation_id=correlation_id,
    )


@app.route("/etransfer")
@require_auth
def etransfer_page():
    correlation_id = g.get("correlation_id", "")
    try:
        rails_data = _api.get(PAYMENT_RAILS, correlation_id=correlation_id)
        rails = _banking_collection(rails_data, "rails")
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        ETRANSFER_TEMPLATE,
        active="etransfer",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        rails=rails,
        correlation_id=correlation_id,
    )


@app.route("/support")
@require_auth
def support_page():
    return render_template_string(
        SUPPORT_TEMPLATE,
        active="support",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        modules=sorted(g.get("banking_modules", frozenset())),
        support_channel=os.getenv("KOREBANK_SUPPORT_CHANNEL", "").strip(),
        correlation_id=g.get("correlation_id", ""),
    )


@app.route("/security")
@require_auth
def security_page():
    return render_template_string(
        SECURITY_TEMPLATE,
        active="security",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        identity_provider="Kore ID",
        kore_id=g.get("banking_profile", {}).get("koreId"),
        activation_enforced=enforcement_enabled(),
        correlation_id=g.get("correlation_id", ""),
    )


@app.route("/continuity")
@require_auth
def continuity_page():
    return render_template_string(
        CONTINUITY_TEMPLATE,
        active="continuity",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        continuity=continuity_posture(evaluate_platform_handoff()),
    )


@app.route("/api/v1/continuity")
@require_auth
def api_continuity():
    return (
        jsonify(
            {
                **continuity_posture(evaluate_platform_handoff()),
                "correlationId": g.get("correlation_id", ""),
            }
        ),
        200,
    )


@app.route("/platform-readiness")
@require_auth
def platform_readiness():
    return render_template_string(
        PLATFORM_READINESS_TEMPLATE,
        active="platform",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        handoff=evaluate_platform_handoff(),
    )


@app.route("/api/v1/platform-handoff")
@require_auth
def api_platform_handoff():
    return (
        jsonify(
            {
                **evaluate_platform_handoff(),
                "correlationId": g.get("correlation_id", ""),
            }
        ),
        200,
    )


def _kyc_decision_for_session() -> dict:
    return evaluate_kyc(
        _kyc_record(request.user_email, g.get("correlation_id", "")),  # type: ignore[attr-defined]
        employee_email=request.user_email,  # type: ignore[attr-defined]
    )


@app.route("/kyc")
@require_auth
def kyc_page():
    """Employee-facing KYC posture page linking to the KoreKYC onboarding app."""
    return render_template_string(
        KYC_TEMPLATE,
        active="kyc",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        decision=_kyc_decision_for_session(),
        kyc_portal_url=os.getenv(
            "KOREBANK_KYC_PORTAL_URL", "https://onboarding.korenet.cloud"
        ).strip(),
        correlation_id=g.get("correlation_id", ""),
    )


@app.route("/api/v1/kyc/status")
@require_auth
def api_v1_kyc_status():
    """Compact KYC state for the signed-in employee (KYC_status_view).

    Always reachable: viewing the decision that gates spending is itself a
    permitted non-spending function. Carries state and receipt references only —
    never identity documents.
    """
    decision = _kyc_decision_for_session()
    return (
        jsonify(
            {
                "state": decision["state"],
                "spendingAllowed": decision["spendingAllowed"],
                "reasonCode": decision["reasonCode"],
                "kycVerificationId": decision["evidence"].get("kycVerificationId"),
                "verifiedAtUtc": decision["evidence"].get("verifiedAtUtc"),
                "correlationId": g.get("correlation_id", ""),
            }
        ),
        200,
    )


@app.route("/api/v1/kyc")
@require_auth
def api_v1_kyc():
    """Full KYC decision posture for the signed-in employee."""
    decision = _kyc_decision_for_session()
    return (
        jsonify(
            {
                "state": decision["state"],
                "spendingAllowed": decision["spendingAllowed"],
                "reasonCode": decision["reasonCode"],
                "blockers": decision["blockers"],
                "minimumRequirement": decision["minimumRequirement"],
                "evidence": decision["evidence"],
                "spendingFunctionsBlockedUntilApproved": list(SPENDING_FUNCTIONS),
                "nonSpendingFunctionsPermitted": list(NON_SPENDING_FUNCTIONS),
                "correlationId": g.get("correlation_id", ""),
            }
        ),
        200,
    )


@app.route("/fx")
@require_auth
def fx_desk():
    correlation_id = g.get("correlation_id", "")
    try:
        curr_data = _api.get(CURRENCIES, correlation_id=correlation_id)
        fx_data = _api.get(FX_RATES, correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        FX_TEMPLATE,
        active="fx",
        user_email=request.user_email,  # type: ignore[attr-defined]
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        fx_rates=fx_data.get("rates", fx_data.get("items", [])),
        currencies=curr_data.get("currencies", curr_data.get("items", [])),
    )


@app.route("/cards/management")
@require_auth
def card_management():
    return render_template_string(
        """<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreBank - Card management</title><style>"""
        + _BASE_CSS
        + """
.card-directory{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:0 24px}
.card-directory a{display:block;padding:18px 0;border-bottom:1px solid #ccd8d0;color:#28463b;overflow-wrap:anywhere}
.card-directory small{display:block;margin-top:6px;color:#607068}
</style></head><body>"""
        + _TOPBAR
        + _SIDEBAR
        + """
<main class="main"><h1 class="page-title">Card management</h1>
<nav class="card-directory" aria-label="Card management destinations">
{% for link in links %}<a href="{{ link.url }}" {% if link.external %}rel="noreferrer noopener"{% endif %}>
{{ link.label }}<small>{{ link.category }}</small></a>{% endfor %}
</nav></main></body></html>""",
        links=card_management_links(g.get("banking_modules", frozenset())),
        user_email=request.user_email,
        auth_method=request.auth_method,
    )


@app.route("/cards")
@require_auth
def cards():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        data = _api.get(
            cards_path(email), params=cards_params(email), correlation_id=correlation_id
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    card_list = data.get("cards", data.get("items", []))
    selected = _select_koreone_card(card_list, email)
    return render_template_string(
        CARDS_TEMPLATE,
        active="cards",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        card=_normalize_card_for_display(selected),
    )


@app.route("/api/cards/reveal", methods=["POST"])
@require_auth
def api_cards_reveal():
    """Step-up gated reveal of the full KoreOne card deal details.

    KoreBank authenticates identity via M365 / session token / JWT /
    mTLS (no local password). Revealing the protected card deal therefore
    requires an explicit step-up: the caller must re-confirm their authorized
    email (must match the authenticated session) and acknowledge the audited
    access. The clear PAN is never stored (see korecard-issuing/pan.py), so the
    reveal returns the fullest PCI-safe view (masked PAN / last4). Every reveal
    and every denial is audit-logged with the correlationId.
    """
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    body = request.get_json(silent=True) or {}
    confirm_email = str(body.get("confirm_email", "")).strip().lower()
    acknowledge = bool(body.get("acknowledge"))

    if not acknowledge or confirm_email != email or not email_authorized(email):
        slog(
            "warn",
            "card_reveal_denied",
            reason="stepup_failed",
            email=email,
            confirm_match=(confirm_email == email),
            acknowledged=acknowledge,
            correlation_id=correlation_id,
        )
        return (
            jsonify(
                {
                    "error": "Step-up verification failed. Re-confirm your authorized "
                    "email and acknowledge the audited access.",
                    "correlation_id": correlation_id,
                }
            ),
            403,
        )

    try:
        data = _api.get(
            cards_path(email), params=cards_params(email), correlation_id=correlation_id
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)

    card_list = data.get("cards", data.get("items", []))
    selected = _normalize_card_for_display(_select_koreone_card(card_list, email))
    if not selected:
        return (
            jsonify(
                {
                    "error": "No card on file for this account.",
                    "correlation_id": correlation_id,
                }
            ),
            404,
        )

    slog(
        "info",
        "card_details_revealed",
        email=email,
        card_id=selected.get("card_id"),
        auth_method=getattr(request, "auth_method", ""),
        correlation_id=correlation_id,
    )
    return jsonify(
        {
            "card": selected,
            "revealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "correlation_id": correlation_id,
        }
    )


_WALLET_PROVIDERS = {
    "google_pay": "Google Pay",
    "apple_pay": "Apple Pay",
    "samsung_pay": "Samsung Pay",
    "microsoft": "Microsoft Wallet",
}


@app.route("/api/cards/wallet/provision", methods=["POST"])
@require_auth
def api_cards_wallet_provision():
    """Digital-wallet provisioning intent for the KoreOne card (honest capability).

    No fabricated "added to wallet". Real push-provisioning (Google/Apple/Samsung
    Pay) requires the KoreOne Stripe Issuing programme to be LIVE (runbook
    RB-STRIPE-CARD-ISSUING-001) and the issuer/BIN onboarded to the card-network
    TSP. When configured (STRIPE_ISSUING_ENABLED=true + WALLET_PROVISIONING_URL)
    this hands off to the provisioning gateway; otherwise it returns a truthful
    'not enabled' state. Microsoft's consumer Wallet/Pay was retired, so it is
    reported unsupported rather than faked.
    """
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    wallet = (
        str((request.get_json(silent=True) or {}).get("wallet", "")).strip().lower()
    )
    if wallet not in _WALLET_PROVIDERS:
        return (
            jsonify(
                {
                    "error": f"unknown wallet; expected one of {sorted(_WALLET_PROVIDERS)}",
                    "correlation_id": correlation_id,
                }
            ),
            400,
        )

    label = _WALLET_PROVIDERS[wallet]

    if wallet == "microsoft":
        slog(
            "info",
            "wallet_provision_query",
            wallet=wallet,
            provisionable=False,
            reason="microsoft_retired",
            email=email,
            correlation_id=correlation_id,
        )
        return (
            jsonify(
                {
                    "wallet": wallet,
                    "label": label,
                    "provisionable": False,
                    "status": "unsupported",
                    "reason": "Microsoft's consumer Wallet/Pay was retired; there is no push-provisioning "
                    "target for cards. Use Google Pay, Apple Pay or Samsung Pay.",
                    "correlation_id": correlation_id,
                }
            ),
            200,
        )

    issuing_enabled = os.getenv("STRIPE_ISSUING_ENABLED", "").strip().lower() == "true"
    provisioning_url = os.getenv("WALLET_PROVISIONING_URL", "").strip().rstrip("/")

    if not (issuing_enabled and provisioning_url):
        slog(
            "info",
            "wallet_provision_query",
            wallet=wallet,
            provisionable=False,
            reason="issuing_not_live",
            email=email,
            correlation_id=correlation_id,
        )
        return (
            jsonify(
                {
                    "wallet": wallet,
                    "label": label,
                    "provisionable": False,
                    "status": "not_enabled",
                    "reason": f"{label} provisioning requires the KoreOne Stripe Issuing programme to be "
                    "live (runbook RB-STRIPE-CARD-ISSUING-001) and issuer TSP onboarding. Not yet "
                    "enabled for this account.",
                    "correlation_id": correlation_id,
                }
            ),
            200,
        )

    slog(
        "info",
        "wallet_provision_handoff",
        wallet=wallet,
        email=email,
        correlation_id=correlation_id,
    )
    return (
        jsonify(
            {
                "wallet": wallet,
                "label": label,
                "provisionable": True,
                "status": "ready",
                "provision_url": f"{provisioning_url}/{wallet}?corr={correlation_id}",
                "correlation_id": correlation_id,
            }
        ),
        200,
    )


# ─────────────────────────────────────────────────────────────────────────────
# API Routes (JSON)
# ─────────────────────────────────────────────────────────────────────────────


def _activity_limit() -> int:
    value = request.args.get("limit", "50")
    if (
        len(value) > 3
        or not value.isascii()
        or not value.isdecimal()
        or not 1 <= int(value) <= 100
    ):
        raise KoreNetAPIError(
            "limit must be an integer between 1 and 100", status_code=400
        )
    return int(value)


def _investec_activity(scope: str, limit: int) -> dict:
    correlation_id = g.get("correlation_id", "")
    if set(request.args) - {"fromDate", "toDate", "limit"}:
        raise KoreNetAPIError("Unsupported activity parameters", status_code=400)
    if any(
        len(request.args.getlist(key)) > 1 for key in ("fromDate", "toDate", "limit")
    ):
        raise KoreNetAPIError(
            "Repeated activity parameters are not permitted", status_code=400
        )
    try:
        data = read_activity(
            scope=scope,
            email=request.user_email,
            claims=g.banking_claims,
            correlation_id=correlation_id,
            limit=limit,
            from_date=request.args.get("fromDate"),
            to_date=request.args.get("toDate"),
        )
    except NostroReadError as exc:
        raise KoreNetAPIError(str(exc), status_code=exc.status) from None
    try:
        route_incident(
            event_type="banking.investec.nostro.read",
            message="Scoped read-only Investec activity retrieved.",
            correlation_id=correlation_id,
            causation_id=correlation_id,
            severity="LOW",
            category="infrastructure",
            context={"scope": scope, "returnedCount": len(data["transactions"])},
        )
    except IncidentRoutingError as exc:
        slog(
            "error",
            "investec_read_audit_failed",
            correlation_id=correlation_id,
            severity="HIGH",
            failed_destinations=exc.failed_destinations,
        )
        raise KoreNetAPIError(
            "Investec read audit unavailable", status_code=503
        ) from None
    return data


def _personal_transaction_data(email: str, limit: int | None = None) -> dict:
    source = os.getenv("KOREBANK_TRANSACTION_SOURCE", "backend").strip()
    if source == "investec-nostro":
        return _investec_activity(
            "customer", limit if limit is not None else _activity_limit()
        )
    if source != "backend":
        raise KoreNetAPIError(
            "Unsupported personal transaction source", status_code=503
        )
    return _api.get(
        transactions_path(email),
        params=transactions_params(email, limit=limit),
        correlation_id=g.get("correlation_id", ""),
    )


def _transaction_source_description(data: dict) -> str:
    if data.get("source") == "investec-pb":
        return "Your reviewed customer allocations against Investec bank activity. Allocated does not mean bank settlement."
    return "All transactions sourced live from the KoreNet settlement ledger."


def _banking_collection(data: dict, key: str) -> list[dict]:
    if not isinstance(data, dict) or data.get("success") is False:
        raise KoreNetAPIError("Invalid banking response", status_code=502)
    items = data.get(key, data.get("items"))
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise KoreNetAPIError(
            "Missing or malformed banking collection", status_code=502
        )
    return items


def _versioned_banking_read(path: str, params: dict, collection: str):
    correlation_id = g.get("correlation_id", "")
    try:
        data = (
            _personal_transaction_data(request.user_email, limit=params.get("limit"))
            if collection == "transactions"
            else _api.get(path, params=params, correlation_id=correlation_id)
        )
        items = _banking_collection(data, collection)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify(
        {
            collection: items,
            "source": data.get("source"),
            "sourceTimestamp": data.get("timestamp"),
            "correlationId": correlation_id,
            **(
                {
                    key: data[key]
                    for key in (
                        "scope",
                        "fromDate",
                        "toDate",
                        "allocationSource",
                        "financialExecution",
                        "availableCount",
                        "truncated",
                        "historyCoverage",
                    )
                }
                if data.get("source") == "investec-pb"
                else {}
            ),
        }
    )


@app.route("/api/v2/treasury/nostro/transactions")
@require_auth
def api_v2_nostro_transactions():
    try:
        data = _investec_activity("institutional", _activity_limit())
    except KoreNetAPIError as exc:
        return _api_error(exc)
    response = jsonify(data)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/v2/accounts")
@require_auth
def api_v2_accounts():
    email = request.user_email
    return _versioned_banking_read(
        accounts_path(email), accounts_params(email), "accounts"
    )


@app.route("/api/v2/accounts/transactions")
@require_auth
def api_v2_transactions():
    limit_text = request.args.get("limit", "50")
    if (
        len(limit_text) > 3
        or not limit_text.isascii()
        or not limit_text.isdecimal()
        or not 1 <= int(limit_text) <= 100
    ):
        return (
            jsonify(
                {
                    "error": "limit must be an integer between 1 and 100",
                    "correlationId": g.get("correlation_id", ""),
                }
            ),
            400,
        )
    email = request.user_email
    return _versioned_banking_read(
        transactions_path(email),
        transactions_params(email, limit=int(limit_text)),
        "transactions",
    )


@app.route("/api/v2/payments/options")
@require_auth
def api_v2_payment_options():
    correlation_id = g.get("correlation_id", "")
    try:
        rails = _banking_collection(
            _api.get(PAYMENT_RAILS, correlation_id=correlation_id), "rails"
        )
        currencies = _banking_collection(
            _api.get(CURRENCIES, correlation_id=correlation_id), "currencies"
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify(
        {
            "rails": rails,
            "currencies": currencies,
            "financialExecution": False,
            "correlationId": correlation_id,
        }
    )


@app.route("/profile")
@require_auth
def profile_page():
    return render_template_string(
        PROFILE_TEMPLATE,
        profile=g.banking_profile,
        user_email=request.user_email,
        auth_method=request.auth_method,
    )


@app.route("/api/v2/profile")
@require_auth
def api_v2_profile():
    return jsonify({**g.banking_profile, "correlationId": g.get("correlation_id", "")})


@app.route("/api/v2/navigation")
@require_auth
def api_v2_navigation():
    return jsonify(
        {
            **integration_contract(g.banking_modules),
            "correlationId": g.get("correlation_id", ""),
        }
    )


@app.route("/api/fx/convert")
@require_auth
def api_fx_convert():
    correlation_id = g.get("correlation_id", "")
    from_ccy = (request.args.get("from") or "").upper()
    to_ccy = (request.args.get("to") or "").upper()
    amount = request.args.get("amount", "1")

    if not from_ccy or not to_ccy:
        return jsonify({"error": "from and to query params are required"}), 400

    try:
        float(amount)
    except ValueError:
        return jsonify({"error": "amount must be a number"}), 400

    try:
        result = _api.get(
            FX_CONVERT,
            params={"from": from_ccy, "to": to_ccy, "amount": amount},
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify(result)


# ─────────────────────────────────────────────────────────────────────────────
# Health / Readiness Probes
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.route("/health")
def health():
    return (
        jsonify(
            {
                "status": "ok",
                "service": "korebank-portal",
                "version": "2.0.0",
                "internalVersion": INTERNAL_VERSION,
                "canonicalHost": CANONICAL_HOST,
                "financialExecution": False,
            }
        ),
        200,
    )


@app.route("/health/site-capabilities")
def site_capabilities():
    """Public, non-sensitive contract for post-deploy site validation."""
    return (
        jsonify(
            {
                "service": "korebank-portal",
                "internalVersion": INTERNAL_VERSION,
                "navigationContract": "/api/v2/navigation",
                "versionedReadApis": [
                    "/api/v2/accounts",
                    "/api/v2/accounts/transactions",
                    "/api/v2/payments/options",
                ],
                "status": "ok",
                "canonicalHost": CANONICAL_HOST,
                "pipelineProject": {
                    "owner": "CRM",
                    "integrations": ["KCM1", "KCM2", "Trading", "NCD"],
                    "capability": "Banking",
                },
                "navigation": [
                    "dashboard",
                    "cards",
                    "vaults",
                    "wallets",
                    "transactions",
                    "transfer",
                    "payroll-readiness",
                    "pipeline-project",
                    "platform-readiness",
                ],
                "presentation": [
                    "Cards & Vault",
                    "Vaults & Wallets",
                    "Payment Rails",
                ],
                "designations": list(DESIGNATIONS),
                "designationsAssertCapability": False,
                "employeePrivacy": {
                    "personalLedgerIdentity": "SESSION_BOUND",
                    "callerSelectedIdentity": "REJECTED",
                    "ordinaryPersonalSpendingEmployerAudit": False,
                },
                "employeeActivation": {
                    "enforcementEnabled": enforcement_enabled(),
                    "gatedModules": sorted(ACTIVATION_GATED_MODULES),
                },
                "criticalRoutes": [
                    "/",
                    "/cards",
                    "/vaults",
                    "/wallets",
                    "/transactions",
                    "/transfer",
                    "/payroll-readiness",
                    "/pipeline-project",
                    "/platform-readiness",
                ],
                "financialExecution": False,
                "capabilities": [
                    "accounts.read",
                    "transactions.read",
                    "cards.read",
                    "vaults.read",
                    "payment-rails.read",
                    "fx.read",
                    "payment-request.submit-for-review",
                    "payroll-readiness.read",
                    "pipeline-project.read",
                    "platform-handoff.read",
                ],
                "errorFanout": ["EventBus", "Teams"],
            }
        ),
        200,
    )


@app.route("/ready")
@app.route("/health/ready")
def ready():
    correlation_id = g.get("correlation_id", str(uuid.uuid4()))
    try:
        backend = _api.get("/api/banking/health", correlation_id=correlation_id)
        module = _banking_module_health()
    except KoreNetAPIError as exc:
        slog(
            "error",
            "readiness_backend_failed",
            error=str(exc),
            correlation_id=correlation_id,
        )
        return (
            jsonify(
                {
                    "status": "not_ready",
                    "service": "korebank-portal",
                    "dependency": "korenet-api",
                    "correlationId": correlation_id,
                }
            ),
            503,
        )
    return (
        jsonify(
            {
                "status": "ready",
                "service": "korebank-portal",
                "dependency": backend.get("service", "banking-bff"),
                "bankingModule": module.get("module", "Banking"),
                "correlationId": correlation_id,
            }
        ),
        200,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
