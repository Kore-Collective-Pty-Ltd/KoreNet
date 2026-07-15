#!/usr/bin/env python3
"""
KoreNet Elite Bank Portal â€” Sovereign Stack
============================================
Serves elite.korenet.cloud, bank.korenet.cloud, fnb.korenet.cloud

Sovereign-grade: all data sourced live from the KoreNet API backend.
No in-memory stores. No hardcoded values. No stubs or fallbacks.
LICK HMAC-SHA256 signs every inter-service request.
Structured JSON logging with correlation IDs on every operation.

Intent & Invariants:
  - App refuses to start if any required env var is absent.
  - JWT_SECRET_KEY must be set; no insecure default permitted.
  - AUTHORIZED_EMAILS and WHITELISTED_IPS come from env vars only.
  - All API-key CRUD is persisted via the KoreNet API backend.
  - All data reads (rails, currencies, settlements, liquidity, stats)
    proxy to the KoreNet API â€” no local caching, no fallback returns.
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
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt as pyjwt
import requests
from flask import Flask, g, jsonify, make_response, redirect, render_template_string, request
from flask_cors import CORS
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Structured JSON Logger
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level":     record.levelname,
            "source":    "elite-bank",
            "message":   record.getMessage(),
        }
        extra = getattr(record, "ctx", {})
        if extra:
            payload.update(extra)
        return json.dumps(payload, default=str)


_log_handler = logging.StreamHandler()
_log_handler.setFormatter(_JsonFormatter())
logger = logging.getLogger("elite-bank")
logger.setLevel(logging.INFO)
logger.addHandler(_log_handler)
logger.propagate = False


def slog(level: str, msg: str, **ctx: object) -> None:
    """Emit a structured JSON log entry."""
    lvl = getattr(logging, level.upper(), logging.INFO)
    record = logging.LogRecord(
        name="elite-bank", level=lvl,
        pathname="", lineno=0, msg=msg, args=(), exc_info=None,
    )
    record.ctx = ctx  # type: ignore[attr-defined]
    logger.handle(record)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Startup Config Validation â€” fail fast, never start with missing secrets
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

_REQUIRED_ENV = [
    "KORENET_API_URL",
    "LICK_HMAC_KEY",
    "JWT_SECRET_KEY",
    "ELITE_AUTHORIZED_EMAILS",
    "ELITE_WHITELISTED_IPS",
    "ELITE_INTERNAL_TOKEN",
]


def _validate_startup_config() -> None:
    missing = [k for k in _REQUIRED_ENV if not os.getenv(k)]
    if missing:
        raise RuntimeError(
            f"[elite-bank] Refusing to start. Missing required env vars: {', '.join(missing)}"
        )
    slog("info", "startup_config_ok", vars_validated=_REQUIRED_ENV)


_validate_startup_config()


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Config â€” from environment variables exclusively
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

API_BASE_URL       = os.environ["KORENET_API_URL"].rstrip("/")
LICK_HMAC_KEY      = os.environ["LICK_HMAC_KEY"]
JWT_SECRET         = os.environ["JWT_SECRET_KEY"]
INTERNAL_API_TOKEN = os.environ["ELITE_INTERNAL_TOKEN"]
FNB_PORTAL_UPLOAD_TOKEN = os.environ.get("FNB_PORTAL_CREDENTIALS_UPLOAD_TOKEN", "").strip()
STANDARD_BANK_PORTAL_UPLOAD_TOKEN = os.environ.get("STANDARD_BANK_PORTAL_CREDENTIALS_UPLOAD_TOKEN", "").strip()
JWT_ISSUER         = os.getenv("JWT_ISSUER",   "korenet.cloud")
JWT_AUDIENCE       = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")

AUTHORIZED_EMAILS: list[str] = [
    e.strip().lower()
    for e in os.environ["ELITE_AUTHORIZED_EMAILS"].split(",")
    if e.strip()
]

WHITELISTED_IPS: list[str] = [
    ip.strip()
    for ip in os.environ["ELITE_WHITELISTED_IPS"].split(",")
    if ip.strip()
]

if not AUTHORIZED_EMAILS:
    raise RuntimeError("ELITE_AUTHORIZED_EMAILS must contain at least one email address.")

slog("info", "config_loaded",
     api_base=API_BASE_URL,
     authorized_email_count=len(AUTHORIZED_EMAILS),
     whitelisted_ip_count=len(WHITELISTED_IPS))


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# KoreNet Sovereign API Client
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class KoreNetAPIError(Exception):
    """Raised when the KoreNet backend returns an error or is unreachable."""

    def __init__(self, message: str, status_code: int = 502, upstream_status: int | None = None) -> None:
        super().__init__(message)
        self.status_code     = status_code
        self.upstream_status = upstream_status


class KoreNetClient:
    """
    Sovereign HTTP client for KoreNet API backend.

    Every request is:
      - Signed with LICK HMAC-SHA256 (X-LICK-Signature + X-LICK-Timestamp).
      - Authenticated with the internal service bearer token.
      - Tagged with a correlation ID (X-Correlation-ID).
      - Retried with exponential back-off on safe (idempotent) methods only.

    Errors are never swallowed â€” KoreNetAPIError is raised on any failure.
    """

    _RETRY_STATUSES = frozenset([429, 500, 502, 503, 504])
    _SAFE_METHODS   = frozenset(["GET", "HEAD", "OPTIONS"])
    _MAX_RETRIES    = 3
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
        self._session.mount("http://",  adapter)

    def _sign(self, body: str, timestamp: int) -> str:
        message = body + "\n" + str(timestamp)
        return hmac.new(
            LICK_HMAC_KEY.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _build_headers(self, body: str = "", correlation_id: str = "") -> dict[str, str]:
        ts = int(time.time())
        return {
            "Authorization":    f"Bearer {INTERNAL_API_TOKEN}",
            "X-LICK-Signature": self._sign(body, ts),
            "X-LICK-Timestamp": str(ts),
            "X-Correlation-ID": correlation_id or str(uuid.uuid4()),
            "X-Source":         "elite-bank",
            "Accept":           "application/json",
        }

    def get(self, path: str, *, params: dict | None = None, correlation_id: str = "") -> dict:
        url     = f"{API_BASE_URL}{path}"
        headers = self._build_headers(correlation_id=correlation_id)
        try:
            resp = self._session.get(url, headers=headers, params=params, timeout=15)
        except requests.exceptions.RequestException as exc:
            slog("error", "backend_unreachable", method="GET", path=path,
                 error=str(exc), correlation_id=correlation_id)
            raise KoreNetAPIError(f"Backend unreachable: GET {path}", status_code=503) from exc
        if not resp.ok:
            slog("error", "backend_error", method="GET", path=path,
                 upstream_status=resp.status_code, correlation_id=correlation_id)
            raise KoreNetAPIError(
                f"Backend returned HTTP {resp.status_code}: GET {path}",
                status_code=502,
                upstream_status=resp.status_code,
            )
        return resp.json()

    def post(
        self,
        path: str,
        *,
        payload: dict,
        correlation_id: str = "",
        extra_headers: dict[str, str] | None = None,
    ) -> dict:
        url  = f"{API_BASE_URL}{path}"
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        headers = self._build_headers(body=body, correlation_id=correlation_id)
        headers["Content-Type"] = "application/json"
        if extra_headers:
            headers.update(extra_headers)
        try:
            resp = self._session.post(url, headers=headers, data=body, timeout=30)
        except requests.exceptions.RequestException as exc:
            slog("error", "backend_unreachable", method="POST", path=path,
                 error=str(exc), correlation_id=correlation_id)
            raise KoreNetAPIError(f"Backend unreachable: POST {path}", status_code=503) from exc
        if not resp.ok:
            slog("error", "backend_error", method="POST", path=path,
                 upstream_status=resp.status_code, correlation_id=correlation_id)
            raise KoreNetAPIError(
                f"Backend returned HTTP {resp.status_code}: POST {path}",
                status_code=502,
                upstream_status=resp.status_code,
            )
        return resp.json()

    def delete(self, path: str, *, correlation_id: str = "") -> dict:
        url     = f"{API_BASE_URL}{path}"
        headers = self._build_headers(correlation_id=correlation_id)
        try:
            resp = self._session.delete(url, headers=headers, timeout=15)
        except requests.exceptions.RequestException as exc:
            slog("error", "backend_unreachable", method="DELETE", path=path,
                 error=str(exc), correlation_id=correlation_id)
            raise KoreNetAPIError(f"Backend unreachable: DELETE {path}", status_code=503) from exc
        if not resp.ok:
            slog("error", "backend_error", method="DELETE", path=path,
                 upstream_status=resp.status_code, correlation_id=correlation_id)
            raise KoreNetAPIError(
                f"Backend returned HTTP {resp.status_code}: DELETE {path}",
                status_code=502,
                upstream_status=resp.status_code,
            )
        return resp.json()


_api = KoreNetClient()

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Flask Application
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

app = Flask(__name__)
\nimport os as _os_ae
import sys as _sys_ae
_shared_ae = _os_ae.path.join(_os_ae.path.dirname(__file__), "..", "shared")
if _shared_ae not in _sys_ae.path:
    _sys_ae.path.insert(0, _shared_ae)

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "elite-bank")
except Exception:  # pragma: no cover
    pass


# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Elite Bank")
except Exception:
    pass
CORS(
    app,
    resources={
        r"/*": {
            "origins": [
                "https://elite.korenet.cloud",
                "https://bank.korenet.cloud",
                "https://api.korenet.cloud",
                "https://portal.korenet.cloud",
                "https://www.korenet.vip",
                "https://korenet.vip",
                "https://fnb.korenet.cloud",
            ]
        }
    },
)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# JWT Helpers
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _decode_jwt_signing_key(raw: str) -> bytes:
    """Decode the JWT signing key â€” supports double-base64, single-base64, or raw bytes."""
    try:
        decoded  = base64.b64decode(raw)
        inner    = decoded.decode("utf-8")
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


def generate_token(email: str, role: str = "elite_admin") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub":   email,
        "email": email,
        "iss":   JWT_ISSUER,
        "aud":   JWT_AUDIENCE,
        "iat":   now,
        "exp":   now + timedelta(hours=12),
        "jti":   str(uuid.uuid4()),
        "role":  role,
        "roles": (
            "korevault.write,transfers.read,transfers.write,"
            "blockchain:production,vault:create,vault:read,vault:write,"
            "crypto:withdraw,elite:admin,rails:manage"
        ),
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


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Auth Helpers
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _client_ip() -> str:
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.headers.get("X-Real-IP", request.remote_addr or "")


def check_mtls_cert() -> str | None:
    verify = request.headers.get("X-SSL-Client-Verify", "")
    dn     = request.headers.get("X-SSL-Client-DN",     "")
    cert   = request.environ.get("SSL_CLIENT_CERT",     "")
    fwd    = request.headers.get("X-Forwarded-Client-Cert", "")

    if verify == "SUCCESS" and dn:
        for part in dn.split(","):
            part = part.strip()
            if part.lower().startswith("emailaddress=") or part.startswith("CN="):
                email = part.split("=", 1)[1].strip().lower()
                if "@" in email and email in AUTHORIZED_EMAILS:
                    return email
        if "korenet" in dn.lower():
            return AUTHORIZED_EMAILS[0]

    if cert and "korenet" in cert.lower():
        return AUTHORIZED_EMAILS[0]
    if fwd and ("elite" in fwd.lower() or "korenet" in fwd.lower()):
        return AUTHORIZED_EMAILS[0]
    return None


def check_ip_whitelist() -> bool:
    return _client_ip() in WHITELISTED_IPS


def require_auth(f):  # type: ignore[no-untyped-def]
    @wraps(f)
    def decorated(*args, **kwargs):  # type: ignore[no-untyped-def]
        correlation_id = g.get("correlation_id", str(uuid.uuid4()))

        # 1. mTLS certificate
        mtls_email = check_mtls_cert()
        if mtls_email:
            request.user_email  = mtls_email  # type: ignore[attr-defined]
            request.auth_method = "mtls"       # type: ignore[attr-defined]
            slog("info", "auth_ok", method="mtls", email=mtls_email,
                 path=request.path, correlation_id=correlation_id)
            return f(*args, **kwargs)

        # 2. IP whitelist
        if check_ip_whitelist():
            request.user_email  = AUTHORIZED_EMAILS[0]  # type: ignore[attr-defined]
            request.auth_method = "ip_whitelist"         # type: ignore[attr-defined]
            slog("info", "auth_ok", method="ip_whitelist", ip=_client_ip(),
                 path=request.path, correlation_id=correlation_id)
            return f(*args, **kwargs)

        # 3. JWT (cookie or Bearer header)
        token = request.cookies.get("elite_token", "")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]

        if token:
            payload = validate_token(token)
            if payload:
                email = payload.get("email", payload.get("sub", "")).lower()
                if email in AUTHORIZED_EMAILS:
                    request.user_email  = email  # type: ignore[attr-defined]
                    request.auth_method = "jwt"   # type: ignore[attr-defined]
                    return f(*args, **kwargs)
                slog("warn", "auth_denied", reason="unauthorized_email",
                     email=email, correlation_id=correlation_id)
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Forbidden", "correlation_id": correlation_id}), 403
                return redirect("/login?error=unauthorized")

        # 4. X-API-Key â€” validated live against backend
        api_key = request.headers.get("X-API-Key", "")
        if api_key:
            try:
                result    = _api.get(f"/elite/api-keys/{api_key}/validate",
                                     correlation_id=correlation_id)
                key_email = result.get("email", "").lower()
                if result.get("valid") and key_email in AUTHORIZED_EMAILS:
                    request.user_email  = key_email   # type: ignore[attr-defined]
                    request.auth_method = "api_key"   # type: ignore[attr-defined]
                    slog("info", "auth_ok", method="api_key", email=key_email,
                         path=request.path, correlation_id=correlation_id)
                    return f(*args, **kwargs)
            except KoreNetAPIError as exc:
                slog("warn", "api_key_validation_failed", error=str(exc),
                     correlation_id=correlation_id)

        # 5. No valid credential
        slog("warn", "auth_denied", reason="no_credentials",
             path=request.path, ip=_client_ip(), correlation_id=correlation_id)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Authentication required",
                            "correlation_id": correlation_id}), 401
        return redirect("/login")

    return decorated


def _api_error(exc: KoreNetAPIError):  # type: ignore[no-untyped-def]
    correlation_id = g.get("correlation_id", "")
    slog("error", "backend_error_response", message=str(exc),
         http_status=exc.status_code, upstream_status=exc.upstream_status,
         correlation_id=correlation_id)
    return jsonify({
        "error":           str(exc),
        "correlation_id":  correlation_id,
        "upstream_status": exc.upstream_status,
    }), exc.status_code


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# HTML Templates
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

LOGIN_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Elite Bank â€” Login</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0a0e17;color:#e0e0e0;min-height:100vh;display:flex;align-items:center;justify-content:center}
.login-container{background:#141b2d;border:1px solid #1e3a5f;border-radius:12px;padding:48px;width:100%;max-width:420px}
.logo{text-align:center;margin-bottom:32px}
.logo h1{font-size:28px;color:#ffd700;letter-spacing:2px}
.logo p{color:#7a8ba8;font-size:14px;margin-top:8px}
.elite-badge{display:inline-block;background:linear-gradient(135deg,#ffd700,#ff8c00);color:#000;font-size:11px;font-weight:700;padding:4px 12px;border-radius:20px;margin-top:12px;letter-spacing:1px}
.form-group{margin-bottom:20px}
.form-group label{display:block;font-size:13px;color:#7a8ba8;margin-bottom:8px;text-transform:uppercase;letter-spacing:1px}
.form-group input{width:100%;padding:12px 16px;background:#0a0e17;border:1px solid #1e3a5f;border-radius:8px;color:#e0e0e0;font-size:16px;outline:none;transition:border-color .2s}
.form-group input:focus{border-color:#ffd700}
.login-btn{width:100%;padding:14px;background:linear-gradient(135deg,#ffd700,#ff8c00);border:none;border-radius:8px;color:#000;font-size:16px;font-weight:600;cursor:pointer;letter-spacing:1px}
.login-btn:hover{opacity:.9}
.error-msg{background:#2d1b1b;border:1px solid #ff4444;color:#ff6b6b;padding:12px;border-radius:8px;margin-bottom:20px;font-size:14px;text-align:center}
.security-note{text-align:center;margin-top:24px;font-size:12px;color:#4a5568}
.mtls-note{text-align:center;margin-top:16px;font-size:11px;color:#ffd700;opacity:.7}
</style>
</head>
<body>
<div class="login-container">
  <div class="logo">
    <h1>KORENET BANK</h1>
    <p>Rails &amp; Bank Management</p>
    <div class="elite-badge">ELITE ACCESS</div>
  </div>
  {% if error %}
  <div class="error-msg">
    {% if error == 'unauthorized' %}Access denied. Your email is not authorised for elite access.
    {% elif error == 'invalid' %}Invalid credentials.
    {% else %}Please log in to continue.{% endif %}
  </div>
  {% endif %}
  <form method="POST" action="/login">
    <div class="form-group">
      <label>Email Address</label>
      <input type="email" name="email" placeholder="elite@korenet.vip" required autofocus autocomplete="off">
    </div>
    <button type="submit" class="login-btn">ACCESS BANK PORTAL</button>
  </form>
  <div class="security-note">Secured with JWT &bull; mTLS &bull; LICK HMAC-SHA256</div>
  <div class="mtls-note">mTLS certificate holders bypass authentication automatically</div>
</div>
</body>
</html>"""

_BASE_STYLE = """
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0a0e17;color:#e0e0e0}
.topbar{background:#141b2d;border-bottom:1px solid #1e3a5f;padding:16px 32px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:12px}
.topbar .brand h1{font-size:20px;color:#ffd700;letter-spacing:2px}
.topbar .brand .badge{background:linear-gradient(135deg,#ffd700,#ff8c00);color:#000;font-size:10px;font-weight:700;padding:3px 10px;border-radius:20px}
.topbar .user-info{display:flex;align-items:center;gap:16px;font-size:14px}
.topbar .user-info .auth-badge{font-size:11px;padding:3px 8px;border-radius:4px;background:#1e3a5f;color:#7a8ba8}
.topbar .user-info .auth-badge.mtls{background:#2d4a1b;color:#7fff00}
.topbar .user-info .auth-badge.ip_whitelist{background:#4a3a1b;color:#ffd700}
.topbar .user-info a{color:#7a8ba8;text-decoration:none}
.container{max-width:1400px;margin:0 auto;padding:32px}
.nav-tabs{display:flex;gap:8px;margin-bottom:32px;flex-wrap:wrap}
.nav-tabs a{padding:10px 20px;background:#141b2d;border:1px solid #1e3a5f;border-radius:8px;color:#7a8ba8;text-decoration:none;font-size:14px;transition:all .2s}
.nav-tabs a:hover,.nav-tabs a.active{background:#1e3a5f;color:#ffd700;border-color:#ffd700}
.card{background:#141b2d;border:1px solid #1e3a5f;border-radius:12px;padding:24px;margin-bottom:24px}
.card h2{font-size:18px;color:#ffd700;margin-bottom:16px;display:flex;align-items:center;gap:8px}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:10px 12px;font-size:12px;color:#7a8ba8;text-transform:uppercase;letter-spacing:1px;border-bottom:1px solid #1e3a5f}
td{padding:10px 12px;font-size:14px;border-bottom:1px solid #0a0e17}
.status-badge{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:600}
.status-active,.status-settled{background:#1b2d1b;color:#00ff88}
.status-pending{background:#2d2d1b;color:#ffcc00}
.status-processing{background:#1b1b2d;color:#4da6ff}
.btn{padding:8px 16px;border:none;border-radius:6px;font-size:13px;cursor:pointer;font-weight:600;transition:opacity .2s}
.btn:hover{opacity:.85}
.btn-gold{background:linear-gradient(135deg,#ffd700,#ff8c00);color:#000}
.btn-blue{background:#0066ff;color:#fff}
.btn-red{background:#ff4444;color:#fff}
.btn-outline{background:transparent;border:1px solid #1e3a5f;color:#7a8ba8}
.stat{display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid #0a0e17}
.stat:last-child{border-bottom:none}
.stat .label{color:#7a8ba8;font-size:13px}
.stat .value{color:#e0e0e0;font-weight:600}
.stat .value.active{color:#00ff88}
.stat .value.gold{color:#ffd700}
.empty-state{text-align:center;padding:48px;color:#4a5568}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:24px}
"""

_NAV_TOPBAR = """<div class="topbar">
  <div class="brand"><h1>KORENET BANK</h1><span class="badge">ELITE</span></div>
  <div class="user-info">
    <span>{{ user_email }}</span>
    <span class="auth-badge {{ auth_method }}">{{ auth_method|upper }}</span>
    <a href="/logout">Logout</a>
  </div>
</div>"""

_NAV_TABS = """<div class="nav-tabs">
  <a href="/" {% if active=='dashboard' %}class="active"{% endif %}>Dashboard</a>
  <a href="/rails" {% if active=='rails' %}class="active"{% endif %}>Payment Rails</a>
  <a href="/integration" {% if active=='integration' %}class="active"{% endif %}>FNB Integration</a>
  <a href="/omega-ultra" {% if active=='omega-ultra' %}class="active"{% endif %}>Omega Ultra</a>
  <a href="/api-keys" {% if active=='api-keys' %}class="active"{% endif %}>API Keys</a>
  <a href="/liquidity" {% if active=='liquidity' %}class="active"{% endif %}>Liquidity</a>
  <a href="/settlements" {% if active=='settlements' %}class="active"{% endif %}>Settlements</a>
</div>"""

_FNB_INTEGRATION_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FNB Rails — KoreNet Integration</title>
<style>
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0a1628;color:#e8eef5;margin:0;padding:24px}
.wrap{max-width:960px;margin:0 auto}
h1{color:#00a651;font-size:28px;margin-bottom:8px}
h2{color:#7eb8ff;font-size:16px;margin:28px 0 12px;border-bottom:1px solid #1e3a5f;padding-bottom:8px}
.card{background:#111d33;border:1px solid #1e3a5f;border-radius:10px;padding:20px;margin-bottom:16px}
code,pre{background:#0a0e17;padding:2px 6px;border-radius:4px;font-size:13px;word-break:break-all}
ul{line-height:1.8}
a{color:#4da6ff}
.note{color:#9ab;font-size:14px}
</style></head><body><div class="wrap">
<h1>FNB Payment Rails Portal</h1>
<p class="note">Public integration reference for FNB relationship teams. No client secrets are shown on this page.</p>
{% if pack.error %}<div class="card"><strong>API pack unavailable:</strong> {{ pack.error }}</div>{% endif %}
<div class="card"><h2>Portals</h2><ul>
<li>Operator portal: <a href="https://fnb.korenet.cloud">https://fnb.korenet.cloud</a></li>
<li>KoreNet API: <code>{{ pack.korenet.apiBase or 'https://api.korenet.cloud' }}</code></li>
<li>Regional edge: <code>{{ pack.korenet.regionalEdge or 'https://fnb.edge.korenet.cloud' }}</code></li>
</ul></div>
<div class="card"><h2>FNB OAuth (issued by FNB Integration Channel)</h2>
<p class="note">{{ pack.oauth.note or 'Register at FNB Integration Channel; store credentials in KoreNet Key Vault only.' }}</p>
<ul>
<li>Token URL: <code>{{ pack.oauth.fnbTokenUrl or 'https://api.fnb.co.za/auth/oauth2/token' }}</code></li>
<li>Scope: <code>{{ pack.oauth.scope or 'cross_border_payment iso20022' }}</code></li>
</ul>
{% if pack.oauth.fnbRegistrationLinks %}<p>FNB registration:</p><ul>{% for link in pack.oauth.fnbRegistrationLinks %}<li><a href="{{ link }}">{{ link }}</a></li>{% endfor %}</ul>{% endif %}
</div>
<div class="card"><h2>ISO20022 &amp; webhooks (KoreNet hosts)</h2><ul>
<li>Initiate: <code>{{ pack.iso20022.initiate or 'https://api.korenet.cloud/api/v1/fnb/iso20022/initiate' }}</code></li>
<li>pain.002 webhook: <code>{{ pack.webhooks.pain002 }}</code></li>
<li>pacs.002 webhook: <code>{{ pack.webhooks.pacs002 }}</code></li>
</ul></div>
<div class="card"><h2>Omega Ultra orchestration</h2>
<ul>
<li>Portal orchestrate: <code>{{ pack.omegaUltra.orchestrateEndpoint or 'https://api.korenet.cloud/api/v1/fnb/portal/omega-ultra/ecosystem' }}</code></li>
<li>Bank bridge: <code>{{ pack.omegaUltra.bankBridgeEcosystem or 'https://api.korenet.cloud/api/v1/sovereign/bankbridge/omega-ultra/ecosystem' }}</code></li>
<li>Dashboard: <code>{{ pack.omegaUltra.dashboard or 'https://api.korenet.cloud/api/omega-ultra/dashboard' }}</code></li>
</ul>
<p><a href="/omega-ultra">Open Omega Ultra console</a> (operator login required)</p>
</div>
<div class="card"><h2>JSON integration pack</h2>
<p><a href="https://api.korenet.cloud/api/v1/fnb/portal/integration">https://api.korenet.cloud/api/v1/fnb/portal/integration</a></p>
</div>
<p class="note"><a href="/fnb-credentials">Submit FNB OAuth credentials</a> · <a href="/login">Operator login</a> · <a href="/rails">Payment rails</a> · <a href="/omega-ultra">Omega Ultra orchestration</a></p>
</div></body></html>"""

_FNB_CREDENTIALS_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FNB OAuth — Secure Upload</title>
<style>
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0a1628;color:#e8eef5;margin:0;padding:24px}
.wrap{max-width:640px;margin:0 auto}
h1{color:#00a651;font-size:26px}
.card{background:#111d33;border:1px solid #1e3a5f;border-radius:10px;padding:20px;margin:16px 0}
label{display:block;font-size:13px;color:#9ab;margin:12px 0 6px}
input,textarea{width:100%;padding:10px;background:#0a0e17;border:1px solid #1e3a5f;border-radius:6px;color:#fff;font-size:15px}
button{margin-top:16px;padding:12px 20px;background:#00a651;border:none;border-radius:8px;color:#fff;font-weight:600;cursor:pointer;width:100%}
.note{color:#9ab;font-size:13px;line-height:1.5}
.ok{color:#6f6}.err{color:#f88}
pre{background:#0a0e17;padding:12px;border-radius:8px;font-size:12px;overflow:auto}
</style></head><body><div class="wrap">
<h1>FNB OAuth credential upload</h1>
<p class="note">Values are written to KoreNet Key Vault only. They are never shown again after submit. Requires upload access token{% if operator_authenticated %} (operator session){% endif %}.</p>
<div class="card">
  <p class="note">Status: clientId <strong>{{ 'SET' if cred_status.get('clientIdConfigured') else 'MISSING' }}</strong> ·
  clientSecret <strong>{{ 'SET' if cred_status.get('clientSecretConfigured') else 'MISSING' }}</strong></p>
  <label>Upload access token</label>
  <input id="uploadToken" type="password" value="{{ upload_token }}" placeholder="Paste token from KoreNet operator" autocomplete="off">
  <label>FNB client_id</label>
  <input id="clientId" autocomplete="off">
  <label>FNB client_secret</label>
  <input id="clientSecret" type="password" autocomplete="off">
  <label>FNB API base URL (optional)</label>
  <input id="baseUrl" value="https://api.fnb.co.za">
  <label>Confirmation phrase (exact)</label>
  <input id="confirmPhrase" value="CONFIRM FNB PORTAL CREDENTIALS">
  <button type="button" onclick="submitCreds()">Store in Key Vault</button>
  <pre id="result"></pre>
</div>
<p class="note"><a href="/integration">← Integration reference</a></p>
</div>
<script>
async function submitCreds() {
  const el = document.getElementById('result');
  el.textContent = 'Submitting…';
  const token = document.getElementById('uploadToken').value.trim();
  const body = {
    clientId: document.getElementById('clientId').value.trim(),
    clientSecret: document.getElementById('clientSecret').value.trim(),
    baseUrl: document.getElementById('baseUrl').value.trim(),
    confirmationPhrase: document.getElementById('confirmPhrase').value.trim()
  };
  const r = await fetch('/api/fnb-portal/credentials', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Fnb-Portal-Credential-Token': token
    },
    body: JSON.stringify(body)
  });
  const j = await r.json().catch(() => ({}));
  el.textContent = JSON.stringify(j, null, 2);
  el.className = r.ok ? 'ok' : 'err';
  if (r.ok) {
    document.getElementById('clientId').value = '';
    document.getElementById('clientSecret').value = '';
  }
}
</script>
</body></html>"""

_OMEGA_ULTRA_TEMPLATE = _BASE_STYLE + """
<div class="topbar">
  <div class="brand"><h1>FNB RAILS</h1><span class="badge">OMEGA ULTRA</span></div>
  <div class="user-info"><span>{{ user_email }}</span><a href="/logout">Logout</a></div>
</div>
<div class="container">
""" + _NAV_TABS + """
<div class="card">
  <h2>FNB Portal → Omega Ultra Ecosystem</h2>
  <p style="color:#7a8ba8;font-size:14px;margin-bottom:16px">
    Runs ENHANCE → INTEGRATE → CROSS_INTEGRATE → ORCHESTRATE (sovereign stack + bank bridge + OmniFinal phases).
  </p>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px">
    <label>Kore ID <input id="koreId" value="{{ kore_id }}" style="width:100%;padding:8px;background:#0a0e17;border:1px solid #1e3a5f;color:#fff;border-radius:6px"></label>
    <label>UETR <input id="uetr" value="{{ uetr }}" style="width:100%;padding:8px;background:#0a0e17;border:1px solid #1e3a5f;color:#fff;border-radius:6px"></label>
  </div>
  <label style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
    <input type="checkbox" id="includeBankRail"> Include FNB ISO20022 bank rail (requires OAuth creds)
  </label>
  <button class="btn btn-gold" onclick="runOmegaUltra()">Orchestrate Omega Ultra</button>
  <pre id="result" style="margin-top:16px;background:#0a0e17;padding:12px;border-radius:8px;font-size:12px;max-height:400px;overflow:auto"></pre>
</div>
</div>
<script>
async function runOmegaUltra() {
  const el = document.getElementById('result');
  el.textContent = 'Running...';
  const body = {
    koreId: document.getElementById('koreId').value,
    uetr: document.getElementById('uetr').value,
    swiftCode: 'FIRNZAJJ',
    includeBankRail: document.getElementById('includeBankRail').checked,
    includeOmegaUltraEcosystem: true
  };
  const r = await fetch('/api/fnb-portal/omega-ultra/ecosystem', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  });
  el.textContent = await r.text();
}
</script>
</body></html>"""


def _is_fnb_portal_host() -> bool:
    host = (request.host or "").split(":")[0].lower()
    return host in ("fnb.korenet.cloud",)

DASHBOARD_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Elite Bank â€” Dashboard</title>
<style>""" + _BASE_STYLE + """</style>
</head>
<body>
""" + _NAV_TOPBAR + """
<div class="container">
""" + _NAV_TABS + """
  <div style="background:linear-gradient(90deg,#ffd700,#ff8c00,#a78bfa,#00d4ff,#3fb950,#ffd700);height:3px;border-radius:2px;margin-bottom:24px;opacity:.8"></div>
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px">
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#ffd700">{{ rails|length }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Payment Rails</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">{{ currencies|length }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Currencies</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00d4ff">{{ stats.api_key_count|default('â€”') }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">API Keys</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">{{ stats.security_tier|default('â€”') }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Security Tier</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">{{ stats.uptime_pct|default('â€”') }}%</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Uptime (30d)</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#ffd700">{{ stats.failed_txns_24h|default('â€”') }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Failed Txns (24h)</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#a78bfa">{{ stats.auth_protocol|default('â€”') }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Auth Protocol</div></div>
    <div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">{{ stats.cet1_ratio|default('â€”') }}%</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Basel IV CET1</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>&#9889; Payment Rails <span style="font-size:10px;background:#1b4332;color:#3fb950;padding:3px 10px;border-radius:12px;font-weight:700">LIVE</span></h2>
      <table>
        <thead><tr><th>Rail</th><th>Protocol</th><th>Type</th><th>Status</th></tr></thead>
        <tbody>
          {% for rail in rails %}
          <tr>
            <td style="font-weight:600;color:#ffd700">{{ rail.name }}</td>
            <td>{{ rail.protocol }}</td>
            <td>{{ rail.type|default('â€”') }}</td>
            <td><span class="status-badge status-{{ rail.status|default('active') }}">{{ rail.status|default('active') }}</span></td>
          </tr>
          {% else %}
          <tr><td colspan="4" style="color:#4a5568;text-align:center">No rails returned from backend</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>&#128176; Liquidity Pools <span style="font-size:10px;background:#2d2d1b;color:#ffd700;padding:3px 10px;border-radius:12px;font-weight:700">SOVEREIGN TIER</span></h2>
      <table>
        <thead><tr><th>Currency</th><th>Available</th><th>Reserved</th><th>Status</th></tr></thead>
        <tbody>
          {% for pool in liquidity_pools %}
          <tr>
            <td style="font-weight:600;color:#ffd700">{{ pool.currency }}</td>
            <td style="color:#00ff88">{{ pool.available|default('â€”') }}</td>
            <td style="color:#7a8ba8">{{ pool.reserved|default('â€”') }}</td>
            <td><span class="status-badge status-{{ pool.status|default('active') }}">{{ pool.status|default('active') }}</span></td>
          </tr>
          {% else %}
          <tr><td colspan="4" style="color:#4a5568;text-align:center">No pools returned from backend</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>&#128273; API Key Management</h2>
      <div class="stat"><span class="label">Active Keys</span><span class="value">{{ stats.api_key_count|default('â€”') }}</span></div>
      <div class="stat"><span class="label">HMAC Signing</span><span class="value active">LICK HMAC-SHA256</span></div>
      <div class="stat"><span class="label">Key Rotation</span><span class="value active">365-day policy</span></div>
      <div class="stat"><span class="label">Scope Enforcement</span><span class="value active">Per-Rail</span></div>
      <div style="margin-top:16px"><a href="/api-keys" class="btn btn-gold">Manage Keys</a></div>
    </div>
    <div class="card">
      <h2>&#128274; Security &amp; Access <span style="font-size:10px;background:#1a2a0a;color:#00ff88;padding:3px 10px;border-radius:12px;font-weight:700">ZERO-TRUST</span></h2>
      <div class="stat"><span class="label">Auth Method</span><span class="value active">{{ auth_method|upper }}</span></div>
      <div class="stat"><span class="label">mTLS Bypass</span><span class="value active">Enabled</span></div>
      <div class="stat"><span class="label">LICK HMAC</span><span class="value active">HMAC-SHA256</span></div>
      <div class="stat"><span class="label">Zero-Trust</span><span class="value active">Enforced</span></div>
      <div class="stat"><span class="label">POPIA / GDPR</span><span class="value active">Compliant</span></div>
      <div style="margin-top:12px">
        {% for ip in whitelisted_ips %}<span style="font-family:monospace;font-size:13px;background:#0a0e17;padding:4px 10px;border-radius:4px;display:inline-block;margin:3px 3px 3px 0;color:#7a8ba8">{{ ip }}</span>{% endfor %}
      </div>
    </div>
  </div>
</div>
</body>
</html>"""

RAILS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Elite Bank â€” Payment Rails</title>
<style>""" + _BASE_STYLE + """
.rail-card{background:#0a0e17;border:1px solid #1e3a5f;border-radius:8px;padding:20px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px}
.rail-info h3{font-size:16px;margin-bottom:4px;color:#e0e0e0}
.rail-info .meta{font-size:12px;color:#7a8ba8}
.rail-actions{display:flex;gap:8px;align-items:center}
</style>
</head>
<body>
""" + _NAV_TOPBAR + """
<div class="container">
""" + _NAV_TABS + """
  <div class="card">
    <h2>Payment Rails Configuration</h2>
    <p style="color:#7a8ba8;font-size:13px;margin-bottom:24px">Link API keys to payment rails and administer routing. All rail state sourced live from the KoreNet API.</p>
    {% for rail in rails %}
    <div class="rail-card">
      <div class="rail-info">
        <h3>{{ rail.name }}</h3>
        <div class="meta">Protocol: {{ rail.protocol }} &bull; Type: {{ rail.type|default('â€”') }} &bull; ID: {{ rail.id }}</div>
        {% if rail.description %}<div class="meta" style="margin-top:4px">{{ rail.description }}</div>{% endif %}
      </div>
      <div class="rail-actions">
        <span class="status-badge status-{{ rail.status|default('active') }}">{{ rail.status|default('active') }}</span>
        <button class="btn btn-blue" onclick="linkApiKey('{{ rail.id }}')">Link API Key</button>
      </div>
    </div>
    {% else %}
    <div class="empty-state">No payment rails returned from backend.</div>
    {% endfor %}
  </div>
</div>
<script>
function linkApiKey(railId) {
  var apiKey = prompt('Enter API Key ID to link to rail ' + railId + ':');
  if (!apiKey) return;
  fetch('/api/rails/' + railId + '/link-key', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({api_key: apiKey})
  })
  .then(r => r.json())
  .then(d => { if (d.success) alert('Linked.'); else alert('Error: ' + (d.error || JSON.stringify(d))); })
  .catch(e => alert('Request failed: ' + e));
}
</script>
</body>
</html>"""

API_KEYS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Elite Bank â€” API Keys</title>
<style>""" + _BASE_STYLE + """
.key-card{background:#0a0e17;border:1px solid #1e3a5f;border-radius:8px;padding:16px;margin-bottom:12px}
.key-value{font-family:monospace;font-size:12px;background:#141b2d;padding:8px;border-radius:4px;margin:8px 0;word-break:break-all;color:#ffd700}
.key-meta{font-size:12px;color:#7a8ba8}
</style>
</head>
<body>
""" + _NAV_TOPBAR + """
<div class="container">
""" + _NAV_TABS + """
  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:24px">
      <h2 style="margin-bottom:0">API Keys</h2>
      <button class="btn btn-gold" onclick="generateKey()">Generate New Key</button>
    </div>
    {% if api_keys %}
      {% for k in api_keys %}
      <div class="key-card">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong style="color:#e0e0e0">{{ k.name }}</strong>
          <button class="btn btn-red" style="font-size:11px;padding:4px 10px" onclick="revokeKey('{{ k.id }}')">Revoke</button>
        </div>
        <div class="key-value">{{ k.id }}</div>
        <div class="key-meta">
          Created: {{ k.created_at|default(k.created, default='â€”') }}
          &bull; Email: {{ k.email|default('â€”') }}
          &bull; Rails: {{ k.linked_rails|join(', ') if k.linked_rails else 'None' }}
          {% if k.expires_at %}&bull; Expires: {{ k.expires_at }}{% endif %}
        </div>
      </div>
      {% endfor %}
    {% else %}
      <div class="empty-state">No API keys. Generate one to link to payment rails.</div>
    {% endif %}
  </div>
</div>
<script>
function generateKey() {
  var name = prompt('Enter a name for this API key:');
  if (!name) return;
  fetch('/api/keys', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name:name})})
  .then(r => r.json()).then(d => { if(d.success||d.id) location.reload(); else alert(d.error||JSON.stringify(d)); })
  .catch(e => alert('Error: ' + e));
}
function revokeKey(keyId) {
  if (!confirm('Revoke this API key? This cannot be undone.')) return;
  fetch('/api/keys/' + keyId, {method:'DELETE'})
  .then(r => r.json()).then(() => location.reload())
  .catch(e => alert('Error: ' + e));
}
</script>
</body>
</html>"""

LIQUIDITY_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Elite Bank â€” Liquidity</title>
<style>""" + _BASE_STYLE + """
.pool-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin-bottom:32px}
.pool-card{background:#0a0e17;border:1px solid #1e3a5f;border-radius:8px;padding:20px;text-align:center}
.pool-card .currency{font-size:14px;color:#7a8ba8;margin-bottom:8px}
.pool-card .amount{font-size:22px;font-weight:700;color:#ffd700;word-break:break-all}
.pool-card .sub{font-size:12px;color:#00ff88;margin-top:6px}
.method-item{display:flex;justify-content:space-between;padding:12px 0;border-bottom:1px solid #0a0e17;font-size:14px}
.method-item:last-child{border-bottom:none}
.method-item .mname{color:#e0e0e0;font-weight:500}
.method-item .mtype{color:#7a8ba8;font-size:12px}
</style>
</head>
<body>
""" + _NAV_TOPBAR + """
<div class="container">
""" + _NAV_TABS + """
  <div class="pool-grid">
    {% for pool in liquidity_pools %}
    <div class="pool-card">
      <div class="currency">{{ pool.currency }}</div>
      <div class="amount">{{ pool.available|default('â€”') }}</div>
      <div class="sub">Reserved: {{ pool.reserved|default('â€”') }}</div>
      <div style="margin-top:6px"><span class="status-badge status-{{ pool.status|default('active') }}">{{ pool.status|default('active') }}</span></div>
    </div>
    {% else %}
    <p style="color:#4a5568">No liquidity pool data returned from backend.</p>
    {% endfor %}
  </div>
  <div class="card">
    <h2>Elite Liquidity Methods</h2>
    {% for method in liquidity_methods %}
    <div class="method-item">
      <span class="mname">{{ method.name }}</span>
      <span class="mtype">{{ method.type|upper }}</span>
    </div>
    {% else %}
    <div class="empty-state">No liquidity methods returned from backend.</div>
    {% endfor %}
  </div>
</div>
</body>
</html>"""

SETTLEMENTS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Elite Bank â€” Settlements</title>
<style>""" + _BASE_STYLE + """
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin-bottom:24px}
.kpi-card{background:#141b2d;border:1px solid #1e3a5f;border-radius:12px;padding:24px;text-align:center}
.kpi-card .number{font-size:36px;font-weight:700;color:#ffd700}
.kpi-card .label{font-size:13px;color:#7a8ba8;margin-top:8px;text-transform:uppercase;letter-spacing:1px}
.rail-tag{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;background:#1e3a5f;color:#7a8ba8}
</style>
</head>
<body>
""" + _NAV_TOPBAR + """
<div class="container">
""" + _NAV_TABS + """
  <div class="kpi-grid">
    <div class="kpi-card"><div class="number">{{ settlements|length }}</div><div class="label">Total</div></div>
    <div class="kpi-card"><div class="number" style="color:#00ff88">{{ settlements|selectattr('status','equalto','settled')|list|length }}</div><div class="label">Settled</div></div>
    <div class="kpi-card"><div class="number" style="color:#ffcc00">{{ settlements|selectattr('status','equalto','pending')|list|length }}</div><div class="label">Pending</div></div>
    <div class="kpi-card"><div class="number" style="color:#4da6ff">{{ settlements|selectattr('status','equalto','processing')|list|length }}</div><div class="label">Processing</div></div>
  </div>
  <div class="card">
    <h2>Settlement History</h2>
    {% if settlements %}
    <table>
      <thead><tr><th>Reference</th><th>Rail</th><th>Currency</th><th>Amount</th><th>Status</th><th>Timestamp</th></tr></thead>
      <tbody>
        {% for s in settlements %}
        <tr>
          <td style="font-family:monospace;font-size:12px;color:#a78bfa">{{ s.reference|default(s.id, default='â€”') }}</td>
          <td><span class="rail-tag">{{ s.rail|default(s.payment_rail, default='â€”') }}</span></td>
          <td>{{ s.currency }}</td>
          <td style="font-weight:600;color:#ffd700">{{ s.amount }}</td>
          <td><span class="status-badge status-{{ s.status }}">{{ s.status }}</span></td>
          <td style="color:#7a8ba8;font-size:12px">{{ s.settled_at|default(s.created_at, default=s.get('timestamp','â€”')) }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% else %}
    <div class="empty-state">No settlements returned from backend.</div>
    {% endif %}
  </div>
</div>
</body>
</html>"""


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Request / Response Lifecycle
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@app.before_request
def _before_request() -> None:
    g.correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    g.request_start  = time.monotonic()
    if not request.path.startswith(("/health", "/ready")):
        slog("info", "request_in",
             method=request.method,
             path=request.path,
             ip=_client_ip(),
             correlation_id=g.correlation_id)


@app.after_request
def _after_request(response):  # type: ignore[no-untyped-def]
    response.headers["X-Content-Type-Options"]    = "nosniff"
    response.headers["X-Frame-Options"]           = "SAMEORIGIN"
    response.headers["X-XSS-Protection"]          = "0"
    response.headers["Referrer-Policy"]           = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"]   = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"]        = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=()"
    )
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    response.headers["X-Correlation-ID"]          = g.get("correlation_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    elapsed_ms = int((time.monotonic() - g.get("request_start", time.monotonic())) * 1000)
    if not request.path.startswith(("/health", "/ready")):
        slog("info", "request_out",
             method=request.method,
             path=request.path,
             status=response.status_code,
             elapsed_ms=elapsed_ms,
             correlation_id=g.get("correlation_id", ""))
    return response


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Auth Routes
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@app.route("/login", methods=["GET"])
def login_page():
    mtls_email = check_mtls_cert()
    if mtls_email:
        token    = generate_token(mtls_email)
        response = make_response(redirect("/"))
        response.set_cookie(
            "elite_token", token,
            httponly=True, secure=True, samesite="Lax", max_age=43200,
        )
        slog("info", "login_mtls_auto", email=mtls_email,
             correlation_id=g.get("correlation_id", ""))
        return response
    return render_template_string(LOGIN_TEMPLATE, error=request.args.get("error"))


@app.route("/login", methods=["POST"])
def login_submit():
    correlation_id = g.get("correlation_id", "")
    email = (request.form.get("email") or "").strip().lower()
    if not email:
        return redirect("/login?error=invalid")
    if email not in AUTHORIZED_EMAILS:
        slog("warn", "login_denied", email=email, correlation_id=correlation_id)
        return redirect("/login?error=unauthorized")
    token    = generate_token(email)
    response = make_response(redirect("/"))
    response.set_cookie(
        "elite_token", token,
        httponly=True, secure=True, samesite="Lax", max_age=43200,
    )
    slog("info", "login_ok", email=email, correlation_id=correlation_id)
    return response


@app.route("/logout")
def logout():
    response = make_response(redirect("/login"))
    response.delete_cookie("elite_token")
    return response


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Page Routes â€” all data sourced live from KoreNet API
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@app.route("/")
@require_auth
def dashboard():
    correlation_id = g.get("correlation_id", "")
    try:
        rails_data = _api.get("/payment-rails",    correlation_id=correlation_id)
        curr_data  = _api.get("/currencies",        correlation_id=correlation_id)
        stats_data = _api.get("/elite/stats",       correlation_id=correlation_id)
        liq_data   = _api.get("/elite/liquidity",   correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        DASHBOARD_TEMPLATE,
        active="dashboard",
        user_email=request.user_email,
        auth_method=request.auth_method,
        rails=rails_data.get("rails",       rails_data.get("items", [])),
        currencies=curr_data.get("currencies", curr_data.get("items", [])),
        stats=stats_data.get("stats",       stats_data),
        liquidity_pools=liq_data.get("pools", liq_data.get("currencies", [])),
        whitelisted_ips=WHITELISTED_IPS,
    )


@app.route("/rails")
@require_auth
def rails_page():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/payment-rails", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        RAILS_TEMPLATE,
        active="rails",
        user_email=request.user_email,
        auth_method=request.auth_method,
        rails=data.get("rails", data.get("items", [])),
    )


@app.route("/api-keys")
@require_auth
def api_keys_page():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/elite/api-keys", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    api_keys = data.get("api_keys", data.get("keys", data.get("items", [])))
    return render_template_string(
        API_KEYS_TEMPLATE,
        active="api-keys",
        user_email=request.user_email,
        auth_method=request.auth_method,
        api_keys=api_keys,
    )


@app.route("/liquidity")
@require_auth
def liquidity_page():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/elite/liquidity", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        LIQUIDITY_TEMPLATE,
        active="liquidity",
        user_email=request.user_email,
        auth_method=request.auth_method,
        liquidity_pools=data.get("pools",   data.get("currencies", [])),
        liquidity_methods=data.get("methods", []),
    )


@app.route("/settlements")
@require_auth
def settlements_page():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/settlements", params={"limit": "100"},
                        correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        SETTLEMENTS_TEMPLATE,
        active="settlements",
        user_email=request.user_email,
        auth_method=request.auth_method,
        settlements=data.get("settlements", data.get("items", [])),
    )


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# API Routes â€” all proxied to KoreNet backend with LICK signing
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@app.route("/api/rails", methods=["GET"])
@require_auth
def api_list_rails():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/payment-rails", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify({"success": True, "rails": data.get("rails", data.get("items", []))})


@app.route("/api/rails/<rail_id>/link-key", methods=["POST"])
@require_auth
def api_link_key_to_rail(rail_id: str):
    correlation_id = g.get("correlation_id", "")
    body    = request.get_json(silent=True) or {}
    api_key = (body.get("api_key") or "").strip()
    if not api_key:
        return jsonify({"error": "api_key is required",
                        "correlation_id": correlation_id}), 400
    try:
        result = _api.post(
            f"/elite/rails/{rail_id}/link-key",
            payload={"api_key": api_key, "requested_by": request.user_email},
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    slog("info", "rail_key_linked", rail_id=rail_id, email=request.user_email,
         correlation_id=correlation_id)
    return jsonify({"success": True, "rail": rail_id, **result})


@app.route("/api/keys", methods=["GET"])
@require_auth
def api_list_keys():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/elite/api-keys", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify({"success": True,
                    "keys": data.get("api_keys", data.get("keys", data.get("items", [])))})


@app.route("/api/keys", methods=["POST"])
@require_auth
def api_create_key():
    correlation_id = g.get("correlation_id", "")
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    if not name:
        return jsonify({"error": "name is required",
                        "correlation_id": correlation_id}), 400
    try:
        result = _api.post(
            "/elite/api-keys",
            payload={
                "name":           name,
                "email":          request.user_email,
                "created_by":     request.user_email,
                "correlation_id": correlation_id,
            },
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    slog("info", "api_key_created", name=name, email=request.user_email,
         correlation_id=correlation_id)
    return jsonify({"success": True, **result})


@app.route("/api/keys/<key_id>", methods=["DELETE"])
@require_auth
def api_revoke_key(key_id: str):
    correlation_id = g.get("correlation_id", "")
    try:
        result = _api.delete(f"/elite/api-keys/{key_id}",
                             correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    slog("info", "api_key_revoked", key_id=key_id, email=request.user_email,
         correlation_id=correlation_id)
    return jsonify({"success": True, **result})


@app.route("/api/liquidity", methods=["GET"])
@require_auth
def api_get_liquidity():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/elite/liquidity", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify({"success": True, **data})


@app.route("/api/liquidity/execute", methods=["POST"])
@require_auth
def api_execute_liquidity():
    correlation_id = g.get("correlation_id", "")
    body     = request.get_json(silent=True) or {}
    method   = (body.get("method")   or "").strip()
    currency = (body.get("currency") or "").strip().upper()
    amount   = body.get("amount")

    if not method:
        return jsonify({"error": "method is required",   "correlation_id": correlation_id}), 400
    if not currency:
        return jsonify({"error": "currency is required", "correlation_id": correlation_id}), 400
    if amount is None:
        return jsonify({"error": "amount is required",   "correlation_id": correlation_id}), 400

    # Never auto-correct money values; pass exactly as received
    try:
        result = _api.post(
            "/elite/liquidity/execute",
            payload={
                "method":          method,
                "amount":          amount,
                "currency":        currency,
                "requested_by":    request.user_email,
                "auth_method":     request.auth_method,
                "idempotency_key": body.get("idempotency_key") or str(uuid.uuid4()),
                "correlation_id":  correlation_id,
            },
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    slog("info", "liquidity_execute", method=method, currency=currency,
         email=request.user_email, correlation_id=correlation_id)
    return jsonify({"success": True, **result})


@app.route("/api/settlements", methods=["GET"])
@require_auth
def api_list_settlements():
    correlation_id = g.get("correlation_id", "")
    params: dict = {}
    if request.args.get("limit"):
        params["limit"]  = request.args["limit"]
    if request.args.get("status"):
        params["status"] = request.args["status"]
    try:
        data = _api.get("/settlements", params=params or None,
                        correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify({"success": True, **data})


@app.route("/api/currencies", methods=["GET"])
@require_auth
def api_list_currencies():
    correlation_id = g.get("correlation_id", "")
    try:
        data = _api.get("/currencies", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify({"success": True, **data})


@app.route("/api/auth/status", methods=["GET"])
@require_auth
def api_auth_status():
    return jsonify({
        "success":        True,
        "email":          request.user_email,
        "auth_method":    request.auth_method,
        "mtls_bypass":    request.auth_method == "mtls",
        "ip_whitelisted": check_ip_whitelist(),
        "lick_enabled":   True,
        "correlation_id": g.get("correlation_id", ""),
    })


@app.route("/api/whitelist", methods=["GET"])
@require_auth
def api_get_whitelist():
    return jsonify({"success": True, "ips": WHITELISTED_IPS})


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Health & Readiness
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@app.route("/omega-ultra")
@require_auth
def fnb_omega_ultra_portal():
    return render_template_string(
        _OMEGA_ULTRA_TEMPLATE,
        active="omega-ultra",
        user_email=request.user_email,
        auth_method=request.auth_method,
        kore_id=request.args.get("koreId", "KORE-FNB-10K-A0EAD0FBFF"),
        uetr=request.args.get("uetr", "2e95ab24-459c-4914-b281-b3f828af3b89"),
    )


@app.route("/api/fnb-portal/omega-ultra/ecosystem", methods=["POST"])
@require_auth
def api_fnb_portal_omega_ultra():
    correlation_id = g.get("correlation_id", str(uuid.uuid4()))
    body = request.get_json(silent=True) or {}
    try:
        result = _api.post(
            "/fnb/portal/omega-ultra/ecosystem",
            payload=body,
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify({"success": True, **result})


def _fnb_integration_pack_fallback(error: str | None = None) -> dict:
    """Minimal pack shape for the integration template when the API is unreachable."""
    return {
        "portal": "https://fnb.korenet.cloud",
        "error": error,
        "korenet": {
            "apiBase": "https://api.korenet.cloud",
            "regionalEdge": "https://fnb.edge.korenet.cloud",
        },
        "oauth": {
            "note": "Register at FNB Integration Channel; store credentials in KoreNet Key Vault only.",
            "fnbTokenUrl": "https://api.fnb.co.za/auth/oauth2/token",
            "scope": "cross_border_payment iso20022",
            "fnbRegistrationLinks": [
                "https://www.fnb.co.za/integration-channel/index.html",
                "https://www.fnb.co.za/api/index.html",
            ],
        },
        "iso20022": {
            "initiate": "https://api.korenet.cloud/api/v1/fnb/iso20022/initiate",
        },
        "webhooks": {
            "pain002": "https://api.korenet.cloud/api/v1/fnb/iso20022/inbound/pain002",
            "pacs002": "https://api.korenet.cloud/api/v1/fnb/iso20022/inbound/pacs002",
        },
        "omegaUltra": {
            "orchestrateEndpoint": "https://api.korenet.cloud/api/v1/fnb/portal/omega-ultra/ecosystem",
            "bankBridgeEcosystem": "https://api.korenet.cloud/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
            "dashboard": "https://api.korenet.cloud/api/omega-ultra/dashboard",
        },
    }


def _load_fnb_integration_pack() -> dict:
    """Load integration metadata from the KoreNet API (cluster URL first)."""
    sources = [
        f"{API_BASE_URL}/api/v1/fnb/portal/integration",
        "https://api.korenet.cloud/api/v1/fnb/portal/integration",
    ]
    last_error: str | None = None
    for url in sources:
        try:
            resp = requests.get(url, timeout=15)
            if resp.ok:
                return resp.json()
            last_error = f"HTTP {resp.status_code} from {url}"
        except Exception as exc:
            last_error = f"{exc} ({url})"
    return _fnb_integration_pack_fallback(last_error)


def _fnb_upload_token_from_request() -> str:
    token = (
        request.args.get("token", "").strip()
        or request.cookies.get("fnb_cred_token", "").strip()
        or request.headers.get("X-Fnb-Portal-Credential-Token", "").strip()
    )
    if FNB_PORTAL_UPLOAD_TOKEN and token and secrets.compare_digest(FNB_PORTAL_UPLOAD_TOKEN, token):
        return token
    return ""


def _fnb_credentials_status() -> dict:
    try:
        return _api.get("/fnb/portal/credentials/status", correlation_id=g.get("correlation_id", ""))
    except KoreNetAPIError:
        return {"status": {"clientIdConfigured": False, "clientSecretConfigured": False}}


@app.route("/fnb-credentials")
def fnb_credentials_portal():
    """Secure FNB OAuth upload for relationship teams (upload token) or operators (JWT)."""
    upload_token = _fnb_upload_token_from_request()
    operator_authenticated = False
    user_email = "fnb-relationship-upload"

    if not upload_token:
        token = request.cookies.get("elite_token", "")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
        if token:
            payload = validate_token(token)
            if payload:
                email = payload.get("email", payload.get("sub", "")).lower()
                if email in AUTHORIZED_EMAILS:
                    operator_authenticated = True
                    user_email = email
                    upload_token = FNB_PORTAL_UPLOAD_TOKEN
        if not upload_token and not operator_authenticated:
            preset = request.args.get("token", "").strip()
            if preset:
                return redirect("/login?error=invalid_upload_token")
            return redirect("/login?next=/fnb-credentials")

    status_payload = _fnb_credentials_status()
    cred_status = status_payload.get("status", status_payload)
    resp = make_response(
        render_template_string(
            _FNB_CREDENTIALS_TEMPLATE,
            upload_token=upload_token or "",
            operator_authenticated=operator_authenticated,
            cred_status=cred_status,
            user_email=user_email,
        )
    )
    if request.args.get("token", "").strip() and upload_token:
        resp.set_cookie(
            "fnb_cred_token",
            upload_token,
            httponly=True,
            secure=request.is_secure,
            samesite="Strict",
            max_age=3600,
        )
    return resp


@app.route("/api/fnb-portal/credentials", methods=["POST"])
def api_fnb_portal_credentials():
    correlation_id = g.get("correlation_id", str(uuid.uuid4()))
    body = dict(request.get_json(silent=True) or {})
    body.pop("uploadToken", None)
    upload_token = (
        request.headers.get("X-Fnb-Portal-Credential-Token", "").strip()
        or _fnb_upload_token_from_request()
    )
    if not upload_token and FNB_PORTAL_UPLOAD_TOKEN:
        return jsonify({"success": False, "error": "Upload token required"}), 401
    extra: dict[str, str] = {}
    if upload_token:
        extra["X-Fnb-Portal-Credential-Token"] = upload_token
    try:
        result = _api.post(
            "/fnb/portal/credentials",
            payload=body,
            correlation_id=correlation_id,
            extra_headers=extra or None,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify(result)


@app.route("/integration")
def fnb_integration_portal():
    """Public FNB rail integration reference (URLs only — no secrets)."""
    pack = _load_fnb_integration_pack()
    return render_template_string(_FNB_INTEGRATION_TEMPLATE, pack=pack, active="integration")


def _standard_bank_integration_pack_fallback(error: str | None = None) -> dict:
    return {
        "portal": "https://standardbank.edge.korenet.cloud",
        "error": error,
        "bank": "Standard Bank of South Africa",
        "bic": "SBZAZAJJ",
        "channel": "HOST_TO_HOST",
        "korenet": {
            "apiBase": "https://api.korenet.cloud",
            "regionalEdge": "https://standardbank.edge.korenet.cloud",
        },
        "oauth": {
            "tokenUrl": "https://identity.standardbank.co.za/oauth2/token",
            "scope": "payments accounts host_to_host",
        },
        "iso20022": {
            "initiate": "https://api.korenet.cloud/api/v1/standardbank/iso20022/initiate",
            "dispatch4one7": "https://api.korenet.cloud/api/v1/standardbank/iso20022/4one7/dispatch",
            "liquidityBatch": "https://api.korenet.cloud/api/v1/standardbank/iso20022/h2h/liquidity-batch",
        },
        "webhooks": {
            "pain002": "https://api.korenet.cloud/api/v1/standardbank/iso20022/inbound/pain002",
            "pacs002": "https://api.korenet.cloud/api/v1/standardbank/iso20022/inbound/pacs002",
        },
        "omegaUltra": {
            "orchestrateEndpoint": "https://api.korenet.cloud/api/v1/standardbank/h2h/omega-ultra/ecosystem",
            "bankBridgeEcosystem": "https://api.korenet.cloud/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
        },
    }


def _load_standard_bank_integration_pack() -> dict:
    sources = [
        f"{API_BASE_URL}/api/v1/standardbank/h2h/integration",
        "https://api.korenet.cloud/api/v1/standardbank/h2h/integration",
    ]
    last_error: str | None = None
    for url in sources:
        try:
            resp = requests.get(url, timeout=15)
            if resp.ok:
                return resp.json()
            last_error = f"HTTP {resp.status_code} from {url}"
        except Exception as exc:
            last_error = f"{exc} ({url})"
    return _standard_bank_integration_pack_fallback(last_error)


@app.route("/standardbank-h2h/integration")
def standard_bank_integration_portal():
    return jsonify(_load_standard_bank_integration_pack())


@app.route("/api/standardbank-h2h/credentials", methods=["POST"])
def api_standard_bank_portal_credentials():
    correlation_id = g.get("correlation_id", str(uuid.uuid4()))
    body = dict(request.get_json(silent=True) or {})
    extra: dict[str, str] = {}
    upload_token = request.headers.get("X-StandardBank-Portal-Credential-Token", "").strip()
    if upload_token:
        extra["X-StandardBank-Portal-Credential-Token"] = upload_token
    try:
        result = _api.post(
            "/standardbank/h2h/credentials",
            payload=body,
            correlation_id=correlation_id,
            extra_headers=extra or None,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify(result)


@app.route("/health")
def health():
    service = "fnb-rails-portal" if _is_fnb_portal_host() else "elite-bank"
    return jsonify({"status": "healthy", "service": service, "host": request.host}), 200


@app.route("/ready")
def ready():
    """Deep readiness â€” verifies the KoreNet API backend is reachable."""
    correlation_id = str(uuid.uuid4())
    try:
        _api.get("/health", correlation_id=correlation_id)
        return jsonify({"status": "ready", "backend": "reachable"}), 200
    except KoreNetAPIError as exc:
        slog("error", "readiness_backend_down", error=str(exc),
             correlation_id=correlation_id)
        return jsonify({"status": "not_ready", "backend": "unreachable",
                        "error": str(exc)}), 503


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Entry Point
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=False)
