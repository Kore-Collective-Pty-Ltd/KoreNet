"""
KoreNet Banking Rail - Base Classes and Interfaces

Defines the core abstractions for all banking rail connectors:
- BankingRailConnector: Abstract base for all rail implementations
- PaymentRequest/PaymentResponse: Standard payment message types
- PaymentStatus: Canonical payment status tracking
- SlipCapture: Bank confirmation slip artifact
"""

import contextvars
import functools
import hashlib
import logging
import os
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.BankingRails")


class StatementRetrievalUnavailableError(NotImplementedError):
    """Fail-closed: statement retrieval is unavailable for this connector.

    Raised when a connector has no statement channel wired (base class) or
    when the required bank credentials/configuration are absent (concrete
    connector). Subclasses ``NotImplementedError`` deliberately: the ledger
    puller treats ``NotImplementedError`` as the explicit capability-skip
    signal, so this stays catchable by that path while giving callers a
    typed, self-describing error name. Never surfaces as an empty statement.
    """


class BankingRailType(Enum):
    """Supported banking rail types for South Africa and international."""

    # South Africa domestic
    PASA_EFT = "PASA_EFT"  # PASA Electronic Funds Transfer (T+1/T+2)
    PASA_EFT_SAMEDAY = "PASA_EFT_SAMEDAY"  # PASA Same-Day EFT
    PAYSHAP = "PAYSHAP"  # PayShap real-time (low-value, R3000 limit)
    RTC = "RTC"  # BankservAfrica Real-Time Clearing (sub-R5m)
    SAMOS_RTGS = "SAMOS_RTGS"  # SARB SAMOS RTGS (real-time, high-value)
    DEBICHECK = "DEBICHECK"  # Authenticated debit orders

    # Open Banking
    OPEN_BANKING_SA = "OPEN_BANKING_SA"  # SA Open Banking (Stitch, TymeBank API)
    OPEN_BANKING_PSD2 = "OPEN_BANKING_PSD2"  # PSD2 Open Banking (EU/UK)

    # International
    SWIFT_GPI = "SWIFT_GPI"  # SWIFT gpi (cross-border)
    SWIFT_MT103 = "SWIFT_MT103"  # SWIFT MT103 single customer credit
    SWIFT_PACS008 = "SWIFT_PACS008"  # ISO 20022 pacs.008

    # United States
    ACH = "ACH"  # Automated Clearing House (US domestic)
    FEDWIRE = "FEDWIRE"  # Fedwire Funds Service (US RTGS)
    CHIPS = "CHIPS"  # Clearing House Interbank Payments (US large-value)

    # Canada
    LYNX = "LYNX"  # Bank of Canada Lynx high-value RTGS (ex-LVTS)
    ACSS = "ACSS"  # Automated Clearing Settlement System (retail batch)
    INTERAC = "INTERAC"  # Interac e-Transfer (real-time retail)

    # Europe
    SEPA_SCT = "SEPA_SCT"  # SEPA Credit Transfer (EU/EEA)
    SEPA_INST = "SEPA_INST"  # SEPA Instant Credit Transfer
    TARGET2 = "TARGET2"  # Trans-European RTGS

    # United Kingdom
    BACS = "BACS"  # Bankers' Automated Clearing Services (UK)
    CHAPS = "CHAPS"  # Clearing House Automated Payment System (UK RTGS)
    FPS = "FPS"  # Faster Payments Service (UK real-time)

    # Middle East
    UAEFTS = "UAEFTS"  # UAE Funds Transfer System
    IPP = "IPP"  # UAE Instant Payment Platform

    # Payment providers (non-bank rails)
    AKOPAY = "AKOPAY"  # AkoPay external payment provider rail

    # Crypto
    USDT_TRC20 = "USDT_TRC20"  # USDT on Tron
    USDT_ERC20 = "USDT_ERC20"  # USDT on Ethereum
    USDC_ERC20 = "USDC_ERC20"  # USDC on Ethereum
    BTC_ONCHAIN = "BTC_ONCHAIN"  # Bitcoin on-chain
    ETH_ONCHAIN = "ETH_ONCHAIN"  # Ethereum on-chain
    BNB_BSC = "BNB_BSC"  # BNB on Binance Smart Chain
    SOL_ONCHAIN = "SOL_ONCHAIN"  # Solana on-chain

    @property
    def is_domestic_sa(self) -> bool:
        return self in (
            BankingRailType.PASA_EFT,
            BankingRailType.PASA_EFT_SAMEDAY,
            BankingRailType.PAYSHAP,
            BankingRailType.SAMOS_RTGS,
            BankingRailType.DEBICHECK,
            BankingRailType.OPEN_BANKING_SA,
        )

    @property
    def is_domestic_us(self) -> bool:
        return self in (
            BankingRailType.ACH,
            BankingRailType.FEDWIRE,
            BankingRailType.CHIPS,
        )

    @property
    def is_domestic_uk(self) -> bool:
        return self in (
            BankingRailType.BACS,
            BankingRailType.CHAPS,
            BankingRailType.FPS,
        )

    @property
    def is_domestic_eu(self) -> bool:
        return self in (
            BankingRailType.SEPA_SCT,
            BankingRailType.SEPA_INST,
            BankingRailType.TARGET2,
        )

    @property
    def is_crypto(self) -> bool:
        return self in (
            BankingRailType.USDT_TRC20,
            BankingRailType.USDT_ERC20,
            BankingRailType.USDC_ERC20,
            BankingRailType.BTC_ONCHAIN,
            BankingRailType.ETH_ONCHAIN,
            BankingRailType.BNB_BSC,
            BankingRailType.SOL_ONCHAIN,
        )

    @property
    def is_realtime(self) -> bool:
        return self in (
            BankingRailType.PAYSHAP,
            BankingRailType.SAMOS_RTGS,
            BankingRailType.FEDWIRE,
            BankingRailType.CHAPS,
            BankingRailType.FPS,
            BankingRailType.SEPA_INST,
            BankingRailType.TARGET2,
            BankingRailType.UAEFTS,
            BankingRailType.IPP,
        )

    @property
    def settlement_cycle(self) -> str:
        cycles = {
            BankingRailType.PASA_EFT: "T+1",
            BankingRailType.PASA_EFT_SAMEDAY: "T+0",
            BankingRailType.PAYSHAP: "T+0 (instant)",
            BankingRailType.SAMOS_RTGS: "T+0 (real-time)",
            BankingRailType.DEBICHECK: "T+1",
            BankingRailType.OPEN_BANKING_SA: "T+0",
            BankingRailType.OPEN_BANKING_PSD2: "T+0",
            BankingRailType.SWIFT_GPI: "T+0 to T+2",
            BankingRailType.SWIFT_MT103: "T+1 to T+3",
            BankingRailType.SWIFT_PACS008: "T+0 to T+1",
            BankingRailType.ACH: "T+1 to T+2",
            BankingRailType.FEDWIRE: "T+0 (real-time)",
            BankingRailType.CHIPS: "T+0 (same-day)",
            BankingRailType.SEPA_SCT: "T+1",
            BankingRailType.SEPA_INST: "T+0 (instant)",
            BankingRailType.TARGET2: "T+0 (real-time)",
            BankingRailType.BACS: "T+3",
            BankingRailType.CHAPS: "T+0 (real-time)",
            BankingRailType.FPS: "T+0 (instant)",
            BankingRailType.UAEFTS: "T+0 (real-time)",
            BankingRailType.IPP: "T+0 (instant)",
            BankingRailType.USDT_TRC20: "T+0 (blockchain)",
            BankingRailType.USDT_ERC20: "T+0 (blockchain)",
            BankingRailType.USDC_ERC20: "T+0 (blockchain)",
            BankingRailType.BTC_ONCHAIN: "T+0 (blockchain, ~10min)",
            BankingRailType.ETH_ONCHAIN: "T+0 (blockchain, ~12s)",
            BankingRailType.BNB_BSC: "T+0 (blockchain, ~3s)",
            BankingRailType.SOL_ONCHAIN: "T+0 (blockchain, ~0.4s)",
        }
        return cycles.get(self, "UNKNOWN")


class PaymentStatus(Enum):
    """Canonical payment status across all rails."""

    CREATED = "CREATED"
    VALIDATING = "VALIDATING"
    AUTHORIZED = "AUTHORIZED"
    SUBMITTED = "SUBMITTED"
    DISPATCHED = "DISPATCHED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    PROCESSING = "PROCESSING"
    SETTLING = "SETTLING"
    SETTLED = "SETTLED"
    CONFIRMED = "CONFIRMED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    TIMEOUT = "TIMEOUT"


@dataclass
class PaymentRequest:
    """Standard payment request for any banking rail."""

    # Transaction identifiers
    kore_id: str
    uetr: str
    idempotency_key: str = field(default_factory=lambda: str(uuid.uuid4()))

    # Sender details
    sender_name: str = ""
    sender_account: str = ""
    sender_bic: str = ""
    sender_branch: str = ""
    sender_bank: str = ""

    # Beneficiary details
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_bic: str = ""
    beneficiary_branch: str = ""
    beneficiary_bank: str = ""
    beneficiary_account_type: str = "Current Account"

    # Payment details
    amount: float = 0.0
    currency: str = "ZAR"
    payment_reference: str = ""
    remittance_info: str = ""

    # Rail selection
    rail_type: BankingRailType = BankingRailType.PASA_EFT
    urgency: str = "normal"  # normal, urgent, express

    # Auth
    auth_token: str = ""
    certificate_path: str = ""

    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    # Per-transaction rail transport override: direct | agent-node | hybrid.
    # Empty means "use the dispatcher policy" (KORENET_RAIL_TRANSPORT).
    transport: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "idempotency_key": self.idempotency_key,
            "sender": {
                "name": self.sender_name,
                "account": self.sender_account,
                "bic": self.sender_bic,
                "branch": self.sender_branch,
                "bank": self.sender_bank,
            },
            "beneficiary": {
                "name": self.beneficiary_name,
                "account": self.beneficiary_account,
                "bic": self.beneficiary_bic,
                "branch": self.beneficiary_branch,
                "bank": self.beneficiary_bank,
                "account_type": self.beneficiary_account_type,
            },
            "amount": self.amount,
            "currency": self.currency,
            "payment_reference": self.payment_reference,
            "remittance_info": self.remittance_info,
            "rail_type": self.rail_type.value,
            "urgency": self.urgency,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "transport": self.transport,
        }


@dataclass
class PaymentResponse:
    """Standard payment response from any banking rail."""

    # Identifiers
    kore_id: str = ""
    uetr: str = ""
    rail_payment_id: str = ""  # Bank-specific payment ID
    rail_reference: str = ""  # Bank-specific reference number

    # Status
    status: PaymentStatus = PaymentStatus.CREATED
    rail_status: str = ""  # Raw status from the rail
    status_message: str = ""

    # Settlement
    rail_type: BankingRailType = BankingRailType.PASA_EFT
    transport: str = ""  # actual transport used: direct | agent-node | ...
    settlement_date: str = ""
    settlement_reference: str = ""
    sarb_reference: str = ""  # SARB/SAMOS reference for RTGS

    # Confirmation
    confirmation_number: str = ""
    bank_slip_available: bool = False

    # Timestamps
    submitted_at: str = ""
    acknowledged_at: str = ""
    settled_at: str = ""

    # Fees
    fee_amount: float = 0.0
    fee_currency: str = "ZAR"

    # Raw response
    raw_response: Dict[str, Any] = field(default_factory=dict)

    # Errors
    error_code: str = ""
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "rail_payment_id": self.rail_payment_id,
            "rail_reference": self.rail_reference,
            "status": self.status.value,
            "rail_status": self.rail_status,
            "status_message": self.status_message,
            "rail_type": self.rail_type.value,
            "transport": self.transport,
            "settlement_date": self.settlement_date,
            "settlement_reference": self.settlement_reference,
            "sarb_reference": self.sarb_reference,
            "confirmation_number": self.confirmation_number,
            "bank_slip_available": self.bank_slip_available,
            "submitted_at": self.submitted_at,
            "acknowledged_at": self.acknowledged_at,
            "settled_at": self.settled_at,
            "fee_amount": self.fee_amount,
            "fee_currency": self.fee_currency,
            "error_code": self.error_code,
            "error_message": self.error_message,
        }


@dataclass
class SlipCapture:
    """Bank confirmation slip artifact."""

    slip_id: str = field(
        default_factory=lambda: f"SLIP-{uuid.uuid4().hex[:12].upper()}"
    )
    kore_id: str = ""
    uetr: str = ""

    # Slip details
    slip_type: str = ""  # EFT_CONFIRMATION, RTGS_CONFIRMATION, PAYSHAP_RECEIPT, etc.
    bank_name: str = ""
    confirmation_number: str = ""
    reference_number: str = ""

    # Content
    content_type: str = (
        "application/json"  # application/json, application/pdf, text/plain
    )
    content_hash: str = ""
    artifact_path: str = ""
    raw_data: Dict[str, Any] = field(default_factory=dict)

    # Metadata
    captured_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    capture_method: str = ""  # API, SCREEN_CAPTURE, WEBHOOK, MANUAL

    def compute_hash(self) -> str:
        """Compute SHA-256 hash of slip content for immutability."""
        import json as json_mod

        content = json_mod.dumps(self.raw_data, sort_keys=True, default=str)
        self.content_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.content_hash

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slip_id": self.slip_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "slip_type": self.slip_type,
            "bank_name": self.bank_name,
            "confirmation_number": self.confirmation_number,
            "reference_number": self.reference_number,
            "content_type": self.content_type,
            "content_hash": self.content_hash,
            "artifact_path": self.artifact_path,
            "captured_at": self.captured_at,
            "capture_method": self.capture_method,
        }


# ---------------------------------------------------------------------------
# Durable per-leg payment idempotency for connector-level dispatch
# (W12-BANKING-RAILS)
#
# ``RailDispatcher.dispatch_payment`` claims a leg before calling
# ``connector.initiate_payment`` (W10-INFRA-ORCH), but connectors are also
# reachable directly — ``dispatcher.get_connector(bic).initiate_payment()``,
# Scripts rail dispatchers, the sovereign payout adapter. This wrapper gives
# EVERY concrete connector the same durable ``(payment_id, instruction_hash)``
# claim so a direct double-call, a caller retry, or an internal re-entry can
# never produce a second bank submission.
#
# Identity doctrine (mirrors W10):
#   * ``payment_id`` = stable economic identity only — UETR / kore_id, else a
#     hash of sender/beneficiary accounts+BICs, amount, currency, references
#     and rail. Generated ids (``idempotency_key`` UUID, ``rail_payment_id``),
#     timestamps and metadata are NEVER part of it.
#   * Namespaced ``RDC:`` so connector claims never collide with the
#     dispatcher's ``RDP:`` records for the same payment.
#   * Re-entrant: a connector delegating via ``super().initiate_payment()``
#     (StandardBank / Stanlib / ABN Amro) claims once at the outermost frame.
#   * Outcomes: explicit rejection -> ``rejected`` (safe retry); rail-accepted
#     statuses -> ``acknowledged``; everything else (transport errors, 5xx,
#     ambiguous statuses, unexpected exceptions) -> ``indeterminate`` — never
#     auto-resubmit.
# ---------------------------------------------------------------------------

# Set while a wrapped initiate_payment is executing so nested super() calls
# do not double-claim the same leg.
_RAIL_INITIATE_ACTIVE: contextvars.ContextVar = contextvars.ContextVar(
    "korenet_rail_initiate_active", default=False
)

_IDEM = None
_IDEM_LOADED = False

# PaymentResponse.status values that mean the rail ACCEPTED the instruction.
# Anything else after a completed exchange is ambiguous -> indeterminate.
_RAIL_ACCEPTED_STATUSES = frozenset(
    {
        "CREATED",
        "VALIDATING",
        "AUTHORIZED",
        "SUBMITTED",
        "DISPATCHED",
        "ACKNOWLEDGED",
        "PROCESSING",
        "SETTLING",
        "SETTLED",
        "CONFIRMED",
        "COMPLETED",
    }
)


def _connector_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception:  # noqa: BLE001 - try package-relative fallback
        try:
            from ..payment import idempotency as _idem_mod  # type: ignore

            _IDEM = _idem_mod
        except Exception as exc:  # noqa: BLE001
            logger.warning("payment idempotency helpers unavailable: %s", exc)
            _IDEM = None
    return _IDEM


def _rail_enum_value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _request_amount_str(request: Any) -> str:
    try:
        return f"{float(getattr(request, 'amount', 0.0) or 0.0):.2f}"
    except (TypeError, ValueError):
        return str(getattr(request, "amount", "") or "")


def _connector_leg_payment_id(connector: "BankingRailConnector", request: Any) -> str:
    """Stable economic identity for a connector-level dispatch leg."""
    uetr = str(getattr(request, "uetr", "") or "").strip()
    kore_id = str(getattr(request, "kore_id", "") or "").strip()
    if uetr or kore_id:
        return f"RDC:{uetr or kore_id}"
    eco = "|".join(
        [
            str(getattr(connector, "bic", "") or getattr(connector, "_bic", "") or ""),
            str(getattr(request, "sender_bic", "") or ""),
            str(getattr(request, "beneficiary_bic", "") or ""),
            str(getattr(request, "sender_account", "") or ""),
            str(getattr(request, "beneficiary_account", "") or ""),
            str(getattr(request, "beneficiary_name", "") or ""),
            _request_amount_str(request),
            str(getattr(request, "currency", "") or ""),
            str(getattr(request, "payment_reference", "") or ""),
            str(getattr(request, "remittance_info", "") or ""),
            _rail_enum_value(getattr(request, "rail_type", "")),
            str(getattr(request, "urgency", "") or ""),
        ]
    )
    return "RDC-ECO:" + hashlib.sha256(eco.encode("utf-8")).hexdigest()[:24]


def _connector_leg_instruction(connector: Any, request: Any) -> Dict[str, Any]:
    """Full economic content claimed for the leg — any mutation fails closed."""
    return {
        "rail": f"banking_rails.connector:{type(connector).__name__}",
        "rail_type": _rail_enum_value(getattr(request, "rail_type", "")),
        "bic": str(
            getattr(connector, "bic", "") or getattr(connector, "_bic", "") or ""
        ),
        "sender_bic": str(getattr(request, "sender_bic", "") or ""),
        "sender_account": str(getattr(request, "sender_account", "") or ""),
        "sender_name": str(getattr(request, "sender_name", "") or ""),
        "beneficiary_bic": str(getattr(request, "beneficiary_bic", "") or ""),
        "beneficiary_account": str(getattr(request, "beneficiary_account", "") or ""),
        "beneficiary_name": str(getattr(request, "beneficiary_name", "") or ""),
        "beneficiary_branch": str(getattr(request, "beneficiary_branch", "") or ""),
        "amount": _request_amount_str(request),
        "currency": str(getattr(request, "currency", "") or ""),
        "payment_reference": str(getattr(request, "payment_reference", "") or ""),
        "remittance_info": str(getattr(request, "remittance_info", "") or ""),
        "urgency": str(getattr(request, "urgency", "") or ""),
    }


def _connector_refusal_response(
    request: Any,
    rail_status: str,
    status_message: str,
    error_code: str,
    error_message: str,
) -> "PaymentResponse":
    """Fail-closed PaymentResponse for a blocked connector dispatch."""
    rail = getattr(request, "rail_type", None)
    return PaymentResponse(
        kore_id=str(getattr(request, "kore_id", "") or ""),
        uetr=str(getattr(request, "uetr", "") or ""),
        status=PaymentStatus.FAILED,
        rail_status=rail_status,
        status_message=status_message,
        error_code=error_code,
        error_message=error_message,
        rail_type=(
            rail if isinstance(rail, BankingRailType) else BankingRailType.PASA_EFT
        ),
    )


def _guarded_connector_initiate(
    connector: "BankingRailConnector",
    impl: Any,
    request: Any,
    args: tuple,
    kwargs: Dict[str, Any],
) -> "PaymentResponse":
    """Claim -> dispatch -> finish around a connector's initiate_payment."""
    if _RAIL_INITIATE_ACTIVE.get():
        # Nested delegation via super().initiate_payment — the outermost
        # frame already holds the durable claim for this economic leg.
        return impl(connector, request, *args, **kwargs)

    idem = _connector_idempotency()
    if idem is None:
        return _connector_refusal_response(
            request,
            "IDEMPOTENCY_GUARD_UNAVAILABLE",
            "Durable payment idempotency guard unavailable; refusing dispatch",
            "IDEMPOTENCY_UNAVAILABLE",
            "payment_idempotency module could not be loaded (Scripts/ absent or opted out)",
        )

    payment_id = _connector_leg_payment_id(connector, request)
    instruction = _connector_leg_instruction(connector, request)
    guard = idem.new_payment_guard()
    claim, claim_err = idem.claim_or_none(
        guard, payment_id, instruction, channel="rail_connector"
    )
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = getattr(claim, "status", "error") if claim is not None else "error"
        detail = (
            (getattr(claim, "detail", "") or claim_err or "")
            if claim is not None
            else (claim_err or "")
        )
        return _connector_refusal_response(
            request,
            f"IDEMPOTENT_{str(cstatus).upper()}",
            f"Payment leg {payment_id} not dispatched: {detail}",
            "IDEMPOTENT_BLOCKED",
            f"claim status={cstatus} {detail}",
        )

    token = _RAIL_INITIATE_ACTIVE.set(True)
    try:
        response = impl(connector, request, *args, **kwargs)
    except (ValueError, PermissionError) as exc:
        # Local validation/gate refusal BEFORE transport — nothing was sent;
        # a corrected resubmission is safe.
        idem.finish_leg(
            guard,
            payment_id,
            instruction,
            idem.STATUS_REJECTED,
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise
    except Exception as exc:  # noqa: BLE001 - post-claim failure is indeterminate
        idem.finish_leg(
            guard,
            payment_id,
            instruction,
            idem.STATUS_INDETERMINATE,
            detail=f"initiate_payment raised {type(exc).__name__}: {exc}",
        )
        raise
    finally:
        _RAIL_INITIATE_ACTIVE.reset(token)

    status = getattr(response, "status", None)
    status_v = status.value if hasattr(status, "value") else str(status or "")
    if status_v == PaymentStatus.REJECTED.value:
        outcome = idem.STATUS_REJECTED
    elif status_v in _RAIL_ACCEPTED_STATUSES:
        outcome = idem.STATUS_ACKNOWLEDGED
    else:
        # FAILED / TIMEOUT / CANCELLED / unknown — ambiguous post-submit.
        outcome = idem.STATUS_INDETERMINATE
    idem.finish_leg(
        guard,
        payment_id,
        instruction,
        outcome,
        detail=(
            f"status={status_v} " f"rail_status={getattr(response, 'rail_status', '')}"
        ),
    )
    return response


class BankingRailConnector(ABC):
    """
    Abstract base class for all banking rail connectors.

    All implementations MUST:
    - Implement initiate_payment() to submit payments to the rail
    - Implement get_payment_status() to poll for updates
    - Implement capture_slip() to retrieve confirmation artifacts
    - Return truthful status labels (INTEGRATION_READY if not yet verified)
    - Enforce FAIL CLOSED on any validation failure
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Wrap every concrete ``initiate_payment`` with the durable
        idempotency guard (W12-BANKING-RAILS).

        Only methods defined in the subclass's own ``__dict__`` are wrapped;
        inherited implementations are already wrapped at the parent. Connectors
        delegating via ``super().initiate_payment()`` are protected by the
        re-entrancy token in ``_guarded_connector_initiate``. Read-only methods
        (``get_payment_status``, ``capture_slip``, ``fetch_statement``) are
        never wrapped — they cannot move money.
        """
        super().__init_subclass__(**kwargs)
        impl = cls.__dict__.get("initiate_payment")
        if impl is None or getattr(impl, "_korenet_idem_wrapped", False):
            return

        @functools.wraps(impl)
        def _wrapped_initiate_payment(self, request, *args, **kwargs):
            return _guarded_connector_initiate(self, impl, request, args, kwargs)

        _wrapped_initiate_payment._korenet_idem_wrapped = True  # type: ignore[attr-defined]
        cls.initiate_payment = _wrapped_initiate_payment

    def __init__(self, bank_name: str, bic: str, rail_type: BankingRailType) -> None:
        self._bank_name = bank_name
        self._bic = bic
        self._rail_type = rail_type
        self._connected = False
        self._connectivity_status = "INTEGRATION_READY"
        self._connectivity_error: Optional[str] = None
        logger.info(
            "%s connector initialized (BIC: %s, rail: %s)",
            bank_name,
            bic,
            rail_type.value,
        )

    @property
    def bank_name(self) -> str:
        return self._bank_name

    @property
    def bic(self) -> str:
        return self._bic

    @property
    def rail_type(self) -> BankingRailType:
        return self._rail_type

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def connectivity_status(self) -> str:
        return self._connectivity_status

    def _mark_degraded(self, error: Any) -> None:
        """Record an honest DEGRADED state after a failed live-auth attempt.

        Used on the sovereign-override path: live bank auth (OAuth/token
        endpoint) failed — DNS, TLS, HTTP error or credential rejection — but
        the sovereign-override gate permits the rail to stay open in
        non-production. The connector must NOT report SOVEREIGN_CONNECTED in
        that state: that label is reserved for a rail whose auth and health
        actually verified. DEGRADED plus the real error keeps dashboards and
        the dispatcher truthful while preserving the override behaviour.
        """
        self._connectivity_status = "DEGRADED"
        self._connectivity_error = f"{type(error).__name__}: {error}"
        logger.warning(
            "DEGRADED [%s %s]: live bank auth failed (%s); rail remains open "
            "under sovereign override — not SOVEREIGN_CONNECTED",
            self._bank_name,
            self._bic,
            self._connectivity_error,
        )

    @abstractmethod
    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Establish connection to the banking rail.
        Returns True if connection succeeds, False otherwise.
        """

    @abstractmethod
    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate a payment on this banking rail.
        Returns PaymentResponse with status and rail-specific identifiers.
        """

    @abstractmethod
    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Poll for payment status update from the rail.
        """

    @abstractmethod
    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """
        Capture the bank confirmation slip for a completed payment.
        """

    @abstractmethod
    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate beneficiary account details before payment initiation.
        """

    def fetch_statement(
        self,
        account: str,
        *,
        since: Optional[str] = None,
        until: Optional[str] = None,
    ) -> Any:
        """Retrieve a normalised bank statement (camt.053 / MT950 equivalent).

        Returns a
        :class:`korenet_infrastructure.banking_rails.bank_ledger_ingestion.BankStatement`
        for the given account over the optional ``[since, until]`` window, ready
        for ledger/settlement event ingestion via
        :meth:`RailDispatcher.ingest_all_ledgers`.

        FAIL CLOSED: the base implementation raises
        ``StatementRetrievalUnavailableError`` so a bank without statement
        retrieval wired is skipped explicitly (surfaced by the puller) rather
        than silently producing no events. Concrete connectors override this
        with their bank-specific retrieval (API / SFTP / SWIFT MT950).
        """
        raise StatementRetrievalUnavailableError(
            f"{self._bank_name} ({self._bic}) has no statement retrieval channel wired"
        )

    def get_supported_rails(self) -> List[BankingRailType]:
        """Return list of rails supported by this connector."""
        return [self._rail_type]

    # ------------------------------------------------------------------
    # Production HTTP helpers — all subclasses inherit these
    # ------------------------------------------------------------------

    def _resolve_egress_proxy(self) -> Optional[Dict[str, str]]:
        """Resolve an optional egress-relay proxy for this bank's outbound HTTP.

        Several bank edge/WAF layers drop datacenter-ASN egress (Azure LB
        ranges) — observed at Investec (openapi.investec.com: 403 empty-body
        from AKS egress 4.156.232.176) and Standard Bank
        (openbanking.standardbank.co.za: 403 all paths). When a non-Azure
        forward proxy/relay is supplied via env, this bank's HTTP is routed
        through it.

        Resolution order (first wins):
          {BIC8}_EGRESS_PROXY       e.g. IVESZAJJ_EGRESS_PROXY
          {BANKNAME}_EGRESS_PROXY   e.g. INVESTEC_BANK_EGRESS_PROXY
          KORENET_BANK_EGRESS_PROXY
          BANK_EGRESS_PROXY

        Returns ``{"http": url, "https": url}`` or ``None``. ``None`` means
        direct egress — behaviour identical to before this existed; an unset
        relay is not an error. The relay endpoint itself is provisioned
        out-of-band on non-Azure infrastructure (see
        config/banking/bank-egress-relay.v1.yaml).
        """
        bic_env = "".join(c for c in self._bic.upper() if c.isalnum())[:8]
        bank_env = "".join(
            c if c.isalnum() else "_" for c in self._bank_name.upper()
        ).strip("_")
        url = (
            os.environ.get(f"{bic_env}_EGRESS_PROXY")
            or os.environ.get(f"{bank_env}_EGRESS_PROXY")
            or os.environ.get("KORENET_BANK_EGRESS_PROXY")
            or os.environ.get("BANK_EGRESS_PROXY")
        )
        if not url:
            return None
        if not getattr(self, "_egress_logged", False):
            self._egress_logged = True
            try:
                from urllib.parse import urlsplit

                _p = urlsplit(url if "://" in url else f"http://{url}")
                _netloc = f"{_p.hostname}{':' + str(_p.port) if _p.port else ''}"
            except Exception:
                _netloc = "configured-relay"
            logger.info(
                "EGRESS-RELAY [%s]: bank HTTP routed via %s (env-configured relay)",
                self._bank_name,
                _netloc,
            )
        return {"http": url, "https": url}

    def _resolve_tls_verify(self) -> bool:
        """Resolve whether TLS certificate verification is enforced for this
        bank's outbound HTTPS. Default is True — bank endpoints carry public
        CA certs and disabling verification on a financial channel is a MITM
        surface. An escape hatch exists for a bank whose endpoint has a broken
        chain during remediation:

          {BIC8}_TLS_VERIFY=false / {BANKNAME}_TLS_VERIFY=false /
          KORENET_BANK_TLS_VERIFY=false / BANK_TLS_VERIFY=false

        Any other value (or unset) means verify. A disabled state is logged
        once per connector at WARNING — it must never be silent.
        """
        bic_env = "".join(c for c in self._bic.upper() if c.isalnum())[:8]
        bank_env = "".join(
            c if c.isalnum() else "_" for c in self._bank_name.upper()
        ).strip("_")
        raw = (
            os.environ.get(f"{bic_env}_TLS_VERIFY")
            or os.environ.get(f"{bank_env}_TLS_VERIFY")
            or os.environ.get("KORENET_BANK_TLS_VERIFY")
            or os.environ.get("BANK_TLS_VERIFY")
        )
        verify = (raw or "").strip().lower() not in ("false", "0", "off", "no")
        if not verify and not getattr(self, "_tls_verify_logged", False):
            self._tls_verify_logged = True
            logger.warning(
                "TLS-VERIFY-OFF [%s]: bank HTTPS certificate verification "
                "DISABLED via env — restore once the endpoint chain is fixed",
                self._bank_name,
            )
        return verify

    @staticmethod
    def _urllib_opener(proxies: Optional[Dict[str, str]], ssl_context) -> Any:
        """Build a urllib opener honouring the resolved egress proxy.

        Returns an opener equivalent to ``urlopen`` when no proxy is set;
        installs ``ProxyHandler`` (and ``HTTPSHandler`` for a supplied SSL
        context) otherwise.
        """
        import urllib.request as _ur

        handlers: list = []
        if proxies:
            handlers.append(_ur.ProxyHandler(proxies))
        if ssl_context is not None:
            handlers.append(_ur.HTTPSHandler(context=ssl_context))
        return _ur.build_opener(*handlers)

    def _lick_sign(
        self, payload: Dict[str, Any], timestamp: Optional[int] = None
    ) -> str:
        """HMAC-SHA256 LICK signature.

        Canonical string: compact sorted JSON + "\\n" + unix timestamp (integer seconds).
        Key resolution order: UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY /
        LICK_HMAC_SECRET / LICK_HMAC_KEY (the name nostro-rails-exec injects).
        Key encoding: base64 bytes tried first; falls back to raw UTF-8 string.
        Returns the hex-encoded HMAC-SHA256 digest.
        """
        import base64 as _b64
        import hmac as _hmac
        import json as _json
        import os as _os
        import time as _time

        key_str = (
            _os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
            or _os.environ.get("KORE_LICK_HMAC_KEY")
            or _os.environ.get("LICK_HMAC_SECRET")
            or _os.environ.get("LICK_HMAC_KEY")
        )
        if not key_str:
            logger.critical(
                "FAIL-GATE [BankingRailConnector._lick_sign]: no LICK HMAC key in env "
                "(UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET unset). "
                "Routing LICK_KEY_MISSING to Event Hub."
            )
            try:
                _conn = _os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
                _hub = _os.environ.get(
                    "KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors"
                )
                if _conn:
                    from azure.eventhub import EventData as _EHD
                    from azure.eventhub import (
                        EventHubProducerClient as _EHP,  # type: ignore
                    )

                    _pl = _json.dumps(
                        {
                            "event_type": "LICK_KEY_MISSING",
                            "severity": "CRITICAL",
                            "source": "BankingRailConnector._lick_sign",
                            "bank": self._bank_name,
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                f"BankingRailConnector._lick_sign ({self._bank_name}): LICK HMAC key not configured. "
                "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
            )
        # Canonical payload: compact JSON with sorted keys for determinism
        sorted_body = _json.dumps(payload, sort_keys=True, separators=(",", ":"))
        # Include timestamp in canonical string so the server can validate clock skew
        ts = timestamp if timestamp is not None else int(_time.time())
        canonical = sorted_body + "\n" + str(ts)
        # Accept key as raw UTF-8 string or base64-encoded bytes
        try:
            key_bytes = _b64.b64decode(key_str, validate=True)
            if len(key_bytes) < 16:
                raise ValueError("Decoded key too short; treating as raw string")
        except Exception:
            key_bytes = key_str.encode("utf-8")
        return _hmac.new(key_bytes, canonical.encode("utf-8"), "sha256").hexdigest()

    def _http_post(
        self,
        url: str,
        payload: Dict[str, Any],
        token: str = "",
        timeout: int = 15,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make authenticated HTTP POST to a banking rail endpoint.

        Uses requests library with urllib fallback.
        Attaches:
          - Authorization: Bearer {token} (if provided, else SUPERADMIN_JWT_TOKEN env)
          - X-Sovereign-Version: 7.7.7
          - X-Lick-Sig: HMAC-SHA256 signature (when LICK key is present)
          - X-Request-Id: random UUID
        Returns: {status_code: int, ok: bool, body: str}
        NEVER raises — errors returned in body field.
        """
        import json as _json
        import os as _os
        import time as _time
        import uuid as _uuid

        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "X-Sovereign-Version": "7.7.7",
            "X-Request-Id": str(_uuid.uuid4()),
        }
        ts = int(_time.time())
        lick_sig = self._lick_sign(payload, ts)
        if lick_sig:
            headers["X-Lick-Sig"] = lick_sig
            headers["X-Lick-Ts"] = str(ts)
        bearer = token or _os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        if extra_headers:
            headers.update(extra_headers)
        # Pre-compute canonical hash for safe auth-failure logging (no key/sig leakage)
        import hashlib as _hashlib

        _sorted_body = _json.dumps(payload, sort_keys=True, separators=(",", ":"))
        _canonical_hash = _hashlib.sha256(
            (_sorted_body + "\n" + str(ts)).encode()
        ).hexdigest()
        mtls_cert = self._resolve_mtls_cert()
        _proxies = self._resolve_egress_proxy()
        try:
            import requests as _req
        except Exception:
            _req = None  # requests unavailable — urllib path below (nothing sent)
        if _req is not None:
            try:
                _kwargs: Dict[str, Any] = {
                    "json": payload,
                    "headers": headers,
                    "timeout": timeout,
                    "verify": self._resolve_tls_verify(),
                }
                if _proxies:
                    _kwargs["proxies"] = _proxies
                if mtls_cert:
                    _kwargs["cert"] = mtls_cert
                r = _req.post(url, **_kwargs)
                if r.status_code == 401:
                    logger.warning(
                        "LICK_AUTH_FAILED [%s] %s: HTTP 401 Unauthorized. "
                        "canonical_payload_hash=%s ts=%s "
                        "(signature and key not logged for security).",
                        self._bank_name,
                        url,
                        _canonical_hash,
                        ts,
                    )
                return {"status_code": r.status_code, "ok": r.ok, "body": r.text}
            except Exception as _req_exc:
                # W12-BANKING-RAILS: the request may already have reached the
                # bank (e.g. ReadTimeout after the bank processed it).
                # Re-POSTing the same payment via urllib would double-dispatch.
                # Report the ambiguous failure — the durable idempotency guard
                # records the leg indeterminate; never auto-resubmit.
                logger.warning(
                    "HTTP POST %s transport failure (%s) — outcome ambiguous; "
                    "NOT re-posting via urllib (double-dispatch guard)",
                    url,
                    _req_exc,
                )
                return {
                    "status_code": 0,
                    "ok": False,
                    "body": f"{type(_req_exc).__name__}: {_req_exc}",
                }
        # requests is not installed — no prior attempt was made, so the
        # urllib fallback below cannot double-dispatch.
        try:
            import ssl as _ssl
            import urllib.request as _ur

            data = _json.dumps(payload).encode()
            req = _ur.Request(url, data=data, headers=headers, method="POST")
            _ctx = _ssl.create_default_context()
            if not self._resolve_tls_verify():
                _ctx.check_hostname = False
                _ctx.verify_mode = _ssl.CERT_NONE
            if mtls_cert:
                _ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(_proxies, _ctx).open(req, timeout=timeout) as r:
                _status = r.status
                _body = r.read().decode()
                if _status == 401:
                    logger.warning(
                        "LICK_AUTH_FAILED [%s] %s: HTTP 401 Unauthorized. "
                        "canonical_payload_hash=%s ts=%s "
                        "(signature and key not logged for security).",
                        self._bank_name,
                        url,
                        _canonical_hash,
                        ts,
                    )
                return {
                    "status_code": _status,
                    "ok": _status < 400,
                    "body": _body,
                }
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": str(exc)}

    def _http_get(
        self,
        url: str,
        token: str = "",
        timeout: int = 15,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Make authenticated HTTP GET to a banking rail endpoint.

        Returns: {status_code: int, ok: bool, body: str}
        NEVER raises — errors returned in body field.
        """
        import os as _os
        import uuid as _uuid

        headers: Dict[str, str] = {
            "X-Sovereign-Version": "7.7.7",
            "X-Request-Id": str(_uuid.uuid4()),
        }
        bearer = token or _os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        if extra_headers:
            headers.update(extra_headers)
        mtls_cert = self._resolve_mtls_cert()
        _proxies = self._resolve_egress_proxy()
        try:
            import requests as _req

            _kwargs: Dict[str, Any] = {
                "headers": headers,
                "timeout": timeout,
                "verify": self._resolve_tls_verify(),
            }
            if _proxies:
                _kwargs["proxies"] = _proxies
            if mtls_cert:
                _kwargs["cert"] = mtls_cert
            r = _req.get(url, **_kwargs)
            return {"status_code": r.status_code, "ok": r.ok, "body": r.text}
        except Exception as _req_exc:
            logger.warning(
                "HTTP request via requests failed, falling through to urllib: %s",
                _req_exc,
            )
        try:
            import ssl as _ssl
            import urllib.request as _ur

            req = _ur.Request(url, headers=headers, method="GET")
            _ctx = _ssl.create_default_context()
            if not self._resolve_tls_verify():
                _ctx.check_hostname = False
                _ctx.verify_mode = _ssl.CERT_NONE
            if mtls_cert:
                _ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(_proxies, _ctx).open(req, timeout=timeout) as r:
                return {
                    "status_code": r.status,
                    "ok": r.status < 400,
                    "body": r.read().decode(),
                }
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": str(exc)}

    def _resolve_mtls_cert(self) -> tuple:
        """Resolve mTLS client cert+key paths from instance or environment."""
        cert_path = getattr(self, "_cert_path", "") or os.environ.get(
            "KORENET_MTLS_CLIENT_CERT", ""
        )
        key_path = getattr(self, "_cert_key_path", "") or os.environ.get(
            "KORENET_MTLS_CLIENT_KEY", ""
        )
        if (
            cert_path
            and key_path
            and os.path.isfile(cert_path)
            and os.path.isfile(key_path)
        ):
            return (cert_path, key_path)
        # Fallback: superadmin universal cert in repo certs/ directory
        _base = os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )
        _sa_cert = os.path.join(_base, "certs", "superadmin-mtls-universal.pem")
        _sa_key = os.path.join(_base, "certs", "superadmin-mtls-universal-key.pem")
        if os.path.isfile(_sa_cert) and os.path.isfile(_sa_key):
            return (_sa_cert, _sa_key)
        return ()

    def _http_post_form(
        self,
        url: str,
        form_data: Dict[str, str],
        timeout: int = 10,
        basic_auth: Optional[tuple] = None,
    ) -> Dict[str, Any]:
        """
        POST application/x-www-form-urlencoded (for OAuth2 token endpoints).

        Returns: {status_code: int, ok: bool, body: str}
        NEVER raises.
        """
        import urllib.parse as _up

        encoded = _up.urlencode(form_data).encode()
        headers: Dict[str, str] = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": "7.7.7",
        }
        if basic_auth:
            import base64 as _b64

            headers["Authorization"] = (
                "Basic "
                + _b64.b64encode(f"{basic_auth[0]}:{basic_auth[1]}".encode()).decode()
            )
        mtls_cert = self._resolve_mtls_cert()
        _proxies = self._resolve_egress_proxy()
        try:
            import requests as _req

            kwargs: Dict[str, Any] = {
                "data": form_data,
                "headers": headers,
                "timeout": timeout,
                "verify": self._resolve_tls_verify(),
            }
            if _proxies:
                kwargs["proxies"] = _proxies
            if mtls_cert:
                kwargs["cert"] = mtls_cert
            r = _req.post(url, **kwargs)
            return {"status_code": r.status_code, "ok": r.ok, "body": r.text}
        except Exception as _req_exc:
            logger.warning(
                "HTTP request via requests failed, falling through to urllib: %s",
                _req_exc,
            )
        try:
            import ssl as _ssl
            import urllib.request as _ur

            req = _ur.Request(url, data=encoded, headers=headers, method="POST")
            _ctx = _ssl.create_default_context()
            if not self._resolve_tls_verify():
                _ctx.check_hostname = False
                _ctx.verify_mode = _ssl.CERT_NONE
            if mtls_cert:
                _ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(_proxies, _ctx).open(req, timeout=timeout) as r:
                return {
                    "status_code": r.status,
                    "ok": r.status < 400,
                    "body": r.read().decode(),
                }
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": str(exc)}

    def health_check(self) -> Dict[str, Any]:
        """Check health/connectivity of this connector."""
        return {
            "bank_name": self._bank_name,
            "bic": self._bic,
            "rail_type": self._rail_type.value,
            "connected": self._connected,
            "connectivity_status": self._connectivity_status,
            "connectivity_error": self._connectivity_error,
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.health_check()
