"""Read-only Investec Open API client for the collector.

Mirrors the auth flow proven in services/investec-pb: OAuth2 client-credentials
(Basic clientId:secret + x-api-key), token cached until shortly before expiry,
then Bearer on resource calls.

READ-ONLY by construction. Only accounts/balance/transactions are implemented;
no money-movement endpoint exists here. Fails CLOSED - missing credentials or a
non-2xx response raises rather than returning an empty or invented result.
"""

from __future__ import annotations

import base64
import time
from typing import Any, Dict, List, Optional

import httpx

from .config import Settings


class CollectorSourceError(RuntimeError):
    """Raised when the upstream bank cannot be read. Never swallowed."""

    def __init__(self, message: str, *, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class InvestecSource:
    def __init__(
        self, settings: Settings, client: Optional[httpx.Client] = None
    ) -> None:
        self._s = settings
        self._client = client or httpx.Client(timeout=settings.investec_timeout_s)
        self._token: Optional[str] = None
        self._expiry: float = 0.0

    def _fetch_token(self) -> str:
        if not self._s.investec_configured:
            raise CollectorSourceError(
                "Investec credentials not configured (fail-closed)"
            )
        basic = base64.b64encode(
            f"{self._s.investec_client_id}:{self._s.investec_client_secret}".encode()
        ).decode()
        resp = self._client.post(
            f"{self._s.investec_api_base}/identity/v2/oauth2/token",
            headers={
                "Authorization": f"Basic {basic}",
                "x-api-key": self._s.investec_api_key or "",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "client_credentials"},
        )
        if resp.status_code != 200:
            raise CollectorSourceError(
                f"Investec token request failed: HTTP {resp.status_code}",
                status=resp.status_code,
            )
        body = resp.json()
        token = body.get("access_token")
        if not token:
            raise CollectorSourceError("Investec token response missing access_token")
        self._token = token
        self._expiry = time.monotonic() + float(body.get("expires_in", 1800)) - 60
        return token

    def _bearer(self) -> str:
        if self._token and time.monotonic() < self._expiry:
            return self._token
        return self._fetch_token()

    def _get(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        resp = self._client.get(
            f"{self._s.investec_api_base}{path}",
            headers={
                "Authorization": f"Bearer {self._bearer()}",
                "Accept": "application/json",
            },
            params=params or {},
        )
        if resp.status_code != 200:
            raise CollectorSourceError(
                f"Investec GET {path} failed: HTTP {resp.status_code}",
                status=resp.status_code,
            )
        return resp.json()

    def list_accounts(self) -> List[Dict[str, Any]]:
        body = self._get("/za/pb/v1/accounts")
        accounts = (body.get("data") or {}).get("accounts")
        if accounts is None:
            raise CollectorSourceError(
                "Investec accounts response has no data.accounts"
            )
        return list(accounts)

    def get_transactions(
        self, account_id: str, from_date: str, to_date: str
    ) -> List[Dict[str, Any]]:
        body = self._get(
            f"/za/pb/v1/accounts/{account_id}/transactions",
            params={"fromDate": from_date, "toDate": to_date},
        )
        txns = (body.get("data") or {}).get("transactions")
        if txns is None:
            raise CollectorSourceError(
                "Investec transactions response has no data.transactions"
            )
        return list(txns)

    def close(self) -> None:
        self._client.close()
