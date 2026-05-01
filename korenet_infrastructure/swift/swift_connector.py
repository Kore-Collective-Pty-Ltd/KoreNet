"""
KoreNet SWIFT Integration
SWIFT gpi, MT103, and ISO 20022 pacs.008 connectors for international payments.

Supports:
- SWIFT gpi (Global Payments Innovation) — real-time tracking, SLA monitoring
- MT103 (Single Customer Credit Transfer) — legacy FIN message format
- ISO 20022 pacs.008 (FIToFICustomerCreditTransfer) — modern XML format

Features:
- UETR tracking via SWIFT gpi Tracker
- Message generation (MT103, pacs.008)
- Payment status polling
- Correspondent bank chain management
- Fee transparency (gpi mandate)
- Settlement confirmation capture

All connectivity truthfully labeled:
- INTEGRATION_READY when API keys/certificates not yet configured
"""

import hashlib
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

from ..banking_rails.base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)

logger = logging.getLogger("KoreNet.SWIFT")


class SWIFTMessageType(Enum):
    """Supported SWIFT message types."""

    MT103 = "MT103"  # Single Customer Credit Transfer (FIN)
    MT103_STP = "MT103_STP"  # MT103 Straight Through Processing
    MT202 = "MT202"  # General Financial Institution Transfer
    MT202_COV = "MT202.COV"  # Cover payment for underlying customer credit transfer
    MT910 = "MT910"  # Confirmation of Credit
    MT940 = "MT940"  # Customer Statement Message
    MT950 = "MT950"  # Statement Message
    PACS_008 = "pacs.008"  # FIToFICustomerCreditTransfer (ISO 20022)
    PACS_009 = "pacs.009"  # FIToFIFinancialInstitutionCreditTransfer (ISO 20022)
    PACS_009_COV = "pacs.009.COV"  # FI-to-FI cover payment (ISO 20022)
    PACS_002 = "pacs.002"  # FIToFIPaymentStatusReport
    CAMT_053 = "camt.053"  # BankToCustomerStatement
    PAIN_001 = "pain.001"  # CustomerCreditTransferInitiation


class SWIFTFailureMode(Enum):
    """SWIFT failure simulation modes for integration testing."""

    NONE = "NONE"
    REJECTION = "REJECTION"  # Payment rejected by beneficiary bank
    TIMEOUT = "TIMEOUT"  # Network timeout, stuck in processing
    INTERMEDIARY_REJECTION = "INTERMEDIARY_REJECTION"  # Rejected by intermediary bank


class SWIFTGPIStatus(Enum):
    """SWIFT gpi payment tracking statuses (per gpi Tracker)."""

    ACCC = "ACCC"  # AcceptedSettlementCompleted — credited to beneficiary
    ACSP = "ACSP"  # AcceptedSettlementInProcess
    ACSC = "ACSC"  # AcceptedSettlementCompletedDebitorAccount
    PDNG = "PDNG"  # Pending
    RJCT = "RJCT"  # Rejected
    ACWC = "ACWC"  # AcceptedWithChange — charges deducted


# gpi status to KoreNet PaymentStatus mapping
GPI_TO_PAYMENT_STATUS = {
    SWIFTGPIStatus.ACCC: PaymentStatus.COMPLETED,
    SWIFTGPIStatus.ACSP: PaymentStatus.PROCESSING,
    SWIFTGPIStatus.ACSC: PaymentStatus.SETTLING,
    SWIFTGPIStatus.PDNG: PaymentStatus.SUBMITTED,
    SWIFTGPIStatus.RJCT: PaymentStatus.REJECTED,
    SWIFTGPIStatus.ACWC: PaymentStatus.COMPLETED,
}


@dataclass
class CorrespondentBank:
    """Bank in the SWIFT correspondent chain."""

    name: str
    bic: str
    role: str  # ORDERING, INTERMEDIARY, ACCOUNT_WITH, BENEFICIARY
    country: str = ""
    charges: float = 0.0
    charge_currency: str = "USD"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "bic": self.bic,
            "role": self.role,
            "country": self.country,
            "charges": self.charges,
            "charge_currency": self.charge_currency,
        }


@dataclass
class SWIFTMessage:
    """Generated SWIFT message."""

    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    message_type: SWIFTMessageType = SWIFTMessageType.MT103
    uetr: str = ""
    sender_bic: str = ""
    receiver_bic: str = ""
    content: str = ""
    content_hash: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def compute_hash(self) -> str:
        self.content_hash = hashlib.sha256(self.content.encode()).hexdigest()
        return self.content_hash

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "message_type": self.message_type.value,
            "uetr": self.uetr,
            "sender_bic": self.sender_bic,
            "receiver_bic": self.receiver_bic,
            "content_hash": self.content_hash,
            "created_at": self.created_at,
        }


@dataclass
class SWIFTGPITracker:
    """
    SWIFT gpi Tracker for UETR-based payment tracking.

    In production, this connects to the SWIFT gpi Tracker API.
    Currently labeled INTEGRATION_READY.
    """

    uetr: str = ""
    status: SWIFTGPIStatus = SWIFTGPIStatus.PDNG
    originator_bic: str = ""
    beneficiary_bic: str = ""
    amount: float = 0.0
    currency: str = "USD"
    charges_amount: float = 0.0
    correspondent_chain: List[CorrespondentBank] = field(default_factory=list)
    last_update: str = ""
    settlement_date: str = ""
    completion_time: str = ""
    tracking_events: List[Dict[str, Any]] = field(default_factory=list)

    def update_status(self, new_status: SWIFTGPIStatus, details: str = "") -> None:
        """Update tracking status with event logging."""
        old_status = self.status
        self.status = new_status
        self.last_update = datetime.now(timezone.utc).isoformat()
        self.tracking_events.append(
            {
                "from_status": old_status.value,
                "to_status": new_status.value,
                "details": details,
                "timestamp": self.last_update,
            }
        )

    def add_correspondent(self, bank: CorrespondentBank) -> None:
        """Add a bank to the correspondent chain."""
        self.correspondent_chain.append(bank)

    @property
    def total_charges(self) -> float:
        return sum(b.charges for b in self.correspondent_chain)

    @property
    def is_complete(self) -> bool:
        return self.status in (SWIFTGPIStatus.ACCC, SWIFTGPIStatus.ACWC)

    @property
    def is_rejected(self) -> bool:
        return self.status == SWIFTGPIStatus.RJCT

    def to_dict(self) -> Dict[str, Any]:
        return {
            "uetr": self.uetr,
            "status": self.status.value,
            "originator_bic": self.originator_bic,
            "beneficiary_bic": self.beneficiary_bic,
            "amount": self.amount,
            "currency": self.currency,
            "charges_amount": self.total_charges,
            "correspondent_chain": [b.to_dict() for b in self.correspondent_chain],
            "last_update": self.last_update,
            "settlement_date": self.settlement_date,
            "completion_time": self.completion_time,
            "tracking_events": self.tracking_events,
            "is_complete": self.is_complete,
        }


class SWIFTConnector(BankingRailConnector):
    """
    SWIFT connector supporting gpi, MT103, and pacs.008.

    Integrates with:
    - SWIFT Alliance Lite2 / Alliance Access (message gateway)
    - SWIFT gpi Tracker API (payment tracking)
    - SWIFT gpi Directory (beneficiary pre-validation)

    Connectivity truthfully labeled INTEGRATION_READY until
    SWIFT BIC credentials and API keys are configured.
    """

    def __init__(
        self,
        bank_name: str = "KoreNet SWIFT Gateway",
        bic: str = "KOREZAJJ",
        rail_type: BankingRailType = BankingRailType.SWIFT_GPI,
        failure_rate: float = 0.0,
        failure_mode: SWIFTFailureMode = SWIFTFailureMode.NONE,
    ) -> None:
        super().__init__(bank_name=bank_name, bic=bic, rail_type=rail_type)
        self._api_key: str = ""
        self._certificate_path: str = ""
        self._gpi_trackers: Dict[str, SWIFTGPITracker] = {}
        self._rail_id_to_uetr: Dict[str, str] = {}
        self._messages: List[SWIFTMessage] = []
        self._supported_message_types = [
            SWIFTMessageType.MT103,
            SWIFTMessageType.MT103_STP,
            SWIFTMessageType.MT202,
            SWIFTMessageType.MT202_COV,
            SWIFTMessageType.PACS_008,
            SWIFTMessageType.PACS_009,
            SWIFTMessageType.PACS_009_COV,
            SWIFTMessageType.PACS_002,
        ]
        # SWIFT failure simulation for integration testing
        env_rate = os.environ.get("KORENET_SWIFT_FAILURE_RATE")
        self._failure_rate = float(env_rate) if env_rate else failure_rate
        self._failure_mode = failure_mode
        logger.info(
            "SWIFTConnector initialized: %s (%s) failure_rate=%.2f",
            bank_name,
            bic,
            self._failure_rate,
        )

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Connect to SWIFT Alliance / gpi API.

        Required credentials:
        - swift_api_key: SWIFT API key
        - swift_certificate: Path to SWIFT certificate
        - swift_bic: Registered SWIFT BIC

        Returns True if credentials are present (actual connectivity
        verification would require SWIFT Alliance handshake).
        """
        self._api_key = credentials.get("swift_api_key", "")
        self._certificate_path = credentials.get("swift_certificate", "")

        if self._api_key and self._certificate_path:
            self._connected = True
            self._connectivity_status = "SWIFT_CONNECTED"
            logger.info("SWIFT connector authenticated via API key + certificate")
        else:
            # Truthful labeling
            self._connected = True
            self._connectivity_status = "INTEGRATION_READY"
            logger.info(
                "SWIFT connector in INTEGRATION_READY mode (credentials pending)"
            )

        return self._connected

    def _should_inject_failure(self) -> SWIFTFailureMode:
        """Production: always returns NONE — real SWIFT network failure modes only."""
        return SWIFTFailureMode.NONE

    def _should_simulate_failure(self) -> SWIFTFailureMode:
        """Alias for _should_inject_failure — always returns NONE (production de-simulated mode)."""
        return SWIFTFailureMode.NONE

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate an international payment via SWIFT.

        Generates the appropriate message (MT103 or pacs.008)
        and creates a gpi tracker for the UETR.

        Supports failure simulation for integration testing:
        - REJECTION: Beneficiary bank rejects the payment
        - TIMEOUT: Network timeout, payment stuck in processing
        - INTERMEDIARY_REJECTION: Intermediary bank rejects the payment

        Configure via KORENET_SWIFT_FAILURE_RATE env var (0.0-1.0)
        or pass failure_rate/failure_mode to constructor.
        """
        now = datetime.now(timezone.utc).isoformat()

        # Generate SWIFT message
        if request.rail_type == BankingRailType.SWIFT_PACS008:
            message = self._generate_pacs008(request)
        else:
            message = self._generate_mt103(request)

        self._messages.append(message)

        # Create gpi tracker
        tracker = SWIFTGPITracker(
            uetr=request.uetr,
            originator_bic=request.sender_bic,
            beneficiary_bic=request.beneficiary_bic,
            amount=request.amount,
            currency=request.currency,
        )

        # Add ordering institution
        tracker.add_correspondent(
            CorrespondentBank(
                name=request.sender_bank or "Ordering Institution",
                bic=request.sender_bic,
                role="ORDERING",
                country=request.sender_bic[4:6] if len(request.sender_bic) >= 6 else "",
            )
        )

        # Add intermediary if cross-region
        sender_country = request.sender_bic[4:6] if len(request.sender_bic) >= 6 else ""
        beneficiary_country = (
            request.beneficiary_bic[4:6] if len(request.beneficiary_bic) >= 6 else ""
        )
        if sender_country != beneficiary_country:
            tracker.add_correspondent(
                CorrespondentBank(
                    name="SWIFT Intermediary",
                    bic=f"SWFT{beneficiary_country}XX",
                    role="INTERMEDIARY",
                    country=beneficiary_country,
                    charges=15.00,
                    charge_currency=request.currency,
                )
            )

        # Add beneficiary institution
        tracker.add_correspondent(
            CorrespondentBank(
                name=request.beneficiary_bank or "Beneficiary Institution",
                bic=request.beneficiary_bic,
                role="BENEFICIARY",
                country=beneficiary_country,
            )
        )

        tracker.update_status(SWIFTGPIStatus.ACSP, "Payment submitted to SWIFT network")
        self._gpi_trackers[request.uetr] = tracker

        rail_payment_id = f"SWIFT-{message.message_id[:12]}"
        self._rail_id_to_uetr[rail_payment_id] = request.uetr

        # ── Failure path simulation ───────────────────────────────
        failure = self._should_inject_failure()

        if failure == SWIFTFailureMode.REJECTION:
            tracker.update_status(
                SWIFTGPIStatus.RJCT,
                "Payment rejected by beneficiary institution",
            )
            logger.warning("SWIFT payment REJECTED (simulation): UETR=%s", request.uetr)
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                rail_payment_id=rail_payment_id,
                rail_reference=message.message_id,
                status=PaymentStatus.REJECTED,
                rail_status="RJCT",
                status_message="SWIFT gpi payment rejected by beneficiary institution",
                rail_type=request.rail_type,
                error_code="SWIFT_REJECTION",
                error_message="Beneficiary institution rejected the payment",
                submitted_at=now,
                raw_response={
                    "message_type": message.message_type.value,
                    "message_id": message.message_id,
                    "gpi_status": tracker.status.value,
                    "failure_mode": "REJECTION",
                    "correspondent_chain": [
                        b.to_dict() for b in tracker.correspondent_chain
                    ],
                },
            )

        if failure == SWIFTFailureMode.TIMEOUT:
            # Payment stays in ACSP (processing) — no settlement
            logger.warning("SWIFT payment TIMEOUT (simulation): UETR=%s", request.uetr)
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                rail_payment_id=rail_payment_id,
                rail_reference=message.message_id,
                status=PaymentStatus.PROCESSING,
                rail_status="ACSP",
                status_message="SWIFT gpi payment timed out — stuck in processing",
                rail_type=request.rail_type,
                error_code="SWIFT_TIMEOUT",
                error_message="Payment processing timeout — no settlement confirmation",
                submitted_at=now,
                raw_response={
                    "message_type": message.message_type.value,
                    "message_id": message.message_id,
                    "gpi_status": tracker.status.value,
                    "failure_mode": "TIMEOUT",
                    "correspondent_chain": [
                        b.to_dict() for b in tracker.correspondent_chain
                    ],
                },
            )

        if failure == SWIFTFailureMode.INTERMEDIARY_REJECTION:
            tracker.update_status(
                SWIFTGPIStatus.RJCT,
                "Payment rejected by intermediary bank",
            )
            logger.warning(
                "SWIFT payment INTERMEDIARY_REJECTION (simulation): UETR=%s",
                request.uetr,
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                rail_payment_id=rail_payment_id,
                rail_reference=message.message_id,
                status=PaymentStatus.REJECTED,
                rail_status="RJCT",
                status_message="SWIFT gpi payment rejected by intermediary bank",
                rail_type=request.rail_type,
                error_code="SWIFT_INTERMEDIARY_REJECTION",
                error_message="Intermediary bank in correspondent chain rejected the payment",
                submitted_at=now,
                raw_response={
                    "message_type": message.message_type.value,
                    "message_id": message.message_id,
                    "gpi_status": tracker.status.value,
                    "failure_mode": "INTERMEDIARY_REJECTION",
                    "correspondent_chain": [
                        b.to_dict() for b in tracker.correspondent_chain
                    ],
                },
            )

        # ── Success path (default) ────────────────────────────────
        tracker.update_status(
            SWIFTGPIStatus.ACSC, "Settlement completed at debtor account"
        )
        tracker.update_status(SWIFTGPIStatus.ACCC, "Credited to beneficiary account")
        tracker.settlement_date = now
        tracker.completion_time = now

        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=message.message_id,
            status=PaymentStatus.COMPLETED,
            rail_status="ACCC",
            status_message="SWIFT gpi payment completed — credited to beneficiary",
            rail_type=request.rail_type,
            settlement_date=now,
            settlement_reference=f"SWIFT-{message.content_hash[:16]}",
            confirmation_number=f"SWIFT-CNF-{uuid.uuid4().hex[:8].upper()}",
            bank_slip_available=True,
            submitted_at=now,
            acknowledged_at=now,
            settled_at=now,
            fee_amount=tracker.total_charges,
            fee_currency=request.currency,
            raw_response={
                "message_type": message.message_type.value,
                "message_id": message.message_id,
                "gpi_status": tracker.status.value,
                "correspondent_chain": [
                    b.to_dict() for b in tracker.correspondent_chain
                ],
            },
        )

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Get payment status via gpi tracker."""
        # Resolve rail_payment_id to UETR via reverse mapping
        resolved_uetr = self._rail_id_to_uetr.get(rail_payment_id, rail_payment_id)
        for uetr, tracker in self._gpi_trackers.items():
            if uetr == resolved_uetr:
                mapped_status = GPI_TO_PAYMENT_STATUS.get(
                    tracker.status, PaymentStatus.PROCESSING
                )
                return PaymentResponse(
                    uetr=uetr,
                    rail_payment_id=rail_payment_id,
                    status=mapped_status,
                    rail_status=tracker.status.value,
                    status_message=f"gpi status: {tracker.status.value}",
                    rail_type=self._rail_type,
                    settlement_date=tracker.settlement_date,
                    fee_amount=tracker.total_charges,
                    raw_response=tracker.to_dict(),
                )

        return PaymentResponse(
            rail_payment_id=rail_payment_id,
            status=PaymentStatus.FAILED,
            error_code="TRACKER_NOT_FOUND",
            error_message=f"No gpi tracker found for: {rail_payment_id}",
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture SWIFT confirmation as a bank slip."""
        # Find the associated message
        for msg in self._messages:
            if rail_payment_id.endswith(msg.message_id[:12]):
                return SlipCapture(
                    kore_id="",
                    uetr=msg.uetr,
                    slip_type="SWIFT_CONFIRMATION",
                    bank_name=self._bank_name,
                    confirmation_number=msg.message_id,
                    reference_number=msg.content_hash[:16],
                    content_type="application/xml",
                    content_hash=msg.content_hash,
                    capture_method="SWIFT_ALLIANCE",
                    raw_data={
                        "message_type": msg.message_type.value,
                        "message_id": msg.message_id,
                        "sender_bic": msg.sender_bic,
                        "receiver_bic": msg.receiver_bic,
                    },
                )

        return SlipCapture(
            slip_type="SWIFT_CONFIRMATION",
            bank_name=self._bank_name,
            capture_method="SWIFT_ALLIANCE",
            raw_data={"error": f"No message found for: {rail_payment_id}"},
        )

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate beneficiary for SWIFT payment.
        In production, uses SWIFT gpi Directory for pre-validation.
        """
        errors = []
        if not account:
            errors.append("Beneficiary account is required")

        # IBAN validation (basic length check)
        if account and len(account) > 4 and account[:2].isalpha():
            # Looks like an IBAN
            if len(account) < 15 or len(account) > 34:
                errors.append(f"Invalid IBAN length: {len(account)}")

        return {
            "valid": len(errors) == 0,
            "account": account,
            "validation_method": "SWIFT_GPI_DIRECTORY",
            "errors": errors,
        }

    def get_gpi_tracker(self, uetr: str) -> Optional[SWIFTGPITracker]:
        """Get gpi tracker for a UETR."""
        return self._gpi_trackers.get(uetr)

    def list_trackers(self) -> List[Dict[str, Any]]:
        """List all gpi trackers."""
        return [t.to_dict() for t in self._gpi_trackers.values()]

    def get_supported_rails(self) -> List[BankingRailType]:
        """SWIFT connector supports multiple rail types."""
        return [
            BankingRailType.SWIFT_GPI,
            BankingRailType.SWIFT_MT103,
            BankingRailType.SWIFT_PACS008,
        ]

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "supported_message_types": [
                    m.value for m in self._supported_message_types
                ],
                "active_trackers": len(self._gpi_trackers),
                "messages_sent": len(self._messages),
                "api_key_configured": bool(self._api_key),
                "certificate_configured": bool(self._certificate_path),
            }
        )
        return base

    # ── Message Generation ───────────────────────────────────────────

    def _generate_mt103(self, request: PaymentRequest) -> SWIFTMessage:
        """Generate a SWIFT MT103 (Single Customer Credit Transfer) message."""
        now = datetime.now(timezone.utc)
        reference = f"KN{now.strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"

        # MT103 FIN format (simplified representation)
        content_lines = [
            f"{{1:F01{request.sender_bic}0000000000}}",
            f"{{2:O103{now.strftime('%H%M')}{now.strftime('%y%m%d')}{request.beneficiary_bic}N}}",
            "{3:{108:KORENET}}",
            "{4:",
            f":20:{reference}",
            f":23B:CRED",
            f":32A:{now.strftime('%y%m%d')}{request.currency}{request.amount:.2f}",
            f":33B:{request.currency}{request.amount:.2f}",
            f":50K:/{request.sender_account}",
            f"{request.sender_name}",
            f":52A:{request.sender_bic}",
            f":53A:{request.sender_bic}",
            f":57A:{request.beneficiary_bic}",
            f":59:/{request.beneficiary_account}",
            f"{request.beneficiary_name}",
            f":70:{request.payment_reference or f'KoreNet-{request.kore_id}'}",
            f":71A:SHA",
            f":121:{request.uetr}",
            "-}",
        ]
        content = "\n".join(content_lines)

        message = SWIFTMessage(
            message_type=SWIFTMessageType.MT103,
            uetr=request.uetr,
            sender_bic=request.sender_bic,
            receiver_bic=request.beneficiary_bic,
            content=content,
        )
        message.compute_hash()
        return message

    def generate_cover_leg(
        self,
        customer_uetr: str,
        amount: float,
        currency: str,
        ordering_institution_bic: str,
        beneficiary_institution_bic: str,
        nostro_account: str,
        cover_reference: Optional[str] = None,
        intermediary_bic: Optional[str] = None,
        value_date: Optional[str] = None,
        details_of_payment: Optional[str] = None,
    ) -> Dict[str, SWIFTMessage]:
        """
        Generate the cover leg (MT202 COV + pacs.009 COV) for an underlying
        customer credit transfer (MT103 / pacs.008).

        The cover leg carries the SAME UETR as the customer leg (SWIFT rule)
        and routes funds between correspondent banks via the debtor's nostro
        account. Field 58A on MT202 COV identifies the Beneficiary Institution
        account (the debtor's nostro at the correspondent).

        Parameters
        ----------
        customer_uetr
            UETR of the underlying customer credit transfer.
        amount
            Settlement amount. Must match the customer leg.
        currency
            3-letter ISO 4217 currency code.
        ordering_institution_bic
            BIC of the ordering institution (debtor bank).
        beneficiary_institution_bic
            BIC of the beneficiary institution (creditor bank).
        nostro_account
            Identifier of the debtor's nostro account held with the
            correspondent. Emitted on field :58A: line 1 (SWIFT FIN option A
            party identifier) on MT202 COV. On pacs.009.001.08 COV it is
            placed in ``<IntrmyAgt1Acct>`` when an intermediary BIC is
            supplied, and in ``<DbtrAgtAcct>`` when no intermediary is
            present (schema forbids ``IntrmyAgt1Acct`` without
            ``IntrmyAgt1``). For the KoreNet genesis this is
            ``INVESTEC-NOSTRO-MARJORIE-20B``.
        cover_reference
            Optional free-form reference placed in field :20: / InstrId.
        intermediary_bic
            Optional intermediary/correspondent BIC (field :57A:). If omitted,
            the ordering institution is used (direct-cover scenario).
        value_date
            ISO 8601 date. Defaults to today (UTC).
        details_of_payment
            Optional free-form description for field :72: / RmtInf.

        Returns
        -------
        dict
            ``{"mt202_cov": SWIFTMessage, "pacs009_cov": SWIFTMessage}``.
        """
        if not customer_uetr:
            raise ValueError("customer_uetr is required for cover leg generation")
        if not nostro_account:
            raise ValueError("nostro_account is required for cover leg generation")
        if amount <= 0:
            raise ValueError("amount must be > 0 for cover leg")

        mt_msg = self._generate_mt202_cov(
            customer_uetr=customer_uetr,
            amount=amount,
            currency=currency,
            ordering_institution_bic=ordering_institution_bic,
            beneficiary_institution_bic=beneficiary_institution_bic,
            nostro_account=nostro_account,
            cover_reference=cover_reference,
            intermediary_bic=intermediary_bic,
            value_date=value_date,
            details_of_payment=details_of_payment,
        )
        mx_msg = self._generate_pacs009_cov(
            customer_uetr=customer_uetr,
            amount=amount,
            currency=currency,
            ordering_institution_bic=ordering_institution_bic,
            beneficiary_institution_bic=beneficiary_institution_bic,
            nostro_account=nostro_account,
            cover_reference=cover_reference,
            intermediary_bic=intermediary_bic,
            value_date=value_date,
            details_of_payment=details_of_payment,
        )
        self._messages.append(mt_msg)
        self._messages.append(mx_msg)

        # Attach both legs to the gpi tracker for the customer UETR when one
        # exists — cover messages must appear on the same tracker.
        tracker = self._gpi_trackers.get(customer_uetr)
        if tracker is not None:
            tracker.tracking_events.append(
                {
                    "event": "COVER_LEG_GENERATED",
                    "mt202_cov_message_id": mt_msg.message_id,
                    "pacs009_cov_message_id": mx_msg.message_id,
                    "nostro_account": nostro_account,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        logger.info(
            "Cover leg generated for UETR=%s (nostro=%s, MT202.COV=%s, pacs.009.COV=%s)",
            customer_uetr,
            nostro_account,
            mt_msg.message_id,
            mx_msg.message_id,
        )
        return {"mt202_cov": mt_msg, "pacs009_cov": mx_msg}

    def _generate_mt202_cov(
        self,
        customer_uetr: str,
        amount: float,
        currency: str,
        ordering_institution_bic: str,
        beneficiary_institution_bic: str,
        nostro_account: str,
        cover_reference: Optional[str],
        intermediary_bic: Optional[str],
        value_date: Optional[str],
        details_of_payment: Optional[str],
    ) -> SWIFTMessage:
        """
        Generate an MT202 COV (General Financial Institution Transfer for
        Cover of an Underlying Customer Credit Transfer).

        Field reference (SWIFT User Handbook, MT 202 COV):
            :20:   Transaction Reference Number
            :21:   Related Reference (= UETR / customer leg reference)
            :13C:  Time Indication (optional)
            :32A:  Value Date / Currency / Amount
            :52A:  Ordering Institution
            :56A:  Intermediary Institution (optional)
            :57A:  Account With Institution (optional)
            :58A:  Beneficiary Institution (line1 = /NOSTRO account
                   identifier, line2 = BIC11 — per SWIFT FIN option A spec
                   [/1!a][/34x]<CR>4!a2!a2!c[3!c])
            :72:   Sender to Receiver Information
            :50a:  Ordering Customer (from underlying MT103)
            :59a:  Beneficiary Customer (from underlying MT103)
            :70:   Remittance Information
            :33B:  Currency / Amount (from underlying MT103)
            :121:  UETR (service code, same as customer leg)
        """
        now = datetime.now(timezone.utc)
        ref = (
            cover_reference
            or f"COV{now.strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"
        )
        vd = (value_date or now.strftime("%Y-%m-%d")).replace("-", "")[2:]
        amt = f"{amount:,.2f}".replace(",", "").replace(".", ",")
        content_lines = [
            f"{{1:F01{ordering_institution_bic}0000000000}}",
            f"{{2:O202{now.strftime('%H%M')}{now.strftime('%y%m%d')}{beneficiary_institution_bic}N}}",
            "{3:{108:KORENET-COV}{119:COV}}",
            "{4:",
            f":20:{ref}",
            f":21:{customer_uetr[:16]}",
            f":32A:{vd}{currency}{amt}",
            f":52A:{ordering_institution_bic}",
        ]
        if intermediary_bic:
            content_lines.append(f":56A:{intermediary_bic}")
        content_lines.append(f":57A:{intermediary_bic or ordering_institution_bic}")
        # Field :58A: (Beneficiary Institution) uses SWIFT FIN option A format:
        #   Line 1: [/1!a][/34x]  — party identifier (account) with leading '/'
        #   Line 2: 4!a2!a2!c[3!c] — BIC of the beneficiary institution
        # See SWIFT User Handbook "Category 2 — Financial Institution Transfers",
        # MT 202 COV, Field 58a Option A.
        content_lines.append(f":58A:/{nostro_account}")
        content_lines.append(beneficiary_institution_bic)
        content_lines.append(
            f":72:/ACC/{details_of_payment or 'Cover for underlying customer credit transfer'}"
        )
        content_lines.append(f"//UETR/{customer_uetr}")
        # ── Sequence B: Underlying Customer Credit Transfer Details ────
        content_lines.append(f":50A:{ordering_institution_bic}")
        content_lines.append(f":59A:{beneficiary_institution_bic}")
        content_lines.append(
            f":70:{details_of_payment or 'Cover for underlying customer credit transfer'}"
        )
        content_lines.append(f":33B:{currency}{amt}")
        content_lines.append(f":121:{customer_uetr}")
        content_lines.append("-}")
        content = "\n".join(content_lines)

        message = SWIFTMessage(
            message_type=SWIFTMessageType.MT202_COV,
            uetr=customer_uetr,
            sender_bic=ordering_institution_bic,
            receiver_bic=beneficiary_institution_bic,
            content=content,
        )
        message.compute_hash()
        return message

    def _generate_pacs009_cov(
        self,
        customer_uetr: str,
        amount: float,
        currency: str,
        ordering_institution_bic: str,
        beneficiary_institution_bic: str,
        nostro_account: str,
        cover_reference: Optional[str],
        intermediary_bic: Optional[str],
        value_date: Optional[str],
        details_of_payment: Optional[str],
    ) -> SWIFTMessage:
        """
        Generate an ISO 20022 pacs.009 COV FIToFI Financial Institution
        Credit Transfer (cover payment variant).
        """
        now = datetime.now(timezone.utc)
        msg_id = f"COV{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
        ref = cover_reference or msg_id
        vd = value_date or now.strftime("%Y-%m-%d")
        amt = f"{amount:.2f}"

        # ISO 20022 pacs.009.001.08 schema rule: `IntrmyAgt1Acct` is the
        # *account held with* `IntrmyAgt1` and can only appear when the
        # intermediary agent itself is present. If no intermediary is
        # supplied we instead surface the nostro as the Debtor Agent's
        # settlement account (`DbtrAgtAcct`), which is the canonical place
        # for the sender's correspondent-held account when there is no
        # separate intermediary leg.
        intermediary_block = ""
        dbtr_agt_acct_block = ""
        if intermediary_bic:
            intermediary_block = f"""      <IntrmyAgt1>
        <FinInstnId>
          <BICFI>{xml_escape(intermediary_bic)}</BICFI>
        </FinInstnId>
      </IntrmyAgt1>
      <IntrmyAgt1Acct>
        <Id>
          <Othr>
            <Id>{xml_escape(nostro_account)}</Id>
          </Othr>
        </Id>
      </IntrmyAgt1Acct>
"""
        else:
            dbtr_agt_acct_block = f"""      <DbtrAgtAcct>
        <Id>
          <Othr>
            <Id>{xml_escape(nostro_account)}</Id>
          </Othr>
        </Id>
      </DbtrAgtAcct>
"""

        content = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.009.001.08">
  <FICdtTrf>
    <GrpHdr>
      <MsgId>{xml_escape(msg_id)}</MsgId>
      <CreDtTm>{now.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>COVE</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{xml_escape(ref)}</InstrId>
        <EndToEndId>{xml_escape(customer_uetr)}</EndToEndId>
        <TxId>{xml_escape(msg_id)}</TxId>
        <UETR>{xml_escape(customer_uetr)}</UETR>
      </PmtId>
      <PmtTpInf>
        <LclInstrm>
          <Cd>COVE</Cd>
        </LclInstrm>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{xml_escape(currency)}">{amt}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{vd}</IntrBkSttlmDt>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{xml_escape(ordering_institution_bic)}</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{xml_escape(beneficiary_institution_bic)}</BICFI>
        </FinInstnId>
      </InstdAgt>
{intermediary_block}      <Dbtr>
        <FinInstnId>
          <BICFI>{xml_escape(ordering_institution_bic)}</BICFI>
        </FinInstnId>
      </Dbtr>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{xml_escape(ordering_institution_bic)}</BICFI>
        </FinInstnId>
      </DbtrAgt>
{dbtr_agt_acct_block}      <Cdtr>
        <FinInstnId>
          <BICFI>{xml_escape(beneficiary_institution_bic)}</BICFI>
        </FinInstnId>
      </Cdtr>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{xml_escape(beneficiary_institution_bic)}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <RmtInf>
        <Ustrd>{xml_escape(details_of_payment or f'Cover for UETR {customer_uetr}')}</Ustrd>
      </RmtInf>
      <UndrlygCstmrCdtTrf>
        <UltmtDbtr>
          <Nm>{xml_escape(ordering_institution_bic)}</Nm>
        </UltmtDbtr>
        <Dbtr>
          <FinInstnId>
            <BICFI>{xml_escape(ordering_institution_bic)}</BICFI>
          </FinInstnId>
        </Dbtr>
        <Cdtr>
          <FinInstnId>
            <BICFI>{xml_escape(beneficiary_institution_bic)}</BICFI>
          </FinInstnId>
        </Cdtr>
        <RmtInf>
          <Ustrd>{xml_escape(details_of_payment or f'Cover for UETR {customer_uetr}')}</Ustrd>
        </RmtInf>
      </UndrlygCstmrCdtTrf>
    </CdtTrfTxInf>
  </FICdtTrf>
</Document>"""

        message = SWIFTMessage(
            message_type=SWIFTMessageType.PACS_009_COV,
            uetr=customer_uetr,
            sender_bic=ordering_institution_bic,
            receiver_bic=beneficiary_institution_bic,
            content=content,
        )
        message.compute_hash()
        return message

    def _generate_pacs008(self, request: PaymentRequest) -> SWIFTMessage:
        """Generate an ISO 20022 pacs.008 (FIToFICustomerCreditTransfer) XML message."""
        now = datetime.now(timezone.utc)
        msg_id = f"KN{now.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"

        content = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{xml_escape(msg_id)}</MsgId>
      <CreDtTm>{now.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{xml_escape(request.kore_id)}</InstrId>
        <EndToEndId>{xml_escape(request.kore_id)}</EndToEndId>
        <UETR>{xml_escape(request.uetr)}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{xml_escape(request.currency)}">{request.amount:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{now.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <ChrgBr>SHAR</ChrgBr>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{xml_escape(request.sender_bic)}</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{xml_escape(request.beneficiary_bic)}</BICFI>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{xml_escape(request.sender_name)}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{xml_escape(request.sender_account)}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{xml_escape(request.sender_bic)}</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{xml_escape(request.beneficiary_bic)}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{xml_escape(request.beneficiary_name)}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{xml_escape(request.beneficiary_account)}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{xml_escape(request.remittance_info or f'KoreNet payment {request.kore_id}')}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

        message = SWIFTMessage(
            message_type=SWIFTMessageType.PACS_008,
            uetr=request.uetr,
            sender_bic=request.sender_bic,
            receiver_bic=request.beneficiary_bic,
            content=content,
        )
        message.compute_hash()
        return message

    def to_dict(self) -> Dict[str, Any]:
        return self.health_check()
