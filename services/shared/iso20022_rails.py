"""ISO 20022 & Payment Rail Modernization engine — KoreNet Top-50 (#31–#40).

A single, deterministic, fail-closed, offline-testable core that gives KoreNet a
canonical ISO 20022 payment model and rail-modernization services.  It does **not**
transmit messages or move money — it validates, canonicalises, routes and traces,
and every send path is fail-closed until a separately-gated live gateway is wired
(shadow-mode / NO_DIRECT_PAYMENT_EXECUTION_BYPASS / API_FIRST_BANK_CONNECTIVITY).

Enhancements implemented here:

  * #31 ISO 20022 Canonical Payment Model     -> :class:`CanonicalPayment` + :class:`Iso20022Codec`
  * #32 Real-Time Bank API Connectivity Layer  -> :class:`BankApiRegistry` / :class:`BankApiConnector`
  * #33 Universal Payment Routing Engine        -> :class:`RoutingEngine`
  * #34 Instant Payments Readiness Platform      -> :class:`InstantPaymentsAssessor`
  * #35 Rail Capability Registry                 -> :class:`RailRegistry` / :class:`RailCapability`
  * #36 Structured Beneficiary Intelligence      -> :class:`BeneficiaryIntelligence`
  * #37 Address Validation Framework             -> :class:`AddressValidator` / :class:`PostalAddress`
  * #38 UETR Governance & Traceability           -> :class:`UetrService`
  * #39 Rail Cost Optimization Service           -> :class:`RailCostOptimizer`
  * #40 Rail Availability Intelligence Service    -> :class:`RailAvailabilityService`

The high-level :class:`Iso20022RailsEngine` wires these together so the HTTP
surface (services/koreiso) stays thin.

Mandatory architectural controls enforced structurally (not by convention):

    * Fail Closed                    — every invalid message / route RAISES.
    * ISO 20022 Canonical Messaging  — one internal model, all message families map to it.
    * UETR Governance Enforcement    — a value-bearing payment without a valid UETR is rejected.
    * API-First Bank Connectivity     — connectors prepare canonical requests; transmit is gated off.
    * Money is ``Decimal`` end to end — never float, never implicit rounding.
    * Deterministic Traceability      — injected clock, ordered UETR history, stable routing scores.

Pure standard library. No network I/O, no floats.
"""

from __future__ import annotations

import re
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

# Canonical payment-truth posture (services/shared, optional import): the
# values below mirror payment_truth.EvidenceClass exactly — kept as literals
# so this module stays dependency-free (same constraint as
# inward-confirmation-ingestor/ici/truth_labels.py).
try:
    import truth_wiring as _tw  # noqa: F401  (canonical vocabulary, optional)
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]  # noqa: F401
    except ImportError:
        _tw = None

# ISO 20022 status codes meaning "accepted, settlement completed" on the rail —
# the strongest class a status report can truthfully carry is rail_settlement.
# beneficiary_credit / end_to_end are NEVER derivable from a status code.
_ISO_SETTLED_STATUSES = frozenset({"ACCC", "ACSC", "ACSP"})
_CLASS_RAIL_SETTLEMENT = "rail_settlement"
_CLASS_TRANSPORT_ACK = "transport_ack"


def _status_evidence_class(status: Optional[str]) -> Optional[str]:
    """Canonical evidence class for an ISO status report, or None.

    Fail-closed mapping: only accepted-settlement-complete statuses earn
    ``rail_settlement``; in-flight/technical-accept statuses are at most
    ``transport_ack``; rejections, cancellations, pending and unknown codes
    get no evidence class (None). NEVER returns beneficiary_credit /
    end_to_end — a status report cannot prove a beneficiary credit.
    """
    head = (status or "").strip().upper().split("/", 1)[0]
    if head in _ISO_SETTLED_STATUSES:
        label = _CLASS_RAIL_SETTLEMENT
    elif head in {"ACWC", "ACTC", "ACCP", "PDNG"}:
        label = _CLASS_TRANSPORT_ACK
    else:
        return None
    # Pin to the canonical vocabulary when the module is importable; an
    # unrecognised label degrades to None rather than upgrading silently.
    if _tw is not None:
        return _tw.canonical_label(label)
    return label

__all__ = [
    "IsoError",
    "ValidationError",
    "RoutingError",
    "UetrError",
    "RailError",
    "MessageType",
    "RailType",
    "ChargeBearer",
    "PostalAddress",
    "AddressValidator",
    "Party",
    "BeneficiaryIntelligence",
    "CanonicalPayment",
    "Iso20022Codec",
    "UetrRecord",
    "UetrService",
    "RailCapability",
    "RailRegistry",
    "CostQuote",
    "RailCostOptimizer",
    "RailHealth",
    "RailAvailabilityService",
    "RouteOption",
    "RoutingEngine",
    "InstantAssessment",
    "InstantPaymentsAssessor",
    "BankApiCapability",
    "BankApiEndpoint",
    "BankApiConnector",
    "BankApiRegistry",
    "Iso20022RailsEngine",
]


# --------------------------------------------------------------------------- errors
class IsoError(Exception):
    """Base fail-closed error for the ISO 20022 / rails engine."""


class ValidationError(IsoError):
    """Raised on any ISO 20022 / address / party validation failure."""


class RoutingError(IsoError):
    """Raised when no feasible rail route can be produced."""


class UetrError(IsoError):
    """Raised on UETR generation / validation / governance failure."""


class RailError(IsoError):
    """Raised on rail-registry / capability / availability failure."""


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(value: Any, *, field_name: str = "amount") -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise ValidationError(
            f"{field_name} is not a valid decimal: {value!r}"
        ) from exc
    if amount != amount:  # NaN guard
        raise ValidationError(f"{field_name} must not be NaN")
    if amount < 0:
        raise ValidationError(f"{field_name} must not be negative: {amount}")
    return amount


# ISO 20022 restricted "Latin" basic character set (FATF/SWIFT x-set superset used
# for structured names & addresses).  Anything outside fails closed.
_ISO_TEXT_RE = re.compile(r"^[A-Za-z0-9\s/\-?:().,'+]*$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")
# ISO 9362 BIC: 4 bank + 2 country + 2 location (+ optional 3 branch).
_BIC_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")
# RFC 4122 v4 UUID (SWIFT UETR).
_UETR_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


def _iso_text(value: str, *, field_name: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be a string")
    text = value.strip()
    if not text:
        raise ValidationError(f"{field_name} must not be empty")
    if len(text) > max_len:
        raise ValidationError(
            f"{field_name} exceeds ISO 20022 max length {max_len}: {len(text)}"
        )
    if not _ISO_TEXT_RE.match(text):
        raise ValidationError(
            f"{field_name} contains characters outside the ISO 20022 basic set"
        )
    return text


# --------------------------------------------------------------------------- enums
class MessageType(str, Enum):
    """Supported ISO 20022 message families (#31)."""

    PAIN_001 = "pain.001"  # CustomerCreditTransferInitiation
    PAIN_002 = "pain.002"  # CustomerPaymentStatusReport
    PAIN_013 = "pain.013"  # CreditorPaymentActivationRequest
    PAIN_014 = "pain.014"  # CreditorPaymentActivationRequestStatusReport
    PACS_008 = "pacs.008"  # FIToFICustomerCreditTransfer
    PACS_009 = "pacs.009"  # FinancialInstitutionCreditTransfer
    PACS_002 = "pacs.002"  # FIToFIPaymentStatusReport
    CAMT_052 = "camt.052"  # BankToCustomerAccountReport (intraday)
    CAMT_053 = "camt.053"  # BankToCustomerStatement (end of day)
    CAMT_054 = "camt.054"  # BankToCustomerDebitCreditNotification
    PACS_004 = "pacs.004"  # PaymentReturn (R-transaction — returns settled funds)
    CAMT_056 = "camt.056"  # FIToFIPaymentCancellationRequest (recall request)

    @property
    def is_value_bearing(self) -> bool:
        """True when the message actually moves funds (needs a UETR + amount)."""
        return self in {
            MessageType.PAIN_001,
            MessageType.PACS_008,
            MessageType.PACS_009,
        }

    @property
    def is_status(self) -> bool:
        return self in {
            MessageType.PAIN_002,
            MessageType.PAIN_014,
            MessageType.PACS_002,
        }

    @property
    def is_return(self) -> bool:
        """pacs.004 — returns funds from a previously-settled payment."""
        return self is MessageType.PACS_004

    @property
    def is_cancellation(self) -> bool:
        """camt.056 — requests recall/cancellation of a prior payment."""
        return self is MessageType.CAMT_056

    @property
    def is_statement(self) -> bool:
        return self in {
            MessageType.CAMT_052,
            MessageType.CAMT_053,
            MessageType.CAMT_054,
        }

    @classmethod
    def coerce(cls, value: "MessageType | str") -> "MessageType":
        if isinstance(value, MessageType):
            return value
        v = str(value).strip().lower()
        for m in cls:
            if m.value == v:
                return m
        raise ValidationError(f"unsupported ISO 20022 message type: {value!r}")


class RailType(str, Enum):
    """Payment rail families (#35)."""

    EFT = "EFT"
    RTP = "RTP"
    RTGS = "RTGS"
    SWIFT = "SWIFT"
    WALLET = "WALLET"
    CARD = "CARD"
    INTERNAL = "INTERNAL"

    @classmethod
    def coerce(cls, value: "RailType | str") -> "RailType":
        if isinstance(value, RailType):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise RailError(f"unknown rail type: {value!r}") from exc


class ChargeBearer(str, Enum):
    """ISO 20022 charge bearer code (ChrgBr)."""

    DEBT = "DEBT"  # borne by debtor
    CRED = "CRED"  # borne by creditor
    SHAR = "SHAR"  # shared
    SLEV = "SLEV"  # service level

    @classmethod
    def coerce(cls, value: "ChargeBearer | str") -> "ChargeBearer":
        if isinstance(value, ChargeBearer):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise ValidationError(f"unknown charge bearer: {value!r}") from exc


# ----------------------------------------------------------------- #37 address
@dataclass(frozen=True)
class PostalAddress:
    """ISO 20022 structured postal address (PostalAddress24 subset)."""

    country: str
    town_name: Optional[str] = None
    post_code: Optional[str] = None
    street_name: Optional[str] = None
    building_number: Optional[str] = None
    building_name: Optional[str] = None
    floor: Optional[str] = None
    post_box: Optional[str] = None
    room: Optional[str] = None
    department: Optional[str] = None
    sub_department: Optional[str] = None
    district_name: Optional[str] = None
    country_sub_division: Optional[str] = None
    address_lines: Tuple[str, ...] = ()

    def as_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"Ctry": self.country}
        mapping = {
            "StrtNm": self.street_name,
            "BldgNb": self.building_number,
            "BldgNm": self.building_name,
            "Flr": self.floor,
            "PstBx": self.post_box,
            "Room": self.room,
            "PstCd": self.post_code,
            "TwnNm": self.town_name,
            "DstrctNm": self.district_name,
            "CtrySubDvsn": self.country_sub_division,
            "Dept": self.department,
            "SubDept": self.sub_department,
        }
        for k, v in mapping.items():
            if v:
                out[k] = v
        if self.address_lines:
            out["AdrLine"] = list(self.address_lines)
        return out


class AddressValidator:
    """ISO 20022 structured address validation & normalization (#37)."""

    # ISO 20022 element max lengths.
    _MAX = {
        "street_name": 70,
        "building_number": 16,
        "building_name": 35,
        "floor": 70,
        "post_box": 16,
        "room": 70,
        "post_code": 16,
        "town_name": 35,
        "district_name": 35,
        "country_sub_division": 35,
        "department": 70,
        "sub_department": 70,
    }
    _MAX_ADDR_LINE = 70
    _MAX_ADDR_LINES = 7

    def validate(self, raw: Mapping[str, Any]) -> PostalAddress:
        country = str(raw.get("country", "")).strip().upper()
        if not _COUNTRY_RE.match(country):
            raise ValidationError(
                f"country must be an ISO 3166-1 alpha-2 code, got {country!r}"
            )
        fields: Dict[str, Any] = {"country": country}
        for name, max_len in self._MAX.items():
            value = raw.get(name)
            if value is None or value == "":
                continue
            fields[name] = _iso_text(str(value), field_name=name, max_len=max_len)

        lines_raw = raw.get("address_lines") or ()
        if isinstance(lines_raw, str):
            lines_raw = [lines_raw]
        lines = [
            _iso_text(str(x), field_name="address_line", max_len=self._MAX_ADDR_LINE)
            for x in lines_raw
        ]
        if len(lines) > self._MAX_ADDR_LINES:
            raise ValidationError(
                f"at most {self._MAX_ADDR_LINES} address lines permitted (ISO 20022)"
            )
        fields["address_lines"] = tuple(lines)

        # ISO 20022 CBPR+ rule: structured address needs either TownName+Country or
        # at least one address line.  Fail closed on an address that is only Country.
        if not fields.get("town_name") and not lines:
            raise ValidationError(
                "structured address requires TownName (with Country) or AddressLine"
            )
        return PostalAddress(**fields)


# --------------------------------------------------------------------- party / bene
def _validate_bic(value: str, *, field_name: str) -> str:
    bic = str(value).strip().upper()
    if not _BIC_RE.match(bic):
        raise ValidationError(f"{field_name} is not a valid ISO 9362 BIC: {value!r}")
    return bic


def _validate_iban(value: str) -> str:
    """Validate an IBAN via ISO 13616 mod-97 (returns the normalized IBAN)."""
    iban = re.sub(r"\s+", "", str(value)).upper()
    if not re.match(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$", iban):
        raise ValidationError(f"malformed IBAN: {value!r}")
    rearranged = iban[4:] + iban[:4]
    digits = "".join(str(int(ch, 36)) if ch.isalpha() else ch for ch in rearranged)
    if int(digits) % 97 != 1:
        raise ValidationError(f"IBAN failed mod-97 checksum: {value!r}")
    return iban


@dataclass(frozen=True)
class Party:
    """An ISO 20022 party (debtor / creditor) with structured identity."""

    name: str
    address: Optional[PostalAddress] = None
    account: Optional[str] = None  # IBAN or other account id
    account_is_iban: bool = False
    agent_bic: Optional[str] = None  # servicing agent BIC (ISO 9362)

    def as_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"Nm": self.name}
        if self.address is not None:
            out["PstlAdr"] = self.address.as_dict()
        if self.account:
            out["Acct"] = (
                {"Id": {"IBAN": self.account}}
                if self.account_is_iban
                else {"Id": {"Othr": {"Id": self.account}}}
            )
        if self.agent_bic:
            out["Agt"] = {"FinInstnId": {"BICFI": self.agent_bic}}
        return out


@dataclass(frozen=True)
class BeneficiaryAssessment:
    """Output of :class:`BeneficiaryIntelligence` enrichment/validation (#36)."""

    party: Party
    completeness_score: int  # 0..100
    identity_verified: bool
    findings: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "party": self.party.as_dict(),
            "completeness_score": self.completeness_score,
            "identity_verified": self.identity_verified,
            "findings": list(self.findings),
        }


class BeneficiaryIntelligence:
    """Structured beneficiary data + enriched identity validation (#36).

    Validates the party's name (ISO char set), structured address, account
    (IBAN mod-97 when flagged) and servicing agent BIC, then produces a
    completeness score and a deterministic list of findings.  Fail-closed on
    structurally-invalid identifiers; "soft" gaps become findings, not raises.
    """

    def __init__(self, address_validator: Optional[AddressValidator] = None) -> None:
        self._addr = address_validator or AddressValidator()

    def build_party(self, raw: Mapping[str, Any]) -> Party:
        name = _iso_text(str(raw.get("name", "")), field_name="name", max_len=140)
        address: Optional[PostalAddress] = None
        if raw.get("address"):
            address = self._addr.validate(raw["address"])
        account = raw.get("account")
        account_is_iban = bool(raw.get("account_is_iban"))
        if account:
            account = str(account).strip()
            if account_is_iban:
                account = _validate_iban(account)
            else:
                account = _iso_text(account, field_name="account", max_len=34)
        agent_bic = raw.get("agent_bic")
        if agent_bic:
            agent_bic = _validate_bic(str(agent_bic), field_name="agent_bic")
        return Party(
            name=name,
            address=address,
            account=account or None,
            account_is_iban=account_is_iban,
            agent_bic=agent_bic or None,
        )

    def assess(self, raw: Mapping[str, Any]) -> BeneficiaryAssessment:
        party = self.build_party(raw)
        findings: List[str] = []
        score = 0
        # Name always present (validated).
        score += 20
        if party.address is not None:
            score += 25
            if party.address.town_name and party.address.post_code:
                score += 10
            else:
                findings.append("address missing town/postcode detail")
        else:
            findings.append("no structured postal address")
        if party.account:
            score += 25
            if party.account_is_iban:
                score += 10
            else:
                findings.append("account is not an IBAN (reduced verifiability)")
        else:
            findings.append("no beneficiary account identifier")
        if party.agent_bic:
            score += 10
        else:
            findings.append("no servicing agent BIC")
        score = min(score, 100)
        # Identity considered verified when we have a name + verifiable account +
        # a routable agent.  This is a structural verification, not a sanctions call.
        identity_verified = bool(
            party.account and party.account_is_iban and party.agent_bic
        )
        return BeneficiaryAssessment(
            party=party,
            completeness_score=score,
            identity_verified=identity_verified,
            findings=tuple(findings),
        )


# ----------------------------------------------------------- #31 canonical model
@dataclass(frozen=True)
class CanonicalPayment:
    """The single internal canonical payment model all ISO 20022 families map to."""

    message_type: MessageType
    message_id: str
    creation_datetime: datetime
    debtor: Party
    creditor: Party
    amount: Optional[Decimal]
    currency: Optional[str]
    uetr: Optional[str] = None
    end_to_end_id: Optional[str] = None
    operation_id: Optional[str] = None
    requested_execution_date: Optional[str] = None  # ISO date (YYYY-MM-DD)
    charge_bearer: Optional[ChargeBearer] = None
    remittance_info: Optional[str] = None
    purpose: Optional[str] = None
    # status-report fields (pain.002 / pacs.002 / pain.014)
    original_message_id: Optional[str] = None
    status: Optional[str] = None  # ISO status: ACSP/ACCC/RJCT/PDNG
    reason_code: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "message_type": self.message_type.value,
            "message_id": self.message_id,
            "operation_id": self.operation_id,
            "creation_datetime": self.creation_datetime.isoformat(),
            "debtor": self.debtor.as_dict(),
            "creditor": self.creditor.as_dict(),
            "amount": str(self.amount) if self.amount is not None else None,
            "currency": self.currency,
            "uetr": self.uetr,
            "end_to_end_id": self.end_to_end_id,
            "requested_execution_date": self.requested_execution_date,
            "charge_bearer": self.charge_bearer.value if self.charge_bearer else None,
            "remittance_info": self.remittance_info,
            "purpose": self.purpose,
            "original_message_id": self.original_message_id,
            "status": self.status,
            "reason_code": self.reason_code,
            # Canonical truth label derived ONLY from the ISO status code.
            # A status report is rail evidence at most — never beneficiary
            # credit or end-to-end completion.
            "canonicalEvidenceClass": _status_evidence_class(self.status),
            "truthNote": (
                "ISO status report label — rail/transport evidence at most; "
                "not destination-posting, beneficiary-credit, or end-to-end "
                "evidence"
            ),
        }


# Valid ISO 20022 status codes for status-report families.
_ISO_STATUS = frozenset({"ACSP", "ACCC", "RJCT", "PDNG", "ACTC", "ACWC", "ACSC"})


class Iso20022Codec:
    """Validate, canonicalise and serialize ISO 20022 messages (#31).

    ``build`` validates a raw payload into a :class:`CanonicalPayment` (fail-closed).
    ``serialize`` emits the family-specific canonical document (GrpHdr + body) that a
    downstream XML renderer or bank API would consume.  Round-trippable via ``parse``.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        uetr_service: Optional["UetrService"] = None,
        beneficiary: Optional[BeneficiaryIntelligence] = None,
    ) -> None:
        self._clock = clock
        self._uetr = uetr_service
        self._bene = beneficiary or BeneficiaryIntelligence()

    def build(self, raw: Mapping[str, Any]) -> CanonicalPayment:
        mt = MessageType.coerce(raw.get("message_type", ""))
        message_id = _iso_text(
            str(raw.get("message_id", "")), field_name="message_id", max_len=35
        )
        operation_id = (
            _iso_text(
                str(raw["operation_id"]),
                field_name="operation_id",
                max_len=35,
            )
            if raw.get("operation_id")
            else None
        )
        debtor = self._bene.build_party(raw.get("debtor") or {"name": "UNKNOWN DEBTOR"})
        creditor = self._bene.build_party(
            raw.get("creditor") or {"name": "UNKNOWN CREDITOR"}
        )
        amount: Optional[Decimal] = None
        currency: Optional[str] = None
        if raw.get("amount") is not None:
            amount = _money(raw["amount"])
            currency = str(raw.get("currency", "")).upper()
            if not _CURRENCY_RE.match(currency or ""):
                raise ValidationError(
                    f"currency must be an ISO 4217 alpha-3 code, got {currency!r}"
                )

        charge_bearer = (
            ChargeBearer.coerce(raw["charge_bearer"])
            if raw.get("charge_bearer")
            else None
        )
        uetr = raw.get("uetr")
        if uetr:
            uetr = UetrService.normalize(str(uetr))

        remittance = raw.get("remittance_info")
        if remittance:
            remittance = _iso_text(
                str(remittance), field_name="remittance_info", max_len=140
            )

        status = raw.get("status")
        if status:
            status = str(status).strip().upper()

        payment = CanonicalPayment(
            message_type=mt,
            message_id=message_id,
            operation_id=operation_id,
            creation_datetime=self._clock(),
            debtor=debtor,
            creditor=creditor,
            amount=amount,
            currency=currency,
            uetr=uetr or None,
            end_to_end_id=(
                _iso_text(
                    str(raw["end_to_end_id"]),
                    field_name="end_to_end_id",
                    max_len=35,
                )
                if raw.get("end_to_end_id")
                else None
            ),
            requested_execution_date=self._iso_date(
                raw.get("requested_execution_date")
            ),
            charge_bearer=charge_bearer,
            remittance_info=remittance or None,
            purpose=(
                _iso_text(str(raw["purpose"]), field_name="purpose", max_len=35)
                if raw.get("purpose")
                else None
            ),
            original_message_id=(
                _iso_text(
                    str(raw["original_message_id"]),
                    field_name="original_message_id",
                    max_len=35,
                )
                if raw.get("original_message_id")
                else None
            ),
            status=status or None,
            reason_code=(
                _iso_text(str(raw["reason_code"]), field_name="reason_code", max_len=35)
                if raw.get("reason_code")
                else None
            ),
        )
        self._enforce_rules(payment)
        return payment

    @staticmethod
    def _iso_date(value: Any) -> Optional[str]:
        if not value:
            return None
        text = str(value).strip()
        try:
            datetime.strptime(text, "%Y-%m-%d")
        except ValueError as exc:  # noqa: BLE001
            raise ValidationError(
                f"requested_execution_date must be ISO YYYY-MM-DD: {value!r}"
            ) from exc
        return text

    def _enforce_rules(self, p: CanonicalPayment) -> None:
        """Per-family required-field enforcement (fail-closed)."""
        if p.message_type.is_value_bearing:
            if p.amount is None or p.amount <= 0:
                raise ValidationError(
                    f"{p.message_type.value} requires a positive amount"
                )
            if not p.currency:
                raise ValidationError(f"{p.message_type.value} requires a currency")
            # UETR Governance Enforcement: value-bearing payment MUST carry a UETR.
            if not p.uetr:
                raise UetrError(
                    f"{p.message_type.value} requires a UETR "
                    "(UETR_GOVERNANCE_ENFORCEMENT)"
                )
            if not p.operation_id:
                raise ValidationError(
                    f"{p.message_type.value} requires an operation_id"
                )
            if not p.end_to_end_id:
                raise ValidationError(
                    f"{p.message_type.value} requires an end_to_end_id"
                )
            # pacs.009 is a FI-to-FI transfer: both agents mandatory.
            if p.message_type is MessageType.PACS_009:
                if not (p.debtor.agent_bic and p.creditor.agent_bic):
                    raise ValidationError(
                        "pacs.009 requires debtor and creditor agent BICs"
                    )
        if p.message_type.is_status:
            if not p.operation_id:
                raise ValidationError(
                    f"{p.message_type.value} requires an operation_id"
                )
            if not p.original_message_id:
                raise ValidationError(
                    f"{p.message_type.value} requires original_message_id"
                )
            if not p.status or p.status not in _ISO_STATUS:
                raise ValidationError(
                    f"{p.message_type.value} requires a valid ISO status code "
                    f"(one of {sorted(_ISO_STATUS)}), got {p.status!r}"
                )
        if p.message_type.is_return:
            # pacs.004 returns funds from a prior settlement: needs the returned
            # amount, the original UETR, the original message reference, and a
            # return reason code (e.g. AC04 closed account, MD07 end customer
            # deceased, RR04 regulatory).
            if p.amount is None or p.amount <= 0:
                raise ValidationError("pacs.004 requires a positive returned amount")
            if not p.currency:
                raise ValidationError("pacs.004 requires a currency")
            if not p.uetr:
                raise UetrError(
                    "pacs.004 requires the original UETR (UETR_GOVERNANCE_ENFORCEMENT)"
                )
            if not p.operation_id:
                raise ValidationError("pacs.004 requires an operation_id")
            if not p.original_message_id:
                raise ValidationError("pacs.004 requires original_message_id")
            if not p.reason_code:
                raise ValidationError("pacs.004 requires a return reason_code")
        if p.message_type.is_cancellation:
            # camt.056 requests recall of a prior payment; no funds move in this
            # message, so it references the original by id + (UETR or E2E id).
            if not p.operation_id:
                raise ValidationError("camt.056 requires an operation_id")
            if not p.original_message_id:
                raise ValidationError("camt.056 requires original_message_id")
            if not p.reason_code:
                raise ValidationError("camt.056 requires a cancellation reason_code")
            if not (p.uetr or p.end_to_end_id):
                raise ValidationError(
                    "camt.056 requires the original UETR or end_to_end_id"
                )

    def serialize(self, p: CanonicalPayment) -> Dict[str, Any]:
        """Emit the family-specific canonical document."""
        grp_hdr = {
            "MsgId": p.message_id,
            "CreDtTm": p.creation_datetime.isoformat(),
        }
        mt = p.message_type
        if mt in (MessageType.PAIN_001, MessageType.PAIN_013):
            root = (
                "CstmrCdtTrfInitn" if mt is MessageType.PAIN_001 else "CdtrPmtActvtnReq"
            )
            body = {
                "GrpHdr": {**grp_hdr, "NbOfTxs": "1"},
                "PmtInf": {
                    "PmtInfId": p.message_id,
                    "ReqdExctnDt": p.requested_execution_date,
                    "Dbtr": p.debtor.as_dict(),
                    "CdtTrfTxInf": [self._tx_block(p)],
                },
            }
            return {root: body}
        if mt in (MessageType.PACS_008, MessageType.PACS_009):
            root = "FIToFICstmrCdtTrf" if mt is MessageType.PACS_008 else "FICdtTrf"
            return {
                root: {
                    "GrpHdr": {**grp_hdr, "NbOfTxs": "1", "SttlmMtd": "CLRG"},
                    "CdtTrfTxInf": [self._tx_block(p, fi=True)],
                }
            }
        if mt in (MessageType.PACS_002, MessageType.PAIN_002, MessageType.PAIN_014):
            root = {
                MessageType.PACS_002: "FIToFIPmtStsRpt",
                MessageType.PAIN_002: "CstmrPmtStsRpt",
                MessageType.PAIN_014: "CdtrPmtActvtnReqStsRpt",
            }[mt]
            return {
                root: {
                    "GrpHdr": grp_hdr,
                    "OrgnlGrpInfAndSts": {"OrgnlMsgId": p.original_message_id},
                    "TxInfAndSts": {
                        "OrgnlEndToEndId": p.end_to_end_id,
                        "OperationId": p.operation_id,
                        "TxSts": p.status,
                        "StsRsnInf": (
                            {"Rsn": {"Cd": p.reason_code}} if p.reason_code else None
                        ),
                        "UETR": p.uetr,
                    },
                }
            }
        if mt is MessageType.PACS_004:
            # PaymentReturn — returns funds referencing the original settlement.
            return {
                "PmtRtr": {
                    "GrpHdr": {**grp_hdr, "NbOfTxs": "1", "SttlmMtd": "CLRG"},
                    "TxInf": {
                        "OrgnlGrpInf": {"OrgnlMsgId": p.original_message_id},
                        "OrgnlEndToEndId": p.end_to_end_id,
                        "OrgnlUETR": p.uetr,
                        "OperationId": p.operation_id,
                        "RtrdInstdAmt": {"Ccy": p.currency, "value": str(p.amount)},
                        "RtrRsnInf": {"Rsn": {"Cd": p.reason_code}},
                    },
                }
            }
        if mt is MessageType.CAMT_056:
            # FIToFIPaymentCancellationRequest — recall of a prior payment.
            return {
                "FIToFIPmtCxlReq": {
                    "Assgnmt": {
                        "Id": p.message_id,
                        "CreDtTm": p.creation_datetime.isoformat(),
                    },
                    "Undrlyg": {
                        "TxInf": {
                            "OrgnlGrpInf": {"OrgnlMsgId": p.original_message_id},
                            "OrgnlEndToEndId": p.end_to_end_id,
                            "OrgnlUETR": p.uetr,
                            "OperationId": p.operation_id,
                            "CxlRsnInf": {"Rsn": {"Cd": p.reason_code}},
                        }
                    },
                }
            }
        # camt.052/053/054 statement families.
        root = {
            MessageType.CAMT_052: "BkToCstmrAcctRpt",
            MessageType.CAMT_053: "BkToCstmrStmt",
            MessageType.CAMT_054: "BkToCstmrDbtCdtNtfctn",
        }[mt]
        entry = {
            "Amt": (
                {"Ccy": p.currency, "value": str(p.amount)}
                if p.amount is not None
                else None
            ),
            "CdtDbtInd": "CRDT",
            "Sts": {"Cd": "BOOK"},
            "NtryDtls": {
                "TxDtls": {
                    "Refs": {"UETR": p.uetr, "EndToEndId": p.end_to_end_id},
                    "RltdPties": {
                        "Dbtr": p.debtor.as_dict(),
                        "Cdtr": p.creditor.as_dict(),
                    },
                }
            },
        }
        return {
            root: {
                "GrpHdr": grp_hdr,
                "Rpt" if mt is MessageType.CAMT_052 else "Stmt": {
                    "Id": p.message_id,
                    "Acct": p.creditor.as_dict().get("Acct"),
                    "Ntry": [entry],
                },
            }
        }

    def _tx_block(self, p: CanonicalPayment, *, fi: bool = False) -> Dict[str, Any]:
        block: Dict[str, Any] = {
            "PmtId": {
                "EndToEndId": p.end_to_end_id,
                "UETR": p.uetr,
            },
            "Amt": {"InstdAmt": {"Ccy": p.currency, "value": str(p.amount)}},
            "Cdtr": p.creditor.as_dict(),
        }
        if p.operation_id:
            block["PmtId"]["OperationId"] = p.operation_id
        if p.charge_bearer:
            block["ChrgBr"] = p.charge_bearer.value
        if p.remittance_info:
            block["RmtInf"] = {"Ustrd": [p.remittance_info]}
        if p.purpose:
            block["Purp"] = {"Cd": p.purpose}
        if fi:
            block["CdtrAgt"] = {"FinInstnId": {"BICFI": p.creditor.agent_bic}}
            block["DbtrAgt"] = {"FinInstnId": {"BICFI": p.debtor.agent_bic}}
        return block

    def anchor(self, p: CanonicalPayment) -> str:
        """Mint a KoreID content anchor committing to the canonical message."""
        return koreid.mint("ISO2", "PAY", p.as_dict())


# ----------------------------------------------------------------- #38 UETR service
@dataclass(frozen=True)
class _UetrEvent:
    seq: int
    status: str
    detail: str
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "status": self.status,
            "detail": self.detail,
            "at": self.at.isoformat(),
        }


@dataclass
class UetrRecord:
    """A tracked UETR with its lifecycle trace (#38)."""

    uetr: str
    created_at: datetime
    corridor: Optional[str] = None
    currency: Optional[str] = None
    message_id: Optional[str] = None
    anchor: Optional[str] = None
    history: List[_UetrEvent] = field(default_factory=list)

    @property
    def current_status(self) -> str:
        return self.history[-1].status if self.history else "PDNG"

    def as_dict(self) -> Dict[str, Any]:
        return {
            "uetr": self.uetr,
            "created_at": self.created_at.isoformat(),
            "corridor": self.corridor,
            "currency": self.currency,
            "message_id": self.message_id,
            "anchor": self.anchor,
            "current_status": self.current_status,
            "history": [e.as_dict() for e in self.history],
        }


# SWIFT gpi lifecycle statuses.
_GPI_STATUS = frozenset({"PDNG", "ACSP", "ACCC", "RJCT"})


class UetrService:
    """UETR generation, validation, traceability & searchability (#38).

    Centralises the Unique End-to-end Transaction Reference: generates RFC 4122 v4
    UUIDs, validates them fail-closed, records a lifecycle trace anchored to a
    KoreID, and supports search by UETR / status / corridor.
    """

    def __init__(self, *, clock: Callable[[], datetime] = _utcnow) -> None:
        self._clock = clock
        self._records: Dict[str, UetrRecord] = {}
        self._lock = threading.RLock()

    # -- generation / validation -------------------------------------------
    @staticmethod
    def generate() -> str:
        """Generate a fresh RFC 4122 v4 UETR."""
        return str(uuid.uuid4())

    @staticmethod
    def is_valid(value: Any) -> bool:
        return isinstance(value, str) and bool(_UETR_RE.match(value.strip().lower()))

    @staticmethod
    def normalize(value: str) -> str:
        v = str(value).strip().lower()
        if not _UETR_RE.match(v):
            raise UetrError(f"invalid UETR (must be RFC 4122 v4 UUID): {value!r}")
        return v

    # -- registry ----------------------------------------------------------
    def register(
        self,
        uetr: Optional[str] = None,
        *,
        corridor: Optional[str] = None,
        currency: Optional[str] = None,
        message_id: Optional[str] = None,
        anchor: Optional[str] = None,
    ) -> UetrRecord:
        with self._lock:
            u = self.normalize(uetr) if uetr else self.generate()
            if u in self._records:
                raise UetrError(f"UETR already registered: {u}")
            rec = UetrRecord(
                uetr=u,
                created_at=self._clock(),
                corridor=corridor,
                currency=(currency.upper() if currency else None),
                message_id=message_id,
                anchor=anchor,
            )
            rec.history.append(
                _UetrEvent(seq=1, status="PDNG", detail="registered", at=self._clock())
            )
            self._records[u] = rec
            return rec

    def track(self, uetr: str, status: str, *, detail: str = "") -> UetrRecord:
        status = str(status).strip().upper()
        if status not in _GPI_STATUS:
            raise UetrError(
                f"invalid gpi status {status!r}; expected one of {sorted(_GPI_STATUS)}"
            )
        with self._lock:
            rec = self.get(uetr)
            if rec.current_status in ("ACCC", "RJCT"):
                raise UetrError(
                    f"UETR {rec.uetr} is terminal ({rec.current_status}); "
                    f"cannot transition to {status}"
                )
            rec.history.append(
                _UetrEvent(
                    seq=len(rec.history) + 1,
                    status=status,
                    detail=detail,
                    at=self._clock(),
                )
            )
            return rec

    def get(self, uetr: str) -> UetrRecord:
        u = self.normalize(uetr)
        try:
            return self._records[u]
        except KeyError as exc:  # noqa: BLE001
            raise UetrError(f"unknown UETR: {u}") from exc

    def search(
        self,
        *,
        status: Optional[str] = None,
        corridor: Optional[str] = None,
        currency: Optional[str] = None,
    ) -> List[UetrRecord]:
        want_status = status.strip().upper() if status else None
        want_ccy = currency.strip().upper() if currency else None
        out: List[UetrRecord] = []
        for rec in self._records.values():
            if want_status and rec.current_status != want_status:
                continue
            if corridor and rec.corridor != corridor:
                continue
            if want_ccy and rec.currency != want_ccy:
                continue
            out.append(rec)
        return sorted(out, key=lambda r: r.uetr)

    def all(self) -> List[UetrRecord]:
        return sorted(self._records.values(), key=lambda r: r.uetr)


# ----------------------------------------------------------- #35 rail registry
@dataclass(frozen=True)
class RailCapability:
    """Declared capabilities of a payment rail (#35)."""

    rail_id: str
    rail_type: RailType
    currencies: frozenset
    corridors: frozenset
    instant: bool
    iso20022_native: bool
    settlement_cycle: str  # T0 / T1 / T2
    max_amount: Optional[Decimal]
    # cost model
    fixed_fee: Decimal
    bps_fee: Decimal  # basis points on amount
    # operating window (UTC); None = 24/7
    cutoff_open: Optional[time] = None
    cutoff_close: Optional[time] = None
    typical_latency_seconds: int = 3600
    risk_weight: int = 10  # 1 (low) .. 100 (high)

    def supports(self, currency: str, corridor: str) -> bool:
        ccy_ok = not self.currencies or currency.upper() in self.currencies
        cor_ok = not self.corridors or corridor in self.corridors
        return ccy_ok and cor_ok

    def as_dict(self) -> Dict[str, Any]:
        return {
            "rail_id": self.rail_id,
            "rail_type": self.rail_type.value,
            "currencies": sorted(self.currencies),
            "corridors": sorted(self.corridors),
            "instant": self.instant,
            "iso20022_native": self.iso20022_native,
            "settlement_cycle": self.settlement_cycle,
            "max_amount": str(self.max_amount) if self.max_amount is not None else None,
            "fixed_fee": str(self.fixed_fee),
            "bps_fee": str(self.bps_fee),
            "cutoff_open": self.cutoff_open.isoformat() if self.cutoff_open else None,
            "cutoff_close": (
                self.cutoff_close.isoformat() if self.cutoff_close else None
            ),
            "typical_latency_seconds": self.typical_latency_seconds,
            "risk_weight": self.risk_weight,
        }


class RailRegistry:
    """Registry of rail capabilities (#35)."""

    def __init__(self) -> None:
        self._rails: Dict[str, RailCapability] = {}
        self._lock = threading.RLock()

    def register(self, cap: RailCapability) -> RailCapability:
        with self._lock:
            if cap.rail_id in self._rails:
                raise RailError(f"rail already registered: {cap.rail_id}")
            self._rails[cap.rail_id] = cap
            return cap

    def upsert(self, cap: RailCapability) -> RailCapability:
        with self._lock:
            self._rails[cap.rail_id] = cap
            return cap

    def get(self, rail_id: str) -> RailCapability:
        try:
            return self._rails[rail_id]
        except KeyError as exc:  # noqa: BLE001
            raise RailError(f"unknown rail: {rail_id}") from exc

    def all(self) -> List[RailCapability]:
        return sorted(self._rails.values(), key=lambda r: r.rail_id)

    def feasible(
        self, *, currency: str, corridor: str, amount: Decimal
    ) -> List[RailCapability]:
        out = []
        for cap in self._rails.values():
            if not cap.supports(currency, corridor):
                continue
            if cap.max_amount is not None and amount > cap.max_amount:
                continue
            out.append(cap)
        return sorted(out, key=lambda r: r.rail_id)


# --------------------------------------------------------- #39 cost optimization
@dataclass(frozen=True)
class CostQuote:
    rail_id: str
    amount: Decimal
    fixed_fee: Decimal
    variable_fee: Decimal
    total_fee: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "rail_id": self.rail_id,
            "amount": str(self.amount),
            "fixed_fee": str(self.fixed_fee),
            "variable_fee": str(self.variable_fee),
            "total_fee": str(self.total_fee),
        }


class RailCostOptimizer:
    """Compute rail cost and choose the cheapest feasible rail (#39)."""

    _CENT = Decimal("0.01")

    def quote(self, cap: RailCapability, amount: Any) -> CostQuote:
        amt = _money(amount)
        variable = (amt * cap.bps_fee / Decimal(10000)).quantize(self._CENT)
        total = (cap.fixed_fee + variable).quantize(self._CENT)
        return CostQuote(
            rail_id=cap.rail_id,
            amount=amt,
            fixed_fee=cap.fixed_fee,
            variable_fee=variable,
            total_fee=total,
        )

    def cheapest(
        self, caps: Sequence[RailCapability], amount: Any
    ) -> Tuple[CostQuote, List[CostQuote]]:
        if not caps:
            raise RailError("no rails supplied for cost optimization")
        quotes = sorted(
            (self.quote(c, amount) for c in caps),
            key=lambda q: (q.total_fee, q.rail_id),
        )
        return quotes[0], quotes


# --------------------------------------------------- #40 availability intelligence
@dataclass
class RailHealth:
    rail_id: str
    status: str  # UP / DEGRADED / DOWN
    last_checked: datetime
    detail: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "rail_id": self.rail_id,
            "status": self.status,
            "last_checked": self.last_checked.isoformat(),
            "detail": self.detail,
        }


_HEALTH_STATES = frozenset({"UP", "DEGRADED", "DOWN"})


class RailAvailabilityService:
    """Monitor rail health & cutoff-window availability (#40)."""

    def __init__(
        self, registry: RailRegistry, *, clock: Callable[[], datetime] = _utcnow
    ) -> None:
        self._registry = registry
        self._clock = clock
        self._health: Dict[str, RailHealth] = {}
        self._lock = threading.RLock()

    def report(self, rail_id: str, status: str, *, detail: str = "") -> RailHealth:
        status = str(status).strip().upper()
        if status not in _HEALTH_STATES:
            raise RailError(
                f"invalid health status {status!r}; expected {sorted(_HEALTH_STATES)}"
            )
        self._registry.get(rail_id)  # validate rail exists (fail-closed)
        with self._lock:
            h = RailHealth(
                rail_id=rail_id,
                status=status,
                last_checked=self._clock(),
                detail=detail,
            )
            self._health[rail_id] = h
            return h

    def health(self, rail_id: str) -> RailHealth:
        with self._lock:
            h = self._health.get(rail_id)
            if h is not None:
                return h
        # Unknown health defaults to UP (registered rail, never reported down).
        self._registry.get(rail_id)
        return RailHealth(rail_id=rail_id, status="UP", last_checked=self._clock())

    @staticmethod
    def _within_window(cap: RailCapability, at: time) -> bool:
        if cap.cutoff_open is None or cap.cutoff_close is None:
            return True  # 24/7
        if cap.cutoff_open <= cap.cutoff_close:
            return cap.cutoff_open <= at <= cap.cutoff_close
        # Window wraps midnight.
        return at >= cap.cutoff_open or at <= cap.cutoff_close

    def is_available(
        self, rail_id: str, *, at: Optional[datetime] = None
    ) -> Tuple[bool, str]:
        cap = self._registry.get(rail_id)
        when = (at or self._clock()).astimezone(timezone.utc)
        h = self.health(rail_id)
        if h.status == "DOWN":
            return False, f"rail {rail_id} is DOWN"
        if cap.instant and cap.cutoff_open is None:
            in_window = True
        else:
            in_window = self._within_window(cap, when.time())
        if not in_window:
            return False, f"outside {rail_id} cutoff window"
        if h.status == "DEGRADED":
            return True, f"rail {rail_id} is DEGRADED but within window"
        return True, "available"


# ------------------------------------------------------------- #33 routing engine
@dataclass(frozen=True)
class RouteOption:
    rail_id: str
    score: Decimal
    cost: CostQuote
    available: bool
    availability_reason: str
    settlement_cycle: str
    instant: bool
    breakdown: Mapping[str, str]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "rail_id": self.rail_id,
            "score": str(self.score),
            "cost": self.cost.as_dict(),
            "available": self.available,
            "availability_reason": self.availability_reason,
            "settlement_cycle": self.settlement_cycle,
            "instant": self.instant,
            "breakdown": dict(self.breakdown),
        }


class RoutingEngine:
    """Universal payment routing across rails (#33).

    Scores every feasible rail on cost, speed, availability and risk (with a
    configurable urgency weighting) and returns a deterministic ranked list.
    Unavailable rails are scored but ranked last so callers see the full picture
    yet never silently route over a closed rail.
    """

    # weight profiles by urgency (cost, speed, risk).  Availability is a hard gate.
    _PROFILES = {
        "normal": (Decimal("0.5"), Decimal("0.2"), Decimal("0.3")),
        "urgent": (Decimal("0.2"), Decimal("0.6"), Decimal("0.2")),
        "instant": (Decimal("0.1"), Decimal("0.8"), Decimal("0.1")),
    }
    _CYCLE_SPEED = {"T0": Decimal("100"), "T1": Decimal("60"), "T2": Decimal("30")}

    def __init__(
        self,
        registry: RailRegistry,
        availability: RailAvailabilityService,
        *,
        cost_optimizer: Optional[RailCostOptimizer] = None,
    ) -> None:
        self._registry = registry
        self._availability = availability
        self._cost = cost_optimizer or RailCostOptimizer()

    def route(
        self,
        *,
        currency: str,
        corridor: str,
        amount: Any,
        urgency: str = "normal",
        at: Optional[datetime] = None,
    ) -> List[RouteOption]:
        ccy = str(currency).upper()
        if not _CURRENCY_RE.match(ccy):
            raise RoutingError(f"currency must be ISO 4217 alpha-3: {currency!r}")
        amt = _money(amount)
        if amt <= 0:
            raise RoutingError("amount must be positive")
        profile = self._PROFILES.get(urgency.lower())
        if profile is None:
            raise RoutingError(
                f"unknown urgency {urgency!r}; expected {sorted(self._PROFILES)}"
            )
        w_cost, w_speed, w_risk = profile

        feasible = self._registry.feasible(currency=ccy, corridor=corridor, amount=amt)
        if not feasible:
            raise RoutingError(
                f"no rail supports {ccy} on corridor {corridor!r} for amount {amt}"
            )
        # For instant urgency, only instant rails qualify.
        if urgency.lower() == "instant":
            feasible = [c for c in feasible if c.instant]
            if not feasible:
                raise RoutingError(
                    f"no instant rail supports {ccy} on corridor {corridor!r}"
                )

        # Cost normalization: cheapest total fee -> best (1.0).
        quotes = {c.rail_id: self._cost.quote(c, amt) for c in feasible}
        max_fee = max((q.total_fee for q in quotes.values()), default=Decimal(0))

        options: List[RouteOption] = []
        for cap in feasible:
            q = quotes[cap.rail_id]
            cost_score = (
                (Decimal(1) - (q.total_fee / max_fee)) if max_fee > 0 else Decimal(1)
            )
            speed_score = self._CYCLE_SPEED.get(
                cap.settlement_cycle, Decimal("30")
            ) / Decimal("100")
            if cap.instant:
                speed_score = Decimal(1)
            risk_score = (Decimal(100) - Decimal(cap.risk_weight)) / Decimal(100)
            available, reason = self._availability.is_available(cap.rail_id, at=at)
            raw = w_cost * cost_score + w_speed * speed_score + w_risk * risk_score
            score = (raw if available else raw * Decimal("0.01")).quantize(
                Decimal("0.0001")
            )
            options.append(
                RouteOption(
                    rail_id=cap.rail_id,
                    score=score,
                    cost=q,
                    available=available,
                    availability_reason=reason,
                    settlement_cycle=cap.settlement_cycle,
                    instant=cap.instant,
                    breakdown={
                        "cost_score": str(cost_score.quantize(Decimal("0.0001"))),
                        "speed_score": str(speed_score.quantize(Decimal("0.0001"))),
                        "risk_score": str(risk_score.quantize(Decimal("0.0001"))),
                    },
                )
            )
        # Deterministic: available first, then score desc, then rail_id.
        options.sort(key=lambda o: (not o.available, -o.score, o.rail_id))
        return options


# ------------------------------------------------ #34 instant payments readiness
@dataclass(frozen=True)
class InstantAssessment:
    eligible: bool
    rail_id: Optional[str]
    reasons: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "eligible": self.eligible,
            "rail_id": self.rail_id,
            "reasons": list(self.reasons),
        }


class InstantPaymentsAssessor:
    """Assess instant / RTP eligibility for a payment (#34)."""

    def __init__(
        self,
        registry: RailRegistry,
        availability: RailAvailabilityService,
    ) -> None:
        self._registry = registry
        self._availability = availability

    def assess(
        self,
        *,
        currency: str,
        corridor: str,
        amount: Any,
        at: Optional[datetime] = None,
    ) -> InstantAssessment:
        ccy = str(currency).upper()
        amt = _money(amount)
        reasons: List[str] = []
        candidates = [
            c
            for c in self._registry.feasible(
                currency=ccy, corridor=corridor, amount=amt
            )
            if c.instant
        ]
        if not candidates:
            return InstantAssessment(
                eligible=False,
                rail_id=None,
                reasons=("no instant/RTP rail supports this currency+corridor+amount",),
            )
        for cap in sorted(candidates, key=lambda c: c.rail_id):
            available, reason = self._availability.is_available(cap.rail_id, at=at)
            if available:
                return InstantAssessment(
                    eligible=True,
                    rail_id=cap.rail_id,
                    reasons=(f"{cap.rail_id} available for instant settlement",),
                )
            reasons.append(f"{cap.rail_id}: {reason}")
        return InstantAssessment(eligible=False, rail_id=None, reasons=tuple(reasons))


# --------------------------------------------- #32 real-time bank API connectivity
class BankApiCapability(str, Enum):
    INITIATION = "INITIATION"  # payment initiation
    BALANCE = "BALANCE"
    STATEMENT = "STATEMENT"
    CONFIRMATION = "CONFIRMATION"


@dataclass(frozen=True)
class BankApiEndpoint:
    """A registered real-time bank API (metadata only; no secrets)."""

    bank_id: str
    bic: str
    base_url: str
    capabilities: frozenset
    iso20022: bool = True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "bank_id": self.bank_id,
            "bic": self.bic,
            "base_url": self.base_url,
            "capabilities": sorted(c.value for c in self.capabilities),
            "iso20022": self.iso20022,
        }


class BankApiConnector:
    """Prepare canonical real-time bank API requests (API-first, #32).

    This is the fail-closed shadow-mode connector: it validates the endpoint and
    the capability and returns the canonical request document that WOULD be sent —
    it never transmits.  Actual transmission requires a separately-gated live
    gateway (NO_DIRECT_PAYMENT_EXECUTION_BYPASS): ``transmit`` always raises here.
    """

    def __init__(self, endpoint: BankApiEndpoint, codec: Iso20022Codec) -> None:
        self._endpoint = endpoint
        self._codec = codec

    @property
    def endpoint(self) -> BankApiEndpoint:
        return self._endpoint

    def prepare_initiation(self, payment: CanonicalPayment) -> Dict[str, Any]:
        if BankApiCapability.INITIATION not in self._endpoint.capabilities:
            raise RailError(
                f"bank {self._endpoint.bank_id} does not support payment initiation"
            )
        if not payment.message_type.is_value_bearing:
            raise ValidationError(
                "initiation requires a value-bearing message (pain.001/pacs.008/pacs.009)"
            )
        return {
            "method": "POST",
            "url": f"{self._endpoint.base_url.rstrip('/')}/payments",
            "bank_id": self._endpoint.bank_id,
            "document": self._codec.serialize(payment),
            "anchor": self._codec.anchor(payment),
            "transmit": False,
            # Prepared request only — transmission is separately gated and
            # disabled (transmit() always raises). No evidence class.
            "canonicalEvidenceClass": None,
            "truthNote": (
                "prepared bank API request — not transmitted, no settlement "
                "or credit evidence"
            ),
        }

    def prepare_query(
        self, capability: "BankApiCapability | str", params: Mapping[str, Any]
    ) -> Dict[str, Any]:
        cap = (
            capability
            if isinstance(capability, BankApiCapability)
            else BankApiCapability(str(capability).upper())
        )
        if cap not in self._endpoint.capabilities:
            raise RailError(
                f"bank {self._endpoint.bank_id} does not support {cap.value}"
            )
        path = {
            BankApiCapability.BALANCE: "/accounts/balance",
            BankApiCapability.STATEMENT: "/accounts/statement",
            BankApiCapability.CONFIRMATION: "/payments/status",
        }[cap]
        return {
            "method": "GET",
            "url": f"{self._endpoint.base_url.rstrip('/')}{path}",
            "bank_id": self._endpoint.bank_id,
            "params": dict(params),
            "transmit": False,
        }

    def transmit(self, *_args: Any, **_kwargs: Any) -> None:
        """Fail-closed: live transmission is a separately-gated capability."""
        raise RailError(
            f"live transmission to {self._endpoint.bank_id} is disabled "
            "(API_FIRST_BANK_CONNECTIVITY: transmit is gated off in shadow-mode)"
        )


class BankApiRegistry:
    """Registry of real-time bank API endpoints + connector factory (#32)."""

    def __init__(self, codec: Iso20022Codec) -> None:
        self._codec = codec
        self._endpoints: Dict[str, BankApiEndpoint] = {}
        self._lock = threading.RLock()

    def register(
        self,
        *,
        bank_id: str,
        bic: str,
        base_url: str,
        capabilities: Sequence["BankApiCapability | str"],
        iso20022: bool = True,
    ) -> BankApiEndpoint:
        bic_v = _validate_bic(bic, field_name="bic")
        if not str(base_url).startswith("https://"):
            raise RailError("bank API base_url must be https:// (fail-closed)")
        caps = frozenset(
            c if isinstance(c, BankApiCapability) else BankApiCapability(str(c).upper())
            for c in capabilities
        )
        if not caps:
            raise RailError("at least one bank API capability required")
        with self._lock:
            if bank_id in self._endpoints:
                raise RailError(f"bank API already registered: {bank_id}")
            ep = BankApiEndpoint(
                bank_id=bank_id,
                bic=bic_v,
                base_url=base_url,
                capabilities=caps,
                iso20022=iso20022,
            )
            self._endpoints[bank_id] = ep
            return ep

    def get(self, bank_id: str) -> BankApiEndpoint:
        try:
            return self._endpoints[bank_id]
        except KeyError as exc:  # noqa: BLE001
            raise RailError(f"unknown bank API: {bank_id}") from exc

    def connector(self, bank_id: str) -> BankApiConnector:
        return BankApiConnector(self.get(bank_id), self._codec)

    def all(self) -> List[BankApiEndpoint]:
        return sorted(self._endpoints.values(), key=lambda e: e.bank_id)


# ================================================================= facade engine
class Iso20022RailsEngine:
    """High-level façade wiring the ISO 20022 & rails services together.

    The HTTP layer (services/koreiso) is a thin adapter over this.  Optionally
    seeds a standard KoreNet rail set so the routing/cost/availability services are
    immediately useful; pass ``seed=False`` for a blank registry.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        seed: bool = True,
    ) -> None:
        self.uetr = UetrService(clock=clock)
        self.beneficiary = BeneficiaryIntelligence()
        self.address = self.beneficiary._addr  # shared validator
        self.codec = Iso20022Codec(
            clock=clock, uetr_service=self.uetr, beneficiary=self.beneficiary
        )
        self.rails = RailRegistry()
        self.availability = RailAvailabilityService(self.rails, clock=clock)
        self.cost = RailCostOptimizer()
        self.routing = RoutingEngine(
            self.rails, self.availability, cost_optimizer=self.cost
        )
        self.instant = InstantPaymentsAssessor(self.rails, self.availability)
        self.bank_apis = BankApiRegistry(self.codec)
        if seed:
            self._seed_rails()

    def _seed_rails(self) -> None:
        """Seed the standard KoreNet rail capability set (#35)."""
        self.rails.register(
            RailCapability(
                rail_id="samos-rtgs",
                rail_type=RailType.RTGS,
                currencies=frozenset({"ZAR"}),
                corridors=frozenset({"ZA-ZA"}),
                instant=False,
                iso20022_native=True,
                settlement_cycle="T0",
                max_amount=None,
                fixed_fee=Decimal("15.00"),
                bps_fee=Decimal("0"),
                cutoff_open=time(6, 0),
                cutoff_close=time(16, 30),
                typical_latency_seconds=120,
                risk_weight=5,
            )
        )
        self.rails.register(
            RailCapability(
                rail_id="payshap-rtp",
                rail_type=RailType.RTP,
                currencies=frozenset({"ZAR"}),
                corridors=frozenset({"ZA-ZA"}),
                instant=True,
                iso20022_native=True,
                settlement_cycle="T0",
                max_amount=Decimal("3000000.00"),
                fixed_fee=Decimal("2.50"),
                bps_fee=Decimal("0"),
                cutoff_open=None,
                cutoff_close=None,
                typical_latency_seconds=10,
                risk_weight=8,
            )
        )
        self.rails.register(
            RailCapability(
                rail_id="eft-batch",
                rail_type=RailType.EFT,
                currencies=frozenset({"ZAR"}),
                corridors=frozenset({"ZA-ZA"}),
                instant=False,
                iso20022_native=False,
                settlement_cycle="T1",
                max_amount=None,
                fixed_fee=Decimal("1.00"),
                bps_fee=Decimal("0"),
                cutoff_open=time(0, 0),
                cutoff_close=time(15, 0),
                typical_latency_seconds=86400,
                risk_weight=15,
            )
        )
        self.rails.register(
            RailCapability(
                rail_id="fedwire",
                rail_type=RailType.RTGS,
                currencies=frozenset({"USD"}),
                corridors=frozenset({"US-US", "ZA-US"}),
                instant=False,
                iso20022_native=True,
                settlement_cycle="T0",
                max_amount=None,
                fixed_fee=Decimal("25.00"),
                bps_fee=Decimal("0"),
                cutoff_open=time(9, 0),
                cutoff_close=time(23, 0),
                typical_latency_seconds=300,
                risk_weight=6,
            )
        )
        self.rails.register(
            RailCapability(
                rail_id="swift-gpi",
                rail_type=RailType.SWIFT,
                currencies=frozenset({"USD", "EUR", "GBP", "ZAR"}),
                corridors=frozenset(),  # global
                instant=False,
                iso20022_native=True,
                settlement_cycle="T2",
                max_amount=None,
                fixed_fee=Decimal("30.00"),
                bps_fee=Decimal("5"),
                cutoff_open=None,
                cutoff_close=None,
                typical_latency_seconds=7200,
                risk_weight=20,
            )
        )
        self.rails.register(
            RailCapability(
                rail_id="internal-book",
                rail_type=RailType.INTERNAL,
                currencies=frozenset(),  # any
                corridors=frozenset(),  # any (on-us)
                instant=True,
                iso20022_native=True,
                settlement_cycle="T0",
                max_amount=None,
                fixed_fee=Decimal("0"),
                bps_fee=Decimal("0"),
                cutoff_open=None,
                cutoff_close=None,
                typical_latency_seconds=1,
                risk_weight=2,
            )
        )
