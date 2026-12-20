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
  AZURE_CLIENT_ID             App registration client ID. Ignored for sign-in
                              when AZURE_FEDERATED_TOKEN_FILE is also set,
                              because the AKS Workload Identity webhook
                              injects a managed identity into that name.
                              Use M365_CLIENT_ID on Workload Identity pods.
  AZURE_CLIENT_SECRET         App registration client secret
  KORENET_JWT_SECRET          HS256 secret for KoreNet-issued JWTs
  KORENET_JWT_AUDIENCE        Expected `aud` for KoreNet HS256 JWTs (optional;
                              aud-bearing tokens are rejected when unset)
  KORENET_JWT_ISSUER          Expected `iss` for KoreNet HS256 JWTs (optional)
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


# ── Server-side login-ticket store (first-party session finalize) ────────────
# The session cookie set on the /auth/callback response is silently dropped by
# browsers that purge cookies set during a cross-site OAuth redirect ("bounce
# tracking"/third-party-cookie protection) — the callback succeeds server-side
# but the browser never keeps the cookie, so the next request bounces back to
# /auth/login. To make login independent of that, /auth/callback stashes the
# verified identity server-side under a single-use, short-lived ticket and hands
# the browser a FIRST-PARTY interstitial that navigates to /auth/finalize. That
# finalize request is same-site, so the session cookie it sets is kept.
_LOGIN_TICKET_DIR = os.path.join(tempfile.gettempdir(), "korenet_login_tickets")
_LOGIN_TICKET_TTL = 120  # seconds — the handoff is immediate

_FINALIZE_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="same-origin">
<meta http-equiv="refresh" content="0; url={{ finalize_url }}">
<title>Completing sign-in...</title>
<script>window.location.replace({{ finalize_url|tojson }});</script>
<style>body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#0b1020;color:#cbd5e1;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}.c{text-align:center}a{color:#60a5fa;text-decoration:none}</style>
</head><body><div class="c"><p>Completing sign-in...</p>
<p><a href="{{ finalize_url }}">Continue &rarr;</a></p></div></body></html>"""


def _store_login_ticket(ticket: str, identity: Dict[str, Any]) -> None:
    key = _safe_state_key(ticket)
    if not key:
        return
    try:
        os.makedirs(_LOGIN_TICKET_DIR, exist_ok=True)
        cutoff = time.time() - _LOGIN_TICKET_TTL
        for stale in glob.glob(os.path.join(_LOGIN_TICKET_DIR, "*.json")):
            try:
                if os.path.getmtime(stale) < cutoff:
                    os.remove(stale)
            except OSError:
                pass
        path = os.path.join(_LOGIN_TICKET_DIR, key + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(identity, fh)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except Exception:  # noqa: BLE001
        log.warning("could not persist login ticket server-side")


def _load_login_ticket(ticket: str) -> Optional[Dict[str, Any]]:
    key = _safe_state_key(ticket)
    if not key:
        return None
    path = os.path.join(_LOGIN_TICKET_DIR, key + ".json")
    try:
        if not os.path.exists(path):
            return None
        if os.path.getmtime(path) < time.time() - _LOGIN_TICKET_TTL:
            os.remove(path)
            return None
        with open(path, "r", encoding="utf-8") as fh:
            identity = json.load(fh)
        try:
            os.remove(path)  # single use
        except OSError:
            pass
        return identity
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

    AZURE_CLIENT_ID normally wins. Under Workload Identity it is demoted to last
    place because the webhook may have overwritten it with a managed identity;
    an explicitly configured sign-in client is preferred. It is demoted rather
    than discarded so a pod that deliberately sets AZURE_CLIENT_ID to a real app
    registration keeps working.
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
    # Static assets only — /benjii-search/api/query stays authenticated.
    "/benjii-search/widget.css",
    "/benjii-search/widget.js",
}

# ──────────────────────────── Login Page HTML ────────────────────────────────

_LOGIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNation Sovereign CRM — Sign In</title>
<link rel="icon" type="image/png" href="/static/branding/korenation_crest.png">
<style>
*{box-sizing:border-box}
:root{color-scheme:dark}
body{margin:0;background:radial-gradient(ellipse at top,#132139 0%,#080d17 62%);
     color:#eef2fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}
.login-shell{display:grid;place-items:center;min-height:100vh;min-height:100svh;
             padding:clamp(12px,5vw,48px)}
/* Keep legacy widget injection off this standalone sign-in surface. */
#kn-benjii-bar{display:none!important}
.login-card{width:100%;max-width:420px;padding:clamp(18px,6vw,36px);text-align:center;
            background:#101a2a;border:1px solid #33415a;border-radius:16px;
            box-shadow:0 20px 60px rgba(0,0,0,.45)}
.brand-crest{display:block;width:66px;height:72px;object-fit:contain;
             background:#fff;border-radius:6px;margin:0 auto 18px}
h1{font-size:clamp(22px,6.5vw,28px);line-height:1.2;margin:0 0 8px}
.login-copy{font-size:14px;line-height:1.5;color:#c4cede;margin:0 0 26px}
.btn{display:flex;min-height:44px;align-items:center;justify-content:center;gap:10px;
     border-radius:8px;text-align:center;font:inherit;font-size:14px;font-weight:650;text-decoration:none;
     padding:10px 12px;cursor:pointer}
.btn-m365{background:#036dbb;color:#fff;border:1px solid #4ca8e3}
.btn-m365:hover{background:#00588f}
.btn-jwt{border:1px solid #425b80;color:#c5e3ff}
.btn-jwt:hover{background:#1a2b45}
.btn-jwt::-webkit-details-marker{display:none}
.btn-jwt::after{content:'+';font-size:16px}
details[open] .btn-jwt::after{content:'−'}
:focus-visible{outline:2px solid #e9c666;outline-offset:3px}
details{margin-top:12px}
.jwt-form{text-align:left;margin-top:16px}
.jwt-form label{display:block;font-size:14px;margin-bottom:6px}
.jwt-form input{display:block;width:100%;min-height:44px;padding:10px 12px;color:#eef2fb;
                background:#0a1220;border:1px solid #425b80;border-radius:8px;
                font:inherit;font-family:monospace;margin-bottom:12px}
.jwt-form button{width:100%}
.jwt-form button:disabled{cursor:wait;opacity:.65}
.error-msg{background:#321e27;border:1px solid #744254;border-radius:8px;
           padding:10px 12px;margin:0 0 12px;font-size:14px;color:#ffd3dc;overflow-wrap:anywhere}
.footer{margin:24px 0 0;font-size:12px;line-height:1.5;color:#aebbd1}
</style>
</head>
<body>
<main class="login-shell" aria-labelledby="login-title">
  <section class="login-card">
    <div aria-label="KORENATION">
      <img class="brand-crest" src="/static/branding/korenation_crest.png" alt="KoreNation crest" width="66" height="72">
      <img src="/static/branding/korelation_logo.png" alt="KoreNation" width="84" style="height:auto;object-fit:contain">
      <img src="/static/branding/korenation_seal.png" alt="KoreNation seal" width="48" style="height:auto;object-fit:contain">
    </div>
    <h1 id="login-title">KoreNation Sovereign CRM</h1>
    <p class="login-copy">Sign in to access your CRM workspace.</p>
    {% if error %}
    <p class="error-msg" role="alert">{{ error }}</p>
    {% endif %}
    <a href="{{ m365_login_url }}" class="btn btn-m365">
      <svg aria-hidden="true" width="20" height="20" viewBox="0 0 21 21" fill="none">
        <path d="M10 0H0v10h10V0Z" fill="#F25022"/>
        <path d="M21 0H11v10h10V0Z" fill="#7FBA00"/>
        <path d="M10 11H0v10h10V11Z" fill="#00A4EF"/>
        <path d="M21 11H11v10h10V11Z" fill="#FFB900"/>
      </svg>
      Sign in with Microsoft 365
    </a>
    <details>
      <summary class="btn btn-jwt">Sign in with a JWT token</summary>
      <form class="jwt-form" id="jwtForm" data-next="{{ next_url }}" aria-describedby="jwtError">
        <label for="jwtToken">Access token</label>
        <input type="password" id="jwtToken" required autocomplete="off" spellcheck="false" autocapitalize="off">
        <p class="error-msg" id="jwtError" role="alert" hidden></p>
        <button type="submit" class="btn btn-m365">Sign in</button>
      </form>
    </details>
    <p class="footer">mTLS client certificates accepted</p>
  </section>
</main>
<script>
const jwtForm = document.getElementById('jwtForm');
const jwtToken = document.getElementById('jwtToken');
const jwtError = document.getElementById('jwtError');
const jwtButton = jwtForm.querySelector('button');

jwtForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (jwtButton.disabled) return;

  jwtError.hidden = true;
  jwtButton.disabled = true;
  jwtForm.setAttribute('aria-busy', 'true');
  jwtButton.textContent = 'Signing in…';

  const abort = new AbortController();
  const timeout = window.setTimeout(() => abort.abort(), 15000);
  try {
    const response = await fetch('/auth/jwt', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({token: jwtToken.value.trim(), next: jwtForm.dataset.next}),
      signal: abort.signal
    });
    const result = await response.json();
    if (response.ok && result.ok) {
      jwtToken.value = '';
      window.location.assign(result.redirect || '/');
      return;
    }
    jwtError.textContent = result.error || 'Sign-in failed. Check your access token and try again.';
  } catch {
    jwtError.textContent = 'CRM could not complete sign-in. Try again.';
  } finally {
    window.clearTimeout(timeout);
    jwtButton.disabled = false;
    jwtForm.removeAttribute('aria-busy');
    jwtButton.textContent = 'Sign in';
  }

  jwtError.hidden = false;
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


def _validate_aad_jwt(token: str, tenant_id: str, audience) -> Optional[Dict]:
    """Validate an AAD-issued RS256 JWT. Returns claims dict or None.

    ``audience`` may be a single client id or a list — PyJWT accepts either.
    Multiple audiences let delegated connectors (e.g. the payroll MCP's
    device-code token for the KoreNet gateway app) authenticate alongside
    tokens minted for this app's own sign-in client id.
    """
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
            audience=audience,
            options={"verify_exp": True},
        )
        return claims
    except Exception as exc:
        log.debug("AAD JWT validation failed: %s", exc)
        return None


def _validate_korenet_jwt(token: str, secret: str) -> Optional[Dict]:
    """Validate a KoreNet-issued HS256 JWT.

    PyJWT raises InvalidAudienceError whenever a token carries an ``aud``
    claim and no ``audience`` is passed to ``decode`` — so aud-scoped fleet
    tokens previously could never validate here. ``KORENET_JWT_AUDIENCE``
    (and optionally ``KORENET_JWT_ISSUER``) configure the expected claims;
    when unset, aud-bearing tokens are still rejected and aud-less service
    tokens validate as before.
    """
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


def _aad_accepted_audiences(client_id: str) -> list:
    """Audiences accepted for AAD RS256 bearer tokens: this app's sign-in
    client id plus any extra first-party audiences listed in
    KORENET_AAD_EXTRA_AUDIENCES (comma-separated) — e.g. the KoreNet gateway
    app registration used by delegated connectors such as the payroll MCP.
    The signed-in Entra identity (preferred_username/upn) still determines
    the access level; this only widens which apps may vouch for it."""
    auds = [client_id] if client_id else []
    for part in os.environ.get("KORENET_AAD_EXTRA_AUDIENCES", "").split(","):
        part = part.strip()
        if part and part not in auds:
            auds.append(part)
    return auds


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


def register_auth(
    app: Flask,
    service_name: str = "KoreNet Portal",
    observability_service: str | None = None,
) -> None:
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
    client_id = _signin_client_id()
    client_secret = _env_first(
        "AZURE_CLIENT_SECRET",
        "AzureAd__ClientSecret",
        "MicrosoftGraph__ClientSecret",
        "GRAPH_CLIENT_SECRET",
        "M365_CLIENT_SECRET",
    )
    for client_name, secret_name in (
        ("M365_CLIENT_ID", "M365_CLIENT_SECRET"),
        ("MicrosoftGraph__ClientId", "MicrosoftGraph__ClientSecret"),
        ("GRAPH_CLIENT_ID", "GRAPH_CLIENT_SECRET"),
        ("AzureAd__ClientId", "AzureAd__ClientSecret"),
    ):
        if _env_first(client_name) == client_id and _env_first(secret_name):
            client_secret = _env_first(secret_name)
            break
    aad_audiences = _aad_accepted_audiences(client_id)
    store_factory = app.config.get("KORENET_OAUTH_STORE_FACTORY")
    oauth_store = (
        store_factory(tenant_id, client_id)
        if store_factory and tenant_id and client_id
        else None
    )
    auth_observer = None

    def auth_storage_failure(operation):
        correlation_id = request.headers.get("X-Correlation-ID") or secrets.token_hex(
            16
        )
        context = {
            "correlationId": correlation_id,
            "severity": "HIGH",
            "source": "crm-portal",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if auth_observer is not None:
            # severity/message/operation are positional in _entry() and must not
            # travel through **ctx or the call raises TypeError and masks the
            # original storage failure.
            obs_context = {k: v for k, v in context.items() if k != "severity"}
            auth_observer.logger.error(
                "OAuth SQL storage unavailable",
                operation=operation,
                category="infrastructure",
                **obs_context,
            )
        else:
            log.error(
                json.dumps(
                    {
                        "eventType": "crm.oauth.storage.failed",
                        "operation": operation,
                        **context,
                    }
                )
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
    # Session cookie SameSite policy. Default is Lax: Lax cookies are always
    # honoured on first-party navigation and are NOT rejected by browsers that
    # block third-party cookies. SameSite=None was previously required so the
    # OAuth `auth_code_flow` state cookie survived the cross-site callback from
    # login.microsoftonline.com — but that same None setting made the *session*
    # cookie be dropped/blocked as a cross-site cookie on the post-login
    # navigation in strict/third-party-blocking browsers, producing a login
    # loop ("callback succeeds -> back to /auth/login"). The OAuth state is now
    # recovered server-side by `state` (see _store_oauth_flow/_load_oauth_flow),
    # so the callback no longer needs the cookie and Lax is safe. Overridable
    # via AUTH_SESSION_COOKIE_SAMESITE for environments that still need None.
    app.config["SESSION_COOKIE_SAMESITE"] = os.environ.get(
        "AUTH_SESSION_COOKIE_SAMESITE", "Lax"
    )
    app.config["SESSION_COOKIE_SECURE"] = True  # HTTPS; required if SameSite=None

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
        next_url = _safe_ui_next_url(request.args.get("next"))
        return render_template_string(
            _LOGIN_HTML,
            error=request.args.get("error", ""),
            m365_login_url=url_for("korenet_auth.login_m365", next=next_url),
            next_url=next_url,
        )

    @auth_bp.route("/login/m365")
    def login_m365():
        if not (tenant_id and client_id and client_secret):
            return redirect(
                url_for("korenet_auth.login_page", error="M365 not configured")
            )

        try:
            msal_app = _build_msal_app(tenant_id, client_id, client_secret)
            browser_binding = (
                secrets.token_urlsafe(32) if oauth_store is not None else None
            )
            session["auth_next"] = _safe_ui_next_url(request.args.get("next", "/"))

            callback_url = _get_callback_url(request)
            flow = msal_app.initiate_auth_code_flow(
                scopes=_get_m365_scopes(),
                redirect_uri=callback_url,
                prompt="select_account" if request.args.get("switch") == "1" else None,
            )
            # Persist the OAuth state cookie through the round-trip to
            # login.microsoftonline.com; a non-permanent cookie here is the
            # classic cause of "State mismatch"/"OAuth session expired".
            session.permanent = True
            session["auth_code_flow"] = flow
            # Also persist server-side keyed by `state`, so the callback still
            # works if the browser drops the cross-site cookie (third-party
            # cookie blocking). See _store_oauth_flow.
            if oauth_store is not None:
                oauth_store.put(
                    "oauth-flow",
                    flow["state"],
                    {
                        "flow": flow,
                        "next": session["auth_next"],
                        "browser_binding_sha256": hashlib.sha256(
                            browser_binding.encode()
                        ).hexdigest(),
                    },
                    _OAUTH_FLOW_TTL,
                )
                session.pop("auth_code_flow", None)
            else:
                _store_oauth_flow(flow.get("state", ""), flow)
            response = redirect(flow["auth_uri"])
            if browser_binding is not None:
                response.set_cookie(
                    "__Host-crm-oauth",
                    browser_binding,
                    max_age=_OAUTH_FLOW_TTL,
                    secure=True,
                    httponly=True,
                    samesite="Lax",
                    path="/",
                )
            return response
        except Exception as exc:
            auth_storage_failure("m365-login-initialize")
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="Microsoft sign-in is temporarily unavailable",
                )
            )

    @auth_bp.route("/callback", methods=["GET", "POST"])
    def oauth_callback():
        auth_response = request.form if request.method == "POST" else request.args
        error = auth_response.get("error")
        if error:
            desc = auth_response.get("error_description", error)
            log.warning("OAuth callback error: %s", desc)
            return redirect(url_for("korenet_auth.login_page", error=desc[:120]))

        flow = session.pop("auth_code_flow", None)
        next_url = session.pop("auth_next", "/")
        browser_binding_sha256 = None
        if oauth_store is not None:
            try:
                stored = oauth_store.take("oauth-flow", auth_response.get("state", ""))
            except ValueError:
                stored = None
            except Exception:
                auth_storage_failure("m365-flow-recovery")
                return redirect(
                    url_for(
                        "korenet_auth.login_page",
                        error="Sign-in storage temporarily unavailable",
                    )
                )
            flow = stored.get("flow") if stored else None
            next_url = stored.get("next", "/") if stored else "/"
            browser_binding_sha256 = (
                stored.get("browser_binding_sha256") if stored else None
            )
        elif not flow:
            # Cookie was dropped on the cross-site return (third-party cookie
            # blocking). Recover the flow from the server-side store using the
            # `state` that Microsoft echoes back in the query string.
            flow = _load_oauth_flow(auth_response.get("state", ""))
        if not flow:
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="OAuth session expired — please sign in again",
                )
            )

        msal_app = _build_msal_app(tenant_id, client_id, client_secret)
        try:
            result = None
            _last_exc = None
            for _attempt in range(2):
                try:
                    result = msal_app.acquire_token_by_auth_code_flow(
                        flow, auth_response
                    )
                    break
                except json.JSONDecodeError as exc:
                    _last_exc = exc
                    log.warning(
                        "OAuth token endpoint returned non-JSON response (attempt %d): %s",
                        _attempt + 1,
                        exc,
                    )
                    if _attempt == 0:
                        time.sleep(1.5)
            if result is None:
                raise _last_exc
        except json.JSONDecodeError as exc:
            log.warning(
                "OAuth token endpoint returned non-JSON response after retry: %s", exc
            )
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
        if oauth_store is None:
            session["user"] = identity
        session.pop("auth_state", None)

        next_url = _safe_ui_next_url(next_url)
        log.info(
            "M365 login OK — %s [%s]",
            identity["email"],
            identity["sub"],
        )
        # The Set-Cookie on this cross-site OAuth-return response is purged by
        # browsers with bounce-tracking / third-party-cookie protection, which
        # manifests as a login loop (callback OK, then bounced to /auth/login).
        # Hand off to a FIRST-PARTY /auth/finalize navigation (client-initiated,
        # same-site) that re-establishes the session cookie in a context the
        # browser keeps. A single-use, short-lived server-side ticket carries the
        # identity across the hop so it never rides a cross-site cookie.
        ticket = secrets.token_urlsafe(32)
        if oauth_store is not None:
            try:
                oauth_store.put(
                    "login-ticket",
                    ticket,
                    {
                        "identity": identity,
                        "next": next_url,
                        "browser_binding_sha256": browser_binding_sha256,
                    },
                    _LOGIN_TICKET_TTL,
                )
            except Exception:
                session.pop("user", None)
                auth_storage_failure("m365-handoff-persist")
                return redirect(
                    url_for(
                        "korenet_auth.login_page",
                        error="Sign-in storage temporarily unavailable",
                    )
                )
        else:
            _store_login_ticket(ticket, identity)
        finalize_url = "/auth/finalize?" + urlencode({"t": ticket, "next": next_url})
        return render_template_string(_FINALIZE_HTML, finalize_url=finalize_url)

    @auth_bp.route("/finalize")
    def finalize():
        # First-party continuation of the OAuth login. Reached via a client-side
        # navigation from /auth/callback (not a server 3xx in the IdP chain), so
        # the session cookie set here is same-site and survives bounce-tracking.
        if oauth_store is not None:
            try:
                stored = oauth_store.take("login-ticket", request.args.get("t", ""))
            except ValueError:
                stored = None
            except Exception:
                auth_storage_failure("m365-handoff-recovery")
                return redirect(
                    url_for(
                        "korenet_auth.login_page",
                        error="Sign-in storage temporarily unavailable",
                    )
                )
            identity = stored.get("identity") if stored else None
            next_url = stored.get("next", "/") if stored else "/"
            browser_binding = request.cookies.get("__Host-crm-oauth", "")
            expected_binding = stored.get("browser_binding_sha256") if stored else None
            if (
                not browser_binding
                or not isinstance(expected_binding, str)
                or not hmac.compare_digest(
                    hashlib.sha256(browser_binding.encode()).hexdigest(),
                    expected_binding,
                )
            ):
                identity = None
        else:
            identity = _load_login_ticket(request.args.get("t", ""))
            next_url = request.args.get("next", "/")
        if not identity:
            return redirect(
                url_for(
                    "korenet_auth.login_page",
                    error="Sign-in link expired — please sign in again",
                )
            )
        session.permanent = True
        session["user"] = identity
        next_url = _safe_ui_next_url(next_url)
        response = redirect(next_url)
        if oauth_store is not None:
            response.delete_cookie(
                "__Host-crm-oauth", path="/", secure=True, httponly=True, samesite="Lax"
            )
        return response

    @auth_bp.route("/jwt", methods=["POST"])
    def auth_via_jwt():
        body = request.get_json(silent=True) or {}
        token = body.get("token") if isinstance(body, dict) else None
        if isinstance(token, str):
            token = re.sub(r"^Bearer\s+", "", token.strip(), flags=re.IGNORECASE)
        if not token:
            return jsonify({"ok": False, "error": "No token provided"}), 400
        if not isinstance(token, str):
            return jsonify({"ok": False, "error": "Invalid token format"}), 400

        identity = None

        # Try AAD RS256
        if tenant_id and client_id:
            claims = _validate_aad_jwt(token, tenant_id, aad_audiences)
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
        next_url = request.args.get("next", "/")
        if not token:
            return redirect(f"/auth/login?next={next_url}")

        identity = None
        if tenant_id and client_id:
            claims = _validate_aad_jwt(token, tenant_id, aad_audiences)
            if claims:
                upn = claims.get("preferred_username", "")
                if required_domain and not upn.lower().endswith(
                    f"@{required_domain.lower()}"
                ):
                    return redirect(
                        f"/auth/login?next={next_url}&error=Domain+restricted"
                    )
                identity = _jwt_identity(claims, "aad_jwt")

        if identity is None and jwt_secret:
            claims = _validate_korenet_jwt(token, jwt_secret)
            if claims:
                identity = _jwt_identity(claims, "korenet_jwt")

        if identity is None:
            return redirect(f"/auth/login?next={next_url}&error=Invalid+token")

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

    @auth_bp.route("/ingress", methods=["GET"], provide_automatic_options=False)
    def ingress_auth():
        return "", 204, {"Cache-Control": "no-store"}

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

        # /health serviceName is a machine contract other systems match on,
        # so it must not follow display branding. Pin via observability_service.
        _obs_service = observability_service or (
            service_name.lower()
            .replace(" ", "-")
            .replace("·", "")
            .replace(".", "-")
            .strip("-")
        )
        _obs = KoreObservability(service_name=_obs_service, service_version="77.7.38")
        _obs.init_app(app)
        auth_observer = _obs
    except Exception:
        pass  # Observability is enhancement-only — never break auth

    # ── Before-request enforcement ────────────────────────────────────────────
    @app.before_request
    def auth_sql_readiness():
        if oauth_store is not None and request.path in {
            "/health",
            "/health/ready",
            "/ready",
        }:
            try:
                oauth_store.assert_ready()
            except Exception:
                auth_storage_failure("m365-sql-readiness")
                return (
                    jsonify(
                        {
                            "status": "unhealthy",
                            "serviceName": "crm-portal",
                            "dependencies": {"oauth_sql": "unavailable"},
                        }
                    ),
                    503,
                )

    @app.before_request
    def enforce_auth():
        # Always allow preflight
        if request.method in _PUBLIC_METHODS:
            return None

        path = request.path

        # Always allow bypass paths
        if path != "/auth/ingress" and _is_public_path(path):
            return None

        identity: Optional[Dict] = None

        # 1. mTLS client certificate (nginx forwarded headers)
        cert_verify = request.headers.get("X-SSL-Client-Verify")
        cert_dn = request.headers.get("X-SSL-Client-DN")
        if not cert_dn:
            cert_dn = request.headers.get("X-SSL-Client-S-DN")
        identity = (
            None
            if path == "/auth/ingress"
            else _parse_mtls_identity(cert_dn, cert_verify)
        )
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
                claims = _validate_aad_jwt(token, tenant_id, aad_audiences)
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
        _want_json = (
            path == "/auth/ingress"
            or path.startswith("/api/")
            or "application/json" in request.headers.get("Accept", "")
        )
        if _want_json:
            return (
                jsonify({"error": "unauthorized", "detail": "Authentication required"}),
                401,
                {"Cache-Control": "no-store"},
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

        return redirect(f"/auth/login?next={path}")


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
    # Browsers normalize backslashes and strip some control characters.
    if (
        not candidate.startswith("/")
        or candidate.startswith("//")
        or "\\" in candidate
        or any(ord(char) < 32 or ord(char) == 127 for char in candidate)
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
