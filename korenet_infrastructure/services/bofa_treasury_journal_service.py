# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
"""BoFA treasury internal journal entry service — validation, LICK evidence, rail dispatch."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException

from korenet_infrastructure.banking_rails.base import PaymentRequest, PaymentStatus
from korenet_infrastructure.banking_rails.bofa_connector import BOFA_BIC, BofaConnector
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.persistence.sql_database import get_database
from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    seal_phase,
)

logger = logging.getLogger("KoreNet.BofaTreasuryJournal")

UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)

POSTED_STATUSES = {
    PaymentStatus.SETTLED,
    PaymentStatus.COMPLETED,
    PaymentStatus.CONFIRMED,
}


class BofaTreasuryJournalService:
    """Execute BoFA treasury -> beneficiary intrabank journal entries."""

    def __init__(self, rail_dispatcher: Optional[RailDispatcher] = None) -> None:
        self._rail_dispatcher = rail_dispatcher
        self._db = get_database(module="persistence")
        try:
            self._hmac_key = load_hmac_key_from_env()
        except SovereignEvidenceError as exc:
            self._hmac_key = None
            logger.error("FAIL-GATE [BofaTreasuryJournal]: %s", exc)

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _payload_hash(body: Dict[str, Any]) -> str:
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def validate_journal_body(self, body: Dict[str, Any]) -> Dict[str, Any]:
        journal_id = str(body.get("journalId") or body.get("transferId") or "").strip()
        kore_id = str(body.get("koreId") or body.get("kore_id") or "").strip()
        uetr = str(body.get("uetr") or "").strip().lower()
        source_account = str(
            body.get("sourceAccount") or body.get("source") or ""
        ).strip()
        destination_account = str(
            body.get("destinationAccount") or body.get("destination") or ""
        ).strip()

        errors: list[str] = []
        if not journal_id:
            errors.append("journalId is required")
        if not kore_id:
            errors.append("koreId is required")
        if not uetr or not UUID4_RE.match(uetr):
            errors.append("uetr must be a canonical lowercase UUIDv4")
        if not source_account:
            errors.append("sourceAccount is required")
        if not destination_account:
            errors.append("destinationAccount is required")
        if source_account == destination_account:
            errors.append("sourceAccount and destinationAccount must differ")

        try:
            amount = float(body.get("amount"))
        except (TypeError, ValueError):
            errors.append("amount must be a positive number")
            amount = 0.0
        if amount <= 0:
            errors.append("amount must be greater than zero")

        currency = str(body.get("currency") or "USD").upper()
        if currency != "USD":
            errors.append("currency must be USD for BoFA treasury journal entries")

        if errors:
            raise HTTPException(
                status_code=400,
                detail={
                    "status": "REJECTED",
                    "errors": errors,
                    "mode": "api_failclosed",
                },
            )

        return {
            "journalId": journal_id,
            "koreId": kore_id,
            "uetr": uetr,
            "sourceAccount": source_account,
            "destinationAccount": destination_account,
            "sourceAccountHolder": body.get("sourceAccountHolder")
            or body.get("sourceHolder"),
            "destinationAccountHolder": body.get("destinationAccountHolder")
            or body.get("destinationHolder"),
            "amount": amount,
            "currency": currency,
            "purpose": body.get("purpose") or "Legal Fees",
            "reference": body.get("reference") or "",
            "purposeCode": body.get("purposeCode"),
            "ioltaDesignation": bool(body.get("ioltaDesignation", False)),
            "journalType": body.get("journalType") or "INTERNAL_BANK_JOURNAL_ENTRY",
            "settlement": body.get("settlement") or "T+0",
            "trn": body.get("trn"),
            "gfoSession": body.get("gfoSession"),
        }

    def _resolve_bofa_connector(self) -> BofaConnector:
        if not self._rail_dispatcher or not self._rail_dispatcher.is_initialized:
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "RAIL_DISPATCHER_UNAVAILABLE",
                    "mode": "api_failclosed",
                    "error": "Rail dispatcher is not initialized",
                },
            )
        connector = self._rail_dispatcher._connectors.get(BOFA_BIC)  # noqa: SLF001
        if not isinstance(connector, BofaConnector):
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "BOFA_CONNECTOR_UNAVAILABLE",
                    "mode": "api_failclosed",
                    "error": "Bank of America connector is not registered",
                },
            )
        return connector

    def _build_payment_request(self, validated: Dict[str, Any]) -> PaymentRequest:
        narrative = validated["reference"] or validated["purpose"]
        return PaymentRequest(
            kore_id=validated["koreId"],
            uetr=validated["uetr"],
            idempotency_key=validated["journalId"],
            sender_name=validated.get("sourceAccountHolder")
            or "KORE COLLECTIVE PTY LTD",
            sender_account=validated["sourceAccount"],
            sender_bic=BOFA_BIC,
            sender_bank="Bank of America, N.A.",
            beneficiary_name=validated.get("destinationAccountHolder") or "Beneficiary",
            beneficiary_account=validated["destinationAccount"],
            beneficiary_bic=BOFA_BIC,
            beneficiary_bank="Bank of America, N.A.",
            beneficiary_account_type=(
                "IOLTA Trust Account"
                if validated["ioltaDesignation"]
                else "Current Account"
            ),
            amount=validated["amount"],
            currency=validated["currency"],
            payment_reference=narrative,
            remittance_info=(
                f"{validated['purpose']} | Ref:{narrative} | Journal:{validated['journalId']}"
            ),
            metadata={
                "journalType": validated["journalType"],
                "journalId": validated["journalId"],
                "ioltaDesignation": validated["ioltaDesignation"],
                "settlement": validated["settlement"],
                "trn": validated.get("trn"),
                "gfoSession": validated.get("gfoSession"),
            },
        )

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self._hmac_key:
            raise HTTPException(
                status_code=502,
                detail={
                    "status": "LICK_SIGNING_FAILED",
                    "mode": "api_failclosed",
                    "error": "LICK_HMAC_KEY is not configured",
                },
            )
        return seal_phase(self._hmac_key, evidence_dir(), slug, payload)

    def execute_journal_entry(self, body: Dict[str, Any]) -> Dict[str, Any]:
        validated = self.validate_journal_body(body)
        payload_hash = self._payload_hash(body)
        connector = self._resolve_bofa_connector()
        payment_request = self._build_payment_request(validated)
        payment_response = connector.initiate_intrabank_journal(payment_request)

        if payment_response.status not in POSTED_STATUSES:
            raise HTTPException(
                status_code=422,
                detail={
                    "status": payment_response.status.value,
                    "mode": "api_failclosed",
                    "railStatus": payment_response.rail_status,
                    "errorCode": payment_response.error_code,
                    "error": payment_response.error_message
                    or payment_response.status_message,
                    "koreId": validated["koreId"],
                    "uetr": validated["uetr"],
                    "journalId": validated["journalId"],
                },
            )

        evidence = self._seal(
            f"bofa_journal_{validated['journalId']}",
            {
                "journalId": validated["journalId"],
                "koreId": validated["koreId"],
                "uetr": validated["uetr"],
                "amount": validated["amount"],
                "currency": validated["currency"],
                "sourceAccount": validated["sourceAccount"],
                "destinationAccount": validated["destinationAccount"],
                "railPaymentId": payment_response.rail_payment_id,
                "postingReference": payment_response.rail_reference,
            },
        )

        dispatch_id = self._db.save_dispatch(
            validated["koreId"],
            {
                "dispatch_id": payment_response.rail_payment_id or str(uuid.uuid4()),
                "journal_id": validated["journalId"],
                "uetr": validated["uetr"],
                "rail_type": "LOCAL_BOOK",
                "bank_connector": "BOFA",
                "status": payment_response.status.value,
                "posting_reference": payment_response.rail_reference,
                "payload_hash": payload_hash,
                "evidence_path": evidence.get("evidence_path"),
                "lick_signature_hex": evidence.get("lick_signature_hex"),
            },
        )

        return {
            "status": "NOT_POSTED",
            "http_status": 200,
            "httpStatus": 200,
            "mode": "api_2xx",
            "hash": payload_hash,
            "lickSignature": evidence.get("lick_signature_hex"),
            "journalId": validated["journalId"],
            "koreId": validated["koreId"],
            "uetr": validated["uetr"],
            "postingReference": payment_response.rail_reference,
            "confirmationNumber": payment_response.confirmation_number,
            "railPaymentId": payment_response.rail_payment_id,
            "dispatchId": dispatch_id,
            "settlementPrimitive": "JOURNAL_ENTRY",
            "transferType": "INTERNAL_BANK_JOURNAL",
            "rail": "LOCAL_BOOK",
            "settlement": validated["settlement"],
            "amount": validated["amount"],
            "currency": validated["currency"],
            "sourceAccount": validated["sourceAccount"],
            "destinationAccount": validated["destinationAccount"],
            "purpose": validated["purpose"],
            "reference": validated["reference"],
            "ioltaDesignation": validated["ioltaDesignation"],
            "beneficiaryCreditStatus": "NOT_EVIDENCED",
            "ledgerState": payment_response.status.value,
            "postedAt": self._now_iso(),
            "postedBy": "Bank of America Treasury Services - Internal Book Transfer Service",
            "evidencePath": evidence.get("evidence_path"),
            "timestamp": self._now_iso(),
        }

    def log_journal_entry(self, body: Dict[str, Any]) -> Dict[str, Any]:
        validated = self.validate_journal_body(body)
        payload_hash = self._payload_hash(body)
        evidence = self._seal(
            f"bofa_journal_log_{validated['journalId']}",
            {
                "journalId": validated["journalId"],
                "koreId": validated["koreId"],
                "uetr": validated["uetr"],
                "type": body.get("type") or "INTERNAL_BANK_JOURNAL_ENTRY",
                "status": body.get("status") or "LOGGED",
            },
        )
        dispatch_id = self._db.save_dispatch(
            validated["koreId"],
            {
                "dispatch_id": f"LOG-{validated['journalId']}",
                "journal_id": validated["journalId"],
                "uetr": validated["uetr"],
                "rail_type": "JOURNAL_LOG",
                "bank_connector": "TREASURY",
                "status": body.get("status") or "LOGGED",
                "payload_hash": payload_hash,
                "evidence_path": evidence.get("evidence_path"),
            },
        )
        return {
            "status": "LOGGED",
            "http_status": 200,
            "httpStatus": 200,
            "mode": "api_2xx",
            "hash": payload_hash,
            "lickSignature": evidence.get("lick_signature_hex"),
            "logStatus": "LOGGED",
            "journalId": validated["journalId"],
            "transferId": body.get("transferId") or validated["journalId"],
            "koreId": validated["koreId"],
            "uetr": validated["uetr"],
            "dispatchId": dispatch_id,
            "timestamp": self._now_iso(),
        }

    def execute_orchestrated_transfer(self, body: Dict[str, Any]) -> Dict[str, Any]:
        result = self.execute_journal_entry(body)
        result["orchestratorWorkflow"] = "COMPLETE"
        result["service"] = "KoreOrchestrator"
        result["gpiStatus"] = "UNVERIFIED"
        return result
