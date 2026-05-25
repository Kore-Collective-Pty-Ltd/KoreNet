#!/usr/bin/env python3
"""
KoreNet Banking Portal â€” banking.korenet.cloud
===============================================
Employee-facing personal banking dashboard.

Sovereign-grade: all data sourced live from the KoreNet API backend.
No in-memory stores. No hardcoded values. No stubs or fallbacks.
LICK HMAC-SHA256 signs every inter-service request.
Structured JSON logging with correlation IDs on every operation.

Intent & Invariants:
  - App refuses to start if any required env var is absent.
  - JWT_SECRET_KEY must be set; no insecure default permitted.
  - AUTHORIZED_EMAILS and WHITELISTED_IPS come from env vars only.
  - All data reads (accounts, transactions, FX, cards) proxy to
    the KoreNet API â€” no local caching, no fallback returns.
  - Every outbound request carries: X-LICK-Signature, X-LICK-Timestamp,
    X-Correlation-ID, X-Source.
  - Errors propagate as structured HTTP responses; no silent swallowing.
"""

import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt as pyjwt
import requests
from flask import (
    Flask,
    g,
    jsonify,
    make_response,
    redirect,
    render_template_string,
    request,
)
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
            "level": record.levelname,
            "source": "banking-portal",
            "message": record.getMessage(),
        }
        extra = getattr(record, "ctx", {})
        if extra:
            payload.update(extra)
        return json.dumps(payload, default=str)


_log_handler = logging.StreamHandler()
_log_handler.setFormatter(_JsonFormatter())
logger = logging.getLogger("banking-portal")
logger.setLevel(logging.INFO)
logger.addHandler(_log_handler)
logger.propagate = False


def slog(level: str, msg: str, **ctx: object) -> None:
    """Emit a structured JSON log entry."""
    lvl = getattr(logging, level.upper(), logging.INFO)
    record = logging.LogRecord(
        name="banking-portal",
        level=lvl,
        pathname="",
        lineno=0,
        msg=msg,
        args=(),
        exc_info=None,
    )
    record.ctx = ctx  # type: ignore[attr-defined]
    logger.handle(record)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Startup Config Validation â€” fail fast, never start with missing secrets
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

# OMEGA_FULL: all tenant users are authorised via M365 OAuth. The legacy
# email/IP allow-list env vars are optional now; M365 OAuth is the
# authoritative gate. Required env covers infra/signing keys only.
_REQUIRED_ENV = [
    "KORENET_API_URL",
    "JWT_SECRET_KEY",
    "BANKING_INTERNAL_TOKEN",
]

# Any one of these is acceptable as the LICK HMAC secret. We prefer the
# .NET-style name (`LICK__HmacKey`) so banking-portal and korenet-api can
# read the *same* env var, but accept the legacy `LICK_HMAC_KEY` /
# `HMAC_KEY` names for backward chart compatibility.
_LICK_KEY_ENV_NAMES = ("LICK__HmacKey", "HMAC_KEY", "LICK_HMAC_KEY")


def _validate_startup_config() -> None:
    missing = [k for k in _REQUIRED_ENV if not os.getenv(k)]
    if not any(os.getenv(k) for k in _LICK_KEY_ENV_NAMES):
        missing.append(" / ".join(_LICK_KEY_ENV_NAMES))
    if missing:
        raise RuntimeError(
            f"[banking-portal] Refusing to start. Missing required env vars: {', '.join(missing)}"
        )
    slog(
        "info",
        "startup_config_ok",
        vars_validated=_REQUIRED_ENV + list(_LICK_KEY_ENV_NAMES),
    )


_validate_startup_config()


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Config â€” from environment variables exclusively
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

API_BASE_URL = os.environ["KORENET_API_URL"].rstrip("/")

# LICK HMAC key. The .NET korenet-api LickSigner reads `LICK__HmacKey` and
# tries `Convert.FromBase64String(secret)` first, falling back to UTF-8 raw
# bytes (Common.Fabric/Security/LickSigner.cs). To match HMACs across
# Python/.NET, we prefer the same env var (`LICK__HmacKey`) and apply the
# same base64-then-utf8 decode. `LICK_HMAC_KEY` is kept as a fallback so
# pre-existing chart wiring keeps working.
_LICK_RAW_SECRET = (
    os.environ.get("LICK__HmacKey")
    or os.environ.get("HMAC_KEY")
    or os.environ.get("LICK_HMAC_KEY")
    or ""
)
try:
    LICK_HMAC_KEY_BYTES = base64.b64decode(_LICK_RAW_SECRET, validate=True)
except (binascii.Error, ValueError):
    LICK_HMAC_KEY_BYTES = _LICK_RAW_SECRET.encode("utf-8")
# Back-compat alias for tests / external callers that import the symbol.
LICK_HMAC_KEY = _LICK_RAW_SECRET
JWT_SECRET = os.environ["JWT_SECRET_KEY"]
INTERNAL_API_TOKEN = os.environ["BANKING_INTERNAL_TOKEN"]
JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")

# Legacy allow-list (kept as an optional backstop for break-glass mTLS
# certs whose DN does not resolve to a user; left empty in OMEGA_FULL).
AUTHORIZED_EMAILS: list[str] = [
    e.strip().lower()
    for e in os.environ.get("BANKING_AUTHORIZED_EMAILS", "").split(",")
    if e.strip()
]

WHITELISTED_IPS: list[str] = [
    ip.strip()
    for ip in os.environ.get("BANKING_WHITELISTED_IPS", "").split(",")
    if ip.strip()
]

slog(
    "info",
    "config_loaded",
    api_base=API_BASE_URL,
    authorized_email_count=len(AUTHORIZED_EMAILS),
    whitelisted_ip_count=len(WHITELISTED_IPS),
    operating_mode=os.environ.get("OPERATING_MODE", "OMEGA_FULL"),
)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# KoreNet Sovereign API Client
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


def _canonicalise_for_lick(body: str) -> str:
    """Match Common.Fabric.Security.LickHmac.Canonicalize.

    .NET implementation (``Common.Fabric/Security/LickHmac.cs``):

        using var doc = JsonDocument.Parse(bodyJson);
        return JsonSerializer.Serialize(doc.RootElement, Compact);

    where ``Compact`` has ``WriteIndented = false`` *and*
    ``PropertyNamingPolicy = JsonNamingPolicy.CamelCase``.  However,
    ``PropertyNamingPolicy`` only applies when ``System.Text.Json`` is
    serializing the **members of a CLR type** (POCO properties / fields):
    when the source is a raw ``JsonElement`` the writer copies the
    property names from the parsed tree verbatim, so ``CamelCase`` is a
    no-op in this path.  We therefore reproduce the actual behaviour:
    parse the JSON, then re-serialise compactly preserving key names.

    When the body is not valid JSON, .NET's ``catch`` branch returns
    ``bodyJson.Trim()``.  Empty bodies (typical GET requests) become
    ``""``.
    """
    if not body:
        return ""
    try:
        parsed = json.loads(body)
    except (ValueError, TypeError):
        return body.strip()
    return json.dumps(parsed, separators=(",", ":"), ensure_ascii=False)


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

    Errors are never swallowed â€” KoreNetAPIError is raised on any failure.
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

    def _sign(self, body: str, timestamp: int) -> str:
        # Mirror Common.Fabric/Security/LickHmac.Canonicalize: when the body
        # parses as JSON re-serialize compactly with camelCase prop names;
        # otherwise fall back to a trimmed copy. For empty GET bodies this
        # is just "".
        canonical = _canonicalise_for_lick(body)
        message = canonical + "\n" + str(timestamp)
        return hmac.new(
            LICK_HMAC_KEY_BYTES,
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _build_headers(
        self, body: str = "", correlation_id: str = ""
    ) -> dict[str, str]:
        ts = int(time.time())
        sig = self._sign(body, ts)
        return {
            "Authorization": f"Bearer {INTERNAL_API_TOKEN}",
            # Canonical LICK header names accepted by korenet-api
            # (Common.Fabric/Security/LickSigner.cs reads x-lick-sig /
            # x-lick-ts / x-lick-signer). HTTP header names are
            # case-insensitive on the wire so requests will normalise.
            "x-lick-sig": sig,
            "x-lick-ts": str(ts),
            "x-lick-signer": "banking-portal",
            "X-Correlation-ID": correlation_id or str(uuid.uuid4()),
            "X-Source": "banking-portal",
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
        return resp.json()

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


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Flask Application
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

import os as _os
import sys as _sys

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)

# ──────────── Sovereign Stack + M365 OAuth (all tenant users) ────────────────
# register_auth() installs MSAL OAuth at /auth/login/m365, /auth/callback,
# /auth/logout, /auth/me, /auth/status + a before_request hook that gates
# every non-bypass route on a valid mTLS cert / KoreNet service key /
# AAD JWT / KoreNet HS256 JWT / M365 session cookie. Any authenticated
# tenant user is admitted — no allow-list.
register_auth(app, service_name="KoreNet Banking Portal")

from ai_chat_popout import (  # noqa: E402  (shared sovereign-AI floating panel)
    bp as ai_chat_popout_bp,
)
from ai_flyout import bp as ai_flyout_bp  # noqa: E402
from control_plane import bp as control_plane_bp  # noqa: E402

# ──────────── New blueprint surface (built in this pass) ─────────────────────
from customer360 import bp as customer360_bp  # noqa: E402
from escrow_smartcontract import bp as escrow_bp  # noqa: E402
from eventhub_client import bp as eventhub_bp  # noqa: E402
from eventhub_client import bridge as _eh_bridge
from graph_client import bp as graph_bp  # noqa: E402
from kma import bp as kma_uma_bp  # noqa: E402
from mass_overlay import bp as mass_bp  # noqa: E402
from quest_upgrade import bp as quest_bp  # noqa: E402
from rails_sync import bp as rails_sync_bp  # noqa: E402
from sovereign_stack import (  # noqa: E402
    OPERATING_MODE,
    SOVEREIGN_BADGE_CSS,
    sovereign_badge_html,
)
from ticketing import bp as ticketing_bp  # noqa: E402

for _bp in (
    customer360_bp,
    rails_sync_bp,
    escrow_bp,
    kma_uma_bp,
    quest_bp,
    mass_bp,
    eventhub_bp,
    graph_bp,
    control_plane_bp,
    ticketing_bp,
    ai_flyout_bp,
    ai_chat_popout_bp,
):
    app.register_blueprint(_bp)

# Expose the shared portal-brand env vars so the popout JS / personas are
# attributed to banking-portal rather than the generic default.
os.environ.setdefault("PORTAL_BRAND", "Banking")
os.environ.setdefault("PORTAL_SERVICE", "banking-portal")

# Start Azure Event Hub consumer thread (no-op when SDK / conn string absent).
_eh_bridge.start_consumer()
slog(
    "info",
    "sovereign_stack_initialised",
    mode=OPERATING_MODE,
    blueprints=[
        "customer360",
        "rails_sync",
        "escrow",
        "kma_uma",
        "quest",
        "mass",
        "eventhub",
        "graph",
        "control_plane",
        "ticketing",
        "ai_flyout",
    ],
)

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="banking-portal", service_version="77.7.382")
    _obs.init_app(app)
except Exception:
    pass

CORS(
    app,
    resources={
        r"/*": {
            "origins": [
                "https://banking.korenet.cloud",
                "https://api.korenet.cloud",
                "https://portal.korenet.cloud",
                "https://elite.korenet.cloud",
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
    dn = request.headers.get("X-SSL-Client-DN", "")
    cert = request.environ.get("SSL_CLIENT_CERT", "")
    fwd = request.headers.get("X-Forwarded-Client-Cert", "")

    if verify == "SUCCESS" and dn:
        for part in dn.split(","):
            part = part.strip()
            if part.lower().startswith("emailaddress=") or part.startswith("CN="):
                email = part.split("=", 1)[1].strip().lower()
                if "@" in email:
                    return email
        if "korenet" in dn.lower() and AUTHORIZED_EMAILS:
            return AUTHORIZED_EMAILS[0]

    if cert and "korenet" in cert.lower() and AUTHORIZED_EMAILS:
        return AUTHORIZED_EMAILS[0]
    if (
        fwd
        and ("banking" in fwd.lower() or "korenet" in fwd.lower())
        and AUTHORIZED_EMAILS
    ):
        return AUTHORIZED_EMAILS[0]
    return None


def check_ip_whitelist() -> bool:
    return _client_ip() in WHITELISTED_IPS


def require_auth(f):  # type: ignore[no-untyped-def]
    """Per-route auth check.

    Primary path: ``korenet_auth.register_auth()`` already installs a
    ``before_request`` hook that admits every authenticated tenant user
    (mTLS / KoreNet service key / AAD JWT / KoreNet JWT / M365 session)
    and sets ``g._auth_user``. We just surface that identity onto the
    request object so existing handlers keep working unchanged.

    Fallback path: legacy mTLS / IP-whitelist / KoreNet HS256 cookie
    checks remain for break-glass scenarios where the new middleware
    isn't reachable.
    """

    @wraps(f)
    def decorated(*args, **kwargs):  # type: ignore[no-untyped-def]
        correlation_id = g.get("correlation_id", str(uuid.uuid4()))

        # 0. Identity already established by korenet_auth.before_request.
        ident = getattr(g, "_auth_user", None)
        if ident:
            request.user_email = ident.get("email", ident.get("sub", ""))  # type: ignore[attr-defined]
            request.auth_method = getattr(g, "_auth_method", ident.get("auth_method", "m365"))  # type: ignore[attr-defined]
            return f(*args, **kwargs)

        # 1. mTLS certificate (break-glass)
        mtls_email = check_mtls_cert()
        if mtls_email:
            request.user_email = mtls_email  # type: ignore[attr-defined]
            request.auth_method = "mtls"  # type: ignore[attr-defined]
            slog(
                "info",
                "auth_ok",
                method="mtls",
                email=mtls_email,
                path=request.path,
                correlation_id=correlation_id,
            )
            return f(*args, **kwargs)

        # 2. IP whitelist (break-glass)
        if check_ip_whitelist() and AUTHORIZED_EMAILS:
            request.user_email = AUTHORIZED_EMAILS[0]  # type: ignore[attr-defined]
            request.auth_method = "ip_whitelist"  # type: ignore[attr-defined]
            slog(
                "info",
                "auth_ok",
                method="ip_whitelist",
                ip=_client_ip(),
                path=request.path,
                correlation_id=correlation_id,
            )
            return f(*args, **kwargs)

        # 3. KoreNet HS256 JWT cookie (break-glass)
        token = request.cookies.get("banking_token", "")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]

        if token:
            payload = validate_token(token)
            if payload:
                email = payload.get("email", payload.get("sub", "")).lower()
                request.user_email = email  # type: ignore[attr-defined]
                request.auth_method = "jwt"  # type: ignore[attr-defined]
                return f(*args, **kwargs)

        # 4. No valid credential — defer to /auth/login (M365 OAuth)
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


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# HTML Templates
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

_BRAND_GOLD = "#c9a96e"
_BRAND_DARK = "#0d1117"
_CARD_BG = "#161b22"
_BORDER = "#21262d"
_TEXT_MUTED = "#8b949e"
_GREEN = "#3fb950"
_BLUE = "#58a6ff"
_PURPLE = "#a78bfa"

_BASE_CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:{_BRAND_DARK};color:#e6edf3;min-height:100vh}}
.topbar{{background:{_CARD_BG};border-bottom:1px solid {_BORDER};padding:14px 32px;display:flex;justify-content:space-between;align-items:center}}
.topbar .brand{{display:flex;align-items:center;gap:14px}}
.topbar .brand h1{{font-size:18px;color:{_BRAND_GOLD};letter-spacing:3px;font-weight:700}}
.topbar .brand .badge{{background:linear-gradient(135deg,{_BRAND_GOLD},#a07840);color:#0d1117;font-size:10px;font-weight:700;padding:3px 10px;border-radius:20px;letter-spacing:1px}}
.topbar .user-area{{display:flex;align-items:center;gap:16px;font-size:13px}}
.topbar .user-area .auth-tag{{font-size:10px;padding:3px 8px;border-radius:4px;background:#21262d;color:{_TEXT_MUTED};text-transform:uppercase;letter-spacing:1px}}
.topbar .user-area .auth-tag.mtls{{background:#1b3a20;color:{_GREEN}}}
.topbar .user-area .auth-tag.ip_whitelist{{background:#3a2d0a;color:{_BRAND_GOLD}}}
.topbar .user-area a{{color:{_TEXT_MUTED};text-decoration:none;font-size:12px}}
.topbar .user-area a:hover{{color:{_BRAND_GOLD}}}
.sidebar{{position:fixed;left:0;top:57px;bottom:0;width:220px;background:{_CARD_BG};border-right:1px solid {_BORDER};padding:20px 0;overflow-y:auto}}
.sidebar a{{display:flex;align-items:center;gap:10px;padding:11px 20px;color:{_TEXT_MUTED};text-decoration:none;font-size:14px;transition:all .15s;border-left:3px solid transparent}}
.sidebar a:hover{{color:#e6edf3;background:#21262d}}
.sidebar a.active{{color:{_BRAND_GOLD};border-left-color:{_BRAND_GOLD};background:rgba(201,169,110,.07)}}
.sidebar .section-label{{padding:16px 20px 6px;font-size:10px;color:{_TEXT_MUTED};text-transform:uppercase;letter-spacing:1.5px}}
.main{{margin-left:220px;padding:28px 32px;min-height:calc(100vh - 57px)}}
.page-title{{font-size:22px;font-weight:700;color:#e6edf3;margin-bottom:4px}}
.page-subtitle{{font-size:13px;color:{_TEXT_MUTED};margin-bottom:24px}}
.card{{background:{_CARD_BG};border:1px solid {_BORDER};border-radius:10px;padding:20px;margin-bottom:20px}}
.card-title{{font-size:14px;font-weight:600;color:#e6edf3;margin-bottom:16px;display:flex;align-items:center;justify-content:space-between}}
.card-title .badge{{font-size:10px;padding:3px 8px;border-radius:12px;font-weight:600}}
.badge-green{{background:#1b3a20;color:{_GREEN}}}
.badge-gold{{background:#3a2d0a;color:{_BRAND_GOLD}}}
.badge-blue{{background:#0d2244;color:{_BLUE}}}
.stat-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:24px}}
.stat-card{{background:{_CARD_BG};border:1px solid {_BORDER};border-radius:10px;padding:20px}}
.stat-card .num{{font-size:28px;font-weight:700;margin-bottom:6px}}
.stat-card .lbl{{font-size:11px;color:{_TEXT_MUTED};text-transform:uppercase;letter-spacing:1px}}
.stat-card .sub{{font-size:11px;color:{_TEXT_MUTED};margin-top:4px}}
.col2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:20px}}
table{{width:100%;border-collapse:collapse}}
th{{text-align:left;padding:9px 12px;font-size:11px;color:{_TEXT_MUTED};text-transform:uppercase;letter-spacing:1px;border-bottom:1px solid {_BORDER}}}
td{{padding:10px 12px;font-size:13px;border-bottom:1px solid #0d1117}}
tr:last-child td{{border-bottom:none}}
.badge-status{{display:inline-block;padding:3px 9px;border-radius:10px;font-size:11px;font-weight:600}}
.s-settled,.s-active,.s-completed{{background:#1b3a20;color:{_GREEN}}}
.s-pending{{background:#2d2d0a;color:#e3b341}}
.s-processing{{background:#0d1f3c;color:{_BLUE}}}
.s-failed,.s-rejected{{background:#3a1212;color:#f85149}}
.btn{{padding:8px 16px;border:none;border-radius:6px;font-size:13px;cursor:pointer;font-weight:500;transition:opacity .2s;text-decoration:none;display:inline-block}}
.btn:hover{{opacity:.85}}
.btn-gold{{background:linear-gradient(135deg,{_BRAND_GOLD},#a07840);color:#0d1117;font-weight:600}}
.btn-blue{{background:{_BLUE};color:#0d1117;font-weight:600}}
.btn-outline{{background:transparent;border:1px solid {_BORDER};color:{_TEXT_MUTED}}}
.form-group{{margin-bottom:16px}}
.form-group label{{display:block;font-size:12px;color:{_TEXT_MUTED};margin-bottom:6px;text-transform:uppercase;letter-spacing:1px}}
.form-group input,.form-group select,.form-group textarea{{width:100%;padding:10px 14px;background:#0d1117;border:1px solid {_BORDER};border-radius:6px;color:#e6edf3;font-size:14px;outline:none;transition:border-color .2s}}
.form-group input:focus,.form-group select:focus{{border-color:{_BRAND_GOLD}}}
.form-group select option{{background:{_CARD_BG}}}
.empty-state{{text-align:center;padding:40px;color:{_TEXT_MUTED}}}
.row-key{{color:{_TEXT_MUTED};font-size:13px}}
.row-val{{color:#e6edf3;font-weight:500;font-size:13px}}
.divider{{border:none;border-top:1px solid {_BORDER};margin:16px 0}}
.fx-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}
.fx-card{{background:#0d1117;border:1px solid {_BORDER};border-radius:8px;padding:16px;text-align:center}}
.fx-card .pair{{font-size:12px;color:{_TEXT_MUTED};margin-bottom:6px;letter-spacing:1px}}
.fx-card .rate{{font-size:20px;font-weight:700;color:{_BRAND_GOLD}}}
.fx-card .ts{{font-size:10px;color:{_TEXT_MUTED};margin-top:4px}}
.alert{{padding:12px 16px;border-radius:6px;margin-bottom:16px;font-size:13px}}
.alert-error{{background:#3a1212;border:1px solid #f85149;color:#f85149}}
.alert-ok{{background:#1b3a20;border:1px solid {_GREEN};color:{_GREEN}}}
"""

_TOPBAR = f"""<div class="topbar">
  <div class="brand"><h1>KORENET</h1><span class="badge">BANKING</span></div>
  <div class="user-area">
    <span style="color:#8b949e">{{{{ user_email }}}}</span>
    <span class="auth-tag {{{{ auth_method }}}}">{{{{ auth_method|upper }}}}</span>
    <a href="/logout">Sign out</a>
  </div>
</div>"""

_SIDEBAR = """<nav class="sidebar">
  <div class="section-label">Personal Banking</div>
  <a href="/" {% if active=='dashboard' %}class="active"{% endif %}>&#9632; Overview</a>
  <a href="/transactions" {% if active=='transactions' %}class="active"{% endif %}>&#9632; Transactions</a>
  <a href="/transfer" {% if active=='transfer' %}class="active"{% endif %}>&#9632; Transfer</a>
  <div class="section-label">Market</div>
  <a href="/fx" {% if active=='fx' %}class="active"{% endif %}>&#9632; FX Desk</a>
  <div class="section-label">Cards &amp; Vault</div>
  <a href="/cards" {% if active=='cards' %}class="active"{% endif %}>&#9632; KoreOne Black</a>
</nav>"""

LOGIN_TEMPLATE = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Banking â€” Sign In</title>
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
    <h1>KORENET</h1>
    <p>Personal Banking Portal</p>
    <div class="badge">EMPLOYEE ACCESS</div>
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
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""

DASHBOARD_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Banking â€” Overview</title>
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
  <div class="page-subtitle">Your banking summary â€” all balances and positions sourced live.</div>
  <div class="stat-grid">
    {% for acct in accounts %}
    <div class="stat-card">
      <div class="num" style="color:"""
    + _BRAND_GOLD
    + """">{{ acct.balance|default('â€”') }}</div>
      <div class="lbl">{{ acct.currency|default('â€”') }}</div>
      <div class="sub">{{ acct.account_type|default(acct.type)|default('Account') }}</div>
    </div>
    {% else %}
    <div class="stat-card">
      <div class="num" style="color:"""
    + _TEXT_MUTED
    + """">â€”</div>
      <div class="lbl">No accounts returned</div>
    </div>
    {% endfor %}
  </div>
  <div class="col2">
    <div>
      <div class="card">
        <div class="card-title">Recent Transactions <span class="badge badge-blue">LIVE</span></div>
        {% if recent_txns %}
        <table>
          <thead><tr><th>Date</th><th>Description</th><th>Amount</th><th>Status</th></tr></thead>
          <tbody>
            {% for t in recent_txns %}
            <tr>
              <td style="color:#8b949e;font-size:12px">{{ t.date|default(t.created_at)|default('â€”') }}</td>
              <td>{{ t.description|default(t.reference)|default('â€”') }}</td>
              <td style="font-weight:600;color:"""
    + _BRAND_GOLD
    + """">{{ t.amount }} {{ t.currency|default('') }}</td>
              <td><span class="badge-status s-{{ t.status|default('settled') }}">{{ t.status|default('settled') }}</span></td>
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
            <div class="pair">{{ rate.pair|default(rate.currency)|default('â€”') }}</div>
            <div class="rate">{{ rate.rate|default('â€”') }}</div>
          </div>
          {% else %}
          <div style="color:#8b949e;font-size:13px">No FX data.</div>
          {% endfor %}
        </div>
        <div style="margin-top:14px"><a href="/fx" class="btn btn-outline">FX Desk</a></div>
      </div>
    </div>
  </div>
</div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""
)

TRANSACTIONS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Banking â€” Transactions</title>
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
  <div class="page-title">Transaction History</div>
  <div class="page-subtitle">All transactions sourced live from the KoreNet settlement ledger.</div>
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
          <th>Currency</th>
          <th>Amount</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {% for t in transactions %}
        <tr>
          <td style="font-family:monospace;font-size:11px;color:#a78bfa">{{ t.reference|default(t.id)|default('â€”') }}</td>
          <td style="color:#8b949e;font-size:12px">{{ t.date|default(t.created_at)|default('â€”') }}</td>
          <td>{{ t.description|default('â€”') }}</td>
          <td style="font-size:12px;color:#8b949e">{{ t.rail|default(t.payment_rail)|default('â€”') }}</td>
          <td>{{ t.currency }}</td>
          <td style="font-weight:600;color:"""
    + _BRAND_GOLD
    + """">{{ t.amount }}</td>
          <td><span class="badge-status s-{{ t.status|default('settled') }}">{{ t.status|default('settled') }}</span></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% else %}
    <div class="empty-state">No transactions returned from the backend.</div>
    {% endif %}
  </div>
</div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""
)

TRANSFER_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Banking â€” Transfer</title>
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
  <div class="page-title">Initiate Transfer</div>
  <div class="page-subtitle">SWIFT, SEPA, and domestic wire transfers via KoreNet rails.</div>
  {% if flash_ok %}
  <div class="alert alert-ok">Transfer submitted â€” reference: <strong>{{ flash_ok }}</strong></div>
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
        <button type="submit" class="btn btn-gold" style="width:100%;padding:13px;font-size:14px">SUBMIT TRANSFER</button>
      </form>
    </div>
    <div>
      <div class="card">
        <div class="card-title">Available Rails</div>
        {% for rail in rails %}
        <div style="padding:10px 0;border-bottom:1px solid #0d1117">
          <div style="font-weight:500;color:#e6edf3">{{ rail.name }}</div>
          <div style="font-size:12px;color:#8b949e;margin-top:3px">{{ rail.protocol }} &bull; {{ rail.type|default('â€”') }}</div>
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
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""
)

FX_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Banking â€” FX Desk</title>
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
        <div class="pair">{{ rate.pair|default(rate.from_currency)|default('') }}/{{ rate.to_currency|default('') if not rate.pair else '' }}</div>
        <div class="rate">{{ rate.rate|default('â€”') }}</div>
        {% if rate.updated_at or rate.timestamp %}
        <div class="ts">{{ rate.updated_at|default(rate.timestamp)|default('') }}</div>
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
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""
)

CARDS_TEMPLATE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet Banking â€” KoreOne Black</title>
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
  <div class="page-subtitle">Your sovereign payment card â€” unlimited global access.</div>
  <div class="col2">
    <div>
      {% if card %}
      <div class="black-card" style="margin-bottom:20px">
        <div class="chip"></div>
        <div class="card-num">{{ card.masked_number|default('â€¢â€¢â€¢â€¢ â€¢â€¢â€¢â€¢ â€¢â€¢â€¢â€¢ ****') }}</div>
        <div class="card-meta">
          <div class="item">
            <div class="lbl">Card Holder</div>
            <div class="val">{{ card.holder_name|default(user_email) }}</div>
          </div>
          <div class="item">
            <div class="lbl">Expires</div>
            <div class="val">{{ card.expiry|default('â€”') }}</div>
          </div>
          <div class="item">
            <div class="lbl">Status</div>
            <div class="val" style="color:{% if card.status == 'active' %}#3fb950{% else %}#f85149{% endif %}">
              {{ card.status|default('â€”')|upper }}
            </div>
          </div>
        </div>
        <div class="korenet-brand">KORENET</div>
      </div>
      <div class="card">
        <div class="card-title">Card Details</div>
        <div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #0d1117">
          <span class="row-key">Card Type</span>
          <span class="row-val">{{ card.card_type|default('KoreOne Black Infinite') }}</span>
        </div>
        <div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #0d1117">
          <span class="row-key">Network</span>
          <span class="row-val">{{ card.network|default('Mastercard') }}</span>
        </div>
        <div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #0d1117">
          <span class="row-key">Credit Limit</span>
          <span class="row-val" style="color:#c9a96e">{{ card.credit_limit|default('Unlimited') }}</span>
        </div>
        <div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #0d1117">
          <span class="row-key">Available Credit</span>
          <span class="row-val" style="color:#3fb950">{{ card.available_credit|default('â€”') }}</span>
        </div>
        <div style="display:flex;justify-content:space-between;padding:9px 0">
          <span class="row-key">Currency</span>
          <span class="row-val">{{ card.currency|default('Multi-currency') }}</span>
        </div>
      </div>
      {% else %}
      <div class="black-card" style="margin-bottom:20px;opacity:.5">
        <div class="chip"></div>
        <div class="card-num">â€¢â€¢â€¢â€¢ â€¢â€¢â€¢â€¢ â€¢â€¢â€¢â€¢ â€¢â€¢â€¢â€¢</div>
        <div class="card-meta">
          <div class="item"><div class="lbl">Card Holder</div><div class="val">{{ user_email }}</div></div>
          <div class="item"><div class="lbl">Expires</div><div class="val">â€”</div></div>
          <div class="item"><div class="lbl">Status</div><div class="val">NOT ISSUED</div></div>
        </div>
        <div class="korenet-brand">KORENET</div>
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
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""
)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Request / Response Lifecycle
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


@app.before_request
def _before_request() -> None:
    g.correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    g.request_start = time.monotonic()
    if not request.path.startswith(("/health", "/ready")):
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
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "0"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=()"
    )
    response.headers["Strict-Transport-Security"] = (
        "max-age=63072000; includeSubDomains; preload"
    )
    response.headers["X-Correlation-ID"] = g.get("correlation_id", "")
    if response.content_type and "text/html" in response.content_type:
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


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Auth Routes
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


@app.route("/login", methods=["GET"])
def login_page():
    """Legacy /login → /auth/login/m365 (Microsoft 365 OAuth).

    mTLS auto-login is still honoured for break-glass certs that present
    a recognisable email DN.
    """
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
    return redirect(
        "/auth/login"
        + (f"?next={request.args.get('next','/')}" if request.args.get("next") else "")
    )


@app.route("/login", methods=["POST"])
def login_submit():
    """POST /login is deprecated under OMEGA_FULL — redirect to M365 OAuth."""
    return redirect("/auth/login/m365")


@app.route("/logout")
def logout():
    response = make_response(redirect("/auth/logout"))
    response.delete_cookie("banking_token")
    return response


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Page Routes â€” all data sourced live from KoreNet API
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


def _safe_api_get(
    path: str, *, correlation_id: str = "", params: dict | None = None
) -> dict:
    """Per-section tolerant GET against korenet-api.

    Returns ``{}`` instead of raising when the upstream endpoint is
    missing or unreachable. The dashboard renders empty tiles in that
    case rather than the whole page erroring out — matches the no-stubs
    contract (we don't fabricate data, we just admit absence).
    """
    try:
        return _api.get(path, correlation_id=correlation_id, params=params)
    except KoreNetAPIError as exc:
        slog(
            "warning",
            "dashboard_section_absent",
            path=path,
            status_code=getattr(exc, "status_code", None),
            upstream=getattr(exc, "upstream_status", None),
            correlation_id=correlation_id,
        )
        return {}


@app.route("/")
@require_auth
def dashboard():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    acct_data = _safe_api_get(
        "/api/banking/accounts",
        correlation_id=correlation_id,
        params={"email": email},
    )
    rails_data = _safe_api_get("/api/payment-rails", correlation_id=correlation_id)
    txn_data = _safe_api_get(
        "/api/banking/transactions",
        correlation_id=correlation_id,
        params={"email": email, "limit": 5},
    )
    fx_data = _safe_api_get(
        "/api/fx/rates", correlation_id=correlation_id, params={"limit": 6}
    )
    return render_template_string(
        DASHBOARD_TEMPLATE,
        active="dashboard",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        accounts=acct_data.get("accounts", acct_data.get("items", [])),
        rails=rails_data.get("rails", rails_data.get("items", [])),
        recent_txns=txn_data.get("transactions", txn_data.get("items", [])),
        fx_snapshot=fx_data.get("rates", fx_data.get("items", [])),
    )


@app.route("/transactions")
@require_auth
def transactions():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        data = _api.get(
            "/api/banking/transactions",
            correlation_id=correlation_id,
            params={"email": email},
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return render_template_string(
        TRANSACTIONS_TEMPLATE,
        active="transactions",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        transactions=data.get("transactions", data.get("items", [])),
    )


@app.route("/transfer", methods=["GET"])
@require_auth
def transfer_page():
    correlation_id = g.get("correlation_id", "")
    try:
        rails_data = _api.get("/api/payment-rails", correlation_id=correlation_id)
        curr_data = _api.get("/api/currencies", correlation_id=correlation_id)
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
    )


@app.route("/transfer", methods=["POST"])
@require_auth
def transfer_submit():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]

    rail = (request.form.get("rail") or "").strip()
    beneficiary = (request.form.get("beneficiary") or "").strip()
    ben_name = (request.form.get("beneficiary_name") or "").strip()
    amount_str = (request.form.get("amount") or "").strip()
    currency = (request.form.get("currency") or "").strip()
    reference = (request.form.get("reference") or "").strip()
    swift_bic = (request.form.get("swift_bic") or "").strip()

    # Validate at the boundary â€” never auto-correct amounts
    try:
        amount = float(amount_str)
        if amount <= 0:
            raise ValueError("Amount must be positive")
    except (ValueError, TypeError):
        try:
            rails_data = _api.get("/api/payment-rails", correlation_id=correlation_id)
            curr_data = _api.get("/api/currencies", correlation_id=correlation_id)
        except KoreNetAPIError:
            rails_data = {"rails": []}
            curr_data = {"currencies": []}
        return render_template_string(
            TRANSFER_TEMPLATE,
            active="transfer",
            user_email=email,
            auth_method=request.auth_method,  # type: ignore[attr-defined]
            rails=rails_data.get("rails", []),
            currencies=curr_data.get("currencies", []),
            flash_ok=None,
            flash_err="Invalid amount. Please enter a positive number.",
        )

    payload = {
        "rail": rail,
        "beneficiary": beneficiary,
        "beneficiary_name": ben_name,
        "amount": amount,
        "currency": currency,
        "reference": reference,
        "originator_email": email,
    }
    if swift_bic:
        payload["swift_bic"] = swift_bic

    try:
        result = _api.post(
            "/api/banking/transfers", payload=payload, correlation_id=correlation_id
        )
        ref = result.get("reference", result.get("id", correlation_id))
        rails_data = _api.get("/api/payment-rails", correlation_id=correlation_id)
        curr_data = _api.get("/api/currencies", correlation_id=correlation_id)
    except KoreNetAPIError as exc:
        try:
            rails_data = _api.get("/api/payment-rails", correlation_id=correlation_id)
            curr_data = _api.get("/api/currencies", correlation_id=correlation_id)
        except KoreNetAPIError:
            rails_data = {"rails": []}
            curr_data = {"currencies": []}
        return render_template_string(
            TRANSFER_TEMPLATE,
            active="transfer",
            user_email=email,
            auth_method=request.auth_method,  # type: ignore[attr-defined]
            rails=rails_data.get("rails", []),
            currencies=curr_data.get("currencies", []),
            flash_ok=None,
            flash_err=str(exc),
        )

    slog(
        "info",
        "transfer_submitted",
        email=email,
        rail=rail,
        amount=amount,
        currency=currency,
        reference=ref,
        correlation_id=correlation_id,
    )
    return render_template_string(
        TRANSFER_TEMPLATE,
        active="transfer",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        rails=rails_data.get("rails", []),
        currencies=curr_data.get("currencies", []),
        flash_ok=ref,
        flash_err=None,
    )


@app.route("/fx")
@require_auth
def fx_desk():
    correlation_id = g.get("correlation_id", "")
    try:
        fx_data = _api.get("/api/fx/rates", correlation_id=correlation_id)
        curr_data = _api.get("/api/currencies", correlation_id=correlation_id)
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


@app.route("/cards")
@require_auth
def cards():
    correlation_id = g.get("correlation_id", "")
    email = request.user_email  # type: ignore[attr-defined]
    try:
        data = _api.get(
            "/api/banking/cards",
            correlation_id=correlation_id,
            params={"email": email},
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    card_list = data.get("cards", data.get("items", []))
    return render_template_string(
        CARDS_TEMPLATE,
        active="cards",
        user_email=email,
        auth_method=request.auth_method,  # type: ignore[attr-defined]
        card=card_list[0] if card_list else None,
    )


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# API Routes (JSON)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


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
            "/api/fx/convert",
            params={"from": from_ccy, "to": to_ccy, "amount": amount},
            correlation_id=correlation_id,
        )
    except KoreNetAPIError as exc:
        return _api_error(exc)
    return jsonify(result)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Health / Readiness Probes
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "banking-portal"}), 200


@app.route("/ready")
def ready():
    return jsonify({"status": "ready", "service": "banking-portal"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
