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
import hashlib
import json
import re
import time
from decimal import Decimal
from typing import Any, Dict, Optional

import httpx

from config import InvestecConfig

# ---------------------------------------------------------------------------
# W16-CLASSA-MIXED — durable payment idempotency on money-movement writes
#
# ``_post`` backs ``pay_multiple`` and ``transfer_multiple`` — the only
# value-moving calls in this client (reads use ``_get``; the OAuth token
# fetch is auth, not a payment leg). Every write now claims a durable
# (payment_id, instruction_hash) record BEFORE transport via the shared
# ``PaymentGuard`` (``korenet_infrastructure.payment.idempotency`` when
# importable, else the ``Scripts/payment_idempotency.py`` shim — same
# dual-resolution as the external-integration providers) and records
# acknowledged|rejected|indeterminate AFTER. payment_id is the stable
# economic leg identity (account + endpoint + beneficiary/amount digest —
# never timestamps or run ids); the full request body is claimed as the
# instruction so any mutation raises PaymentConflict (fail-closed) instead
# of minting a second payment. Guard unavailability, a duplicate, or an
# indeterminate prior claim refuses the dispatch — an unguarded Investec
# transfer is never sent.
# ---------------------------------------------------------------------------
_IDEM_GUARD = None
_IDEM_GUARD_FAILED = False


def _idem_guard():
    """Lazily build the shared PaymentGuard, or None when unavailable."""
    global _IDEM_GUARD, _IDEM_GUARD_FAILED
    if _IDEM_GUARD is not None or _IDEM_GUARD_FAILED:
        return _IDEM_GUARD
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM_GUARD = _idem_mod.new_payment_guard()
    except Exception:  # noqa: BLE001
        try:
            import payment_idempotency as _pi

            _IDEM_GUARD = _pi.PaymentGuard()
        except Exception:  # noqa: BLE001
            _IDEM_GUARD = None
    _IDEM_GUARD_FAILED = _IDEM_GUARD is None
    return _IDEM_GUARD


def _idem_leg_id(path: str, body: Dict[str, Any]) -> str:
    """Stable economic identity for an Investec write leg.

    Derived from account + endpoint + the beneficiary/account and amount
    of every item — deliberately excluding ``myReference``/
    ``theirReference`` so that a retry mutating only the reference still
    collides on payment_id and is refused by PaymentConflict rather than
    double-paying.
    """
    m = re.search(r"/accounts/([^/]+)/", path)
    account = m.group(1) if m else "unknown"
    endpoint = path.rsplit("/", 1)[-1]
    items = body.get("paymentList") or body.get("transferList") or []
    econ = []
    for it in items:
        if isinstance(it, dict):
            econ.append(
                {
                    "beneficiary": it.get("beneficiaryId")
                    or it.get("beneficiaryAccountId"),
                    "amount": it.get("amount"),
                }
            )
    econ.sort(key=lambda d: json.dumps(d, sort_keys=True, default=str))
    digest = hashlib.sha256(
        json.dumps(econ, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:24]
    return f"INVESTEC:{account}:{endpoint}:{digest}"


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
        # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
        guard = _idem_guard()
        if guard is None:
            raise InvestecError(
                "IDEMPOTENCY_GUARD_UNAVAILABLE: durable payment idempotency "
                "guard unavailable; refusing unguarded dispatch",
                status=503,
            )
        leg_id = _idem_leg_id(path, body)
        instruction = {"path": path, "body": body}
        try:
            claim = guard.claim(leg_id, instruction, channel="investec-pb")
        except Exception as exc:  # noqa: BLE001 - PaymentConflict etc.
            raise InvestecError(
                f"IDEMPOTENT_CLAIM_REFUSED: leg {leg_id} not dispatched: "
                f"{type(exc).__name__}: {exc}",
                status=409,
            ) from exc
        cstatus = getattr(claim, "status", None)
        if cstatus != "proceed":
            raise InvestecError(
                f"IDEMPOTENT_{str(cstatus or 'error').upper()}: leg {leg_id} "
                f"not dispatched: {getattr(claim, 'detail', '') or 'claim refused'}",
                status=409,
            )
        try:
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
        except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
            try:
                guard.finish(
                    leg_id, instruction, "indeterminate",
                    detail=f"{type(exc).__name__}: {exc}",
                )
            except Exception:  # noqa: BLE001
                pass
            raise
        code = resp.status_code
        if code in (200, 201, 202):
            outcome = "acknowledged"
        elif 400 <= code < 500:
            outcome = "rejected"
        else:
            outcome = "indeterminate"
        try:
            guard.finish(leg_id, instruction, outcome, detail=f"HTTP {code}")
        except Exception:  # noqa: BLE001 - audit must never break dispatch
            pass
        if code not in (200, 201, 202):
            raise InvestecError(
                f"POST {path} failed: HTTP {code} {resp.text[:300]}",
                status=code,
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
