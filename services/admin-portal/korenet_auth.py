"""
KoreNet Universal Authentication Middleware
============================================
Provides a single ``register_auth(app, service_name)`` call that adds
multi-layer authentication to any Flask portal or dashboard.

Authentication layers (checked in priority order):
  1. mTLS client certificate  — X-SSL-Client-Cert / X-SSL-Client-DN headers
                                 forwarded by nginx ingress
  2. KoreNet service key      — X-KoreNet-Service-Key header (pre-shared secret)
  3. JWT Bearer token         — Authorization: Bearer <token>
                                 • AAD RS256 (validated against Microsoft JWKS)
                                 • KoreNet HS256 (local KORENET_JWT_SECRET)
  4. M365 OAuth2 session      — MSAL authorization-code flow, stored in
                                 Flask signed cookie session

Configuration (environment variables):
  AZURE_TENANT_ID             AAD tenant for M365 OAuth
  AZURE_CLIENT_ID             App registration client ID
  AZURE_CLIENT_SECRET         App registration client secret
  KORENET_JWT_SECRET          HS256 secret for KoreNet-issued JWTs
  KORENET_SERVICE_SECRET      Pre-shared key for service-to-service calls
  AUTH_SESSION_SECRET         Flask session signing key. REQUIRED.
                              MUST be shared across all replicas of a
                              service so the OAuth `auth_state` cookie
                              set by pod A can be verified by pod B
                              under round-robin LB. configure_auth()
                              refuses to start if unset. Set
                              AUTH_SESSION_SECRET_ALLOW_EPHEMERAL=true
                              to opt into a per-process random key for
                              single-replica dev environments only.
  AUTH_BYPASS_PATHS           Comma-separated path prefixes that skip auth
                               (default: /health,/metrics,/auth,/static)
  AUTH_REQUIRE_M365_DOMAIN    If set (e.g. "korenet.cloud") and
                               AUTH_ALLOW_ALL_M365_USERS=false, only allow users
                               whose UPN ends in that domain
  AUTH_ALLOW_ALL_M365_USERS   Defaults true: any valid M365/Entra user in the
                               configured tenant can access the portal.
  AUTH_SUPERADMIN_EMAILS       Comma-separated M365 UPNs granted admin,
                               superadmin, and portal_admin roles.
  AUTH_SUPERADMIN_EXTRA_EMAILS Additional UPNs appended to the built-in
                               superadmin list.
"""

from __future__ import annotations

import base64
import glob
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import msal
import requests as _requests
from flask import (
    Blueprint,
    Flask,
    g,
    jsonify,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)

log = logging.getLogger("korenet.auth")

# ──────────────────────────── Constants ──────────────────────────────────────

_AAD_JWKS_CACHE: Dict[str, Any] = {}
_AAD_JWKS_LOCK = threading.Lock()
_JWKS_CACHE_TTL = 3600  # seconds

# ── Server-side OAuth flow store ─────────────────────────────────────────────
# The MSAL auth-code flow (state + nonce + PKCE code_verifier) is normally kept
# in the Flask session cookie across the redirect to login.microsoftonline.com.
# Browsers that block third-party cookies drop that cookie on the cross-site
# callback, so /auth/callback sees no flow and bounces the user back to login
# ("OAuth session expired" — the M365 login just never completes). To make login
# independent of the cross-site cookie, the flow is ALSO persisted to the pod's
# local filesystem keyed by the OAuth `state` (which always returns in the URL).
# All gunicorn workers in a pod share this directory. Files are single-use and
# TTL-expired. This is a short-lived server-side secret store, not a cookie.
_OAUTH_FLOW_DIR = os.path.join(tempfile.gettempdir(), "korenet_oauth_flows")
_OAUTH_FLOW_TTL = 900  # seconds (15 min) — MSAL auth codes expire well before


def _safe_state_key(state: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", state or "")[:128]


def _store_oauth_flow(state: str, flow: Dict[str, Any]) -> None:
    key = _safe_state_key(state)
    if not key:
        return
    try:
        os.makedirs(_OAUTH_FLOW_DIR, exist_ok=True)
        cutoff = time.time() - _OAUTH_FLOW_TTL
        for stale in glob.glob(os.path.join(_OAUTH_FLOW_DIR, "*.json")):
            try:
                if os.path.getmtime(stale) < cutoff:
                    os.remove(stale)
            except OSError:
                pass
        path = os.path.join(_OAUTH_FLOW_DIR, key + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(flow, fh)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:  # noqa: BLE001 — cookie remains the primary path
        log.warning("could not persist OAuth flow server-side (cookie fallback only)")


def _load_oauth_flow(state: str) -> Optional[Dict[str, Any]]:
    key = _safe_state_key(state)
    if not key:
        return None
    path = os.path.join(_OAUTH_FLOW_DIR, key + ".json")
    try:
        if not os.path.exists(path):
            return None
        if os.path.getmtime(path) < time.time() - _OAUTH_FLOW_TTL:
            os.remove(path)
            return None
        with open(path, "r", encoding="utf-8") as fh:
            flow = json.load(fh)
        try:
            os.remove(path)  # single use
        except OSError:
            pass
        return flow
    except Exception:  # noqa: BLE001
        return None


_PUBLIC_METHODS = {"OPTIONS"}
_SUPERADMIN_ROLES = ["admin", "superadmin", "portal_admin"]
# Granted to any signed-in M365 / @korenet.cloud user: portal access only,
# never admin or superadmin. Those require AUTH_SUPERADMIN_EMAILS.
_PORTAL_ROLES = ["portal_admin"]
_M365_USER_ROLES = ["m365_user"]


def _parse_email_set(raw: str) -> set[str]:
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def _superadmin_emails_from_env() -> set[str]:
    return _parse_email_set(
        os.environ.get("AUTH_SUPERADMIN_EMAILS", "")
    ) | _parse_email_set(os.environ.get("AUTH_SUPERADMIN_EXTRA_EMAILS", ""))


def _grant_superadmin_roles(email: str, roles: list, *, m365: bool = False) -> list:
    em = (email or "").lower().strip()
    if em and em in _superadmin_emails_from_env():
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    if m365 or em.endswith("@korenet.cloud"):
        return sorted(set(roles) | set(_PORTAL_ROLES))
    return roles


def _env_first(*names: str) -> str:
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


_DEFAULT_BYPASS = {
    "/health",
    "/health/live",
    "/health/ready",
    "/healthz",
    "/ready",
    "/metrics",
    "/favicon.ico",
    "/robots.txt",
    "/static",
    "/auth",
    "/ai-chat/widget.css",
    "/ai-chat/widget.js",
    "/ai-chat/api/personas",
    "/ai-chat/api/health",
}

# ──────────────────────────── Login Page HTML ────────────────────────────────

_LOGIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Sign in | {{ service_name }}</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
     background:radial-gradient(ellipse at top,#0d1117 0%,#050810 60%);
     min-height:100vh;display:grid;place-items:center;padding:16px;
     color:#c8d6e5}
.card{background:linear-gradient(135deg,#0d1117,#161b22);
      border:1px solid #30363d;border-radius:16px;padding:clamp(20px,6vw,40px);
      width:100%;max-width:420px;text-align:center;
      box-shadow:0 24px 64px rgba(0,0,0,.6)}
.logo{font-size:32px;font-weight:800;letter-spacing:4px;
      background:linear-gradient(135deg,#ff6b35,#ffd700);
      -webkit-background-clip:text;-webkit-text-fill-color:transparent;
      margin-bottom:8px}
.tagline{font-size:12px;color:#8b949e;letter-spacing:2px;
          text-transform:uppercase;margin-bottom:22px}
.service-name{font-size:14px;color:#58a6ff;font-weight:600;
               margin-bottom:20px;padding:8px 12px;
               background:#0a1628;border-radius:8px;
               border:1px solid #1a3a5a;display:inline-block}
.btn{display:flex;align-items:center;justify-content:center;gap:12px;
     width:100%;padding:14px 20px;border-radius:10px;font-size:14px;
     font-weight:600;cursor:pointer;border:none;text-decoration:none;
     transition:all .2s;margin-bottom:12px}
.btn-m365{background:linear-gradient(135deg,#0078d4,#005a9e);color:#fff}
.btn-m365:hover{background:linear-gradient(135deg,#1a8be0,#0069b4);
                 transform:translateY(-1px)}
.btn-jwt{background:#161b22;color:#58a6ff;border:1px solid #1a3a5a}
.btn-jwt:hover{background:#1a2535;transform:translateY(-1px)}
.jwt-form{text-align:left;margin-top:14px}
.jwt-form summary{cursor:pointer;color:#9dcaff;padding:8px 2px;font-size:14px}
.jwt-form summary + form{margin-top:10px}
.jwt-form label{display:block;font-size:13px;margin-bottom:6px}
.jwt-form input{width:100%;padding:12px;background:#0d1117;
                border:1px solid #55657a;border-radius:8px;color:#e4edf8;
                font-size:16px;margin-bottom:12px}
:focus-visible{outline:2px solid #ffd77e;outline-offset:3px}
.footer{margin-top:18px;font-size:12px;color:#9ba8bb}
.error-msg{background:#2d1b1b;border:1px solid #5a1a1a;border-radius:8px;
            padding:12px;margin-bottom:20px;font-size:13px;color:#ff6b6b}
</style>
</head>
<body>
<main class="card" id="kux-main" tabindex="-1">
  <div class="logo" aria-hidden="true">KORENET</div>
  <div class="tagline">Sovereign Settlement Platform</div>
  <h1 class="service-name">Sign in to {{ service_name }}</h1>
  {% if error %}
  <div class="error-msg" role="alert">{{ error }}</div>
  {% endif %}
  <a href="{{ url_for('korenet_auth.login_m365', next=next_url) }}" class="btn btn-m365">
    <svg aria-hidden="true" width="20" height="20" viewBox="0 0 21 21" fill="none">
      <path d="M10 0H0v10h10V0Z" fill="#F25022"/>
      <path d="M21 0H11v10h10V0Z" fill="#7FBA00"/>
      <path d="M10 11H0v10h10V11Z" fill="#00A4EF"/>
      <path d="M21 11H11v10h10V11Z" fill="#FFB900"/>
    </svg>
    Sign in with Microsoft 365
  </a>
  <details class="jwt-form">
    <summary>Use an access token</summary>
    <form id="jwtForm" data-next="{{ next_url }}">
      <label for="jwtToken">JWT access token</label>
      <input type="password" id="jwtToken" autocomplete="off" spellcheck="false" required>
      <p id="jwtError" class="error-msg" role="alert" hidden></p>
      <button type="submit" class="btn btn-jwt">Sign in with token</button>
    </form>
  </details>
  <p class="footer">KoreNet · {{ year }}</p>
</main>
<script>
const form = document.getElementById('jwtForm');
const token = document.getElementById('jwtToken');
const error = document.getElementById('jwtError');
const submit = form.querySelector('button');
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (submit.disabled) return;
  error.hidden = true;
  const value = token.value.trim();
  if (!value) {
    error.textContent = 'Enter your access token.';
    error.hidden = false;
    token.focus();
    return;
  }

  submit.disabled = true;
  submit.textContent = 'Signing in…';
  try {
    const response = await fetch('/auth/jwt', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
      body: JSON.stringify({token: value, next: form.dataset.next}),
      signal: AbortSignal.timeout(10000)
    });
    const result = await response.json().catch(() => null);
    if (response.ok && result?.ok === true) {
      window.location.assign(result.redirect || form.dataset.next);
      return;
    }
    error.textContent = result?.error || 'Sign-in is unavailable. Try again.';
  } catch {
    error.textContent = 'Could not reach the sign-in service. Try again.';
  }
  error.hidden = false;
  submit.disabled = false;
  submit.textContent = 'Sign in with token';
});
</script>
</body>
</html>"""

# ──────────────────────────── JWKS Helpers ───────────────────────────────────


def _fetch_aad_jwks(tenant_id: str) -> Dict[str, Any]:
    """Fetch and cache AAD JWKS for RS256 token validation."""
    now = time.time()
    with _AAD_JWKS_LOCK:
        cached = _AAD_JWKS_CACHE.get(tenant_id)
        if cached and now < cached.get("_expires", 0):
            return cached
    try:
        oidc_url = f"https://login.microsoftonline.com/{tenant_id}/v2.0/.well-known/openid-configuration"
        oidc = _requests.get(oidc_url, timeout=10).json()
        jwks_uri = oidc.get("jwks_uri", "")
        if not jwks_uri:
            return {}
        jwks = _requests.get(jwks_uri, timeout=10).json()
        jwks["_expires"] = now + _JWKS_CACHE_TTL
        with _AAD_JWKS_LOCK:
            _AAD_JWKS_CACHE[tenant_id] = jwks
        return jwks
    except Exception as exc:
        log.warning("JWKS fetch failed for tenant %s: %s", tenant_id, exc)
        return {}


def _jwk_to_rsa_key(jwk: Dict[str, Any]):
    """Convert a JWK dict to a cryptography RSA public key object."""
    try:
        from cryptography.hazmat.backends import default_backend
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers

        def _b64(s: str) -> int:
            padded = s + "=" * (4 - len(s) % 4)
            return int.from_bytes(base64.urlsafe_b64decode(padded), "big")

        e = _b64(jwk["e"])
        n = _b64(jwk["n"])
        pub = RSAPublicNumbers(e, n).public_key(default_backend())
        return pub
    except Exception as exc:
        log.debug("JWK to RSA key failed: %s", exc)
        return None


# ──────────────────────────── Token Validators ───────────────────────────────


def _validate_aad_jwt(token: str, tenant_id: str, client_id: str) -> Optional[Dict]:
    """Validate an AAD-issued RS256 JWT. Returns claims dict or None."""
    try:
        import jwt as pyjwt

        jwks = _fetch_aad_jwks(tenant_id)
        if not jwks:
            return None

        header = pyjwt.get_unverified_header(token)
        kid = header.get("kid", "")

        # Find matching key
        key_obj = None
        for k in jwks.get("keys", []):
            if k.get("kid") == kid:
                key_obj = _jwk_to_rsa_key(k)
                break

        if key_obj is None:
            return None

        claims = pyjwt.decode(
            token,
            key_obj,
            algorithms=["RS256"],
            audience=client_id,
            options={"verify_exp": True},
        )
        return claims
    except Exception as exc:
        log.debug("AAD JWT validation failed: %s", exc)
        return None


def _validate_korenet_jwt(token: str, secret: str) -> Optional[Dict]:
    """Validate a KoreNet-issued HS256 JWT."""
    try:
        import jwt as pyjwt

        claims = pyjwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience=os.environ.get("KORENET_JWT_AUDIENCE"),
            issuer=os.environ.get("KORENET_JWT_ISSUER"),
            options={"verify_exp": True},
        )
        return claims
    except Exception as exc:
        log.debug("KoreNet JWT validation failed: %s", exc)
        return None


def _configured_service_keys(primary: str = "") -> list[str]:
    """All valid service/API keys (env + optional primary from register_auth)."""
    keys: list[str] = []
    if primary:
        keys.append(primary.strip())
    for env_name in (
        "KORENET_SERVICE_SECRET",
        "CRM_API_KEY",
        "CRM_SERVICE_SECRET",
        "PAYROLL_CRM_API_KEY",
    ):
        value = os.environ.get(env_name, "").strip()
        if value and value not in keys:
            keys.append(value)
    extra = os.environ.get("CRM_SERVICE_API_KEYS", "")
    for part in extra.split(","):
        part = part.strip()
        if part and part not in keys:
            keys.append(part)
    return keys


def _validate_service_key(provided: str, expected: str = "") -> bool:
    """Constant-time comparison against any configured service pre-shared key."""
    if not provided:
        return False
    for key in _configured_service_keys(expected):
        if hmac.compare_digest(provided.encode("utf-8"), key.encode("utf-8")):
            return True
    return False


def _parse_mtls_identity(
    cert_dn: Optional[str],
    cert_verify: Optional[str],
) -> Optional[Dict]:
    """Parse mTLS identity from nginx-forwarded headers.

    nginx sets:
      X-SSL-Client-Verify: SUCCESS|FAILED|NONE
      X-SSL-Client-DN:     Subject DN, e.g. /CN=svc-name/O=KoreNet/...
    """
    if cert_verify != "SUCCESS":
        return None
    if not cert_dn:
        return None

    # Parse /CN=.../O=.../OU=... format
    parts: Dict[str, str] = {}
    for segment in cert_dn.lstrip("/").split("/"):
        if "=" in segment:
            k, _, v = segment.partition("=")
            parts[k.upper()] = v

    cn = parts.get("CN", "")
    org = parts.get("O", "KoreNet")
    if not cn:
        return None

    return {
        "sub": cn,
        "name": cn,
        "email": f"{cn.lower().replace(' ', '.')}@{org.lower()}.internal",
        "auth_method": "mtls",
        "roles": ["service"],
        "org": org,
        "cert_dn": cert_dn,
    }


# ──────────────────────────── MSAL OAuth2 Flow ───────────────────────────────


def _build_msal_app(
    tenant_id: str, client_id: str, client_secret: str
) -> msal.ConfidentialClientApplication:
    return msal.ConfidentialClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant_id}",
        client_credential=client_secret,
    )


def _get_m365_scopes() -> list:
    # MSAL adds openid/profile/offline_access automatically. Do not pass them
    # explicitly — Microsoft rejects reserved scopes in the user-provided list.
    return ["https://graph.microsoft.com/User.Read"]


# ──────────────────────────── Main Auth Blueprint ────────────────────────────


def register_auth(app: Flask, service_name: str = "KoreNet Portal") -> None:
    """Register authentication on a Flask app.

    Adds:
    - ``/auth/login``    — login page (HTML)
    - ``/auth/login/m365`` — redirect to Microsoft M365 OAuth
    - ``/auth/callback`` — OAuth2 callback from Microsoft
    - ``/auth/jwt``      — POST endpoint to authenticate with a JWT token
    - ``/auth/logout``   — clear session, redirect to login
    - ``/auth/me``       — GET current identity (JSON)
    - ``/auth/status``   — GET auth system status (JSON)
    - ``before_request`` hook that enforces authentication on all other routes
    """

    # ── Config ────────────────────────────────────────────────────────────────
    tenant_id = _env_first(
        "AZURE_TENANT_ID",
        "AzureAd__TenantId",
        "MicrosoftGraph__TenantId",
        "GRAPH_TENANT_ID",
        "M365_TENANT_ID",
    )
    client_id = _env_first(
        "AZURE_CLIENT_ID",
        "AzureAd__ClientId",
        "MicrosoftGraph__ClientId",
        "GRAPH_CLIENT_ID",
        "M365_CLIENT_ID",
    )
    client_secret = _env_first(
        "AZURE_CLIENT_SECRET",
        "AzureAd__ClientSecret",
        "MicrosoftGraph__ClientSecret",
        "GRAPH_CLIENT_SECRET",
        "M365_CLIENT_SECRET",
    )
    jwt_secret = os.environ.get("KORENET_JWT_SECRET", "")
    service_key = os.environ.get("KORENET_SERVICE_SECRET", "")
    allow_all_m365_users = _truthy(os.environ.get("AUTH_ALLOW_ALL_M365_USERS", "true"))
    required_domain = (
        "" if allow_all_m365_users else os.environ.get("AUTH_REQUIRE_M365_DOMAIN", "")
    )
    # AUTH_SESSION_SECRET (with KORENET_SIGNING_KEY / KORENET_JWT_SECRET
    # as last-resort aliases) MUST be shared across all replicas of this
    # service. Falling back to a per-pod random value silently breaks
    # OAuth state validation under round-robin LB (see banking-portal
    # "State mismatch — possible CSRF" regression, PR #4892). Fail
    # closed on missing config.
    session_secret = (
        os.environ.get("AUTH_SESSION_SECRET")
        or os.environ.get("KORENET_SIGNING_KEY")
        or os.environ.get("KORENET_JWT_SECRET")
    )
    if not session_secret:
        if os.environ.get("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL") == "true":
            session_secret = secrets.token_hex(32)
            log.warning(
                "Neither AUTH_SESSION_SECRET, KORENET_SIGNING_KEY, nor KORENET_JWT_SECRET "
                "is set and AUTH_SESSION_SECRET_ALLOW_EPHEMERAL=true — signing Flask "
                "sessions with a per-process random key. OAuth state validation WILL "
                "break under multi-replica deployments.",
            )
        else:
            raise RuntimeError(
                "AUTH_SESSION_SECRET is not set (and neither KORENET_SIGNING_KEY nor "
                "KORENET_JWT_SECRET is available as a fallback). Refusing to start "
                "with a per-pod random session key: this silently breaks OAuth state "
                "validation under round-robin load balancing (manifests as 'State "
                "mismatch — possible CSRF' on /auth/callback). Inject the shared "
                "portal session secret (e.g. korenet-portal-auth:AUTH_SESSION_SECRET) "
                "or set AUTH_SESSION_SECRET_ALLOW_EPHEMERAL=true for single-replica "
                "dev environments.",
            )

    extra_bypass_raw = os.environ.get("AUTH_BYPASS_PATHS", "")
    extra_bypass = {p.strip() for p in extra_bypass_raw.split(",") if p.strip()}

    bypass_prefixes = _DEFAULT_BYPASS | extra_bypass

    # Flask session config
    app.secret_key = session_secret
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    # OAuth state (auth_code_flow) lives in the session cookie and MUST survive
    # the cross-site redirect back from login.microsoftonline.com. SameSite=Lax
    # drops the cookie on the IdP callback in current browsers, so /auth/callback
    # sees no flow and bounces the user back to /auth/login (observed as bank
    # OAuth "auto-expiry"/"expires instantly"). SameSite=None (which REQUIRES
    # Secure) lets the cookie ride the OAuth return. Overridable via env.
    app.config["SESSION_COOKIE_SAMESITE"] = os.environ.get(
        "AUTH_SESSION_COOKIE_SAMESITE", "None"
    )
    app.config["SESSION_COOKIE_SECURE"] = True  # required for SameSite=None; HTTPS

    # Durable session lifetime. Without an explicit PERMANENT_SESSION_LIFETIME
    # (and session.permanent=True on login) Flask emits a non-permanent
    # browser-session cookie with no Max-Age/Expires. Behind the HTTPS ingress
    # and multi-replica LB that cookie is frequently dropped/not renewed, which
    # surfaced as M365/bank OAuth logins "expiring instantly" (user is bounced
    # straight back to /auth/login after a successful callback). Marking the
    # session permanent with a bounded, per-request-refreshed lifetime makes the
    # cookie durable and gives it a real, non-zero expiry.
    try:
        _session_hours = int(os.environ.get("AUTH_SESSION_LIFETIME_HOURS", "8"))
    except ValueError:
        _session_hours = 8
    if _session_hours <= 0:
        _session_hours = 8
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", timedelta(hours=_session_hours))
    # Slide the expiry forward on every authenticated request so active users
    # are not logged out mid-session.
    app.config["SESSION_REFRESH_EACH_REQUEST"] = True

    # ── Helper: is path public? ───────────────────────────────────────────────
    def _is_public_path(path: str) -> bool:
        for prefix in bypass_prefixes:
            if (
                path == prefix
                or path.startswith(prefix + "/")
                or path.startswith(prefix + "?")
            ):
                return True
        return False

    # ── Helper: build identity dict from M365 claims ─────────────────────────
    def _m365_identity(claims: Dict) -> Dict:
        email = claims.get(
            "preferred_username", claims.get("email", claims.get("upn", ""))
        )
        roles = sorted(
            set(
                _grant_superadmin_roles(email, list(claims.get("roles", [])), m365=True)
            )
            | set(_M365_USER_ROLES)
        )
        return {
            "sub": claims.get("oid", claims.get("sub", "")),
            "name": claims.get("name", claims.get("preferred_username", "")),
            "email": email,
            "auth_method": "m365",
            "roles": roles,
            "tenant": claims.get("tid", tenant_id),
        }

    # ── Helper: build identity dict from JWT claims ───────────────────────────
    def _jwt_identity(claims: Dict, method: str) -> Dict:
        email = claims.get(
            "email", claims.get("preferred_username", claims.get("upn", ""))
        )
        roles = list(claims.get("roles", []))
        if method == "aad_jwt":
            roles = sorted(
                set(_grant_superadmin_roles(email, roles, m365=True))
                | set(_M365_USER_ROLES)
            )
        return {
            "sub": claims.get("sub", claims.get("oid", "")),
            "name": claims.get("name", claims.get("sub", "")),
            "email": email,
            "auth_method": method,
            "roles": roles,
        }

    # ── Auth blueprint ────────────────────────────────────────────────────────
    auth_bp = Blueprint("korenet_auth", __name__, url_prefix="/auth")

    @auth_bp.route("/login")
    def login_page():
        error = request.args.get("error", "")
        return render_template_string(
            _LOGIN_HTML,
            service_name=service_name,
            error=error,
            next_url=_safe_ui_next_url(request.args.get("next")),
            year=datetime.now(timezone.utc).year,
        )

    @auth_bp.route("/login/m365")
    def login_m365():
        if not (tenant_id and client_id and client_secret):
            return redirect(
                url_for("korenet_auth.login_page", error="M365 not configured")
            )

        try:
            msal_app = _build_msal_app(tenant_id, client_id, client_secret)
            session["auth_next"] = _safe_ui_next_url(request.args.get("next", "/"))

            callback_url = _get_callback_url(request)
            flow = msal_app.initiate_auth_code_flow(
                scopes=_get_m365_scopes(),
                redirect_uri=callback_url,
                prompt="select_account" if request.args.get("switch") == "1" else None,
            )
            # Bind the local target to this OAuth state, including in the
            # existing server-side fallback if the browser drops its cookie.
            # The metadata is removed before passing the flow back to MSAL.
            flow["_korenet_ui_next"] = session["auth_next"]
            # Persist the OAuth state cookie through the round-trip to
            # login.microsoftonline.com; a non-permanent cookie here is the
            # classic cause of "State mismatch"/"OAuth session expired".
            session.permanent = True
            session["auth_code_flow"] = flow
            # Also persist server-side keyed by `state`, so the callback still
            # works if the browser drops the cross-site cookie (third-party
            # cookie blocking). See _store_oauth_flow.
            _store_oauth_flow(flow.get("state", ""), flow)
            return redirect(flow["auth_uri"])
        except Exception as exc:
            log.exception("M365 login initialization failed: %s", exc)
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="Microsoft sign-in is temporarily unavailable",
                )
            )

    @auth_bp.route("/callback")
    def oauth_callback():
        error = request.args.get("error")
        if error:
            desc = request.args.get("error_description", error)
            log.warning("OAuth callback error: %s", desc)
            return redirect(url_for("korenet_auth.login_page", error=desc[:120]))

        flow = session.pop("auth_code_flow", None)
        cookie_flow = bool(flow)
        if not flow:
            # Cookie was dropped on the cross-site return (third-party cookie
            # blocking). Recover the flow from the server-side store using the
            # `state` that Microsoft echoes back in the query string.
            flow = _load_oauth_flow(request.args.get("state", ""))
        if not flow:
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="OAuth session expired — please sign in again",
                )
            )

        # Preserve the reviewed local route across the cookie-less recovery
        # path. Old flows may fall back to the session target only if this
        # callback actually recovered their flow from the same session.
        flow = dict(flow)
        saved_next = flow.pop("_korenet_ui_next", None)
        session_next = session.pop("auth_next", "/")
        next_url = _safe_ui_next_url(
            saved_next if saved_next is not None else session_next if cookie_flow else "/"
        )

        msal_app = _build_msal_app(tenant_id, client_id, client_secret)
        try:
            result = None
            _last_exc = None
            # The token endpoint occasionally returns an empty/non-JSON body
            # (json.JSONDecodeError "Expecting value" surfaces from inside
            # acquire_token_by_auth_code_flow). That is transient transport
            # noise, not a CSRF failure — retry once before reporting it.
            # Genuine state/nonce validation failures are ValueError raised
            # by MSAL and are never retried.
            for _attempt in range(2):
                try:
                    result = msal_app.acquire_token_by_auth_code_flow(flow, request.args)
                    break
                except json.JSONDecodeError as exc:
                    _last_exc = exc
                    log.warning(
                        "OAuth token endpoint returned non-JSON response (attempt %d): %s",
                        _attempt + 1, exc,
                    )
                    if _attempt == 0:
                        time.sleep(1.5)
            if result is None:
                raise _last_exc
        except json.JSONDecodeError as exc:
            log.warning("OAuth token endpoint returned non-JSON response after retry: %s", exc)
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="Sign-in provider returned an invalid response — please try again",
                )
            )
        except ValueError as exc:
            _msg = str(exc).lower()
            if "state" in _msg or "nonce" in _msg:
                log.warning("OAuth callback validation failed: %s", exc)
                return redirect(
                    url_for(
                        "korenet_auth.login_page",
                        error="State mismatch — possible CSRF",
                    )
                )
            log.warning("OAuth callback validation failed (non-state): %s", exc)
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="Sign-in failed validation — please try again",
                )
            )
        except Exception as exc:
            log.exception("OAuth callback token exchange failed: %s", exc)
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="Microsoft token exchange failed",
                )
            )

        if "error" in result:
            desc = result.get("error_description", result["error"])
            log.warning("Token exchange failed: %s", desc)
            return redirect(url_for("korenet_auth.login_page", error=desc[:120]))

        id_token_claims = result.get("id_token_claims", {})
        upn = id_token_claims.get("preferred_username", "")

        # Domain restriction check
        if required_domain and not upn.lower().endswith(f"@{required_domain.lower()}"):
            log.warning("Login rejected: domain restriction — %s", upn)
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error=f"Access restricted to @{required_domain} accounts",
                )
            )

        identity = _m365_identity(id_token_claims)
        session.permanent = True
        session["user"] = identity
        session.pop("auth_state", None)

        log.info(
            "M365 login OK — %s [%s]",
            identity["email"],
            identity["sub"],
        )
        return redirect(next_url)

    @auth_bp.route("/jwt", methods=["POST"])
    def auth_via_jwt():
        body = request.get_json(silent=True)
        value = body.get("token") if isinstance(body, dict) else None
        token = value.strip() if isinstance(value, str) else ""
        if not token:
            return jsonify({"ok": False, "error": "No token provided"}), 400

        identity = None

        # Try AAD RS256
        if tenant_id and client_id:
            claims = _validate_aad_jwt(token, tenant_id, client_id)
            if claims:
                upn = claims.get("preferred_username", "")
                if required_domain and not upn.lower().endswith(
                    f"@{required_domain.lower()}"
                ):
                    return (
                        jsonify(
                            {
                                "ok": False,
                                "error": f"Access restricted to @{required_domain}",
                            }
                        ),
                        403,
                    )
                identity = _jwt_identity(claims, "aad_jwt")

        # Try KoreNet HS256
        if identity is None and jwt_secret:
            claims = _validate_korenet_jwt(token, jwt_secret)
            if claims:
                identity = _jwt_identity(claims, "korenet_jwt")

        if identity is None:
            return jsonify({"ok": False, "error": "Invalid or expired token"}), 401

        session.permanent = True
        session["user"] = identity
        next_url = _safe_ui_next_url(body.get("next"))
        log.info("JWT login OK — %s [%s]", identity["email"], identity["auth_method"])
        return jsonify({"ok": True, "redirect": next_url, "user": identity["name"]})

    @auth_bp.route("/portal-handoff")
    def portal_handoff():
        """Accept admin-portal JWT via query string and establish a dashboard session."""
        token = (request.args.get("token") or "").strip()
        next_url = _safe_ui_next_url(request.args.get("next"))
        if not token:
            return redirect(url_for("korenet_auth.login_page", next=next_url))

        identity = None
        if tenant_id and client_id:
            claims = _validate_aad_jwt(token, tenant_id, client_id)
            if claims:
                upn = claims.get("preferred_username", "")
                if required_domain and not upn.lower().endswith(
                    f"@{required_domain.lower()}"
                ):
                    return redirect(
                        url_for(
                            "korenet_auth.login_page",
                            next=next_url,
                            error="Domain restricted",
                        )
                    )
                identity = _jwt_identity(claims, "aad_jwt")

        if identity is None and jwt_secret:
            claims = _validate_korenet_jwt(token, jwt_secret)
            if claims:
                identity = _jwt_identity(claims, "korenet_jwt")

        if identity is None:
            return redirect(
                url_for("korenet_auth.login_page", next=next_url, error="Invalid token")
            )

        session.permanent = True
        session["user"] = identity
        log.info(
            "Portal handoff OK — %s [%s]",
            identity["email"],
            identity["auth_method"],
        )
        return redirect(next_url)

    @auth_bp.route("/logout")
    def logout():
        user = session.pop("user", {})
        session.clear()
        email = user.get("email", "")
        log.info("Logout: %s", email)

        # M365 logout
        if tenant_id and user.get("auth_method") == "m365":
            logout_url = (
                f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/logout"
                f"?post_logout_redirect_uri={_base_url(request)}/auth/login"
            )
            return redirect(logout_url)
        return redirect("/auth/login")

    @auth_bp.route("/me")
    def auth_me():
        user = session.get("user") or getattr(g, "_auth_user", None)
        if not user:
            return jsonify({"authenticated": False}), 401
        return jsonify(
            {
                "authenticated": True,
                "sub": user.get("sub"),
                "name": user.get("name"),
                "email": user.get("email"),
                "auth_method": user.get("auth_method"),
                "roles": user.get("roles", []),
            }
        )

    @auth_bp.route("/status")
    def auth_status():
        return jsonify(
            {
                "service": service_name,
                "m365_configured": bool(tenant_id and client_id and client_secret),
                "jwt_configured": bool(jwt_secret),
                "service_key_configured": bool(service_key),
                "allow_all_m365_users": allow_all_m365_users,
                "required_domain": required_domain or None,
                "tenant_id": tenant_id or None,
            }
        )

    app.register_blueprint(auth_bp)

    # ── Sovereign Observability: wire korenet_observability if available ───────
    try:
        import os as _os
        import sys as _sys

        _shared_dir = _os.path.dirname(__file__)
        if _shared_dir not in _sys.path:
            _sys.path.insert(0, _shared_dir)
        from korenet_observability import CorrelationContext as _CorCtx
        from korenet_observability import KoreObservability

        _obs_service = (
            service_name.lower()
            .replace(" ", "-")
            .replace("·", "")
            .replace(".", "-")
            .strip("-")
        )
        _obs = KoreObservability(service_name=_obs_service, service_version="77.7.38")
        _obs.init_app(app)
    except Exception:
        pass  # Observability is enhancement-only — never break auth

    # ── Before-request enforcement ────────────────────────────────────────────
    @app.before_request
    def enforce_auth():
        # Always allow preflight
        if request.method in _PUBLIC_METHODS:
            return None

        path = request.path

        # Always allow bypass paths
        if _is_public_path(path):
            return None

        identity: Optional[Dict] = None

        # 1. mTLS client certificate (nginx forwarded headers)
        cert_verify = request.headers.get("X-SSL-Client-Verify")
        cert_dn = request.headers.get("X-SSL-Client-DN")
        if not cert_dn:
            cert_dn = request.headers.get("X-SSL-Client-S-DN")
        identity = _parse_mtls_identity(cert_dn, cert_verify)
        if identity:
            g._auth_user = identity
            g._auth_method = "mtls"
            return None

        # 2. KoreNet service-to-service key (header: X-KoreNet-Service-Key or X-API-Key)
        provided_key = (
            request.headers.get("X-KoreNet-Service-Key", "")
            or request.headers.get("X-API-Key", "")
            or ""
        ).strip()
        if _validate_service_key(provided_key, service_key):
            identity = {
                "sub": "service",
                "name": "KoreNet Service",
                "email": "service@korenet.internal",
                "auth_method": "service_key",
                "roles": ["service"],
            }
            g._auth_user = identity
            g._auth_method = "service_key"
            return None

        # 3. JWT Bearer token in Authorization header
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()

            # Try AAD RS256 first
            if tenant_id and client_id:
                claims = _validate_aad_jwt(token, tenant_id, client_id)
                if claims:
                    upn = claims.get("preferred_username", "")
                    if required_domain and not upn.lower().endswith(
                        f"@{required_domain.lower()}"
                    ):
                        return (
                            jsonify(
                                {"error": "forbidden", "detail": "Domain restriction"}
                            ),
                            403,
                        )
                    identity = _jwt_identity(claims, "aad_jwt")

            # Try KoreNet HS256
            if identity is None and jwt_secret:
                claims = _validate_korenet_jwt(token, jwt_secret)
                if claims:
                    identity = _jwt_identity(claims, "korenet_jwt")

            if identity:
                g._auth_user = identity
                g._auth_method = identity["auth_method"]
                return None
            # Token was present but invalid/expired: DO NOT reject here. A still
            # valid M365 session cookie (step 4 below) must be allowed to
            # authenticate the request. Previously this returned 401/redirect
            # immediately, so an expired Bearer token (e.g. a 1-hour M365 access
            # token attached by the front-end) shadowed a still-valid 31-day
            # session cookie and forced a re-login every hour ("auth expiry").
            # Fall through to the session-cookie check instead.

        # 4. M365 session cookie
        user = session.get("user")
        if user:
            g._auth_user = user
            g._auth_method = user.get("auth_method", "session")
            return None

        # ── Unauthenticated ───────────────────────────────────────────────────
        _want_json = path.startswith(
            "/api/"
        ) or "application/json" in request.headers.get("Accept", "")
        if _want_json:
            return (
                jsonify({"error": "unauthorized", "detail": "Authentication required"}),
                401,
            )

        # Browser navigation reuses the existing Entra session when permitted.
        if (
            request.method == "GET"
            and tenant_id
            and client_id
            and client_secret
            and request.headers.get("Sec-Fetch-Dest", "document") == "document"
            and "text/html" in request.headers.get("Accept", "")
        ):
            return redirect(
                url_for(
                    "korenet_auth.login_m365",
                    next=_safe_ui_next_url(
                        request.full_path if request.query_string else path
                    ),
                )
            )

        return redirect(
            url_for(
                "korenet_auth.login_page",
                next=request.full_path if request.query_string else path,
            )
        )


# ──────────────────────────── URL Helpers ────────────────────────────────────


def _base_url(req) -> str:
    """Return scheme://host without trailing slash."""
    scheme = req.headers.get("X-Forwarded-Proto", req.scheme)
    host = req.headers.get("X-Forwarded-Host", req.host)
    return f"{scheme}://{host}"


def _get_callback_url(req) -> str:
    """Build the absolute OAuth2 callback URL for this request."""
    base = _base_url(req)
    return f"{base}/auth/callback"


def _safe_ui_next_url(raw_next: Optional[str]) -> str:
    """Return a safe local redirect target; never allow external redirects."""
    if not isinstance(raw_next, str):
        return "/"

    candidate = raw_next.strip()
    if (
        not candidate.startswith("/")
        or candidate.startswith("//")
        or "\\" in candidate
        or any(ord(character) < 32 or ord(character) == 127 for character in candidate)
    ):
        return "/"

    return candidate


# ──────────────────────────── Decorator Helper ───────────────────────────────


def require_role(*roles: str):
    """Decorator: require the authenticated user to have one of the given roles.

    Must be used after ``register_auth`` has been called on the app.

    Usage::

        @app.route("/admin")
        @require_role("admin", "superadmin")
        def admin_view():
            ...
    """

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            user = getattr(g, "_auth_user", None) or session.get("user")
            if not user:
                return jsonify({"error": "unauthorized"}), 401
            user_roles = set(user.get("roles", []))
            if not user_roles.intersection(set(roles)):
                return (
                    jsonify({"error": "forbidden", "required_roles": list(roles)}),
                    403,
                )
            return f(*args, **kwargs)

        return wrapper

    return decorator
