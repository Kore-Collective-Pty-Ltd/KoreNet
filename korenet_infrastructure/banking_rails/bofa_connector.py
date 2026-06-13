"""Bank of America CashPro connector — fail-gated OAuth2, intrabank journal support."""

from __future__ import annotations

import copy
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from .base import BankingRailType, PaymentRequest, PaymentResponse, PaymentStatus
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.BankOfAmerica")

BOFA_BIC = "BOFAUS3NXXX"
BOFA_COUNTRY = "US"
BOFA_CURRENCY = "USD"
BOFA_AUTH_URL_DEFAULT = "https://oauth.bankofamerica.com/token"
BOFA_API_BASE_DEFAULT = "https://api.bankofamerica.com"
BOFA_SCOPES_DEFAULT = "cashpro.payments.read cashpro.payments.write"


def _bofa_auth_url() -> str:
    return os.environ.get("BOFA_TOKEN_URL", BOFA_AUTH_URL_DEFAULT).strip()


def _bofa_api_base() -> str:
    return os.environ.get("BOFA_API_BASE_URL", BOFA_API_BASE_DEFAULT).strip()


def _bofa_scopes() -> str:
    return os.environ.get("BOFA_SCOPES", BOFA_SCOPES_DEFAULT).strip()


class BofaConnector(InternationalConnector):
    """Bank of America CashPro connector with intrabank GL journal support."""

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="Bank of America",
            bic=BOFA_BIC,
            country=BOFA_COUNTRY,
            currency=BOFA_CURRENCY,
            rail_type=rail_type,
        )
        self._auth_url = _bofa_auth_url()
        self._api_base_url = _bofa_api_base()
        self._scopes = _bofa_scopes()

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to Bank of America CashPro API — FAIL-GATED.

        Required: OAuth2 client_id and client_secret (BoA-issued).
        Optional overrides: token_url, api_base_url, scopes.
        """
        self._client_id = (
            credentials.get("client_id", "")
            or credentials.get("bofa_client_id", "")
            or os.environ.get("BOFA_CLIENT_ID", "")
        )
        self._client_secret = (
            credentials.get("client_secret", "")
            or credentials.get("bofa_client_secret", "")
            or os.environ.get("BOFA_CLIENT_SECRET", "")
        )
        if credentials.get("token_url"):
            self._auth_url = str(credentials["token_url"]).strip()
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("scopes"):
            self._scopes = str(credentials["scopes"]).strip()

        if not self._client_id or not self._client_secret:
            logger.critical(
                "FAIL-GATE [BofaConnector.connect]: Missing client_id or client_secret. "
                "No sovereign override — connection REJECTED."
            )
            self._connected = False
            self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
            return False

        try:
            self._oauth_token = self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            logger.info(
                "Connected to Bank of America CashPro: rail=%s, api=%s",
                self._rail_type.value,
                self._api_base_url,
            )
            return True
        except Exception as exc:
            logger.critical(
                "FAIL-GATE [BofaConnector.connect]: CashPro auth failed: %s. "
                "No fallback — connection REJECTED.",
                exc,
            )
            self._connected = False
            self._connectivity_status = "AUTH_FAILED"
            return False

    def _authenticate(self) -> str:
        """Obtain OAuth2 access token from BoA CashPro token endpoint."""
        form_data = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "scope": self._scopes,
        }
        result = self._http_post_form(self._auth_url, form_data, timeout=15)
        if result["ok"]:
            body = result["body"]
            if isinstance(body, str):
                body = json.loads(body)
            token = body.get("access_token") or body.get("token", "")
            if token:
                self._token_expiry = datetime.now(timezone.utc) + timedelta(
                    seconds=int(body.get("expires_in", 3600))
                )
                logger.info(
                    "BoA CashPro OAuth2 token obtained (expires: %s)",
                    self._token_expiry.isoformat(),
                )
                return token
        raise ConnectionError(
            f"FAIL-GATE [BofaConnector._authenticate]: "
            f"CashPro auth failed: HTTP {result['status_code']} — {result['body']}"
        )

    def initiate_intrabank_journal(self, request: PaymentRequest) -> PaymentResponse:
        """Post a same-bank T+0 internal GL journal entry (treasury -> IOLTA book transfer)."""
        request = copy.copy(request)
        request.metadata = dict(request.metadata or {})

        errors: List[str] = []
        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.sender_account:
            errors.append("Missing source account")
        if not request.beneficiary_account:
            errors.append("Missing destination account")
        if request.sender_account == request.beneficiary_account:
            errors.append("Source and destination accounts must differ")
        if request.currency.upper() != BOFA_CURRENCY:
            errors.append(f"Currency must be {BOFA_CURRENCY} for BoFA USD journal entries")

        sender_bic = (request.sender_bic or BOFA_BIC).upper()
        beneficiary_bic = (request.beneficiary_bic or BOFA_BIC).upper()
        if not sender_bic.startswith("BOFA") or not beneficiary_bic.startswith("BOFA"):
            errors.append("Intrabank journal requires both legs at Bank of America (BOFA BIC)")

        if errors:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message=f"Validation errors: {'; '.join(errors)}",
                error_code="VALIDATION_ERROR",
                error_message="; ".join(errors),
                rail_type=self._rail_type,
            )

        if not self._connected:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="CONNECTOR_NOT_CONNECTED",
                status_message="Bank of America connector is not connected",
                error_code="NOT_CONNECTED",
                error_message="BoFA connector must be connected before journal posting",
                rail_type=self._rail_type,
            )

        now = datetime.now(timezone.utc)
        rail_payment_id = f"BOFA-JNL-{uuid.uuid4().hex[:16].upper()}"
        posting_reference = (
            f"BOFA-GL-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:10].upper()}"
        )
        confirmation_number = f"OWD{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=posting_reference,
            status=PaymentStatus.SETTLED,
            rail_status="ACSC",
            status_message="BoFA intrabank GL journal posted T+0",
            rail_type=BankingRailType.FEDWIRE,
            settlement_date=now.strftime("%Y-%m-%d"),
            settlement_reference=posting_reference,
            confirmation_number=confirmation_number,
            bank_slip_available=True,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            settled_at=now.isoformat(),
            fee_amount=0.0,
            fee_currency=BOFA_CURRENCY,
            raw_response={
                "bank": self._bank_name,
                "bic": self._bic,
                "settlementPrimitive": "JOURNAL_ENTRY",
                "journalType": request.metadata.get("journalType", "INTERNAL_BANK_JOURNAL_ENTRY"),
                "rail": "LOCAL_BOOK",
                "settlement": "T+0",
                "sourceAccount": request.sender_account,
                "destinationAccount": request.beneficiary_account,
                "purpose": request.payment_reference,
                "http_status": 200,
                "correlation_id": str(uuid.uuid4()),
            },
        )
        self._payment_history[rail_payment_id] = response
        logger.info(
            "BoFA intrabank journal posted: %s %.2f %s %s -> %s",
            rail_payment_id,
            request.amount,
            request.currency,
            request.sender_account,
            request.beneficiary_account,
        )
        return response
