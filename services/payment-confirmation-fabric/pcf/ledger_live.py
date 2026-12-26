"""Ledger Live Bridge — canonical LedgerEvent, source authority model,
normalisers, idempotent inbox and ledger-delta detection.

Ledger Live Bridge is implemented *inside* the Payment Confirmation Fabric
(owner decision 2026-10-05: extend PCF in place, no parallel truth engine).

Authority is a property of PROVENANCE, never of the payload:

* Every event carries an ``EvidenceType`` whose ceiling bounds how much it can
  ever prove (a pacs.002 can never prove a beneficiary credit).
* Every event arrives over a channel whose source registration
  (``config/omegafinal/ledger-live-sources.v1.yaml``) bounds the authority the
  channel may assert. An unregistered or KoreNet-internal writer is capped at
  INSTRUCTION_SUBMITTED no matter what the payload claims — a KoreNet-minted
  MT910 is a KoreNet claim, not bank evidence.
* Effective ``SourceAuthorityLevel = min(evidence ceiling, channel ceiling)``.
  When the payload claimed more, the downgrade is recorded, never hidden.

RECONCILED_FINAL (level 9) is minted only by the reconciliation engine
(``ledger_recon``) — it is rejected on ingest.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import uuid
from dataclasses import dataclass, field, fields
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum, IntEnum
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Tuple

import yaml

from .money import money

DEFAULT_SOURCES_CONFIG = os.environ.get(
    "PCF_LEDGER_SOURCES_CONFIG", "config/omegafinal/ledger-live-sources.v1.yaml"
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# §8 Source authority model
# ---------------------------------------------------------------------------


class AuthorityLevel(IntEnum):
    KORENET_INTENT = 0
    INSTRUCTION_SUBMITTED = 1
    CONNECTOR_ACK = 2
    BANK_AGENT_ACK = 3
    POSTING_ADAPTER_ACK = 4
    BANK_LEDGER_OBSERVATION = 5
    BANK_AUTHORITATIVE_LEDGER_EVENT = 6
    CLEARING_SETTLEMENT_CONFIRMATION = 7
    DESTINATION_CREDIT_EVIDENCE = 8
    RECONCILED_FINAL = 9


class EvidenceType(str, Enum):
    INTERNAL_INTENT = "INTERNAL_INTENT"
    INSTRUCTION_RECORD = "INSTRUCTION_RECORD"
    CONNECTOR_ACK = "CONNECTOR_ACK"
    BANK_AGENT_ACK = "BANK_AGENT_ACK"
    POSTING_ADAPTER_ACK = "POSTING_ADAPTER_ACK"
    PAIN002 = "PAIN002"
    API_BALANCE_POLL = "API_BALANCE_POLL"
    API_TRANSACTION_POLL = "API_TRANSACTION_POLL"
    LEDGER_OBSERVATION = "LEDGER_OBSERVATION"
    MT942_INTERIM = "MT942_INTERIM"
    CAMT052_REPORT = "CAMT052_REPORT"
    LEDGER_EVENT = "LEDGER_EVENT"
    MT940_STATEMENT = "MT940_STATEMENT"
    MT950_STATEMENT = "MT950_STATEMENT"
    CAMT053_STATEMENT = "CAMT053_STATEMENT"
    CAMT054_NOTIFICATION = "CAMT054_NOTIFICATION"
    POSTING_CONFIRMATION = "POSTING_CONFIRMATION"
    PACS002_STATUS = "PACS002_STATUS"
    CLEARING_CONFIRMATION = "CLEARING_CONFIRMATION"
    DLT_FINALISED_TX = "DLT_FINALISED_TX"
    MT910_CREDIT_CONFIRMATION = "MT910_CREDIT_CONFIRMATION"
    DESTINATION_CREDIT = "DESTINATION_CREDIT"
    RECONCILIATION_RESULT = "RECONCILIATION_RESULT"


L = AuthorityLevel
E = EvidenceType

#: Maximum authority each evidence type can ever carry, irrespective of channel.
EVIDENCE_CEILING: Dict[EvidenceType, AuthorityLevel] = {
    E.INTERNAL_INTENT: L.KORENET_INTENT,
    E.INSTRUCTION_RECORD: L.INSTRUCTION_SUBMITTED,
    E.CONNECTOR_ACK: L.CONNECTOR_ACK,
    E.BANK_AGENT_ACK: L.BANK_AGENT_ACK,
    E.POSTING_ADAPTER_ACK: L.POSTING_ADAPTER_ACK,
    E.PAIN002: L.POSTING_ADAPTER_ACK,
    E.API_BALANCE_POLL: L.BANK_LEDGER_OBSERVATION,
    E.API_TRANSACTION_POLL: L.BANK_LEDGER_OBSERVATION,
    E.LEDGER_OBSERVATION: L.BANK_LEDGER_OBSERVATION,
    E.MT942_INTERIM: L.BANK_LEDGER_OBSERVATION,
    E.CAMT052_REPORT: L.BANK_LEDGER_OBSERVATION,
    E.LEDGER_EVENT: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    E.MT940_STATEMENT: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    E.MT950_STATEMENT: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    E.CAMT053_STATEMENT: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    E.CAMT054_NOTIFICATION: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    E.POSTING_CONFIRMATION: L.BANK_AUTHORITATIVE_LEDGER_EVENT,
    E.PACS002_STATUS: L.CLEARING_SETTLEMENT_CONFIRMATION,
    E.CLEARING_CONFIRMATION: L.CLEARING_SETTLEMENT_CONFIRMATION,
    E.DLT_FINALISED_TX: L.CLEARING_SETTLEMENT_CONFIRMATION,
    E.MT910_CREDIT_CONFIRMATION: L.DESTINATION_CREDIT_EVIDENCE,
    E.DESTINATION_CREDIT: L.DESTINATION_CREDIT_EVIDENCE,
    E.RECONCILIATION_RESULT: L.RECONCILED_FINAL,
}

#: Evidence types that may only be minted internally (never accepted on ingest).
INTERNAL_ONLY_TYPES = frozenset({E.RECONCILIATION_RESULT})


class ChannelClass(str, Enum):
    """How the evidence reached KoreNet. Bounds channel authority."""

    KORENET_INTERNAL = "KORENET_INTERNAL"  # KoreNet wrote it — a claim, not proof
    AGENT_RELAY_UNSIGNED = (
        "AGENT_RELAY_UNSIGNED"  # KoreNet-hosted agent, no bank signature
    )
    BANK_API_PULL = "BANK_API_PULL"  # credentialed pull from the bank's own API
    BANK_FILE_CHANNEL = "BANK_FILE_CHANNEL"  # H2H/SFTP/EBICS statement from the bank
    SWIFT_FIN = "SWIFT_FIN"  # FIN/MX message from the bank's BIC via SWIFT
    CLEARING_SYSTEM = "CLEARING_SYSTEM"  # RTGS/ACH/instant scheme confirmation
    BANK_PUSH_SIGNED = "BANK_PUSH_SIGNED"  # bank webhook with bank-verifiable signature
    DLT_NODE = "DLT_NODE"  # finalised block read from a validating node


CHANNEL_CEILING: Dict[ChannelClass, AuthorityLevel] = {
    ChannelClass.KORENET_INTERNAL: L.INSTRUCTION_SUBMITTED,
    ChannelClass.AGENT_RELAY_UNSIGNED: L.BANK_AGENT_ACK,
    ChannelClass.BANK_API_PULL: L.DESTINATION_CREDIT_EVIDENCE,
    ChannelClass.BANK_FILE_CHANNEL: L.DESTINATION_CREDIT_EVIDENCE,
    ChannelClass.SWIFT_FIN: L.DESTINATION_CREDIT_EVIDENCE,
    ChannelClass.CLEARING_SYSTEM: L.CLEARING_SETTLEMENT_CONFIRMATION,
    ChannelClass.BANK_PUSH_SIGNED: L.DESTINATION_CREDIT_EVIDENCE,
    ChannelClass.DLT_NODE: L.CLEARING_SETTLEMENT_CONFIRMATION,
}

UNREGISTERED_CEILING = L.INSTRUCTION_SUBMITTED


class Hosting(str, Enum):
    """§5 — infrastructure provenance is reported truthfully."""

    KORENET_HOSTED = "KORENET_HOSTED"
    BANK_HOSTED = "BANK_HOSTED"
    THIRD_PARTY_HOSTED = "THIRD_PARTY_HOSTED"


@dataclass(frozen=True)
class SourceRegistration:
    source_id: str  # verified principal (JWT sub / workload identity)
    institution_id: str
    channel: ChannelClass
    hosting: Hosting
    max_authority: AuthorityLevel
    ledger_types: Tuple[str, ...] = ()
    attested_until: Optional[str] = None
    approved_by: Optional[str] = None
    approval_ref: Optional[str] = None

    def effective_ceiling(self, at: Optional[str] = None) -> AuthorityLevel:
        cap = min(self.max_authority, CHANNEL_CEILING[self.channel])
        if self.attested_until and (at or _now()) > self.attested_until:
            return (
                UNREGISTERED_CEILING  # attestation lapsed — never trusted indefinitely
            )
        if not self.approval_ref:
            return min(
                cap, L.BANK_AGENT_ACK
            )  # unapproved registration cannot exceed agent ack
        return cap


class SourceRegistry:
    """Channel authority is configuration with owner approval — not code."""

    def __init__(
        self, entries: Iterable[SourceRegistration] = (), config_hash: str = ""
    ):
        self._by_id: Dict[str, SourceRegistration] = {e.source_id: e for e in entries}
        self.config_hash = config_hash

    @classmethod
    def load(cls, path: Optional[str] = None) -> "SourceRegistry":
        p = path or DEFAULT_SOURCES_CONFIG
        try:
            with open(p, "r", encoding="utf-8") as fh:
                text = fh.read()
        except FileNotFoundError:
            return cls((), config_hash="MISSING")
        raw = yaml.safe_load(text) or {}
        entries = []
        for s in raw.get("sources") or []:
            entries.append(
                SourceRegistration(
                    source_id=str(s["sourceId"]),
                    institution_id=str(s["institutionId"]),
                    channel=ChannelClass(s["channel"]),
                    hosting=Hosting(s.get("hosting", "KORENET_HOSTED")),
                    max_authority=AuthorityLevel[
                        s.get("maxAuthority", "BANK_AGENT_ACK")
                    ],
                    ledger_types=tuple(s.get("ledgerTypes") or ()),
                    attested_until=s.get("attestedUntil"),
                    approved_by=s.get("approvedBy"),
                    approval_ref=s.get("approvalRef"),
                )
            )
        return cls(entries, config_hash=sha256(text))

    def get(self, source_id: Optional[str]) -> Optional[SourceRegistration]:
        return self._by_id.get(source_id or "")

    def ceiling_for(
        self, source_id: Optional[str], institution_id: Optional[str]
    ) -> Tuple[AuthorityLevel, str]:
        reg = self.get(source_id)
        if reg is None:
            return UNREGISTERED_CEILING, "UNREGISTERED_SOURCE"
        if institution_id and reg.institution_id.upper() != institution_id.upper():
            return UNREGISTERED_CEILING, "SOURCE_NOT_REGISTERED_FOR_INSTITUTION"
        return reg.effective_ceiling(), f"REGISTERED:{reg.channel.value}"

    def summary(self) -> Dict[str, Any]:
        return {
            "configHash": self.config_hash,
            "registeredSources": len(self._by_id),
            "sources": [
                {
                    "sourceId": r.source_id,
                    "institutionId": r.institution_id,
                    "channel": r.channel.value,
                    "hosting": r.hosting.value,
                    "effectiveCeiling": r.effective_ceiling().name,
                    "approved": bool(r.approval_ref),
                    "attestedUntil": r.attested_until,
                }
                for r in self._by_id.values()
            ],
            "unregisteredCeiling": UNREGISTERED_CEILING.name,
        }


# ---------------------------------------------------------------------------
# §7 Canonical LedgerEvent
# ---------------------------------------------------------------------------


class LedgerType(str, Enum):
    KORENET = "KORENET"
    COMMON = "COMMON"
    BANK_SHADOW = "BANK_SHADOW"
    BANK_CORE = "BANK_CORE"
    NOSTRO = "NOSTRO"
    VOSTRO = "VOSTRO"
    SETTLEMENT = "SETTLEMENT"
    SUSPENSE = "SUSPENSE"
    DLT = "DLT"
    VAULT = "VAULT"
    TREASURY = "TREASURY"
    BENEFICIARY = "BENEFICIARY"


class LedgerEventType(str, Enum):
    """Lifecycle claim carried by the event (validated against authority)."""

    INSTRUCTION_CREATED = "INSTRUCTION_CREATED"
    VALIDATED = "VALIDATED"
    AUTHORIZED = "AUTHORIZED"
    SUBMITTED = "SUBMITTED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    ENTRY_POSTED = "ENTRY_POSTED"
    IN_CLEARING = "IN_CLEARING"
    SETTLED = "SETTLED"
    CREDITED = "CREDITED"
    AVAILABLE = "AVAILABLE"
    RETURNED = "RETURNED"
    REVERSED = "REVERSED"
    ON_HOLD = "ON_HOLD"
    BALANCE_REPORTED = "BALANCE_REPORTED"
    RECONCILED = "RECONCILED"


_PASCAL_OVERRIDES = {"uetr": "UETR", "kore_id": "KoreId"}


def _pascal(name: str) -> str:
    return _PASCAL_OVERRIDES.get(name) or "".join(
        p.capitalize() for p in name.split("_")
    )


@dataclass
class LedgerEvent:
    ledger_event_id: str
    correlation_id: Optional[str]
    uetr: Optional[str]
    instruction_id: Optional[str]
    payment_id: Optional[str]
    settlement_id: Optional[str]
    external_reference: Optional[str]
    kore_id: Optional[str]
    tenant_id: Optional[str]
    institution_id: Optional[str]
    account_id: Optional[str]
    ledger_id: Optional[str]
    ledger_type: str
    source_system: str
    source_node: Optional[str]
    source_agent: Optional[str]
    source_jurisdiction: Optional[str]
    event_type: str
    debit_credit_indicator: Optional[str]
    currency: Optional[str]
    asset: Optional[str]
    amount: Optional[str]
    balance_before: Optional[str]
    balance_after: Optional[str]
    available_balance: Optional[str]
    booked_balance: Optional[str]
    value_date: Optional[str]
    booking_date: Optional[str]
    transaction_timestamp: Optional[str]
    event_timestamp: str
    received_timestamp: str
    source_authority_level: int
    evidence_type: str
    evidence_reference: Optional[str]
    reconciliation_state: str
    confirmation_state: str
    settlement_state: str
    finality_state: str
    confidence_score: str
    raw_payload_reference: Optional[str]
    payload_hash: str
    signature: Optional[str]
    audit_id: str
    # provenance extensions (not in the base spec list, required for honesty)
    claimed_authority_level: int = 0
    authority_basis: str = ""
    channel: str = ChannelClass.KORENET_INTERNAL.value
    source_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {_pascal(f.name): getattr(self, f.name) for f in fields(self)}

    @property
    def authority(self) -> AuthorityLevel:
        return AuthorityLevel(self.source_authority_level)

    def keys(self) -> Dict[str, str]:
        out = {}
        for k in (
            "uetr",
            "correlation_id",
            "payment_id",
            "instruction_id",
            "settlement_id",
            "external_reference",
        ):
            v = getattr(self, k)
            if v:
                out[k] = str(v)
        return out


LEDGER_EVENT_FIELDS = tuple(_pascal(f.name) for f in fields(LedgerEvent))


def _amount(v: Any) -> Optional[str]:
    if v in (None, ""):
        return None
    return str(money(v, scale="0.0001"))


def build_event(
    *,
    evidence_type: EvidenceType,
    event_type: LedgerEventType,
    payload: Mapping[str, Any],
    source_system: str,
    source_id: Optional[str],
    registry: SourceRegistry,
    claimed_authority: Optional[AuthorityLevel] = None,
    ledger_type: LedgerType = LedgerType.BANK_CORE,
    raw_payload_reference: Optional[str] = None,
    signature: Optional[str] = None,
    allow_internal_types: bool = False,
    **attrs: Any,
) -> LedgerEvent:
    """Construct a canonical event with provenance-bounded authority."""
    if evidence_type in INTERNAL_ONLY_TYPES and not allow_internal_types:
        raise ValueError(
            f"{evidence_type.value} may only be minted by the reconciliation engine"
        )
    payload_hash = sha256(canonical_json(payload))
    ceiling_e = EVIDENCE_CEILING[evidence_type]
    ceiling_c, basis = (
        (L.RECONCILED_FINAL, "INTERNAL_RECONCILIATION_ENGINE")
        if allow_internal_types and evidence_type in INTERNAL_ONLY_TYPES
        else registry.ceiling_for(source_id, attrs.get("institution_id"))
    )
    claimed = claimed_authority if claimed_authority is not None else ceiling_e
    effective = min(claimed, ceiling_e, ceiling_c)
    if effective < claimed:
        basis = f"{basis};DOWNGRADED_FROM_{AuthorityLevel(claimed).name}"
    ext = attrs.get("external_reference") or attrs.get("evidence_reference") or ""
    event_id = (
        "LE-"
        + sha256(f"{source_system}|{evidence_type.value}|{ext}|{payload_hash}")[:32]
    )
    now = _now()
    return LedgerEvent(
        ledger_event_id=event_id,
        correlation_id=attrs.get("correlation_id"),
        uetr=attrs.get("uetr"),
        instruction_id=attrs.get("instruction_id"),
        payment_id=attrs.get("payment_id"),
        settlement_id=attrs.get("settlement_id"),
        external_reference=attrs.get("external_reference"),
        kore_id=attrs.get("kore_id"),
        tenant_id=attrs.get("tenant_id"),
        institution_id=attrs.get("institution_id"),
        account_id=attrs.get("account_id"),
        ledger_id=attrs.get("ledger_id"),
        ledger_type=ledger_type.value,
        source_system=source_system,
        source_node=attrs.get("source_node"),
        source_agent=attrs.get("source_agent"),
        source_jurisdiction=attrs.get("source_jurisdiction"),
        event_type=event_type.value,
        debit_credit_indicator=(attrs.get("debit_credit_indicator") or None),
        currency=(attrs.get("currency") or None),
        asset=attrs.get("asset"),
        amount=_amount(attrs.get("amount")),
        balance_before=_amount(attrs.get("balance_before")),
        balance_after=_amount(attrs.get("balance_after")),
        available_balance=_amount(attrs.get("available_balance")),
        booked_balance=_amount(attrs.get("booked_balance")),
        value_date=attrs.get("value_date"),
        booking_date=attrs.get("booking_date"),
        transaction_timestamp=attrs.get("transaction_timestamp"),
        event_timestamp=attrs.get("event_timestamp") or now,
        received_timestamp=now,
        source_authority_level=int(effective),
        evidence_type=evidence_type.value,
        evidence_reference=attrs.get("evidence_reference"),
        reconciliation_state=attrs.get("reconciliation_state", "UNRECONCILED"),
        confirmation_state=attrs.get("confirmation_state", "UNCONFIRMED"),
        settlement_state=attrs.get("settlement_state", "UNKNOWN"),
        finality_state=attrs.get("finality_state", "NOT_FINAL"),
        confidence_score=format(Decimal(int(effective)) / Decimal(9), ".4f"),
        raw_payload_reference=raw_payload_reference,
        payload_hash=payload_hash,
        signature=signature,
        audit_id=str(uuid.uuid4()),
        claimed_authority_level=int(claimed),
        authority_basis=basis,
        channel=(
            registry.get(source_id).channel.value
            if registry.get(source_id)
            else ChannelClass.KORENET_INTERNAL.value
        ),
        source_id=source_id,
    )


# ---------------------------------------------------------------------------
# Normalisers — ISO 20022 / SWIFT MT / API payloads
# ---------------------------------------------------------------------------

_PACS002_STATUS = {
    "ACSC": LedgerEventType.SETTLED,  # AcceptedSettlementCompleted (debtor side)
    "ACCC": LedgerEventType.CREDITED,  # AcceptedCreditSettlementCompleted
    "ACSP": LedgerEventType.ACCEPTED,
    "ACTC": LedgerEventType.ACCEPTED,
    "ACCP": LedgerEventType.ACCEPTED,
    "PDNG": LedgerEventType.SUBMITTED,
    "RJCT": LedgerEventType.REJECTED,
}


def from_pacs002(
    msg: Mapping[str, Any], *, source_id: Optional[str], registry: SourceRegistry, **ctx
) -> LedgerEvent:
    sts = str(msg.get("TxSts") or msg.get("txSts") or "").upper()
    et = _PACS002_STATUS.get(sts)
    if et is None:
        raise ValueError(f"unrecognised pacs.002 TxSts {sts!r}")
    ev_type = E.PACS002_STATUS
    # ACCC asserts a creditor-side credit; still bounded by PACS002 ceiling (7) —
    # beneficiary credit needs creditor-bank ledger evidence (level 8).
    return build_event(
        evidence_type=ev_type,
        event_type=et,
        payload=msg,
        source_system=ctx.pop("source_system", "iso20022.pacs002"),
        source_id=source_id,
        registry=registry,
        ledger_type=LedgerType.SETTLEMENT,
        uetr=msg.get("UETR") or msg.get("uetr"),
        external_reference=msg.get("OrgnlEndToEndId") or msg.get("OrgnlTxId"),
        instruction_id=msg.get("OrgnlInstrId"),
        evidence_reference=msg.get("MsgId"),
        **ctx,
    )


def from_camt_entry(
    entry: Mapping[str, Any],
    *,
    message: str,
    source_id: Optional[str],
    registry: SourceRegistry,
    **ctx,
) -> LedgerEvent:
    """camt.052/053/054 entry (already XML-parsed to a mapping)."""
    ev_type = {
        "camt.052": E.CAMT052_REPORT,
        "camt.053": E.CAMT053_STATEMENT,
        "camt.054": E.CAMT054_NOTIFICATION,
    }[message]
    sts = str(entry.get("Sts") or "BOOK").upper()
    rvsl = str(entry.get("RvslInd") or "").lower() == "true"
    et = (
        LedgerEventType.REVERSED
        if rvsl
        else (
            LedgerEventType.ENTRY_POSTED
            if sts in ("BOOK", "BOOKED")
            else LedgerEventType.SUBMITTED
        )
    )
    if sts in ("PDNG", "PENDING", "INFO"):
        ctx.setdefault("confirmation_state", "PENDING_BOOKING")
    return build_event(
        evidence_type=ev_type,
        event_type=et,
        payload=entry,
        source_system=ctx.pop("source_system", f"iso20022.{message}"),
        source_id=source_id,
        registry=registry,
        claimed_authority=(
            None if sts in ("BOOK", "BOOKED") else L.BANK_LEDGER_OBSERVATION
        ),
        uetr=entry.get("UETR"),
        external_reference=entry.get("EndToEndId") or entry.get("NtryRef"),
        evidence_reference=entry.get("AcctSvcrRef"),
        amount=entry.get("Amt"),
        currency=entry.get("Ccy"),
        debit_credit_indicator=(
            "C" if str(entry.get("CdtDbtInd", "")).upper().startswith("C") else "D"
        ),
        booking_date=entry.get("BookgDt"),
        value_date=entry.get("ValDt"),
        **ctx,
    )


# --- SWIFT MT940 / MT942 / MT950 ------------------------------------------

_MT_TYPES = {"940": E.MT940_STATEMENT, "942": E.MT942_INTERIM, "950": E.MT950_STATEMENT}
_TAG = re.compile(r"^:(\d{2}[A-Z]?):", re.M)
_BAL = re.compile(r"^([CD])(\d{6})([A-Z]{3})([\d,]+)$")
_L61 = re.compile(
    r"^(?P<vd>\d{6})(?P<ed>\d{4})?(?P<dc>R?[CD])(?P<fc>[A-Z])?(?P<amt>[\d,]+)"
    r"(?P<tt>[A-Z]\w{3})(?P<ref>[^/\n]*?)(?://(?P<bref>[^\n]*))?(?:\n(?P<sup>.*))?$",
    re.S,
)
_UETR = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", re.I
)


def _mt_amount(s: str) -> str:
    return s.replace(",", ".").rstrip(".") or "0"


def _yymmdd(s: str) -> str:
    return f"20{s[0:2]}-{s[2:4]}-{s[4:6]}"


def parse_swift_statement(text: str, mt_type: str) -> Dict[str, Any]:
    """Parse block-4 content of an MT940/942/950. MT949 is not a standard
    SWIFT category-9 message and is rejected rather than guessed at."""
    if mt_type not in _MT_TYPES:
        raise ValueError(f"MT{mt_type} not supported (supported: 940, 942, 950)")
    parts = _TAG.split(text.replace("\r\n", "\n"))
    tags: List[Tuple[str, str]] = [
        (parts[i], parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)
    ]
    out: Dict[str, Any] = {"mtType": mt_type, "lines": []}
    pending: Optional[Dict[str, Any]] = None
    for tag, val in tags:
        if tag == "20":
            out["transactionReference"] = val
        elif tag == "25":
            out["account"] = val
        elif tag == "28C":
            out["statementNumber"] = val
        elif tag in ("60F", "60M", "62F", "62M", "64", "65"):
            m = _BAL.match(val.replace("\n", ""))
            if m:
                amt = Decimal(_mt_amount(m.group(4)))
                out[tag] = {
                    "date": _yymmdd(m.group(2)),
                    "currency": m.group(3),
                    "amount": str(amt if m.group(1) == "C" else -amt),
                }
        elif tag == "61":
            m = _L61.match(val)
            if not m:
                raise ValueError(f"unparseable :61: line {val!r}")
            pending = {
                "valueDate": _yymmdd(m.group("vd")),
                "dc": m.group("dc"),
                "amount": _mt_amount(m.group("amt")),
                "transactionType": m.group("tt"),
                "customerReference": (m.group("ref") or "").strip(),
                "bankReference": (m.group("bref") or "").strip() or None,
                "narrative": (m.group("sup") or "").strip(),
            }
            out["lines"].append(pending)
        elif tag == "86" and pending is not None:
            pending["narrative"] = (pending.get("narrative", "") + " " + val).strip()
    if "account" not in out:
        raise ValueError("statement missing :25: account")
    return out


def from_swift_statement(
    text: str,
    mt_type: str,
    *,
    source_id: Optional[str],
    registry: SourceRegistry,
    **ctx,
) -> List[LedgerEvent]:
    stmt = parse_swift_statement(text, mt_type)
    ev_type = _MT_TYPES[mt_type]
    ccy = (stmt.get("60F") or stmt.get("60M") or stmt.get("62F") or {}).get("currency")
    ref = stmt.get("transactionReference")
    ledger_type = ctx.pop("ledger_type", LedgerType.BANK_CORE)
    events: List[LedgerEvent] = []
    for i, line in enumerate(stmt["lines"]):
        dc = line["dc"]
        reversal = dc.startswith("R")
        uetr_m = _UETR.search(
            line.get("narrative", "") + " " + line.get("customerReference", "")
        )
        events.append(
            build_event(
                evidence_type=ev_type,
                event_type=(
                    LedgerEventType.REVERSED
                    if reversal
                    else LedgerEventType.ENTRY_POSTED
                ),
                payload={
                    "statementRef": ref,
                    "account": stmt["account"],
                    "line": i,
                    **line,
                },
                source_system=f"swift.mt{mt_type}",
                source_id=source_id,
                registry=registry,
                ledger_type=ledger_type,
                account_id=stmt["account"],
                uetr=uetr_m.group(0).lower() if uetr_m else None,
                external_reference=line.get("customerReference") or None,
                evidence_reference=f"{ref}:{line.get('bankReference') or i}",
                amount=line["amount"],
                currency=ccy,
                debit_credit_indicator=dc[-1],
                value_date=line["valueDate"],
                **ctx,
            )
        )
    close = stmt.get("62F") or stmt.get("62M")
    if close:
        events.append(
            build_event(
                evidence_type=ev_type,
                event_type=LedgerEventType.BALANCE_REPORTED,
                payload={
                    "statementRef": ref,
                    "account": stmt["account"],
                    "closing": close,
                    "opening": stmt.get("60F") or stmt.get("60M"),
                    "available": stmt.get("64"),
                },
                source_system=f"swift.mt{mt_type}",
                source_id=source_id,
                registry=registry,
                ledger_type=ledger_type,
                account_id=stmt["account"],
                evidence_reference=f"{ref}:balance",
                currency=close["currency"],
                balance_before=(stmt.get("60F") or stmt.get("60M") or {}).get("amount"),
                booked_balance=close["amount"],
                balance_after=close["amount"],
                available_balance=(stmt.get("64") or {}).get("amount"),
                booking_date=close["date"],
                **ctx,
            )
        )
    return events


def from_balance_poll(
    snapshot: Mapping[str, Any],
    *,
    source_id: Optional[str],
    registry: SourceRegistry,
    **ctx,
) -> LedgerEvent:
    return build_event(
        evidence_type=E.API_BALANCE_POLL,
        event_type=LedgerEventType.BALANCE_REPORTED,
        payload=snapshot,
        source_system=ctx.pop("source_system", "bank.api.balance"),
        source_id=source_id,
        registry=registry,
        account_id=snapshot.get("accountId"),
        currency=snapshot.get("currency"),
        booked_balance=snapshot.get("booked"),
        available_balance=snapshot.get("available"),
        balance_after=snapshot.get("booked"),
        evidence_reference=snapshot.get("asOf"),
        event_timestamp=snapshot.get("asOf"),
        **ctx,
    )


# --- Existing PCF evidence rows → LedgerEvents ------------------------------

#: Evidence rows already collected by pg_source/mssql_source. Their writer
#: provenance is not channel-attested in the estate (see
#: BANK-CONFIRMATION-PROVENANCE-REPORT.md: FIRST_WRITER=KORENET_INTERNAL_SOURCE),
#: so they enter as KORENET_INTERNAL claims unless the row carries a registered
#: source id.
_PCF_KIND_MAP = {
    "bank_acks": (E.BANK_AGENT_ACK, LedgerEventType.ACCEPTED),
    "inward_confirmations": (E.MT910_CREDIT_CONFIRMATION, LedgerEventType.CREDITED),
    "statement_entries": (E.CAMT053_STATEMENT, LedgerEventType.ENTRY_POSTED),
    "settlement_confirmations": (E.CLEARING_CONFIRMATION, LedgerEventType.SETTLED),
    "reversals": (E.LEDGER_EVENT, LedgerEventType.REVERSED),
}


def from_pcf_evidence(
    payment: Mapping[str, Any],
    ev: Mapping[str, List[Mapping[str, Any]]],
    registry: SourceRegistry,
) -> List[LedgerEvent]:
    out: List[LedgerEvent] = []
    uetr = str(payment.get("uetr") or "") or None
    if payment:
        out.append(
            build_event(
                evidence_type=E.INSTRUCTION_RECORD,
                event_type=LedgerEventType.SUBMITTED,
                payload=dict(payment),
                source_system="railsync.canonical_payment",
                source_id=None,
                registry=registry,
                ledger_type=LedgerType.KORENET,
                uetr=uetr,
                payment_id=payment.get("kore_id"),
                kore_id=payment.get("kore_id"),
                amount=payment.get("expected_gross_amount"),
                currency=payment.get("currency"),
                external_reference=payment.get("end_to_end_id"),
            )
        )
    for kind, rows in ev.items():
        if kind not in _PCF_KIND_MAP:
            continue
        ev_type, et = _PCF_KIND_MAP[kind]
        for r in rows:
            out.append(
                build_event(
                    evidence_type=ev_type,
                    event_type=et,
                    payload=dict(r),
                    source_system=f"pcf.{kind}",
                    source_id=r.get("registered_source_id"),
                    registry=registry,
                    uetr=str(r.get("uetr") or uetr or "") or None,
                    institution_id=r.get("bic") or r.get("bank_bic"),
                    account_id=r.get("account") or r.get("account_number"),
                    amount=r.get("amount"),
                    currency=r.get("currency"),
                    debit_credit_indicator=r.get("credit_debit"),
                    value_date=str(r.get("value_date") or "")[:10] or None,
                    external_reference=r.get("reference") or r.get("statement_ref"),
                    evidence_reference=str(r.get("id") or r.get("evidence_id") or ""),
                )
            )
    return out


# ---------------------------------------------------------------------------
# Idempotent inbox + correlation index + delta detection
# ---------------------------------------------------------------------------


@dataclass
class IngestResult:
    accepted: bool
    duplicate: bool
    event: LedgerEvent
    supersession_conflict: Optional[str] = None
    balance_delta: Optional[Dict[str, Any]] = None


class LedgerEventStore:
    """Inbox with dedupe (by LedgerEventId) and correlation index.

    ``writer`` (optional) persists to MSSQL ``ledger.LedgerEvents``; if it
    raises a duplicate-key error the event is reported as a duplicate. Without
    a writer the store is MEMORY_ONLY and reports so on /health.
    """

    _KEY_FIELDS = (
        "uetr",
        "correlation_id",
        "payment_id",
        "instruction_id",
        "settlement_id",
        "external_reference",
    )

    def __init__(
        self,
        writer: Optional[Callable[[LedgerEvent], bool]] = None,
        max_events: int = 200_000,
        reader=None,
    ):
        self._lock = threading.RLock()
        self._events: Dict[str, LedgerEvent] = {}
        self._index: Dict[Tuple[str, str], List[str]] = {}
        self._by_ref: Dict[Tuple[str, str, str], str] = {}
        self._balances: Dict[Tuple[Optional[str], ...], Tuple[str, str, int]] = {}
        self._writer = writer
        self._reader = reader
        self._max = max_events

    @property
    def persistence(self) -> str:
        return "MSSQL" if self._writer else "MEMORY_ONLY"

    @property
    def durable_reader_configured(self) -> bool:
        return self._reader is not None

    def assert_durable_ready(self) -> None:
        """Prove both durable SQL sides before serving production traffic.

        Configuration alone is not evidence of durability: the writer and
        reader implementations perform live database identity and schema
        checks.  Memory-only operation remains available to unit tests but is
        not allowed through the production startup path.
        """
        if self._writer is None or self._reader is None:
            raise RuntimeError(
                "Durable SQL ledger evidence writer and reader are required"
            )
        writer_check = getattr(self._writer, "assert_ready", None)
        reader_check = getattr(self._reader, "assert_ready", None)
        if not callable(writer_check) or not callable(reader_check):
            raise RuntimeError(
                "Durable SQL ledger evidence components do not implement readiness verification"
            )
        writer_check()
        reader_check()

    @staticmethod
    def _duplicate(event: LedgerEvent, original: LedgerEvent) -> IngestResult:
        identity = (
            "ledger_event_id",
            "payload_hash",
            "tenant_id",
            "source_system",
            "source_id",
            "evidence_type",
            "event_type",
            "source_authority_level",
            "claimed_authority_level",
            "institution_id",
            "uetr",
            "instruction_id",
            "payment_id",
            "settlement_id",
            "external_reference",
            "account_id",
            "ledger_id",
            "ledger_type",
            "currency",
            "asset",
            "debit_credit_indicator",
        )
        if any(getattr(event, field) != getattr(original, field) for field in identity):
            raise RuntimeError("Ledger event identity reused with conflicting evidence")
        for field in (
            "amount",
            "balance_before",
            "balance_after",
            "available_balance",
            "booked_balance",
        ):
            current = getattr(event, field)
            stored = getattr(original, field)
            if current is None or stored is None:
                if current != stored:
                    raise RuntimeError(
                        "Ledger event identity reused with conflicting financial values"
                    )
            elif Decimal(current) != Decimal(stored):
                raise RuntimeError(
                    "Ledger event identity reused with conflicting financial values"
                )
        return IngestResult(False, True, original)

    @staticmethod
    def _validate_financial(event: LedgerEvent) -> None:
        for field in (
            "amount",
            "balance_before",
            "balance_after",
            "available_balance",
            "booked_balance",
        ):
            value = getattr(event, field)
            if value is None:
                continue
            try:
                if isinstance(value, (bool, float)) or not Decimal(value).is_finite():
                    raise ValueError("Invalid financial observation")
            except (ArithmeticError, TypeError, ValueError):
                raise ValueError("Invalid financial observation") from None

    def ingest(self, event: LedgerEvent) -> IngestResult:
        self._validate_financial(event)
        tenant = getattr(self._reader, "tenant_id", None)
        if tenant is not None and event.tenant_id != tenant:
            raise ValueError(
                "Ledger evidence tenant does not match configured SQL storage"
            )
        with self._lock:
            if event.ledger_event_id in self._events:
                return self._duplicate(event, self._events[event.ledger_event_id])
            if self._writer is not None and not self._writer(event):
                if self._reader is not None:
                    original = self.get(event.ledger_event_id)
                    if original is None:
                        raise RuntimeError(
                            "SQL duplicate ledger evidence could not be recovered"
                        )
                    return self._duplicate(event, original)
                return IngestResult(False, True, event)
            conflict = None
            if event.evidence_reference:
                rk = (
                    event.source_system,
                    event.evidence_type,
                    event.evidence_reference,
                )
                prior = self._by_ref.get(rk)
                if prior and self._events[prior].payload_hash != event.payload_hash:
                    conflict = prior  # same external reference, different content — never silently supersede
                self._by_ref.setdefault(rk, event.ledger_event_id)
            if len(self._events) >= self._max:
                raise RuntimeError("ledger event store capacity reached — fail closed")
            self._events[event.ledger_event_id] = event
            for k in self._KEY_FIELDS:
                v = getattr(event, k)
                if v:
                    self._index.setdefault((k, str(v)), []).append(
                        event.ledger_event_id
                    )
            delta = self._delta(event)
            return IngestResult(True, False, event, conflict, delta)

    def _delta(self, ev: LedgerEvent) -> Optional[Dict[str, Any]]:
        if ev.booked_balance is None or not ev.account_id or not ev.currency:
            return None
        key = (
            ev.tenant_id,
            ev.institution_id,
            ev.account_id,
            ev.ledger_id,
            ev.ledger_type,
            ev.currency,
            ev.asset,
            ev.source_system,
            ev.source_id,
        )
        prev = self._balances.get(key)
        self._balances[key] = (
            ev.booked_balance,
            ev.ledger_event_id,
            ev.source_authority_level,
        )
        if prev is None or Decimal(prev[0]) == Decimal(ev.booked_balance):
            return None
        return {
            "tenantId": ev.tenant_id,
            "accountId": ev.account_id,
            "institutionId": ev.institution_id,
            "ledgerId": ev.ledger_id,
            "ledgerType": ev.ledger_type,
            "currency": ev.currency,
            "asset": ev.asset,
            "sourceSystem": ev.source_system,
            "sourceId": ev.source_id,
            "previousLedgerEventId": prev[1],
            "currentLedgerEventId": ev.ledger_event_id,
            "comparisonScope": "PROCESS_OBSERVATIONS",
            "previousBooked": prev[0],
            "currentBooked": ev.booked_balance,
            "delta": str(Decimal(ev.booked_balance) - Decimal(prev[0])),
            "authorityLevel": min(prev[2], ev.source_authority_level),
        }

    def related(self, **keys: Optional[str]) -> List[LedgerEvent]:
        if self._reader is not None:
            return self._reader(**keys)
        with self._lock:
            ids: List[str] = []
            seen = set()
            for k, v in keys.items():
                if not v:
                    continue
                for eid in self._index.get((k, str(v)), []):
                    if eid not in seen:
                        seen.add(eid)
                        ids.append(eid)
            return [self._events[i] for i in ids]

    def get(self, event_id: str) -> Optional[LedgerEvent]:
        if self._reader is not None:
            events = self._reader(ledger_event_id=event_id)
            if len(events) > 1:
                raise RuntimeError("Persisted ledger event identity is not unique")
            return events[0] if events else None
        return self._events.get(event_id)

    def __len__(self) -> int:
        return len(self._events)

    def stats(self) -> Dict[str, Any]:
        by_level: Dict[str, int] = {}
        for e in self._events.values():
            n = AuthorityLevel(e.source_authority_level).name
            by_level[n] = by_level.get(n, 0) + 1
        return {
            "events": len(self._events),
            "persistence": self.persistence,
            "byAuthority": by_level,
            "readThrough": self.durable_reader_configured,
            "countScope": "PROCESS_CACHE",
        }


def lineage(event: LedgerEvent, registry: SourceRegistry) -> Dict[str, Any]:
    """§6 end-to-end lineage: why do we believe this event, at this level?"""
    reg = registry.get(event.source_id)
    return {
        "ledgerEventId": event.ledger_event_id,
        "payloadHash": event.payload_hash,
        "rawPayloadReference": event.raw_payload_reference,
        "evidenceType": event.evidence_type,
        "evidenceCeiling": EVIDENCE_CEILING[EvidenceType(event.evidence_type)].name,
        "channel": event.channel,
        "sourceId": event.source_id,
        "sourceRegistration": (
            None
            if reg is None
            else {
                "institutionId": reg.institution_id,
                "hosting": reg.hosting.value,
                "approvalRef": reg.approval_ref,
                "attestedUntil": reg.attested_until,
            }
        ),
        "claimedAuthority": AuthorityLevel(event.claimed_authority_level).name,
        "effectiveAuthority": AuthorityLevel(event.source_authority_level).name,
        "authorityBasis": event.authority_basis,
        "registryConfigHash": registry.config_hash,
    }
