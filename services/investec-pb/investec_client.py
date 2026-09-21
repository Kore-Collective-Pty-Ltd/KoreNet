"""Read-only client for the Investec Programmable Banking Open API.

Implements OAuth2 client-credentials auth (Basic clientId:secret + x-api-key)
with token caching, and the READ-ONLY resource calls:

    GET /za/pb/v1/accounts
    GET /za/pb/v1/accounts/{accountId}/balance
    GET /za/pb/v1/accounts/{accountId}/transactions
    GET /za/pb/v1/profiles/{profileId}/accounts/{accountId}/beneficiaries

DOCTRINE — observability only. Money-movement endpoints (e.g. transfermultiple,
pay) are deliberately NOT implemented here; any value-moving action must go
through the gated runbook executor. Every call fails CLOSED: missing credentials
or a non-2xx upstream response raises InvestecError rather than returning a
fabricated result. The card/account funding shown is whatever Investec (the
licensed issuer) actually reports — this client never invents balances.
"""

from __future__ import annotations

import base64
import time
from typing import Any, Dict, Optional

import httpx

from config import InvestecConfig


class InvestecError(RuntimeError):
    """Raised on missing credentials or a failed/again upstream response."""

    def __init__(self, message: str, *, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class InvestecClient:
    """Thin, fail-closed, read-only wrapper over the Investec PB Open API."""

    def __init__(
        self, config: InvestecConfig, client: Optional[httpx.Client] = None
    ) -> None:
        self._config = config
        self._client = client or httpx.Client(timeout=config.timeout_s)
        self._token: Optional[str] = None
        self._token_expiry: float = 0.0

    # -- auth ---------------------------------------------------------------
    def _fetch_token(self) -> str:
        if not self._config.credentials_present:
            raise InvestecError("Investec credentials not configured (fail-closed)")
        basic = base64.b64encode(
            f"{self._config.client_id}:{self._config.client_secret}".encode()
        ).decode()
        resp = self._client.post(
            f"{self._config.api_base}/identity/v2/oauth2/token",
            headers={
                "Authorization": f"Basic {basic}",
                "x-api-key": self._config.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "client_credentials"},
        )
        if resp.status_code != 200:
            raise InvestecError(
                f"token request failed: HTTP {resp.status_code}",
                status=resp.status_code,
            )
        body = resp.json()
        token = body.get("access_token")
        if not token:
            raise InvestecError("token response missing access_token")
        # refresh 60s before expiry; default 1800s if not provided
        self._token = token
        self._token_expiry = time.monotonic() + float(body.get("expires_in", 1800)) - 60
        return token

    def _token_value(self) -> str:
        if self._token and time.monotonic() < self._token_expiry:
            return self._token
        return self._fetch_token()

    def _get(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        resp = self._client.get(
            f"{self._config.api_base}{path}",
            headers={
                "Authorization": f"Bearer {self._token_value()}",
                "x-api-key": self._config.api_key,
                "Accept": "application/json",
            },
            params=params or {},
        )
        if resp.status_code != 200:
            raise InvestecError(
                f"GET {path} failed: HTTP {resp.status_code}", status=resp.status_code
            )
        return resp.json()

    # -- read-only resources ------------------------------------------------
    def get_accounts(self) -> Dict[str, Any]:
        return self._get("/za/pb/v1/accounts")

    def get_balance(self, account_id: str) -> Dict[str, Any]:
        return self._get(f"/za/pb/v1/accounts/{account_id}/balance")

    def get_transactions(
        self,
        account_id: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        if from_date:
            params["fromDate"] = from_date
        if to_date:
            params["toDate"] = to_date
        return self._get(f"/za/pb/v1/accounts/{account_id}/transactions", params=params)

    def get_beneficiaries(self, profile_id: str, account_id: str) -> Dict[str, Any]:
        return self._get(
            f"/za/pb/v1/profiles/{profile_id}/accounts/{account_id}/beneficiaries"
        )

    def close(self) -> None:
        self._client.close()
