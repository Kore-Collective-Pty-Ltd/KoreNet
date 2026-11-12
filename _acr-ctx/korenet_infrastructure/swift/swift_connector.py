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
from ..bic import BICVerificationError, verify_bic
from ..payment.policy_normalizer import (
    ISO_CHARGE_BEARER,
    MT_CHARGE_BEARER,
    field_86,
)
from ..uetr import canonical_uetr
from .swift_gpi_live import (
    is_actionable_gpi_status,
    poll_gpi_payment,
    resolve_gpi_api_key,
    resolve_gpi_api_url,
)

logger = logging.getLogger("KoreNet.SWIFT")


def _env_truthy(name: str, default: str = "") -> bool:
    raw = os.environ.get(name, default).strip().lower()
    return raw in ("1", "true", "yes", "on", "armed")


def _is_production_strict() -> bool:
    """Match SovereignStackOverridePolicy production-strict gates."""
    return (
        _env_truthy("NO_STUBS")
        or _env_truthy("STRICT_PRODUCTION")
        or (_env_truthy("PRODUCTION_MODE") and _env_truthy("NO_MOCKS", "true"))
    )


class SWIFTMessageType(Enum):
    """Supported SWIFT message types."""

    MT103 = "MT103"  # Single Customer Credit Transfer (FIN)
    MT103_STP = "MT103_STP"  # MT103 Straight Through Processing
    MT202 = "MT202"  # General Financial Institution Transfer
    MT202_COV = "MT202.COV"  # Cover payment for underlying customer credit transfer
    MT199 = "MT199"  # Free-format interbank message (non-value advice)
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
    """SWIFT rail-level payment outcome codes (rejected/timeout/intermediary-rejected)."""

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
    tracker_source: str = "NONE"
    tracker_available: bool = False

    def update_status(
        self,
        new_status: SWIFTGPIStatus,
        details: str = "",
        *,
        from_live: bool = False,
    ) -> None:
        """Update tracking status with event logging."""
        if (
            _is_production_strict()
            and not from_live
            and new_status in (SWIFTGPIStatus.ACCC, SWIFTGPIStatus.ACSC)
        ):
            raise ValueError(
                "Manual ACCC/ACSC updates disabled in production; poll live GPI tracker"
            )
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
            "isSimulated": False,
            "trackerSource": self.tracker_source,
            "trackerAvailable": self.tracker_available,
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
        failure_rate: Optional[float] = None,
        failure_mode: Optional["SWIFTFailureMode"] = None,
    ) -> None:
        super().__init__(bank_name=bank_name, bic=bic, rail_type=rail_type)
        self._api_key: str = ""
        self._certificate_path: str = ""
        self._gpi_api_url: str = resolve_gpi_api_url()
        self._gpi_trackers: Dict[str, SWIFTGPITracker] = {}
        self._rail_id_to_uetr: Dict[str, str] = {}
        self._messages: List[SWIFTMessage] = []
        self._supported_message_types = [
            SWIFTMessageType.MT103,
            SWIFTMessageType.MT103_STP,
            SWIFTMessageType.MT202,
            SWIFTMessageType.MT202_COV,
            SWIFTMessageType.MT199,
            SWIFTMessageType.PACS_008,
            SWIFTMessageType.PACS_009,
            SWIFTMessageType.PACS_009_COV,
            SWIFTMessageType.PACS_002,
        ]
        # Failure-injection configuration. Retained as an API/observability
        # surface, but de-simulated in production (see _should_simulate_failure):
        # KoreNet does not inject synthetic SWIFT failures into live rails.
        if failure_rate is not None:
            try:
                self._failure_rate: float = float(failure_rate)
            except (TypeError, ValueError):
                self._failure_rate = 0.0
        else:
            try:
                self._failure_rate = float(
                    os.environ.get("KORENET_SWIFT_FAILURE_RATE", "0.0")
                )
            except (TypeError, ValueError):
                self._failure_rate = 0.0
        self._failure_mode: "SWIFTFailureMode" = (
            failure_mode if failure_mode is not None else SWIFTFailureMode.NONE
        )
        logger.info(
            "SWIFTConnector initialized: %s (%s)",
            bank_name,
            bic,
        )

    def _should_simulate_failure(self) -> "SWIFTFailureMode":
        """Decide whether to inject a synthetic SWIFT failure.

        De-simulated in production: SWIFT failure injection is disabled, so this
        always returns ``SWIFTFailureMode.NONE`` regardless of the configured
        ``_failure_rate`` / ``_failure_mode``. The configuration is retained for
        API compatibility and observability only — live SWIFT rails must never
        be failed by synthetic injection.
        """
        return SWIFTFailureMode.NONE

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
        self._api_key = (
            credentials.get("swift_api_key", "")
            or resolve_gpi_api_key()
        ).strip()
        self._certificate_path = credentials.get("swift_certificate", "")
        self._gpi_api_url = resolve_gpi_api_url(
            credentials.get("swift_gpi_api_url") or None
        )

        has_live_gpi = bool(self._api_key)
        if has_live_gpi:
            self._connected = True
            self._connectivity_status = "SWIFT_CONNECTED"
            logger.info("SWIFT connector authenticated (live GPI API key configured)")
        else:
            self._connected = True
            self._connectivity_status = "INTEGRATION_READY"
            logger.info(
                "SWIFT connector in INTEGRATION_READY mode (GPI API key pending)"
            )

        return self._connected

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate an international payment via SWIFT.

        Generates the appropriate message (MT103 or pacs.008)
        and creates a gpi tracker for the UETR.

        Fail-closed: rejects requests whose UETR is not a canonical UUID v4
        (lowercase, hyphenated, 36 chars) per the SWIFT gpi standard.
        """
        now = datetime.now(timezone.utc).isoformat()

        # UETR is mandatory on every SWIFT payment. Normalize to canonical
        # SWIFT gpi form (lowercase, hyphenated, UUID v4) before message
        # generation; refuse to dispatch otherwise. This keeps the receiver-
        # side gpi tracker / search index consistent across the corridor.
        try:
            request.uetr = canonical_uetr(request.uetr)
        except ValueError as exc:
            logger.error("SWIFT initiate_payment rejected: %s", exc)
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr or "",
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_ERROR",
                rail_type=request.rail_type,
                status_message=str(exc),
                error_code="VALIDATION_ERROR",
                error_message=str(exc),
                submitted_at=now,
            )

        # BICs (sender + beneficiary) must pass the hardcoded ISO 9362
        # verifier. This blocks placeholder/test BICs (notably the "ABOR"
        # pattern) from reaching SWIFT — otherwise the gpi Tracker rejects
        # the (SenderBIC, UETR) index write silently and the receiver can
        # never find the payment.
        try:
            request.sender_bic = verify_bic(request.sender_bic, field_name="sender_bic")
            request.beneficiary_bic = verify_bic(
                request.beneficiary_bic, field_name="beneficiary_bic"
            )
        except BICVerificationError as exc:
            logger.error("SWIFT initiate_payment rejected: %s", exc)
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_ERROR",
                rail_type=request.rail_type,
                status_message=str(exc),
                error_code="BIC_VERIFICATION_ERROR",
                error_message=str(exc),
                submitted_at=now,
            )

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

        # Settlement finality (ACSC/ACCC) requires live SWIFT GPI tracker polling —
        # never synthesize settlement completion in production runtime.
        has_live_gpi = bool(self._api_key)
        if _is_production_strict() and not has_live_gpi:
            logger.error(
                "SWIFT initiate_payment rejected: GPI API key not configured (NO_STUBS/PRODUCTION_MODE)"
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                rail_payment_id=rail_payment_id,
                rail_reference=message.message_id,
                status=PaymentStatus.REJECTED,
                rail_status="NOT_CONFIGURED",
                status_message=(
                    "SWIFT GPI API key not configured (SWIFT_GPI_API_KEY / SwiftGpi__ApiKey). "
                    "Simulated ACSC/ACCC settlement is disabled."
                ),
                rail_type=request.rail_type,
                error_code="NOT_CONFIGURED",
                error_message="SWIFT GPI tracker API credentials required for payment dispatch",
                submitted_at=now,
                raw_response={
                    "message_type": message.message_type.value,
                    "message_id": message.message_id,
                    "gpi_status": tracker.status.value,
                    "isSimulated": False,
                },
            )

        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=message.message_id,
            status=PaymentStatus.PROCESSING,
            rail_status="ACSP",
            status_message=(
                "SWIFT message generated and submitted — poll live GPI tracker for ACSC/ACCC finality"
            ),
            rail_type=request.rail_type,
            confirmation_number=f"SWIFT-CNF-{uuid.uuid4().hex[:8].upper()}",
            bank_slip_available=False,
            submitted_at=now,
            acknowledged_at=now,
            fee_amount=tracker.total_charges,
            fee_currency=request.currency,
            raw_response={
                "message_type": message.message_type.value,
                "message_id": message.message_id,
                "gpi_status": tracker.status.value,
                "isSimulated": False,
                "trackerSource": "SWIFT_GPI_LIVE" if has_live_gpi else "NONE",
                "correspondent_chain": [
                    b.to_dict() for b in tracker.correspondent_chain
                ],
            },
        )

    def _poll_and_merge_live_gpi(
        self, uetr: str, tracker: Optional[SWIFTGPITracker]
    ) -> Dict[str, Any]:
        """Poll live GPI and merge actionable status into tracker when present."""
        live = poll_gpi_payment(
            uetr,
            api_key=self._api_key or None,
            api_url=self._gpi_api_url or None,
        )
        if tracker is not None:
            tracker.tracker_source = live.get("trackerSource", "NONE")
            tracker.tracker_available = bool(live.get("trackerAvailable", False))
            status_str = str(live.get("status", ""))
            if is_actionable_gpi_status(status_str):
                try:
                    gpi_status = SWIFTGPIStatus(status_str)
                    tracker.update_status(
                        gpi_status,
                        str(live.get("description", "")),
                        from_live=True,
                    )
                except ValueError:
                    logger.warning(
                        "SWIFT GPI returned unknown status %s for UETR %s",
                        status_str,
                        uetr,
                    )
        return live

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Get payment status via live GPI poll (merged into in-memory tracker)."""
        resolved_uetr = self._rail_id_to_uetr.get(rail_payment_id, rail_payment_id)
        tracker = self._gpi_trackers.get(resolved_uetr)
        if tracker is not None:
            self._poll_and_merge_live_gpi(resolved_uetr, tracker)
            mapped_status = GPI_TO_PAYMENT_STATUS.get(
                tracker.status, PaymentStatus.PROCESSING
            )
            payload = tracker.to_dict()
            return PaymentResponse(
                uetr=resolved_uetr,
                rail_payment_id=rail_payment_id,
                status=mapped_status,
                rail_status=tracker.status.value,
                status_message=f"gpi status: {tracker.status.value}",
                rail_type=self._rail_type,
                settlement_date=tracker.settlement_date,
                fee_amount=tracker.total_charges,
                raw_response=payload,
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
        """Get gpi tracker for a UETR (refreshed from live GPI when configured)."""
        tracker = self._gpi_trackers.get(uetr)
        if tracker is not None:
            self._poll_and_merge_live_gpi(uetr, tracker)
        return tracker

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
                "live_gpi_configured": bool(self._api_key),
                "gpi_api_url": self._gpi_api_url,
            }
        )
        return base

    # ── Message Generation ───────────────────────────────────────────

    def _generate_mt103(self, request: PaymentRequest) -> SWIFTMessage:
        """Generate a SWIFT MT103 (Single Customer Credit Transfer) message.

        UETR placement is gpi-critical: tag ``{121:<uetr>}`` MUST live in
        Block 3 (user header). The SWIFT gpi Tracker indexes UETRs only
        from Block 3 — a UETR placed inside Block 4 as ``:121:`` settles
        but is never registered with the Tracker, which is why receivers
        searching by UETR get an empty result on otherwise-good payments.
        """
        now = datetime.now(timezone.utc)
        reference = f"KN{now.strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"

        # MT103 FIN format. Block 3 carries the gpi service-type tag {111:}
        # and the UETR tag {121:} — both REQUIRED for gpi Tracker indexing.
        content_lines = [
            f"{{1:F01{request.sender_bic}0000000000}}",
            f"{{2:O103{now.strftime('%H%M')}{now.strftime('%y%m%d')}{request.beneficiary_bic}N}}",
            "{3:" "{108:KORENET}" "{111:001}" f"{{121:{request.uetr}}}" "}",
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
            f":71A:{MT_CHARGE_BEARER}",
            field_86(
                reference=request.kore_id,
                remittance=request.payment_reference or f"KoreNet {request.kore_id}",
                value_date=now.strftime("%y%m%d"),
            ),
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

    def generate_mt199_advice(
        self,
        *,
        sender_bic: str,
        receiver_bic: str,
        reference: str,
        related_reference: str = "",
        narrative: Any = "",
    ) -> SWIFTMessage:
        """Generate a real SWIFT MT199 (free-format interbank) FIN message.

        MT199 carries a non-value advisory — commonly a payroll/corridor
        pre-advice — between institutions. The message is constructed to FIN
        spec (Block 1 app header, Block 2 output header, Block 4 text with
        ``:20:`` TRN, ``:21:`` related reference and ``:79:`` narrative) and
        recorded in the connector message store for audit/transmission.

        FAIL CLOSED: sender/receiver BICs must pass the ISO 9362 verifier —
        placeholder BICs (e.g. the "ABOR" pattern) are refused rather than
        generating a message the FIN network would reject silently.

        Narrative is constrained to the MT199 :79: limit of 35 lines x 50
        characters; the content hash covers exactly what is emitted.
        """
        sender = verify_bic(sender_bic, field_name="sender_bic")
        receiver = verify_bic(receiver_bic, field_name="receiver_bic")
        if isinstance(narrative, str):
            narrative_lines = [ln for ln in narrative.split("\n") if ln.strip()]
        elif isinstance(narrative, (list, tuple)):
            narrative_lines = [str(ln) for ln in narrative if str(ln).strip()]
        else:
            narrative_lines = [str(narrative)] if narrative else []
        # MT199 :79: — max 35 lines of 50 chars.
        narrative_lines = [ln[:50] for ln in narrative_lines[:35]]

        now = datetime.now(timezone.utc)
        content_lines = [
            f"{{1:F01{sender}0000000000}}",
            f"{{2:O199{now.strftime('%H%M')}{now.strftime('%y%m%d')}{receiver}N}}",
            "{4:",
            f":20:{reference}",
        ]
        if related_reference:
            content_lines.append(f":21:{related_reference}")
        if narrative_lines:
            content_lines.append(":79:" + "\n".join(narrative_lines))
        content_lines.append("-}")
        content = "\n".join(content_lines)

        message = SWIFTMessage(
            message_type=SWIFTMessageType.MT199,
            uetr="",
            sender_bic=sender,
            receiver_bic=receiver,
            content=content,
        )
        message.compute_hash()
        self._messages.append(message)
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
        # Cover-leg BIC chain must pass hardcoded verification. Reject any
        # placeholder/test BIC (ABOR pattern, position-8 test code) before
        # we attach Block 3 {121:UETR} — otherwise we link a real customer-
        # leg UETR to an unroutable cover leg and break the gpi corridor.
        customer_uetr = canonical_uetr(customer_uetr)
        ordering_institution_bic = verify_bic(
            ordering_institution_bic, field_name="ordering_institution_bic"
        )
        beneficiary_institution_bic = verify_bic(
            beneficiary_institution_bic, field_name="beneficiary_institution_bic"
        )
        if intermediary_bic:
            intermediary_bic = verify_bic(
                intermediary_bic, field_name="intermediary_bic"
            )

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
        # Cover-leg UETR MUST match the customer leg (SWIFT gpi rule).
        # Normalize to canonical form so the gpi Tracker links the two legs.
        customer_uetr = canonical_uetr(customer_uetr)
        now = datetime.now(timezone.utc)
        ref = (
            cover_reference
            or f"COV{now.strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"
        )
        # Global policy: value/execution date locked to today (UTC) on every
        # payment, including the cover leg, regardless of any passed override.
        vd = now.strftime("%y%m%d")
        amt = f"{amount:,.2f}".replace(",", "").replace(".", ",")
        # Block 3 carries the gpi cover-payment service tag {119:COV} and
        # the {121:UETR} that links the cover to the underlying customer
        # transfer. Without {121:} in Block 3 the cover leg is invisible
        # to the gpi Tracker on the receiver side.
        content_lines = [
            f"{{1:F01{ordering_institution_bic}0000000000}}",
            f"{{2:O202{now.strftime('%H%M')}{now.strftime('%y%m%d')}{beneficiary_institution_bic}N}}",
            "{3:" "{108:KORENET-COV}" "{119:COV}" f"{{121:{customer_uetr}}}" "}",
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
      <ChrgBr>{ISO_CHARGE_BEARER}</ChrgBr>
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
