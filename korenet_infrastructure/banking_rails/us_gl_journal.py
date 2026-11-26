# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Shared US-bank intrabank GL-journal posting mixin (Bank of America parity).

Provides ``_post_journal_via_api`` + ``initiate_intrabank_journal`` for US bank
connectors that settle same-bank USD book transfers via a treasury journal-entry
API. Mirrors ``BofaConnector`` but is parameterised off the connector's own
``_bic`` / ``_currency`` / ``_api_base_url`` so every US connector shares one
audited, fail-closed implementation.

Live endpoint: ``{api_base}/treasury/journal-entry`` (override ``JOURNAL_ENDPOINT``).

FAIL CLOSED:
- Validation failure           -> REJECTED
- Not connected                -> FAILED (NOT_CONNECTED)
- Sovereign override in prod    -> FAILED (SOVEREIGN_OVERRIDE_BLOCKED)
- Live API not configured (prod)-> FAILED (LIVE_BANK_API_NOT_CONFIGURED)
Non-production without a live API falls back to a clearly-marked synthetic
book posting (``synthetic: True``) so staging/dev works without real bank APIs.
"""

from __future__ import annotations

import copy
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from .base import (
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
)


class UsGlJournalMixin:
    """Intrabank USD GL journal-entry posting for US bank connectors."""

    #: Path appended to ``_api_base_url`` for the live journal-entry endpoint.
    JOURNAL_ENDPOINT: str = "treasury/journal-entry"

    def _journal_prefix(self) -> str:
        """Short bank code used for journal references (e.g. CHAS, WFBI)."""
        bic = getattr(self, "_bic", "") or "USBK"
        return bic[:4].upper()

    def _post_journal_via_api(
        self, request: PaymentRequest, now: datetime
    ) -> Optional[PaymentResponse]:
        """Submit the journal to the bank's treasury HTTP API when configured."""
        currency = getattr(self, "_currency", "USD")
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
        api_key = getattr(self, "_api_key", "")
        api_result = self._http_post(
            f"{self._api_base_url.rstrip('/')}/{self.JOURNAL_ENDPOINT}",
            payload,
            token=getattr(self, "_oauth_token", ""),
            extra_headers={"x-api-key": api_key} if api_key else None,
        )
        body = api_result.get("body", {})
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                body = {"raw": body}

        prefix = self._journal_prefix()
        if not api_result.get("ok"):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status=f"{prefix}_API_REJECTED",
                status_message=f"{self._bank_name} journal API rejected the posting",
                error_code=f"{prefix}_API_REJECTED",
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
            or f"{self._bank_name} intrabank GL journal {'posted' if has_settlement_evidence else 'accepted'} via API",
            rail_type=BankingRailType.FEDWIRE,
            settlement_date=now.strftime("%Y-%m-%d") if has_settlement_evidence else "",
            settlement_reference=posting_reference or rail_payment_id,
            confirmation_number=confirmation_number,
            bank_slip_available=has_settlement_evidence,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            settled_at=now.isoformat() if has_settlement_evidence else "",
            fee_amount=0.0,
            fee_currency=currency,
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
        """Post a same-bank T+0 internal GL journal entry (book transfer)."""
        request = copy.copy(request)
        request.metadata = dict(request.metadata or {})

        currency = getattr(self, "_currency", "USD")
        bic_prefix = (getattr(self, "_bic", "") or "")[:4].upper()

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
        if request.currency.upper() != currency.upper():
            errors.append(
                f"Currency must be {currency} for {self._bank_name} journal entries"
            )

        sender_bic = (request.sender_bic or self._bic).upper()
        beneficiary_bic = (request.beneficiary_bic or self._bic).upper()
        if not sender_bic.startswith(bic_prefix) or not beneficiary_bic.startswith(
            bic_prefix
        ):
            errors.append(
                f"Intrabank journal requires both legs at {self._bank_name} ({bic_prefix} BIC)"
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

        if not getattr(self, "_connected", False):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="CONNECTOR_NOT_CONNECTED",
                status_message=f"{self._bank_name} connector is not connected",
                error_code="NOT_CONNECTED",
                error_message=f"{self._bank_name} connector must be connected before journal posting",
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
                status_message=(
                    f"{self._bank_name} journal posting blocked: sovereign override "
                    "not allowed in production"
                ),
                error_code="SOVEREIGN_OVERRIDE_BLOCKED",
                error_message="Set KORENET_SOVEREIGN_OVERRIDE_ALLOWED=1 only for sovereign test environments",
                rail_type=self._rail_type,
            )

        now = datetime.now(timezone.utc)

        live_configured = bool(getattr(self, "_api_base_url", ""))
        if hasattr(self, "_live_api_configured"):
            live_configured = self._live_api_configured()

        if live_configured and not is_override:
            api_response = self._post_journal_via_api(request, now)
            if api_response is not None:
                return api_response

        if is_production() and not allow_sovereign_override() and not live_configured:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="LIVE_BANK_API_NOT_CONFIGURED",
                status_message=(
                    f"{self._bank_name} journal requires a live treasury API base in production"
                ),
                error_code="LIVE_BANK_API_NOT_CONFIGURED",
                error_message=(
                    f"Configure the {bic_prefix} treasury API base + key for live journal posting"
                ),
                rail_type=self._rail_type,
            )

        # Non-production / sovereign-test synthetic book posting (clearly marked).
        prefix = self._journal_prefix()
        rail_payment_id = f"{prefix}-JNL-{uuid.uuid4().hex[:16].upper()}"
        posting_reference = (
            f"{prefix}-GL-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:10].upper()}"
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
            status_message=f"{self._bank_name} intrabank GL journal simulated (synthetic book posting, no bank API)",
            rail_type=BankingRailType.FEDWIRE,
            settlement_date="",
            settlement_reference="",
            confirmation_number="",
            bank_slip_available=False,
            submitted_at=now.isoformat(),
            acknowledged_at="",
            settled_at="",
            fee_amount=0.0,
            fee_currency=currency,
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
        return response
