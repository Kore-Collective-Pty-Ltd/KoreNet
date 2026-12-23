"""Real Revolut Business API client.

Endpoints (per developer.revolut.com/docs/business):
  sandbox:    https://sandbox-b2b.revolut.com/api/1.0
  production: https://b2b.revolut.com/api/1.0

Auth model:
  1. RSA keypair + self-signed X.509 cert -> public cert uploaded in
     Revolut Business web app (APIs -> Business API -> API Certificates).
     Returns a client_id.
  2. client_assertion JWT (RS256, aud=https://revolut.com, iss=redirect
     URI domain, sub=client_id).
  3. Human consent in the Revolut Business app -> authorization code ->
     POST /auth/token (grant_type=authorization_code) -> access_token +
     refresh_token.
  4. Refresh with grant_type=refresh_token when expired.

No simulated responses. Every method returns the verbatim API payload
and raises RevolutAPIError on non-2xx. Credentials resolve env -> Azure
Key Vault (koreconfigsa) -> fail closed. Never hardcoded.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
import requests

SANDBOX_BASE = "https://sandbox-b2b.revolut.com/api/1.0"
PRODUCTION_BASE = "https://b2b.revolut.com/api/1.0"
ASSERTION_AUDIENCE = "https://revolut.com"
ASSERTION_TYPE = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"

_KV_VAULT = os.environ.get("AZURE_VAULT_NAME", "koreconfigsa")


class RevolutAPIError(RuntimeError):
    """Raised on any non-2xx response. Carries real status + body."""

    def __init__(self, status_code: int, body: Any):
        self.status_code = status_code
        self.body = body
        super().__init__(f"Revolut API {status_code}: {json.dumps(body)[:800]}")


def _kv_secret(name: str) -> Optional[str]:
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        client = SecretClient(
            vault_url=f"https://{_KV_VAULT}.vault.azure.net",
            credential=DefaultAzureCredential(),
        )
        return client.get_secret(name).value
    except Exception:
        return None


def resolve_secret(env_names: tuple[str, ...], kv_names: tuple[str, ...]) -> Optional[str]:
    for n in env_names:
        v = os.environ.get(n)
        if v:
            return v
    for n in kv_names:
        v = _kv_secret(n)
        if v:
            return v
    return None


def mask(value: Optional[str], keep: int = 4) -> str:
    if not value:
        return "<unset>"
    value = str(value)
    return f"***{value[-keep:]}" if len(value) > keep else "****"


@dataclass
class RevolutConfig:
    """Runtime config. env=sandbox|production selects the base URL."""

    env: str
    client_id: Optional[str] = None
    private_key_pem: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    redirect_uri: str = "https://localhost"
    timeout_s: int = 30
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def base_url(self) -> str:
        override = self.extra.get("base_url_override")
        if override:
            return override
        if self.env == "production":
            return PRODUCTION_BASE
        if self.env == "sandbox":
            return SANDBOX_BASE
        raise ValueError(f"REVOLUT_ENV must be 'sandbox' or 'production', got {self.env!r}")

    @classmethod
    def from_env(cls) -> "RevolutConfig":
        env = os.environ.get("REVOLUT_ENV", "sandbox").strip().lower()
        cfg = cls(
            env=env,
            client_id=resolve_secret(
                ("REVOLUT_CLIENT_ID",),
                ("revolut-client-id", "REVOLUT-CLIENT-ID", "Revolut-Client-ID"),
            ),
            private_key_pem=resolve_secret(
                ("REVOLUT_PRIVATE_KEY_PEM", "REVOLUT_PRIVATE_KEY_PATH"),
                (
                    "revolut-private-key-pem",
                    "REVOLUT-PRIVATE-KEY-PEM",
                    "Revolut-Private-KeyNew",
                    "Revolut-Private-Key",
                ),
            ),
            access_token=None,
            refresh_token=None,
            redirect_uri=os.environ.get("REVOLUT_REDIRECT_URI", "https://localhost"),
        )
        # tokens: explicit secrets first, then the revolut-tokens JSON bundle
        cfg.access_token = resolve_secret(
            ("REVOLUT_ACCESS_TOKEN",),
            ("revolut-access-token", "REVOLUT-ACCESS-TOKEN", "Revolut-Access-Token"),
        )
        cfg.refresh_token = resolve_secret(
            ("REVOLUT_REFRESH_TOKEN",),
            ("revolut-refresh-token", "REVOLUT-REFRESH-TOKEN", "Revolut-Refresh-Token"),
        )
        bundle = resolve_secret(("REVOLUT_TOKENS",), ("revolut-tokens", "Revolut-Tokens"))
        if bundle:
            try:
                td = json.loads(bundle)
                cfg.access_token = cfg.access_token or td.get("access_token")
                cfg.refresh_token = cfg.refresh_token or td.get("refresh_token")
                cfg.extra["expires_at"] = td.get("expires_at")
            except (ValueError, AttributeError):
                pass
        base_override = resolve_secret(
            ("REVOLUT_BASE_URL",), ("revolut-base-url", "REVOLUT-BASE-URL", "Revolut-Base-URL")
        )
        if base_override:
            cfg.extra["base_url_override"] = base_override.rstrip("/")
        redirect = resolve_secret(
            ("REVOLUT_REDIRECT_URI",), ("revolut-redirect-uri", "REVOLUT-REDIRECT-URI")
        )
        if redirect:
            cfg.redirect_uri = redirect
        iss_domain = resolve_secret(
            ("REVOLUT_ISS_DOMAIN",), ("revolut-iss-domain", "REVOLUT-ISS-DOMAIN")
        )
        if iss_domain:
            cfg.extra["iss_domain"] = iss_domain
        return cfg


def build_client_assertion(client_id: str, iss_domain: str, private_key_pem: str) -> str:
    """RS256 client assertion per Revolut docs: iss must be the domain of
    the registered OAuth redirect URI; aud=https://revolut.com."""
    now = datetime.now(timezone.utc)
    payload = {
        "iss": iss_domain,
        "sub": client_id,
        "aud": ASSERTION_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, private_key_pem, algorithm="RS256")


def build_consent_url(cfg: RevolutConfig) -> str:
    """URL the operator opens to consent to the application in the
    Revolut Business app. Redirect returns ?code=... ."""
    override = cfg.extra.get("base_url_override")
    if override:
        base = override.split("/api")[0]
    else:
        base = "https://sandbox-b2b.revolut.com" if cfg.env == "sandbox" else "https://b2b.revolut.com"
    return (
        f"{base}/app/confirm?client_id={cfg.client_id}"
        f"&redirect_uri={cfg.redirect_uri}&response_type=code"
    )


class RevolutClient:
    """Thin, real HTTP client. Raises on failure; returns real payloads."""

    def __init__(self, cfg: RevolutConfig):
        self.cfg = cfg
        self.session = requests.Session()
        if cfg.access_token:
            self.session.headers["Authorization"] = f"Bearer {cfg.access_token}"
        self.session.headers["Accept"] = "application/json"

    def _url(self, path: str) -> str:
        return f"{self.cfg.base_url}{path}"

    def _iss_domain(self) -> str:
        return self.cfg.extra.get("iss_domain") or _iss_from_redirect(self.cfg.redirect_uri)

    def _request(self, method: str, path: str, **kwargs) -> Any:
        resp = self.session.request(
            method, self._url(path), timeout=self.cfg.timeout_s, **kwargs
        )
        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:2000]}
        if not resp.ok:
            raise RevolutAPIError(resp.status_code, body)
        return body

    # ---- token lifecycle -------------------------------------------------

    def exchange_code(self, code: str) -> dict:
        """authorization_code -> access_token + refresh_token."""
        assertion = build_client_assertion(
            self.cfg.client_id, self._iss_domain(),
            self.cfg.private_key_pem,
        )
        return self._request(
            "POST", "/auth/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": self.cfg.client_id,
                "client_assertion_type": ASSERTION_TYPE,
                "client_assertion": assertion,
            },
        )

    def refresh(self) -> dict:
        """refresh_token -> new access_token (+rotated refresh)."""
        if not self.cfg.refresh_token:
            raise ValueError("no refresh_token configured")
        assertion = build_client_assertion(
            self.cfg.client_id, self._iss_domain(),
            self.cfg.private_key_pem,
        )
        tokens = self._request(
            "POST", "/auth/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": self.cfg.refresh_token,
                "client_id": self.cfg.client_id,
                "client_assertion_type": ASSERTION_TYPE,
                "client_assertion": assertion,
            },
        )
        self.cfg.access_token = tokens.get("access_token")
        self.session.headers["Authorization"] = f"Bearer {self.cfg.access_token}"
        return tokens

    # ---- read endpoints ---------------------------------------------------

    def accounts(self) -> list:
        return self._request("GET", "/accounts")

    def counterparties(self) -> list:
        return self._request("GET", "/counterparties")

    def transaction(self, transaction_id: str) -> dict:
        return self._request("GET", f"/transaction/{transaction_id}")

    # ---- write endpoints --------------------------------------------------

    def create_counterparty(self, cp: dict) -> dict:
        return self._request("POST", "/counterparty", json=cp)

    def pay(
        self,
        account_id: str,
        counterparty_id: str,
        amount: str,
        currency: str,
        reference: str,
        request_id: str,
        receiver_account_id: Optional[str] = None,
    ) -> dict:
        receiver = {"counterparty_id": counterparty_id}
        if receiver_account_id:
            receiver["account_id"] = receiver_account_id
        body = {
            "request_id": request_id,
            "account_id": account_id,
            "receiver": receiver,
            "amount": amount,
            "currency": currency,
            "reference": reference,
        }
        return self._request("POST", "/pay", json=body)


def _iss_from_redirect(redirect_uri: str) -> str:
    from urllib.parse import urlparse

    return urlparse(redirect_uri).netloc or redirect_uri
