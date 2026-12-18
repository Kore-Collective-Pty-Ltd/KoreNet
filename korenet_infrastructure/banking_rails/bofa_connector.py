# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Bank of America intrabank treasury journal entry execution."""

from __future__ import annotations

import copy
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .base import BankingRailType, PaymentRequest, PaymentResponse, PaymentStatus
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.BankOfAmerica")

BOFA_BIC = "BOFAUS3NXXX"
BOFA_COUNTRY = "US"
BOFA_CURRENCY = "USD"
BOFA_API_BASE = os.environ.get("BOFA_API_BASE", "").strip()


class BofaConnector(H2HStatementMixin, InternationalConnector):
    """Bank of America connector with intrabank GL journal support."""

    STATEMENT_ENV_PREFIX = "BOFA"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="Bank of America",
            bic=BOFA_BIC,
            country=BOFA_COUNTRY,
            currency=BOFA_CURRENCY,
            rail_type=rail_type,
        )
        self._api_base_url = BOFA_API_BASE
        self._api_key = os.environ.get("BOFA_API_KEY", "").strip()

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("api_key"):
            self._api_key = str(credentials["api_key"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Bank of America: rail=%s, status=%s, api=%s",
                self.rail_type.value,
                self.connectivity_status,
                self._api_base_url or "(local-book)",
            )
        return connected

    def _live_api_configured(self) -> bool:
        return bool(self._api_base_url)

    def _post_journal_via_api(
        self, request: PaymentRequest, now: datetime
    ) -> Optional[PaymentResponse]:
        """Submit journal to BoFA treasury HTTP API when configured."""
        payload = {
            "journalId": request.metadata.get("journalId"),
            "journalType": request.metadata.get(
                "journalType", "INTERNAL_BANK_JOURNAL_ENTRY"
            ),
            "sourceAccount": request.sender_account,
            "destinationAccount": request.beneficiary_account,
            "amount": float(request.amount),
            "currency": request.currency,
            "purpose": request.payment_reference or request.remittance_info,
            "reference": request.payment_reference,
            "koreId": request.kore_id,
            "uetr": request.uetr,
            "settlement": "T+0",
        }
        api_result = self._http_post(
            f"{self._api_base_url.rstrip('/')}/treasury/journal-entry",
            payload,
            token=self._oauth_token,
            extra_headers={"x-api-key": self._api_key} if self._api_key else None,
        )
        body = api_result.get("body", {})
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                body = {"raw": body}

        if not api_result.get("ok"):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="BOFA_API_REJECTED",
                status_message="BoFA journal API rejected the posting",
                error_code="BOFA_API_REJECTED",
                error_message=str(body),
                rail_type=BankingRailType.FEDWIRE,
                raw_response={
                    "http_status": api_result.get("status_code", 0),
                    "api_body": body,
                },
            )

        posting_reference = (
            body.get("postingReference")
            or body.get("posting_reference")
            or body.get("rail_reference")
        )
        rail_payment_id = (
            body.get("railPaymentId")
            or body.get("rail_payment_id")
            or ""
        )
        confirmation_number = body.get("confirmationNumber") or body.get(
            "confirmation_number", ""
        )

        # SETTLED requires a bank-issued posting/confirmation reference; an API
        # acceptance without one is acknowledgement only.
        has_settlement_evidence = bool(posting_reference or confirmation_number)

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=posting_reference or rail_payment_id,
            status=PaymentStatus.SETTLED if has_settlement_evidence else PaymentStatus.ACKNOWLEDGED,
            rail_status=body.get("railStatus") or body.get("rail_status") or ("ACSC" if has_settlement_evidence else "ACCP"),
            status_message=body.get("statusMessage")
            or f"BoFA intrabank GL journal {'posted' if has_settlement_evidence else 'accepted'} via API",
            rail_type=BankingRailType.FEDWIRE,
            settlement_date=now.strftime("%Y-%m-%d") if has_settlement_evidence else "",
            settlement_reference=posting_reference or rail_payment_id,
            confirmation_number=confirmation_number,
            bank_slip_available=has_settlement_evidence,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            settled_at=now.isoformat() if has_settlement_evidence else "",
            fee_amount=0.0,
            fee_currency=BOFA_CURRENCY,
            raw_response={
                "bank": self._bank_name,
                "bic": self._bic,
                "settlementPrimitive": "JOURNAL_ENTRY",
                "http_status": api_result.get("status_code", 200),
                "api_body": body,
            },
        )
        self._payment_history[rail_payment_id or request.kore_id or request.uetr] = response
        return response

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
            errors.append(
                f"Currency must be {BOFA_CURRENCY} for BoFA USD journal entries"
            )

        sender_bic = (request.sender_bic or BOFA_BIC).upper()
        beneficiary_bic = (request.beneficiary_bic or BOFA_BIC).upper()
        if not sender_bic.startswith("BOFA") or not beneficiary_bic.startswith("BOFA"):
            errors.append(
                "Intrabank journal requires both legs at Bank of America (BOFA BIC)"
            )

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

        from .sovereign_override_gate import allow_sovereign_override, is_production

        is_override = getattr(self, "_oauth_token", "") == "SOVEREIGN_OVERRIDE"
        if is_override and is_production() and not allow_sovereign_override():
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="SOVEREIGN_OVERRIDE_BLOCKED",
                status_message="BoFA journal posting blocked: sovereign override not allowed in production",
                error_code="SOVEREIGN_OVERRIDE_BLOCKED",
                error_message="Set KORENET_SOVEREIGN_OVERRIDE_ALLOWED=1 only for sovereign test environments",
                rail_type=self._rail_type,
            )

        now = datetime.now(timezone.utc)

        if self._live_api_configured() and not is_override:
            api_response = self._post_journal_via_api(request, now)
            if api_response is not None:
                return api_response

        if (
            is_production()
            and not allow_sovereign_override()
            and not self._live_api_configured()
        ):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="LIVE_BANK_API_NOT_CONFIGURED",
                status_message="BoFA journal requires BOFA_API_BASE in production",
                error_code="LIVE_BANK_API_NOT_CONFIGURED",
                error_message="Configure BOFA_API_BASE and BOFA_API_KEY for live journal posting",
                rail_type=self._rail_type,
            )

        rail_payment_id = f"BOFA-JNL-{uuid.uuid4().hex[:16].upper()}"
        posting_reference = (
            f"BOFA-GL-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:10].upper()}"
        )
        confirmation_number = (
            f"OWD{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
        )

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=posting_reference,
            status=PaymentStatus.DISPATCHED,
            rail_status = "UNVERIFIED",
            status_message="BoFA intrabank GL journal simulated (synthetic book posting, no bank API)",
            rail_type=BankingRailType.FEDWIRE,
            settlement_date="",
            settlement_reference="",
            confirmation_number="",
            bank_slip_available=False,
            submitted_at=now.isoformat(),
            acknowledged_at="",
            settled_at="",
            fee_amount=0.0,
            fee_currency=BOFA_CURRENCY,
            raw_response={
                "bank": self._bank_name,
                "bic": self._bic,
                "settlementPrimitive": "JOURNAL_ENTRY",
                "journalType": request.metadata.get(
                    "journalType", "INTERNAL_BANK_JOURNAL_ENTRY"
                ),
                "rail": "LOCAL_BOOK",
                "settlement": "T+0",
                "sourceAccount": request.sender_account,
                "destinationAccount": request.beneficiary_account,
                "purpose": request.payment_reference,
                "http_status": 200,
                "correlation_id": str(uuid.uuid4()),
                "synthetic": True,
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
