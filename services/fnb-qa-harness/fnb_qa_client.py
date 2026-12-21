"""Egress client for the FNB QA API gateway.

Endpoints and payload shapes follow the OpenAPI contract FNB issued
(KORE_COLLECTIVE.yaml, server https://api.p.fnb.co.za/apigateway):

    POST /oauth2/token/v2                         form-urlencoded, client credentials
    POST /statements/retrieveStatement/v1/        {accountId, fromDate, toDate}
    POST /paymentExecution/initiate/v1            pain.001-shaped credit transfer
    GET  /paymentExecution/retrieveReport/v1/{id}
    POST /paymentExecution/retrieveFilteredUnpaids/v1

DOCTRINE -- this is a conduit, not a simulator. It never invents an instruction
id, a status, or a balance. Every failure raises; a refusal is always
distinguishable from a bank response.
"""

from __future__ import annotations

import time
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, Optional

import httpx

from config import FnbQaConfig


class FnbQaError(RuntimeError):
    def __init__(self, message: str, *, status: Optional[int] = None, body: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.body = body


class FnbQaClient:
    def __init__(self, config: FnbQaConfig, client: Optional[httpx.Client] = None) -> None:
        self._config = config
        self._client = client or httpx.Client(timeout=config.timeout_s)
        self._token: Optional[str] = None
        self._token_expiry: float = 0.0

    # -- auth ---------------------------------------------------------------
    def fetch_token(self) -> Dict[str, Any]:
        gaps = self._config.unmet_requirements()
        if not self._config.credentials_present:
            raise FnbQaError(f"FNB QA credentials not provisioned: {'; '.join(gaps)}")

        form = {
            "grant_type": "client_credentials",
            "client_id": self._config.client_id,
            "client_secret": self._config.client_secret,
        }
        if self._config.scope:
            form["scope"] = self._config.scope

        resp = self._client.post(
            self._config.token_url,
            data=form,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if resp.status_code != 200:
            raise FnbQaError(
                f"FNB QA token request failed: HTTP {resp.status_code}",
                status=resp.status_code,
                body=resp.text[:2000],
            )
        body = resp.json()
        token = body.get("access_token")
        if not token:
            raise FnbQaError("FNB QA token response contained no access_token", body=resp.text[:2000])
        self._token = token
        self._token_expiry = time.monotonic() + float(body.get("expires_in", 1800)) - 60
        return {k: v for k, v in body.items() if k not in ("access_token", "refresh_token")}

    def _bearer(self) -> str:
        if self._token and time.monotonic() < self._token_expiry:
            return self._token
        self.fetch_token()
        assert self._token is not None
        return self._token

    def _headers(
        self, extra: Optional[Dict[str, str]] = None, *, correlation_id: str = ""
    ) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self._bearer()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Correlation-Id": correlation_id or str(uuid.uuid4()),
        }
        if self._config.auth_code:
            headers["Auth_Code"] = self._config.auth_code
        headers.update(extra or {})
        return headers

    def _call(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self._config.base_url}/{path.lstrip('/')}"
        try:
            resp = self._client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise FnbQaError(f"FNB QA transport failure calling {path}: {exc}") from exc
        if resp.status_code >= 400:
            raise FnbQaError(
                f"FNB QA {method} {path} failed: HTTP {resp.status_code}",
                status=resp.status_code,
                body=resp.text[:2000],
            )
        if not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text

    # -- statements ---------------------------------------------------------
    def retrieve_statement(
        self, from_date: str, to_date: str, *, account_id: str = "", correlation_id: str = ""
    ) -> Any:
        account = account_id or self._config.account_id
        if not account:
            raise FnbQaError("no account id supplied (set FNB_QA_ACCOUNT_ID)")
        return self._call(
            "POST",
            "/statements/retrieveStatement/v1/",
            headers=self._headers(
                {"X-Request-ID": str(uuid.uuid4())}, correlation_id=correlation_id
            ),
            json={"accountId": account, "fromDate": from_date, "toDate": to_date},
        )

    # -- payments -----------------------------------------------------------
    def initiate_payment(
        self, payload: Dict[str, Any], *, idempotency_id: str = "", correlation_id: str = ""
    ) -> Any:
        return self._call(
            "POST",
            "/paymentExecution/initiate/v1",
            headers=self._headers(
                {"X-Idempotency-ID": idempotency_id or str(uuid.uuid4())},
                correlation_id=correlation_id,
            ),
            json=payload,
        )

    def retrieve_report(self, instruction_id: str, *, correlation_id: str = "") -> Any:
        return self._call(
            "GET",
            f"/paymentExecution/retrieveReport/v1/{instruction_id}",
            headers=self._headers(correlation_id=correlation_id),
        )

    def retrieve_filtered_unpaids(
        self, filters: Dict[str, Any], *, correlation_id: str = ""
    ) -> Any:
        return self._call(
            "POST",
            "/paymentExecution/retrieveFilteredUnpaids/v1",
            headers=self._headers(correlation_id=correlation_id),
            json=filters,
        )


def build_credit_transfer(
    *,
    requested_execution_date: str,
    debtor_name: str,
    debtor_account: str,
    creditor_name: str,
    creditor_account: str,
    creditor_branch_id: str,
    amount: float,
    currency: str = "ZAR",
    remittance: str = "",
    initiating_party_name: str = "",
    initiating_party_bic: str = "",
    service_level_code: str = "SDVA",
    account_type: str = "CACC",
) -> Dict[str, Any]:
    """Build one single-transaction credit transfer in FNB's initiate shape.

    ``requested_execution_date`` must be a QA calendar date -- resolve it with
    qa_calendar.qa_date_for(), never from the system clock.
    """
    stamp = datetime.now(timezone.utc)
    message_id = f"API.PAY.{stamp.strftime('%y%m%d.%H%M%S')}.{stamp.microsecond // 1000:03d}"
    try:
        date.fromisoformat(requested_execution_date)
    except ValueError as exc:
        raise FnbQaError(f"requestedExecutionDate must be ISO yyyy-mm-dd: {exc}") from exc

    return {
        "groupHeader": {
            "messageId": message_id,
            "creationDateTime": stamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "initiatingPartyName": initiating_party_name or debtor_name,
            "initiatingPartyBIC": initiating_party_bic,
            "totalNumberOfTransactions": 1,
            "totalControlSum": amount,
        },
        "paymentInformation": [
            {
                "paymentInformationId": message_id,
                "paymentInformationMethod": "TRF",
                "batchBooking": True,
                "numberOfTransactions": 1,
                "controlSum": amount,
                "paymentTypeInformationServiceLevelCode": service_level_code,
                "requestedExecutionDate": requested_execution_date,
                "debtor": {"name": debtor_name},
                "debtorAccount": {"accountNumber": debtor_account, "accountType": account_type},
                "creditTransferTransactionInformation": [
                    {
                        "endToEndId": f"E2E-{uuid.uuid4().hex[:12].upper()}",
                        "amount": {"currency": currency, "value": amount},
                        "creditor": {"name": creditor_name},
                        "creditorAccount": {
                            "accountNumber": creditor_account,
                            "accountType": account_type,
                        },
                        "creditorAgent": {"branchId": creditor_branch_id},
                        "remittanceInformationUnstructured": remittance,
                    }
                ],
            }
        ],
    }
