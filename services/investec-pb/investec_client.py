"""Read-only client for the Investec Programmable Banking Open API.

Implements OAuth2 client-credentials auth (Basic clientId:secret + x-api-key)
with token caching, and the READ-ONLY resource calls:

    GET /za/pb/v1/accounts
    GET /za/pb/v1/accounts/{accountId}/balance
    GET /za/pb/v1/accounts/{accountId}/transactions
    GET /za/pb/v1/profiles/{profileId}/accounts/{accountId}/beneficiaries

DOCTRINE — observability is the default posture. Money-movement endpoints
(paymultiple, transfermultiple) are implemented but are WRITE operations:
they must only be invoked through the gated runbook executor / treasury rail
path behind approval + release gates, never from an observability surface.
Every call fails CLOSED: missing credentials
or a non-2xx upstream response raises InvestecError rather than returning a
fabricated result. The card/account funding shown is whatever Investec (the
licensed issuer) actually reports — this client never invents balances.
"""

from __future__ import annotations

import base64
import re
import time
from decimal import Decimal
from typing import Any, Dict, Optional

import httpx

from config import InvestecConfig


class InvestecError(RuntimeError):
    """Raised on missing credentials or a failed/again upstream response."""

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        diagnostics: Optional[Dict[str, Optional[str]]] = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.diagnostics = diagnostics if diagnostics is not None else {}


def _rejection_diagnostics(
    response: httpx.Response, stage: str
) -> Dict[str, Optional[str]]:
    allowed_codes = {
        "invalid_client",
        "unauthorized_client",
        "access_denied",
        "invalid_request",
        "invalid_scope",
        "unsupported_grant_type",
        "invalid_grant",
        "invalid_api_key",
        "temporarily_unavailable",
        "server_error",
    }
    code = None
    response_format = "non-json"
    if "application/json" in response.headers.get("content-type", "").lower():
        try:
            body = response.json()
        except ValueError:
            response_format = "invalid-json"
        else:
            response_format = "json"
            if isinstance(body, dict):
                for key in ("error", "code", "errorCode"):
                    value = body.get(key)
                    if isinstance(value, str) and value in allowed_codes:
                        code = value
                        break
    request_id = response.headers.get("x-amzn-requestid") or response.headers.get(
        "x-request-id"
    )
    if request_id is not None and not re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
        request_id,
    ):
        request_id = None
    return {
        "stage": stage,
        "providerCode": code,
        "providerRequestId": request_id,
        "providerResponseFormat": response_format,
    }


def _exact_transaction_json(value: Any) -> Any:
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise InvestecError(
                "transaction response contains a non-finite value", status=502
            )
        return str(value)
    if isinstance(value, float):
        raise InvestecError(
            "transaction response contains an inexact value", status=502
        )
    if isinstance(value, dict):
        return {key: _exact_transaction_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_exact_transaction_json(item) for item in value]
    return value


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
                diagnostics=_rejection_diagnostics(resp, "oauth-token"),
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
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        exact_decimals: bool = False,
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
                f"GET {path} failed: HTTP {resp.status_code}",
                status=resp.status_code,
                diagnostics=_rejection_diagnostics(resp, "read-resource"),
            )
        return resp.json(parse_float=Decimal) if exact_decimals else resp.json()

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
        body = self._get(
            f"/za/pb/v1/accounts/{account_id}/transactions",
            params=params,
            exact_decimals=True,
        )
        return _exact_transaction_json(body)

    def get_beneficiaries(self, profile_id: str, account_id: str) -> Dict[str, Any]:
        return self._get(
            f"/za/pb/v1/profiles/{profile_id}/accounts/{account_id}/beneficiaries"
        )

    # -- money-movement (write) ----------------------------------------------
    # These endpoints MOVE VALUE. They exist for the gated runbook executor /
    # treasury rail path only — call them from behind the approval + release
    # gates, never from an observability surface. Every call is fail-closed: a
    # non-2xx raises InvestecError and the outcome must be treated as UNKNOWN
    # (do not retry blindly — query transactions first to detect a posted debit).

    def _post(self, path: str, body: Dict[str, Any]) -> Dict[str, Any]:
        resp = self._client.post(
            f"{self._config.api_base}{path}",
            headers={
                "Authorization": f"Bearer {self._token_value()}",
                "x-api-key": self._config.api_key,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            json=body,
        )
        if resp.status_code not in (200, 201, 202):
            raise InvestecError(
                f"POST {path} failed: HTTP {resp.status_code} {resp.text[:300]}",
                status=resp.status_code,
            )
        return resp.json()

    def pay_multiple(
        self,
        account_id: str,
        payments: list,
    ) -> Dict[str, Any]:
        """POST /za/pb/v1/accounts/{accountId}/paymultiple — pay existing
        beneficiaries. Each item: {beneficiaryId, amount, myReference,
        theirReference}. The beneficiary must already exist on the profile —
        Investec does not allow API-created beneficiaries."""
        return self._post(
            f"/za/pb/v1/accounts/{account_id}/paymultiple",
            {"paymentList": payments},
        )

    def transfer_multiple(
        self,
        account_id: str,
        transfers: list,
    ) -> Dict[str, Any]:
        """POST /za/pb/v1/accounts/{accountId}/transfermultiple — own-account
        transfers. Each item: {beneficiaryAccountId, amount, myReference,
        theirReference}. Both accounts must belong to the same profile."""
        return self._post(
            f"/za/pb/v1/accounts/{account_id}/transfermultiple",
            {"transferList": transfers},
        )

    def close(self) -> None:
        self._client.close()
