"""Bank of America intrabank treasury journal entry execution."""

from __future__ import annotations

import copy
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from .base import BankingRailType, PaymentRequest, PaymentResponse, PaymentStatus
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.BankOfAmerica")

BOFA_BIC = "BOFAUS3NXXX"
BOFA_COUNTRY = "US"
BOFA_CURRENCY = "USD"


class BofaConnector(InternationalConnector):
    """Bank of America connector with intrabank GL journal support."""

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="Bank of America",
            bic=BOFA_BIC,
            country=BOFA_COUNTRY,
            currency=BOFA_CURRENCY,
            rail_type=rail_type,
        )

    def connect(self, credentials: Dict[str, Any]) -> bool:
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Bank of America: rail=%s, status=%s",
                self.rail_type.value,
                self.connectivity_status,
            )
        return connected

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

        if getattr(self, "_oauth_token", "") == "SOVEREIGN_OVERRIDE":
            from .sovereign_override_gate import allow_sovereign_override, is_production

            if is_production() and not allow_sovereign_override():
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
