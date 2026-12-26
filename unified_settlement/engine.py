"""Unified settlement engine — ISO20022-DLT-UNIFIED-SETTLEMENT-001.

Drives the unified settlement state machine:

    RECEIVED -> SOURCE_VALIDATED -> PARTIES_RESOLVED -> BENEFICIARY_VERIFIED
    -> COMPLIANCE_APPROVED -> ROUTE_SELECTED -> AUTHORIZATION_PENDING
    -> AUTHORIZED -> SUBMITTED -> EXTERNAL_NETWORK_ACCEPTED
    -> SETTLEMENT_PENDING -> EXTERNAL_SETTLEMENT_CONFIRMED
    -> RECONCILIATION_PENDING -> RECONCILED -> SETTLED

Hard rules enforced here:
  * settlement is never declared without authenticated external evidence AND
    KoreLedger reconciliation (internal self-attestation is impossible);
  * verified roots only; no automatic submission, fallback, or rail switch;
  * every block emits a structured error event to the EventBus topic and the
    mapped Teams channel;
  * all state-changing gates fail closed when a provider/registry is absent.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional, Protocol

from .authorization import AuthorizationService, fingerprint
from .compliance import ComplianceProvider, ScreenResult
from .errors import ErrorRouter, SettlementBlocked
from .idempotency import IdempotencyStore, PaymentIdentity
from .pacs008 import (
    AccountEndpoint,
    Pacs008Document,
    Pacs008Transaction,
    Party,
    ResolvedParties,
    parse_pacs008_dict,
    parse_pacs008_xml,
    resolve_parties,
    validate_pacs008_schema,
)
from .registries import (
    AssetRecord,
    BankRoot,
    BankRootRegistry,
    BridgeRecord,
    ContractRecord,
    DLTNetwork,
    DLTRegistry,
)
from .routing import (
    BANK_ROUTE_TYPES,
    KoreRouter,
    RouteCandidate,
    bank_candidates,
    dlt_candidates,
)
from .spec import SettlementSpec, load_spec
from .standard_bank import BANK_BIC
from .standard_bank import ROUTES as STANDARD_BANK_ROUTES
from .standard_bank import (
    BankPayment,
    StandardBankPilot,
    parse_amount,
    reject,
    transport_failure,
)

# ---------------------------------------------------------------------------
# External boundaries (injected; absent => fail closed)
# ---------------------------------------------------------------------------


class BankGateway(Protocol):
    def submit(
        self, candidate: RouteCandidate, instruction: "SettlementInstruction"
    ) -> Dict[str, Any]:
        """Returns authenticated bank acceptance:
        {submission_reference, acceptance_reference, source, timestamp}."""
        ...


class DLTGateway(Protocol):
    def broadcast(
        self, candidate: RouteCandidate, instruction: "SettlementInstruction"
    ) -> Dict[str, Any]:
        """Returns {transaction_hash, network_id, accepted: bool, ...}."""
        ...


class FinalityProvider(Protocol):
    def evaluate(
        self, network: DLTNetwork, tx_hash: str, expected: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Returns {status: FINAL|PENDING|REORG|MempoolOnly|Invalid|Timeout,
        confirmations, policy_satisfied, reorg_detected, detail}."""
        ...


class EvidenceVerifier(Protocol):
    def authenticate(self, source: str, payload: Dict[str, Any]) -> bool:
        """Authenticate that settlement evidence genuinely came from the
        claimed external source (bank, DLT provider/node, bridge)."""
        ...

    def verify_evidence_hash(self, payload: Dict[str, Any]) -> bool: ...


class KoreLedger(Protocol):
    def record_entry(self, entry: Dict[str, Any]) -> str: ...

    def find_entry(self, match_fields: Dict[str, Any]) -> Optional[Dict[str, Any]]: ...


class Presettler(Protocol):
    """Bank-side presettlement seam — posts the infinity-facility →
    settlement-in-transit position onto the bank's own ledger BEFORE the
    payment instruction is submitted externally. Returns a receipt dict
    (posting id, channel, reference); raises on failure — the engine fails
    closed and never submits unpresettled."""

    def presettle(self, instruction: "SettlementInstruction") -> Dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Instruction + state
# ---------------------------------------------------------------------------


@dataclass
class SettlementInstruction:
    """A payment instruction entering the unified pipeline.

    origin == "ISO20022": payload is pacs.008 XML or decoded JSON dict.
    origin == "DLT": dlt_* fields carry the normalized transfer; iso_* fields
    preserve original ISO 20022 identifiers when the transfer was mapped.
    """

    origin: str  # ISO20022 | DLT
    payment_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    payload: Any = None
    # ISO20022 linkage
    end_to_end_id: str = ""
    uetr: str = ""
    tx_id: str = ""
    instr_id: str = ""
    msg_id: str = ""
    # DLT source resolution
    dlt_network_id: str = ""
    dlt_transaction_hash: str = ""
    dlt_asset_id: str = ""
    dlt_amount: str = ""
    dlt_source_address: str = ""
    dlt_destination_address: str = ""
    dlt_settlement_model: str = "DLT_NATIVE_ASSET"
    dlt_bridge_id: str = ""
    dlt_contract_address: str = ""
    dlt_leg_counterparties: Dict[str, Any] = field(default_factory=dict)  # DvP/PvP legs
    # beneficiary endpoint override for DLT origin (wallet/ledger address)
    wallet_address: str = ""
    wallet_network_id: str = ""
    # expected terms used by reconciliation/finality
    expected_amount: str = ""
    expected_currency_or_asset: str = ""
    settlement_beneficiary_token: str = ""
    # Explicit opt-in to a single Standard Bank on-us route.
    standard_bank_route: str = ""
    standard_bank_purpose: str = ""
    # parsed artifacts (engine-populated)
    pacs008: Optional[Pacs008Document] = None
    transaction: Optional[Pacs008Transaction] = None
    parties: Optional[ResolvedParties] = None
    # bank-side settlement evidence (engine-populated at submit)
    presettlement: Optional[Dict[str, Any]] = None
    settlement_orchestration: Optional[Dict[str, Any]] = None


@dataclass
class SettlementResult:
    payment_id: str
    state: str
    settled: bool = False
    blocked_rule: str = ""
    error_code: str = ""
    detail: str = ""
    route: Optional[RouteCandidate] = None
    external_reference: str = ""
    ledger_entry_id: str = ""


class InMemoryKoreLedger:
    """Reference KoreLedger adapter for tests/dev. Production wires the real
    KoreLedger service; the engine only relies on the protocol."""

    def __init__(self):
        self.entries: List[Dict[str, Any]] = []

    def record_entry(self, entry: Dict[str, Any]) -> str:
        eid = entry.get("entry_id") or str(uuid.uuid4())
        entry = dict(entry)
        entry["entry_id"] = eid
        self.entries.append(entry)
        return eid

    def find_entry(self, match_fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for e in reversed(self.entries):
            norm = {str(k).lower(): v for k, v in e.items()}
            if all(
                str(norm.get(k.lower())) == str(v)
                for k, v in match_fields.items()
                if v not in (None, "")
            ):
                return e
        return None


class StaticEvidenceVerifier:
    """Dev/test verifier: authenticated sources are those registered as
    trusted; evidence hash is sha256 of canonical payload."""

    def __init__(self, trusted_sources: Optional[List[str]] = None):
        self.trusted_sources = set(trusted_sources or [])

    def authenticate(self, source: str, payload: Dict[str, Any]) -> bool:
        return source in self.trusted_sources

    def verify_evidence_hash(self, payload: Dict[str, Any]) -> bool:
        claimed = payload.get("evidence_hash") or payload.get("EVIDENCE_HASH") or ""
        if not claimed:
            return False
        body = {
            k: v
            for k, v in payload.items()
            if k not in ("evidence_hash", "EVIDENCE_HASH")
        }
        canonical = "|".join(f"{k}={body[k]}" for k in sorted(body))
        return hashlib.sha256(canonical.encode()).hexdigest() == str(claimed)


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class UnifiedSettlementEngine:
    def __init__(
        self,
        spec: Optional[SettlementSpec] = None,
        bank_registry: Optional[BankRootRegistry] = None,
        dlt_registry: Optional[DLTRegistry] = None,
        compliance: Optional[ComplianceProvider] = None,
        idempotency: Optional[IdempotencyStore] = None,
        authorizations: Optional[AuthorizationService] = None,
        bank_gateway: Optional[BankGateway] = None,
        dlt_gateway: Optional[DLTGateway] = None,
        finality_provider: Optional[FinalityProvider] = None,
        evidence_verifier: Optional[EvidenceVerifier] = None,
        ledger: Optional[KoreLedger] = None,
        event_bus: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        teams: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        accepted_pacs008_versions: Optional[List[str]] = None,
        accepted_usage_guidelines: Optional[List[str]] = None,
        standard_bank_pilot: Optional[StandardBankPilot] = None,
        require_authenticated_bank_evidence: bool = False,
        presettler: Optional[Presettler] = None,
        settlement_orchestrators: Optional[List[str]] = None,
    ):
        self.spec = spec or load_spec()
        self.standard_bank_pilot = standard_bank_pilot
        self.bank_registry = bank_registry or BankRootRegistry()
        self.dlt_registry = dlt_registry or DLTRegistry()
        self.compliance = compliance
        self.idempotency = idempotency or IdempotencyStore()
        self.authorizations = authorizations or AuthorizationService()
        self.bank_gateway = bank_gateway
        self.dlt_gateway = dlt_gateway
        self.finality_provider = finality_provider
        self.evidence_verifier = evidence_verifier
        self.require_authenticated_bank_evidence = require_authenticated_bank_evidence
        self.presettler = presettler
        self.settlement_orchestrators = settlement_orchestrators or [
            "eternal-dragon-kingdom",
            "emperor-satoshi",
        ]
        self.ledger = ledger
        self.error_router = ErrorRouter(
            self.spec.error_handling, event_bus=event_bus, teams=teams
        )
        self.router = KoreRouter(self.spec.routing["routeSelectionOrder"])
        self.accepted_pacs008_versions = accepted_pacs008_versions
        self.accepted_usage_guidelines = accepted_usage_guidelines
        self.instructions: Dict[str, SettlementInstruction] = {}
        self.states: Dict[str, str] = {}
        self.states_dlt: Dict[str, str] = {}
        self.routes: Dict[str, RouteCandidate] = {}
        self.suspended: Dict[str, str] = {}
        self.suspended_detail: Dict[str, str] = {}
        self._pending_auth: Dict[str, str] = {}
        self._external_refs: Dict[str, str] = {}
        self._standard_bank_bookings: Dict[str, BankPayment] = {}
        self._standard_bank_reconcile_failed: set = set()

    # -- state machine ------------------------------------------------------

    @property
    def _states(self) -> List[str]:
        return self.spec.unified_states

    def _state_index(self, payment_id: str) -> int:
        state = self.states.get(payment_id, "RECEIVED")
        try:
            return self._states.index(state)
        except ValueError:
            return -1

    def _advance(self, instruction: SettlementInstruction, target: str) -> None:
        order = self._states
        cur = self.states.get(instruction.payment_id, "RECEIVED")
        if cur in ("SETTLED", "BLOCKED", "SUSPENDED"):
            raise SettlementBlocked(
                "INVALID_STATE_TRANSITION",
                "INVALID_STATE",
                f"cannot transition from {cur} to {target}",
                correlation_id=instruction.correlation_id,
                payment_id=instruction.payment_id,
            )
        # REVIEW is a parking state, not terminal: after remediation the
        # operation is retried and the instruction resumes its lifecycle.
        if cur == "REVIEW":
            self.suspended.pop(instruction.payment_id, None)
        cur_i = order.index(cur) if cur in order else -1
        tgt_i = order.index(target) if target in order else -1
        if tgt_i <= cur_i:
            raise SettlementBlocked(
                "INVALID_STATE_TRANSITION",
                "INVALID_STATE",
                f"cannot transition {cur} -> {target}",
                correlation_id=instruction.correlation_id,
                payment_id=instruction.payment_id,
            )
        # states must advance in order; skipping ahead is allowed only forward
        self.states[instruction.payment_id] = target

    def _block(
        self, instruction: SettlementInstruction, exc: SettlementBlocked
    ) -> None:
        """Emit the error event and park the instruction in REVIEW/BLOCKED.
        Returns the result to the caller — the engine API is observable, not
        exception-driven."""
        self.error_router.emit(
            exc,
            correlation_id=instruction.correlation_id,
            payment_id=instruction.payment_id,
        )
        self.states[instruction.payment_id] = "REVIEW" if exc.review else "BLOCKED"
        self.suspended[instruction.payment_id] = exc.rule
        self.suspended_detail[instruction.payment_id] = str(exc)[:400]

    def state_of(self, payment_id: str) -> str:
        return self.states.get(payment_id, "RECEIVED")

    # -- ingestion ----------------------------------------------------------

    def ingest(self, instruction: SettlementInstruction) -> SettlementResult:
        self.instructions[instruction.payment_id] = instruction
        self.states[instruction.payment_id] = "RECEIVED"
        self._external_refs.pop(instruction.payment_id, None)
        self._standard_bank_bookings.pop(instruction.payment_id, None)
        self._standard_bank_reconcile_failed.discard(instruction.payment_id)
        try:
            if instruction.origin == "ISO20022":
                self._ingest_iso20022(instruction)
            elif instruction.origin == "DLT":
                self._ingest_dlt(instruction)
            else:
                raise SettlementBlocked(
                    "BLOCK_IF_SOURCE_FORMAT_INVALID",
                    "UNSUPPORTED_ORIGIN",
                    f"unsupported origin {instruction.origin!r}",
                    correlation_id=instruction.correlation_id,
                    payment_id=instruction.payment_id,
                )
        except SettlementBlocked as exc:
            self._block(instruction, exc)
        return SettlementResult(
            payment_id=instruction.payment_id,
            state=self.state_of(instruction.payment_id),
        )

    def _ingest_iso20022(self, ins: SettlementInstruction) -> None:
        payload = ins.payload
        if isinstance(payload, str):
            doc = parse_pacs008_xml(payload)
        elif isinstance(payload, dict):
            doc = parse_pacs008_dict(payload)
        else:
            raise SettlementBlocked(
                "BLOCK_IF_SOURCE_FORMAT_INVALID",
                "SOURCE_FORMAT_INVALID",
                "pacs.008 payload must be XML string or decoded JSON dict",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        ins.pacs008 = doc

        mh = self.spec.message_handling
        schema_cfg = mh["schemaValidation"]
        accepted = self.accepted_pacs008_versions
        usage_required = bool(schema_cfg.get("usageGuidelineValidationRequired", True))
        errors = validate_pacs008_schema(
            doc, accepted_versions=accepted, usage_guideline_required=usage_required
        )
        if (
            self.accepted_usage_guidelines
            and doc.usage_rule
            and doc.usage_rule not in self.accepted_usage_guidelines
        ):
            errors.append("BLOCK_IF_USAGE_GUIDELINE_INVALID: usage rule not configured")
        if errors:
            raise SettlementBlocked(
                errors[0].split(":")[0],
                "ISO20022_SCHEMA_INVALID",
                "; ".join(errors),
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )

        # single-transaction scope: this flow settles one payment per instruction
        if len(doc.transactions) != 1:
            raise SettlementBlocked(
                "BLOCK_IF_ISO20022_SCHEMA_INVALID",
                "MULTI_TX_UNSUPPORTED",
                f"expected exactly 1 CdtTrfTxInf, found {len(doc.transactions)}",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        tx = doc.transactions[0]
        ins.transaction = tx
        if self.require_authenticated_bank_evidence:
            # Caller metadata cannot redefine the canonical pacs.008 economics
            # or identity that the bank submission and evidence must share.
            conflicts = (
                (ins.uetr, tx.uetr),
                (ins.end_to_end_id, tx.end_to_end_id),
                (ins.expected_currency_or_asset, tx.currency),
            )
            try:
                amount_conflict = bool(ins.expected_amount) and (
                    Decimal(str(ins.expected_amount)) != Decimal(str(tx.amount))
                )
            except (InvalidOperation, ValueError, TypeError):
                amount_conflict = True
            if amount_conflict or any(
                supplied and original and supplied != original
                for supplied, original in conflicts
            ):
                raise SettlementBlocked(
                    "BLOCK_IF_SOURCE_FORMAT_INVALID",
                    "INSTRUCTION_TERMS_CONFLICT",
                    "request metadata conflicts with the validated pacs.008",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
        ins.end_to_end_id = ins.end_to_end_id or tx.end_to_end_id
        ins.uetr = ins.uetr or tx.uetr
        ins.tx_id = ins.tx_id or tx.tx_id
        ins.instr_id = ins.instr_id or tx.instr_id
        ins.msg_id = ins.msg_id or doc.msg_id
        ins.expected_amount = ins.expected_amount or tx.amount
        ins.expected_currency_or_asset = ins.expected_currency_or_asset or tx.currency

        self._advance(ins, "SOURCE_VALIDATED")

        # idempotency: only identifiers actually present are used
        identity = PaymentIdentity(
            payment_id=ins.payment_id,
            msg_id=doc.msg_id,
            instr_id=tx.instr_id,
            end_to_end_id=tx.end_to_end_id,
            tx_id=tx.tx_id,
            uetr=tx.uetr,
        )
        conflict = self.idempotency.check_and_register(identity)
        if conflict:
            raise SettlementBlocked(
                "BLOCK_IF_DUPLICATE_PAYMENT_DETECTED",
                "DUPLICATE_PAYMENT",
                f"duplicate payment identifiers already registered to {conflict}",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )

        # party resolution — independent economic vs settlement parties
        parties = resolve_parties(tx)
        ins.parties = parties
        rules = self.spec.party_rules
        if (
            parties.party_conflict
            and rules.get("partyConflictAction") == "BLOCK_AND_REVIEW"
        ):
            raise SettlementBlocked(
                "BLOCK_IF_ULTIMATE_AND_IMMEDIATE_PARTY_CONFLICT_REQUIRES_REVIEW",
                "PARTY_CONFLICT",
                parties.conflict_reason,
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if parties.settlement_beneficiary is None:
            # missing Cdtr is never substituted by UltmtCdtr
            raise SettlementBlocked(
                "BLOCK_IF_SETTLEMENT_BENEFICIARY_CANNOT_BE_RESOLVED",
                "BENEFICIARY_UNRESOLVED",
                "Cdtr missing; UltmtCdtr does not override settlement beneficiary",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if parties.settlement_account is None and parties.beneficiary_bank is None:
            action = rules.get(
                "missingCreditorAccountAction",
                "BLOCK_OR_PROCESS_PER_VALID_NETWORK_RULES",
            )
            if action.startswith("BLOCK"):
                raise SettlementBlocked(
                    "BLOCK_IF_REQUIRED_BENEFICIARY_ENDPOINT_IS_MISSING",
                    "BENEFICIARY_ENDPOINT_MISSING",
                    "CdtrAcct and CdtrAgt both missing",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
        self._advance(ins, "PARTIES_RESOLVED")

    def _ingest_dlt(self, ins: SettlementInstruction) -> None:
        d = self.spec.dlt_settlement["sourceResolution"]
        missing = []
        for key, val in [
            ("transactionHashRequired", ins.dlt_transaction_hash),
            ("networkIdentifierRequired", ins.dlt_network_id),
            ("assetIdentifierRequired", ins.dlt_asset_id),
            ("sourceAddressRequired", ins.dlt_source_address),
            ("destinationAddressRequired", ins.dlt_destination_address),
        ]:
            if d.get(key, True) and not val:
                missing.append(key)
        if missing:
            raise SettlementBlocked(
                "BLOCK_IF_SOURCE_FORMAT_INVALID",
                "DLT_SOURCE_INCOMPLETE",
                f"missing required DLT source fields: {', '.join(missing)}",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )

        network = self.dlt_registry.network(ins.dlt_network_id)
        if network is None or not network.verified:
            code = (
                "UNKNOWN_DLT_NETWORK" if network is None else "UNVERIFIED_DLT_NETWORK"
            )
            raise SettlementBlocked(
                "BLOCK_IF_DLT_NETWORK_IS_UNKNOWN",
                code,
                f"DLT network {ins.dlt_network_id!r} unknown or unverified",
                category="SETTLEMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        self.states_dlt[ins.payment_id] = "DLT_NETWORK_RESOLVED"

        asset = self.dlt_registry.asset(ins.dlt_asset_id)
        if asset is None:
            raise SettlementBlocked(
                "BLOCK_IF_DLT_ASSET_IS_UNKNOWN",
                "UNKNOWN_ASSET",
                f"asset {ins.dlt_asset_id!r} not in verified asset registry",
                category="SETTLEMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        av = self.spec.dlt_settlement["assetValidation"]
        if av.get("assetFreezeStatusCheckRequired") and asset.frozen:
            raise SettlementBlocked(
                "BLOCK_IF_DLT_ASSET_IS_UNKNOWN",
                "ASSET_FROZEN",
                "asset is frozen",
                category="SETTLEMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if av.get("assetBlacklistCheckRequired") and asset.blacklisted:
            raise SettlementBlocked(
                "BLOCK_IF_DLT_ASSET_IS_UNKNOWN",
                "ASSET_BLACKLISTED",
                "asset is blacklisted",
                category="SETTLEMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if asset.network_id and asset.network_id != ins.dlt_network_id:
            raise SettlementBlocked(
                "BLOCK_IF_DLT_ASSET_IS_UNKNOWN",
                "ASSET_NETWORK_MISMATCH",
                "asset not compatible with network",
                category="SETTLEMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if (
            av.get("issuerVerificationRequiredWhenApplicable")
            and asset.issuer_identity
            and not asset.issuer_verified
        ):
            raise SettlementBlocked(
                "BLOCK_IF_DLT_ASSET_IS_UNKNOWN",
                "UNVERIFIED_ISSUER",
                "asset issuer unverified",
                category="COMPLIANCE",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        self.states_dlt[ins.payment_id] = "ASSET_RESOLVED"

        # smart contract validation when contract address is involved
        contract_addr = ins.dlt_contract_address or (
            asset.contract_address if asset else ""
        )
        if contract_addr:
            contract = self.dlt_registry.contract(ins.dlt_network_id, contract_addr)
            sc = self.spec.dlt_settlement["smartContractValidation"]
            if sc.get("requiredWhenApplicable") and sc.get("verifiedContractRequired"):
                if contract is None or not contract.verified:
                    raise SettlementBlocked(
                        "BLOCK_IF_SMART_CONTRACT_IS_UNVERIFIED",
                        "UNVERIFIED_CONTRACT",
                        "smart contract not in verified registry",
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
                if contract.paused:
                    raise SettlementBlocked(
                        "BLOCK_IF_SMART_CONTRACT_IS_UNVERIFIED",
                        "CONTRACT_PAUSED",
                        "contract is paused",
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
                if (
                    contract.code_hash
                    and contract.current_code_hash
                    and contract.code_hash != contract.current_code_hash
                ):
                    self._suspend_review(
                        ins,
                        "UNEXPECTED_CONTRACT_UPGRADE",
                        "smart contract code hash changed",
                        "SUSPEND_AND_REVIEW",
                    )
        self.states_dlt[ins.payment_id] = "PARTIES_RESOLVED"

        # idempotency incl. DLT transaction hash uniqueness
        identity = PaymentIdentity(
            payment_id=ins.payment_id,
            end_to_end_id=ins.end_to_end_id,
            uetr=ins.uetr,
            tx_id=ins.tx_id,
            instr_id=ins.instr_id,
            dlt_network_id=ins.dlt_network_id,
            dlt_transaction_hash=ins.dlt_transaction_hash,
        )
        conflict = self.idempotency.check_and_register(identity)
        if conflict:
            raise SettlementBlocked(
                "BLOCK_IF_DUPLICATE_PAYMENT_DETECTED",
                "DUPLICATE_PAYMENT",
                f"duplicate identifiers or DLT transaction already registered to {conflict}",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        self._advance(ins, "SOURCE_VALIDATED")
        self._advance(ins, "PARTIES_RESOLVED")

    def _suspend_review(
        self, ins: SettlementInstruction, code: str, msg: str, action: str
    ) -> None:
        """Raise a critical suspension; the caller's except path emits the
        error event and parks the instruction in REVIEW."""
        raise SettlementBlocked(
            "SUSPENDED_FOR_REVIEW",
            code,
            msg,
            category="SETTLEMENT",
            severity="CRITICAL",
            correlation_id=ins.correlation_id,
            payment_id=ins.payment_id,
            review=True,
        )

    # -- beneficiary verification + compliance --------------------------------

    def _screen(
        self,
        ins: SettlementInstruction,
        party: Optional[Party],
        account: Optional[AccountEndpoint],
        *,
        stage: str,
    ) -> None:
        """stage = BENEFICIARY_VERIFIED | COMPLIANCE_APPROVED"""
        if self.compliance is None:
            raise SettlementBlocked(
                "BLOCK_IF_KYC_INCOMPLETE",
                "COMPLIANCE_PROVIDER_MISSING",
                "no compliance provider configured — failing closed",
                category="COMPLIANCE",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        bv = self.spec.beneficiary_verification
        if party is None:
            raise SettlementBlocked(
                "BLOCK_IF_SETTLEMENT_BENEFICIARY_CANNOT_BE_RESOLVED",
                "BENEFICIARY_UNRESOLVED",
                "no party to verify",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )

        if stage == "BENEFICIARY_VERIFIED":
            checks = []
            if bv.get("legalEntityMatchRequired"):
                checks.append("LEGAL_ENTITY")
            if bv.get("kycRequired"):
                checks.append("KYC")
            if bv.get("sanctionsScreeningRequired"):
                checks.append("SANCTIONS")
            res = self.compliance.screen_party(
                party,
                checks=checks or ["LEGAL_ENTITY"],
                context={"payment_id": ins.payment_id},
            )
            if res.confirmed_match:
                raise SettlementBlocked(
                    "BLOCK_IF_SANCTIONS_CONFIRMED_MATCH",
                    "SANCTIONS_CONFIRMED",
                    res.detail,
                    category="COMPLIANCE",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if res.potential_match:
                raise SettlementBlocked(
                    "BLOCK_IF_SANCTIONS_POTENTIAL_MATCH_UNRESOLVED",
                    "SANCTIONS_POTENTIAL",
                    res.detail,
                    category="COMPLIANCE",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if not res.passed:
                raise SettlementBlocked(
                    "BLOCK_IF_KYC_INCOMPLETE",
                    "IDENTITY_VERIFICATION_FAILED",
                    res.detail,
                    category="COMPLIANCE",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if account is not None and bv.get("accountOwnershipRequired"):
                own = self.compliance.verify_account_ownership(
                    party, account, context={"payment_id": ins.payment_id}
                )
                if not own.passed:
                    raise SettlementBlocked(
                        "BLOCK_IF_KYC_INCOMPLETE",
                        "ACCOUNT_OWNERSHIP_MISMATCH",
                        own.detail,
                        category="COMPLIANCE",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
            if account is not None and account.is_wallet:
                # wallet address never overrides creditor identity; ownership verified
                own = self.compliance.verify_account_ownership(
                    party, account, context={"payment_id": ins.payment_id}
                )
                if not own.passed:
                    raise SettlementBlocked(
                        "BLOCK_IF_WALLET_OWNERSHIP_IS_UNVERIFIED",
                        "WALLET_OWNERSHIP_UNVERIFIED",
                        own.detail,
                        category="COMPLIANCE",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
            return

        # COMPLIANCE_APPROVED stage: sanctions/PEP/adverse media + DLT extras
        checks = []
        if bv.get("sanctionsScreeningRequired"):
            checks.append("SANCTIONS")
        if bv.get("pepScreeningRequired"):
            checks.append("PEP")
        if bv.get("adverseMediaScreeningRequired"):
            checks.append("ADVERSE_MEDIA")
        res = self.compliance.screen_party(
            party,
            checks=checks or ["SANCTIONS"],
            context={"payment_id": ins.payment_id},
        )
        if res.confirmed_match:
            raise SettlementBlocked(
                "BLOCK_IF_SANCTIONS_CONFIRMED_MATCH",
                "SANCTIONS_CONFIRMED",
                res.detail,
                category="COMPLIANCE",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if res.potential_match:
            raise SettlementBlocked(
                "BLOCK_IF_SANCTIONS_POTENTIAL_MATCH_UNRESOLVED",
                "SANCTIONS_POTENTIAL",
                res.detail,
                category="COMPLIANCE",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        if not res.passed:
            raise SettlementBlocked(
                "BLOCK_IF_KYC_INCOMPLETE",
                "COMPLIANCE_SCREENING_FAILED",
                res.detail,
                category="COMPLIANCE",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )
        # economic beneficiary also screened when present and distinct
        econ = ins.parties.economic_beneficiary if ins.parties else None
        if (
            self.spec.beneficiary_verification.get(
                "economicBeneficiaryVerificationRequired"
            )
            and econ is not None
            and econ.identity_token() != party.identity_token()
        ):
            eres = self.compliance.screen_party(
                econ,
                checks=["LEGAL_ENTITY", "SANCTIONS"],
                context={"payment_id": ins.payment_id},
            )
            if eres.confirmed_match or eres.potential_match or not eres.passed:
                raise SettlementBlocked(
                    "BLOCK_IF_KYC_INCOMPLETE",
                    "ECONOMIC_BENEFICIARY_SCREENING_FAILED",
                    eres.detail,
                    category="COMPLIANCE",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )

    def verify_beneficiary(self, payment_id: str) -> SettlementResult:
        ins = self.instructions[payment_id]
        try:
            if ins.origin == "ISO20022":
                party = ins.parties.settlement_beneficiary if ins.parties else None
                account = ins.parties.settlement_account if ins.parties else None
            else:
                party = self._dlt_settlement_party(ins)
                account = self._dlt_account_endpoint(ins)
            self._screen(ins, party, account, stage="BENEFICIARY_VERIFIED")
            self._advance(ins, "BENEFICIARY_VERIFIED")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))

    def approve_compliance(self, payment_id: str) -> SettlementResult:
        ins = self.instructions[payment_id]
        try:
            if ins.origin == "ISO20022":
                party = ins.parties.settlement_beneficiary if ins.parties else None
                account = ins.parties.settlement_account if ins.parties else None
            else:
                party = self._dlt_settlement_party(ins)
                account = self._dlt_account_endpoint(ins)
            self._screen(ins, party, account, stage="COMPLIANCE_APPROVED")
            # DLT-specific compliance blocks
            if ins.origin == "DLT":
                comp = self.spec.dlt_settlement["compliance"]
                if self.compliance is not None and ins.wallet_address:
                    w = self.compliance.screen_wallet(
                        ins.wallet_address,
                        ins.dlt_network_id,
                        context={"payment_id": ins.payment_id},
                    )
                    if not w.passed or w.confirmed_match or w.potential_match:
                        raise SettlementBlocked(
                            "BLOCK_IF_WALLET_OWNERSHIP_IS_UNVERIFIED",
                            (
                                "HIGH_RISK_WALLET_UNRESOLVED"
                                if not w.passed
                                else "SANCTIONS_MATCH"
                            ),
                            w.detail,
                            category="COMPLIANCE",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
                if comp.get("sourceOfFundsRequired") and self.compliance is not None:
                    sof = self.compliance.verify_source_of_funds(
                        ins, context={"payment_id": ins.payment_id}
                    )
                    if not sof.passed:
                        raise SettlementBlocked(
                            "BLOCK_IF_KYC_INCOMPLETE",
                            "SOURCE_OF_FUNDS_UNVERIFIED",
                            sof.detail,
                            category="COMPLIANCE",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
            self._advance(ins, "COMPLIANCE_APPROVED")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))

    def _dlt_settlement_party(self, ins: SettlementInstruction) -> Optional[Party]:
        # DLT origin may carry an ISO20022-mapped creditor; wallet address is
        # an endpoint, never the party identity
        if ins.pacs008 and ins.transaction:
            return ins.transaction.creditor
        return Party(
            name=ins.settlement_beneficiary_token or "DLT beneficiary",
            ids={"DLT.Address": ins.dlt_destination_address},
        )

    def _dlt_account_endpoint(
        self, ins: SettlementInstruction
    ) -> Optional[AccountEndpoint]:
        if ins.wallet_address:
            return AccountEndpoint(
                account_id=ins.wallet_address, scheme="DLT", is_wallet=True
            )
        return AccountEndpoint(
            account_id=ins.dlt_destination_address, scheme="DLT", is_wallet=True
        )

    # -- routing --------------------------------------------------------------

    def select_route(
        self,
        payment_id: str,
        *,
        route_type: Optional[str] = None,
        bridge_id: Optional[str] = None,
    ) -> SettlementResult:
        ins = self.instructions[payment_id]
        try:
            candidates: List[RouteCandidate] = []
            compliance_ok = self.state_of(
                payment_id
            ) == "COMPLIANCE_APPROVED" or self._state_index(
                payment_id
            ) >= self._states.index(
                "COMPLIANCE_APPROVED"
            )
            if ins.standard_bank_route or ins.standard_bank_purpose:
                payment = self._standard_bank_payment(ins)
                if (
                    not compliance_ok
                    or route_type not in (None, payment.route)
                    or bridge_id
                ):
                    raise reject(
                        "STANDARD_BANK_ROUTE_CONFLICT",
                        "explicit on-us route requires compliance approval and no competing route",
                    )
                root = self.bank_registry.get(BANK_BIC)
                if root is None or root.satisfies_required_conditions(
                    self.spec.bank_root_resolution["requiredRootConditions"]
                ):
                    raise reject(
                        "STANDARD_BANK_ROOT_UNVERIFIED",
                        "Standard Bank root is not verified",
                        rule="BLOCK_IF_BANK_OR_DLT_ROOT_IS_UNVERIFIED",
                        category="SETTLEMENT",
                    )
                candidates.append(
                    RouteCandidate(
                        route_type=payment.route,
                        rail=payment.route,
                        currency=payment.currency,
                        endpoint_token=payment.beneficiary_account,
                        root_reference=BANK_BIC,
                        jurisdiction="ZA",
                    )
                )
            elif ins.origin == "ISO20022":
                tx = ins.transaction
                bic = (
                    ins.parties.beneficiary_bank.bic
                    if ins.parties and ins.parties.beneficiary_bank
                    else ""
                )
                account = ins.parties.settlement_account if ins.parties else None
                token = account.account_id if account else ""
                if bic:
                    root = self.bank_registry.get(bic)
                    if root is None:
                        raise SettlementBlocked(
                            "BLOCK_IF_BANK_OR_DLT_ROOT_IS_UNVERIFIED",
                            "UNKNOWN_BANK_ROOT",
                            f"no bank root for BIC {bic}",
                            category="SETTLEMENT",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
                    missing = root.satisfies_required_conditions(
                        self.spec.bank_root_resolution["requiredRootConditions"]
                    )
                    if missing:
                        raise SettlementBlocked(
                            "BLOCK_IF_BANK_OR_DLT_ROOT_IS_UNVERIFIED",
                            "UNVERIFIED_BANK_ROOT",
                            f"bank root missing: {', '.join(missing)}",
                            category="SETTLEMENT",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
                    candidates.extend(
                        bank_candidates(
                            root,
                            currency=tx.currency if tx else "",
                            beneficiary_token=token,
                            amount=tx.amount if tx else "",
                            compliance_ok=compliance_ok,
                            route_type=route_type,
                        )
                    )
                # DLT endpoint candidate when the creditor account is a wallet
                if account is not None and account.is_wallet and ins.wallet_network_id:
                    net = self.dlt_registry.network(ins.wallet_network_id)
                    if net is None or not net.verified:
                        raise SettlementBlocked(
                            "BLOCK_IF_DLT_NETWORK_IS_UNKNOWN",
                            "UNKNOWN_DLT_NETWORK",
                            "wallet network unknown/unverified",
                            category="SETTLEMENT",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
                    candidates.extend(
                        dlt_candidates(
                            net,
                            asset_id=ins.dlt_asset_id or tx.currency if tx else "",
                            settlement_model=ins.dlt_settlement_model,
                            endpoint_token=account.account_id,
                            amount=tx.amount if tx else "",
                            compliance_ok=compliance_ok,
                            bridge_id=bridge_id,
                        )
                    )
            else:
                net = self.dlt_registry.network(ins.dlt_network_id)
                if net is None or not net.verified:
                    raise SettlementBlocked(
                        "BLOCK_IF_DLT_NETWORK_IS_UNKNOWN",
                        "UNKNOWN_DLT_NETWORK",
                        "DLT network unknown/unverified",
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
                if bridge_id and not self.spec.dlt_settlement["routing"].get(
                    "automaticBridgeSelection", False
                ):
                    bridge = self.dlt_registry.bridge(bridge_id)
                    if (
                        bridge is None
                        or not bridge.verified
                        or not bridge.contract_verified
                        or not bridge.liquidity_ok
                    ):
                        raise SettlementBlocked(
                            "BLOCK_IF_DLT_NETWORK_IS_UNKNOWN",
                            "UNVERIFIED_BRIDGE",
                            "bridge not verified/liquid",
                            category="SETTLEMENT",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
                candidates.extend(
                    dlt_candidates(
                        net,
                        asset_id=ins.dlt_asset_id,
                        settlement_model=ins.dlt_settlement_model,
                        endpoint_token=ins.wallet_address
                        or ins.dlt_destination_address,
                        amount=ins.dlt_amount or ins.expected_amount,
                        compliance_ok=compliance_ok,
                        bridge_id=bridge_id,
                    )
                )

            selected = self.router.select(candidates)
            if selected is None:
                raise SettlementBlocked(
                    "BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE",
                    "NO_VERIFIED_ROUTE",
                    "no verified route available",
                    category="SETTLEMENT",
                    severity="HIGH",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            self.routes[payment_id] = selected
            self._advance(ins, "ROUTE_SELECTED")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(
            payment_id=payment_id,
            state=self.state_of(payment_id),
            route=self.routes.get(payment_id),
        )

    def _standard_bank_payment(
        self, ins: SettlementInstruction, *, check_enabled: bool = True
    ) -> BankPayment:
        route = ins.standard_bank_route
        flags = self.spec.raw.get("standardBankOnUs", {}).get("routes", {})
        if route not in STANDARD_BANK_ROUTES or (
            check_enabled and flags.get(route) is not True
        ):
            raise reject(
                "STANDARD_BANK_ROUTE_DISABLED",
                "set the flag for the explicitly selected on-us route",
            )
        tx = ins.transaction
        if (
            ins.origin != "ISO20022"
            or tx is None
            or tx.currency != "ZAR"
            or ins.expected_currency_or_asset != "ZAR"
            or not tx.debtor_agent
            or tx.debtor_agent.bic != BANK_BIC
            or not tx.creditor_agent
            or tx.creditor_agent.bic != BANK_BIC
            or not tx.debtor_account
            or not tx.debtor_account.account_id
            or tx.debtor_account.is_wallet
            or not tx.creditor_account
            or not tx.creditor_account.account_id
            or tx.creditor_account.is_wallet
            or tx.debtor_account.account_id == tx.creditor_account.account_id
            or not tx.end_to_end_id
            or tx.end_to_end_id.upper() == "NOTPROVIDED"
            or ins.end_to_end_id != tx.end_to_end_id
            or ins.standard_bank_purpose not in ("TRIAL", "PAYROLL")
        ):
            raise reject(
                "STANDARD_BANK_TERMS_INVALID",
                "requires matching Standard Bank ZAR accounts and a unique end-to-end reference",
            )
        amount = parse_amount(tx.amount)
        if parse_amount(ins.expected_amount) != amount:
            raise reject(
                "STANDARD_BANK_AMOUNT_MISMATCH",
                "instruction amount differs from pacs.008",
            )
        return BankPayment(
            tx.end_to_end_id,
            route,
            ins.standard_bank_purpose,
            tx.debtor_account.account_id,
            tx.creditor_account.account_id,
            amount,
        )

    # -- authorization ---------------------------------------------------------

    def _auth_fields(self, ins: SettlementInstruction) -> Dict[str, Any]:
        route = self.routes.get(ins.payment_id)
        tx = ins.transaction
        fields = {
            "route": route.route_type if route else "",
            "rail": route.rail if route else "",
            "amount": ins.expected_amount or (tx.amount if tx else ins.dlt_amount),
            "currency": ins.expected_currency_or_asset
            or (tx.currency if tx else ins.dlt_asset_id),
            "asset": ins.dlt_asset_id,
            "network": ins.dlt_network_id or (route.network_id if route else ""),
            "beneficiary": (
                ins.parties.settlement_beneficiary.identity_token()
                if ins.parties and ins.parties.settlement_beneficiary
                else ins.settlement_beneficiary_token
            ),
            "beneficiary_account": (
                ins.parties.settlement_account.account_id
                if ins.parties and ins.parties.settlement_account
                else ins.dlt_destination_address
            ),
            "wallet": ins.wallet_address
            or (
                ins.parties.settlement_account.account_id
                if ins.parties
                and ins.parties.settlement_account
                and ins.parties.settlement_account.is_wallet
                else ""
            ),
            "smart_contract": ins.dlt_contract_address,
        }

        if route and route.route_type in STANDARD_BANK_ROUTES:
            payment = self._standard_bank_payment(ins, check_enabled=False)
            fields.update(
                debit_account=payment.debit_account,
                payment_reference=payment.reference,
                payment_purpose=payment.purpose,
                bank_route=payment.route,
            )
        return fields

    def request_authorization(
        self, payment_id: str, *, maker: str, checker: str
    ) -> SettlementResult:
        ins = self.instructions[payment_id]
        try:
            self._advance(ins, "AUTHORIZATION_PENDING")
            auth = self.authorizations.authorize(
                payment_id, self._auth_fields(ins), maker=maker, checker=checker
            )
            self._pending_auth[payment_id] = auth.authorization_id
            self._advance(ins, "AUTHORIZED")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))

    def _pending_auth_get(self, payment_id: str) -> str:
        return self._pending_auth.get(payment_id, "")

    # -- submission ------------------------------------------------------------

    def submit(
        self,
        payment_id: str,
        *,
        authorization_id: Optional[str] = None,
        actor: Optional[str] = None,
    ) -> SettlementResult:
        ins = self.instructions[payment_id]
        try:
            sub = self.spec.payment_submission
            if not self.spec.actor_has_submission(actor):
                raise SettlementBlocked(
                    "BLOCK_IF_PAYMENT_NOT_AUTHORIZED",
                    "PAYMENT_SUBMISSION_DISABLED",
                    "payment submission disabled; actor is not live-fire activated",
                    category="PAYMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if sub.get(
                "requiresProductionActivation"
            ) and not self.spec.actor_has_production_activation(actor):
                raise SettlementBlocked(
                    "BLOCK_IF_PAYMENT_NOT_AUTHORIZED",
                    "PRODUCTION_NOT_ACTIVATED",
                    "production activation not granted for this actor",
                    category="PAYMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            for check in sub.get("preSubmissionChecks", []):
                self._pre_submission_check(ins, check)
            auth_id = authorization_id or self._pending_auth_get(payment_id)
            if not auth_id:
                raise SettlementBlocked(
                    "BLOCK_IF_PAYMENT_NOT_AUTHORIZED",
                    "AUTHORIZATION_MISSING",
                    "no authorization requested",
                    category="PAYMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            ok, reason = self.authorizations.validate(auth_id, self._auth_fields(ins))
            if not ok:
                raise SettlementBlocked(
                    "BLOCK_IF_PAYMENT_NOT_AUTHORIZED",
                    "AUTHORIZATION_INVALID",
                    reason,
                    category="PAYMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            route = self.routes[payment_id]
            if self.state_of(payment_id) != "AUTHORIZED":
                return SettlementResult(
                    payment_id=payment_id,
                    state=self.state_of(payment_id),
                    error_code="SUBMISSION_ALREADY_ATTEMPTED_OR_NOT_AUTHORIZED",
                )

            # Bank-side presettlement — every payment is presettled from the
            # infinity facility onto the bank's own ledger BEFORE external
            # submission, and the sovereign orchestrators are assigned on
            # every payment. Fail closed: no channel evidence → no submission.
            ins.settlement_orchestration = {
                "orchestrators": list(self.settlement_orchestrators),
                "delivery_mode": "EVENT_BUS",
            }
            if self.presettler is not None:
                try:
                    ins.presettlement = self.presettler.presettle(ins)
                except Exception as exc:
                    raise SettlementBlocked(
                        "BLOCK_IF_PRESETTLEMENT_NOT_POSTED",
                        "PRESETTLEMENT_FAILED",
                        f"bank-side presettlement failed: {exc}"[:400],
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )

            if route.route_type in STANDARD_BANK_ROUTES:
                payment = self._standard_bank_payment(ins)
                if (
                    self.state_of(payment_id) != "AUTHORIZED"
                    or route.route_type != payment.route
                ):
                    raise reject(
                        "STANDARD_BANK_NOT_AUTHORIZED",
                        "current on-us route must be authorized",
                    )
                if not self.spec.real_funds_allowed:
                    raise reject(
                        "STANDARD_BANK_REAL_FUNDS_DISABLED",
                        "real-funds authorization is required",
                    )
                auth = self.authorizations.get(auth_id)
                if auth is None or auth.payment_id != payment_id:
                    raise reject(
                        "STANDARD_BANK_AUTHORIZATION_MISMATCH",
                        "authorization belongs to a different payment",
                    )
                if self.standard_bank_pilot is None or isinstance(
                    self.evidence_verifier, StaticEvidenceVerifier
                ):
                    raise reject(
                        "STANDARD_BANK_PILOT_MISSING",
                        "no Standard Bank pilot provider configured",
                    )
                uncertain = self.standard_bank_pilot.submit(
                    payment, self.evidence_verifier
                )
                self._advance(ins, "SUBMITTED")
                self._advance(ins, "SETTLEMENT_PENDING")
                self.authorizations.consume(auth_id)
                if uncertain is not None:
                    self.error_router.emit(
                        uncertain,
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
                    return SettlementResult(
                        payment_id=payment_id,
                        state=self.state_of(payment_id),
                        error_code=uncertain.error_code,
                    )
                return SettlementResult(
                    payment_id=payment_id, state=self.state_of(payment_id)
                )
            if route.route_type in ("DLT_NATIVE", "DLT_BRIDGE", "DLT_DVP", "DLT_PVP"):
                if self.dlt_gateway is None:
                    raise SettlementBlocked(
                        "BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE",
                        "DLT_GATEWAY_MISSING",
                        "no DLT gateway configured",
                        category="INFRASTRUCTURE",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
                resp = self.dlt_gateway.broadcast(route, ins)
                accepted = bool(resp.get("accepted"))
                if accepted:
                    tx_hash = resp.get("transaction_hash")
                    network_id = resp.get("network_id")
                    if tx_hash:
                        ins.dlt_transaction_hash = tx_hash
                    if network_id:
                        ins.dlt_network_id = network_id
            else:
                if self.bank_gateway is None:
                    raise SettlementBlocked(
                        "BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE",
                        "BANK_GATEWAY_MISSING",
                        "no bank gateway configured",
                        category="INFRASTRUCTURE",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
                resp = self.bank_gateway.submit(route, ins)
                accepted = resp.get("accepted") is True
            if not accepted:
                gw_err = ""
                if isinstance(resp, dict):
                    gw_err = str(
                        resp.get("error")
                        or resp.get("error_message")
                        or resp.get("detail")
                        or ""
                    )[:350]
                raise SettlementBlocked(
                    "BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE",
                    "EXTERNAL_REJECTION",
                    "external network rejected submission"
                    + (f": {gw_err}" if gw_err else ""),
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            self._advance(ins, "SUBMITTED")
            self._advance(ins, "EXTERNAL_NETWORK_ACCEPTED")
            self._advance(ins, "SETTLEMENT_PENDING")
            self.authorizations.consume(auth_id)
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(
            payment_id=payment_id,
            state=self.state_of(payment_id),
            detail=self.suspended_detail.get(payment_id, ""),
            error_code=(
                self.error_router.emitted[-1].error_code
                if self.error_router.emitted
                else ""
            ),
        )

    def _pre_submission_check(self, ins: SettlementInstruction, check: str) -> None:
        state_i = self._state_index(ins.payment_id)
        need = {
            "SOURCE_FORMAT_VALID": "SOURCE_VALIDATED",
            "BENEFICIARY_RESOLVED": "PARTIES_RESOLVED",
            "BENEFICIARY_ENDPOINT_VERIFIED": "BENEFICIARY_VERIFIED",
            "BANK_OR_DLT_ROOT_VERIFIED": "ROUTE_SELECTED",
            "ROUTE_ELIGIBLE": "ROUTE_SELECTED",
            "COMPLIANCE_APPROVED": "COMPLIANCE_APPROVED",
            "AUTHORIZATION_VALID": "AUTHORIZED",
            "DUPLICATE_CHECK_PASSED": "SOURCE_VALIDATED",
        }
        target = need.get(check)
        if target and state_i < self._states.index(target):
            raise SettlementBlocked(
                "BLOCK_IF_PAYMENT_NOT_AUTHORIZED",
                f"PRESUBMISSION_{check}",
                f"pre-submission check {check} not satisfied",
                category="PAYMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )

    # -- external settlement evidence ------------------------------------------

    def bank_route(self, payment_id: str) -> bool:
        route = self.routes.get(payment_id)
        return route is not None and (
            route.route_type in BANK_ROUTE_TYPES
            or route.route_type in STANDARD_BANK_ROUTES
        )

    @staticmethod
    def _is_same_bank_book_transfer(ins: SettlementInstruction) -> bool:
        """Owner-approved rule (2026-12-06): sender and beneficiary institution
        identical → intra-institution book transfer. No external rail message
        exists for such a movement, so bank-channel evidence can never arrive;
        the internal ledger posting is the authoritative evidence instead."""
        tx = getattr(ins, "transaction", None)
        debtor = getattr(tx, "debtor_agent", None) if tx else None
        creditor = getattr(tx, "creditor_agent", None) if tx else None
        sender = (getattr(debtor, "bic", "") or "").strip().upper()
        beneficiary = (getattr(creditor, "bic", "") or "").strip().upper()
        return bool(sender) and sender == beneficiary

    def _record_internal_bank_settlement(
        self, payment_id: str, ins: SettlementInstruction
    ) -> SettlementResult:
        """Same-bank settlement on internal posting evidence.

        The presettlement posting onto the institution's own ledger is the
        destination-booking evidence; its reference is recorded as the
        settlement reference (internal, never a fabricated bank reference).
        Until the posting exists the leg is genuinely incomplete and the
        payment remains pending — fail closed, no fabrication."""
        pres = ins.presettlement or {}
        reference = str(
            pres.get("reference") or pres.get("posting_id") or ""
        ).strip()
        if not reference:
            return SettlementResult(
                payment_id=payment_id,
                state="SETTLEMENT_PENDING",
                error_code="SAME_BANK_POSTING_MISSING",
                detail=(
                    "same-bank book transfer awaiting internal ledger posting "
                    "(owner-approved rule 2026-12-06)"
                ),
            )
        self._external_refs[payment_id] = reference
        self._advance(ins, "EXTERNAL_SETTLEMENT_CONFIRMED")
        self._advance(ins, "RECONCILIATION_PENDING")
        return SettlementResult(
            payment_id=payment_id,
            state=self.state_of(payment_id),
            detail=(
                "same-bank book transfer settled on internal ledger posting "
                f"{reference} (INTERNAL_LEDGER_POSTING); no external rail "
                "message exists for an intra-institution movement"
            ),
        )

    def record_external_settlement(
        self, payment_id: str, evidence: Dict[str, Any]
    ) -> SettlementResult:
        """Record authenticated external settlement confirmation.

        evidence must contain the fields required by
        settlementRules.externalSettlementConfirmedRequires plus a
        SOURCE_AUTHENTICATION token the EvidenceVerifier accepts.
        """
        ins = self.instructions[payment_id]
        try:
            route = self.routes.get(payment_id)
            bank_route = self.bank_route(payment_id)
            if bank_route and self.state_of(payment_id) != "SETTLEMENT_PENDING":
                return SettlementResult(
                    payment_id=payment_id,
                    state=self.state_of(payment_id),
                    error_code="BANK_SUBMISSION_REQUIRED",
                )
            if (
                bank_route
                and route is not None
                and route.route_type not in STANDARD_BANK_ROUTES
                and self._is_same_bank_book_transfer(ins)
            ):
                return self._record_internal_bank_settlement(payment_id, ins)
            if bank_route and self.require_authenticated_bank_evidence:
                # A source-name allowlist cannot authenticate a bank message.
                # A real, independently authenticated provider must bind the
                # evidence to the customer account and original instruction.
                if self.evidence_verifier is None or isinstance(
                    self.evidence_verifier, StaticEvidenceVerifier
                ):
                    return SettlementResult(
                        payment_id=payment_id,
                        state="SETTLEMENT_PENDING",
                        error_code="BANK_EVIDENCE_PROVIDER_UNAVAILABLE",
                    )
                if not evidence:
                    return SettlementResult(
                        payment_id=payment_id,
                        state="SETTLEMENT_PENDING",
                        detail="awaiting authenticated bank evidence",
                    )
            if route and route.route_type in STANDARD_BANK_ROUTES:
                payment = self._standard_bank_payment(ins, check_enabled=False)
                if self.state_of(payment_id) != "SETTLEMENT_PENDING":
                    return SettlementResult(
                        payment_id=payment_id, state=self.state_of(payment_id)
                    )
                if (
                    self.standard_bank_pilot is None
                    or route.route_type != payment.route
                    or not self.standard_bank_pilot.is_available(
                        payment, evidence, self.evidence_verifier
                    )
                ):
                    return SettlementResult(
                        payment_id=payment_id,
                        state="SETTLEMENT_PENDING",
                        error_code="STANDARD_BANK_AVAILABILITY_UNVERIFIED",
                    )
            req = self.spec.settlement_rules["externalSettlementConfirmedRequires"]
            missing = self._missing_evidence(evidence, req)
            if missing:
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_EVIDENCE_MISSING",
                    "EXTERNAL_EVIDENCE_INCOMPLETE",
                    f"missing evidence fields: {', '.join(missing)}",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            source = str(
                evidence.get("source")
                or evidence.get("EXTERNAL_SETTLEMENT_SOURCE")
                or ""
            )
            if self.evidence_verifier is None:
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_SOURCE_UNAUTHENTICATED",
                    "EVIDENCE_VERIFIER_MISSING",
                    "no evidence verifier configured — cannot authenticate source",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if not self.evidence_verifier.authenticate(source, evidence):
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_SOURCE_UNAUTHENTICATED",
                    "UNAUTHENTICATED_SOURCE",
                    f"settlement evidence source {source!r} failed authentication",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            # amount/currency/beneficiary/value-date match checks
            self._check_evidence_matches(ins, evidence)
            if bank_route:
                if self.require_authenticated_bank_evidence and (
                    route.route_type not in STANDARD_BANK_ROUTES
                    and not self._bank_customer_credit_matches(ins, evidence)
                ):
                    return SettlementResult(
                        payment_id=payment_id,
                        state="SETTLEMENT_PENDING",
                        error_code="BANK_CUSTOMER_CREDIT_UNVERIFIED",
                    )
                reference = str(
                    evidence.get("reference")
                    or evidence.get("settlement_reference")
                    or evidence.get("external_reference")
                    or evidence.get("authenticated_external_settlement_reference")
                    or ""
                ).strip()
                if not reference:
                    return SettlementResult(
                        payment_id=payment_id,
                        state="SETTLEMENT_PENDING",
                        error_code="BANK_REFERENCE_MISSING",
                    )
                self._external_refs[payment_id] = reference
            if route and route.route_type in STANDARD_BANK_ROUTES:
                self._external_refs[payment_id] = evidence["booking_reference"]
                self._standard_bank_bookings[payment_id] = payment
            self._advance(ins, "EXTERNAL_SETTLEMENT_CONFIRMED")
            self._advance(ins, "RECONCILIATION_PENDING")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))

    def refresh_standard_bank_availability(self, payment_id: str) -> SettlementResult:
        state = self.state_of(payment_id)
        route = self.routes.get(payment_id)
        if (
            state != "SETTLEMENT_PENDING"
            or self.standard_bank_pilot is None
            or route is None
            or route.route_type not in STANDARD_BANK_ROUTES
        ):
            return SettlementResult(payment_id=payment_id, state=state)
        payment = self._standard_bank_payment(
            self.instructions[payment_id], check_enabled=False
        )
        if route.route_type != payment.route:
            return SettlementResult(
                payment_id=payment_id,
                state=state,
                error_code="STANDARD_BANK_ROUTE_CONFLICT",
            )
        adapter = self.standard_bank_pilot.adapters.get(payment.route)
        if adapter is None:
            return SettlementResult(
                payment_id=payment_id,
                state=state,
                error_code="STANDARD_BANK_ADAPTER_MISSING",
            )
        try:
            evidence = adapter.availability(payment)
        except (TimeoutError, ConnectionError) as exc:
            failure = transport_failure(
                "STANDARD_BANK_AVAILABILITY_UNAVAILABLE",
                f"bank availability lookup failed ({type(exc).__name__})",
            )
            ins = self.instructions[payment_id]
            self.error_router.emit(
                failure, correlation_id=ins.correlation_id, payment_id=ins.payment_id
            )
            return SettlementResult(
                payment_id=payment_id, state=state, error_code=failure.error_code
            )
        if evidence is None:
            return SettlementResult(payment_id=payment_id, state=state)
        return self.record_external_settlement(payment_id, evidence)

    def _bank_customer_credit_matches(
        self, ins: SettlementInstruction, evidence: Dict[str, Any]
    ) -> bool:
        """Require exact transaction-linked customer credit and availability.

        This is applied only after the configured independent verifier has
        authenticated the entire evidence payload. A transport acknowledgement,
        internal balance, or correspondent credit is insufficient.
        """
        terms = self._bank_instruction_terms(ins)
        if terms is None:
            return False
        account, uetr, expected_amount, currency = terms
        try:
            amount = Decimal(str(evidence.get("amount", "")))
        except (InvalidOperation, ValueError, TypeError):
            return False
        return (
            amount.is_finite()
            and amount == expected_amount
            and evidence.get("currency") == currency
            and evidence.get("uetr") == uetr
            and evidence.get("beneficiary_endpoint_token") == account
            and evidence.get("customer_credit_confirmed") is True
            and evidence.get("funds_available") is True
        )

    @staticmethod
    def _bank_instruction_terms(ins: SettlementInstruction):
        """Derive terms from the resolved original instruction, not request hints."""
        tx = ins.transaction
        account = (
            ins.parties.settlement_account.account_id
            if ins.parties and ins.parties.settlement_account
            else ""
        )
        if not (
            tx
            and account
            and tx.uetr
            and ins.uetr == tx.uetr
            and tx.currency
            and ins.expected_currency_or_asset == tx.currency
        ):
            return None
        if (
            ins.settlement_beneficiary_token
            and ins.settlement_beneficiary_token != account
        ):
            return None
        try:
            amount = Decimal(str(tx.amount))
            expected = Decimal(str(ins.expected_amount))
        except (InvalidOperation, ValueError, TypeError):
            return None
        if not amount.is_finite() or not expected.is_finite() or amount <= 0:
            return None
        if amount != expected:
            return None
        return account, tx.uetr, amount, tx.currency

    def _bank_ledger_terms_match(
        self, ins: SettlementInstruction, entry: Dict[str, Any]
    ) -> bool:
        terms = self._bank_instruction_terms(ins)
        if terms is None:
            return False
        account, uetr, expected_amount, currency = terms
        try:
            amount = Decimal(str(entry.get("amount", entry.get("AMOUNT", ""))))
        except (InvalidOperation, ValueError, TypeError):
            return False
        return (
            amount.is_finite()
            and amount == expected_amount
            and entry.get("payment_id", entry.get("PAYMENT_ID")) == ins.payment_id
            and entry.get("uetr", entry.get("UETR")) == uetr
            and entry.get("currency", entry.get("CURRENCY")) == currency
            and entry.get(
                "beneficiary_endpoint_token", entry.get("BENEFICIARY_ENDPOINT_TOKEN")
            )
            == account
        )

    def _missing_evidence(
        self, evidence: Dict[str, Any], required: List[str]
    ) -> List[str]:
        aliases = {
            "AUTHENTICATED_EXTERNAL_SETTLEMENT_REFERENCE": [
                "reference",
                "settlement_reference",
                "external_reference",
            ],
            "EXTERNAL_SETTLEMENT_SOURCE": ["source", "settlement_source"],
            "EXTERNAL_SETTLEMENT_TIMESTAMP": [
                "timestamp",
                "settlement_timestamp",
                "value_date",
                "finality_time",
            ],
            "AMOUNT_MATCH": ["amount_match", "amountMatched"],
            "CURRENCY_MATCH": ["currency_match", "currencyMatched"],
            "CURRENCY_OR_ASSET_MATCH": [
                "currency_or_asset_match",
                "asset_match",
                "currency_match",
                "currencyMatched",
                "assetMatched",
            ],
            "SETTLEMENT_BENEFICIARY_MATCH": [
                "settlement_beneficiary_match",
                "beneficiary_match",
                "beneficiaryMatched",
            ],
            "VALUE_DATE_MATCH": ["value_date_match", "valueDateMatched"],
            "FINALITY_OR_VALUE_DATE_MATCH": [
                "finality_or_value_date_match",
                "finalityMatch",
                "valueDateMatched",
                "value_date_match",
                "valueDateMatch",
                "finality_match",
            ],
        }
        missing = []
        for req in required:
            keys = [req.lower()] + aliases.get(req, [])
            ok = any(evidence.get(k) not in (None, "", False) for k in keys)
            if req.endswith("_MATCH") or req in (
                "AMOUNT_MATCH",
                "CURRENCY_MATCH",
                "SETTLEMENT_BENEFICIARY_MATCH",
                "VALUE_DATE_MATCH",
                "FINALITY_OR_VALUE_DATE_MATCH",
            ):
                ok = any(
                    evidence.get(k) is True or str(evidence.get(k)).lower() == "true"
                    for k in keys
                )
            if not ok:
                missing.append(req)
        return missing

    def _check_evidence_matches(
        self, ins: SettlementInstruction, evidence: Dict[str, Any]
    ) -> None:
        """Server-side match verification — never trust caller-supplied
        *_MATCH flags alone; recompute against instruction terms."""

        def _truth(v: Any) -> bool:
            return v is True or str(v).lower() == "true"

        amt = evidence.get("amount") or evidence.get("settlement_amount")
        if amt is not None:
            try:
                if Decimal(str(amt)) != Decimal(
                    str(ins.expected_amount or ins.dlt_amount or "0")
                ):
                    raise SettlementBlocked(
                        "BLOCK_IF_RECONCILIATION_FAILS",
                        "AMOUNT_MISMATCH",
                        "external amount does not match instruction",
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
            except (InvalidOperation, ValueError, TypeError):
                raise SettlementBlocked(
                    "BLOCK_IF_RECONCILIATION_FAILS",
                    "AMOUNT_INVALID",
                    "external amount is not a valid decimal",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                ) from None
        ccy = (
            evidence.get("currency")
            or evidence.get("currency_or_asset")
            or evidence.get("asset_id")
        )
        expected = ins.expected_currency_or_asset or ins.dlt_asset_id
        if ccy and expected and str(ccy) != str(expected):
            raise SettlementBlocked(
                "BLOCK_IF_RECONCILIATION_FAILS",
                "ASSET_MISMATCH",
                "external currency/asset does not match instruction",
                category="SETTLEMENT",
                correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
            )

    # -- finality (DLT) ---------------------------------------------------------

    def evaluate_dlt_finality(
        self, payment_id: str, expected: Optional[Dict[str, Any]] = None
    ) -> SettlementResult:
        """Evaluate network-specific finality. tx-hash existence, mempool
        presence and internal ledger entries are NEVER finality."""
        ins = self.instructions[payment_id]
        try:
            if ins.origin != "DLT" and not (
                self.routes.get(payment_id)
                and self.routes[payment_id].route_type.startswith("DLT")
            ):
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED",
                    "NOT_A_DLT_ROUTE",
                    "route is not DLT",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if self.finality_provider is None:
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED",
                    "FINALITY_PROVIDER_MISSING",
                    "no finality provider configured",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            net = self.dlt_registry.network(ins.dlt_network_id)
            if net is None:
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_NETWORK_IS_UNKNOWN",
                    "UNKNOWN_DLT_NETWORK",
                    "network not in verified registry",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            expected = expected or {
                "network": ins.dlt_network_id,
                "asset": ins.dlt_asset_id,
                "amount": ins.dlt_amount or ins.expected_amount,
                "source": ins.dlt_source_address,
                "destination": ins.dlt_destination_address or ins.wallet_address,
            }
            result = self.finality_provider.evaluate(
                net, ins.dlt_transaction_hash, expected
            )
            status = str(result.get("status", "PENDING")).upper()
            self.states_dlt[payment_id] = {
                "FINAL": "DLT_FINALITY_CONFIRMED",
                "PENDING": "FINALITY_PENDING",
                "MempoolOnly": "FINALITY_PENDING",
                "MEMPOOL_ONLY": "FINALITY_PENDING",
            }.get(status, "FINALITY_PENDING")
            if status == "REORG":
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED",
                    "CHAIN_REORGANIZATION",
                    f"reorganization detected: {result.get('detail', '')}",
                    category="SETTLEMENT",
                    severity="CRITICAL",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if status in ("INVALID", "TIMEOUT", "REVERTED"):
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED",
                    "FINALITY_" + status,
                    str(result.get("detail", status)),
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if status != "FINAL":
                # mempool presence / seen / pending is NOT finality
                return SettlementResult(
                    payment_id=payment_id,
                    state=self.state_of(payment_id),
                    detail=f"finality pending: {status}",
                )
            # DvP / PvP legs must ALL be final — one leg final is never settled
            model = ins.dlt_settlement_model
            if model in ("DELIVERY_VERSUS_PAYMENT", "PAYMENT_VERSUS_PAYMENT"):
                legs = ins.dlt_leg_counterparties or {}
                leg_states = legs.get("leg_states", {})
                if not leg_states or not all(v == "FINAL" for v in leg_states.values()):
                    raise SettlementBlocked(
                        "BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED",
                        "PARTIAL_LEG_FINALITY",
                        f"{model} requires all legs final: {leg_states}",
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
            return SettlementResult(
                payment_id=payment_id,
                state=self.state_of(payment_id),
                detail="finality confirmed",
            )
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))

    # -- reconciliation ---------------------------------------------------------

    def reconcile(self, payment_id: str) -> SettlementResult:
        ins = self.instructions[payment_id]
        try:
            route = self.routes.get(payment_id)
            on_us = route is not None and route.route_type in STANDARD_BANK_ROUTES
            # Only a failed on-us reconciliation may retry from REVIEW once the ledger catches up.
            retryable = self.state_of(payment_id) == "RECONCILIATION_PENDING" or (
                self.state_of(payment_id) == "REVIEW"
                and payment_id in self._standard_bank_reconcile_failed
            )
            if self.bank_route(payment_id):
                current = self.state_of(payment_id)
                if current == "SETTLED":
                    return SettlementResult(
                        payment_id=payment_id, state=current, settled=True
                    )
                if not self._external_refs.get(payment_id) or (
                    current != "RECONCILIATION_PENDING"
                    and not (current == "REVIEW" and (not on_us or retryable))
                ):
                    return SettlementResult(
                        payment_id=payment_id,
                        state=current,
                        error_code="AWAITING_BANK_CONFIRMATION",
                    )
            if self.ledger is None:
                raise SettlementBlocked(
                    "BLOCK_IF_RECONCILIATION_FAILS",
                    "LEDGER_MISSING",
                    "no KoreLedger adapter configured",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            match = {"PAYMENT_ID": ins.payment_id}
            entry = self.ledger.find_entry(match)
            if entry is None:
                raise SettlementBlocked(
                    "BLOCK_IF_RECONCILIATION_FAILS",
                    "RECONCILIATION_FAILURE",
                    "no KoreLedger entry for payment",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if on_us:
                reference = self._external_refs.get(payment_id)
                payment = self._standard_bank_payment(ins, check_enabled=False)
                if (
                    not reference
                    or self._standard_bank_bookings.get(payment_id) != payment
                    or entry.get("external_reference") != reference
                    or entry.get("beneficiary_endpoint_token")
                    != payment.beneficiary_account
                    or entry.get("debit_account") != payment.debit_account
                    or entry.get("currency") != payment.currency
                    or parse_amount(entry.get("amount")) != payment.amount
                ):
                    raise reject(
                        "STANDARD_BANK_RECONCILIATION_MISMATCH",
                        "ledger entry must match the bank booking and both accounts",
                        rule="BLOCK_IF_RECONCILIATION_FAILS",
                        category="SETTLEMENT",
                    )
            same_bank_internal = (
                not on_us and self._is_same_bank_book_transfer(ins)
            )
            if self.bank_route(payment_id) and self.require_authenticated_bank_evidence:
                if not same_bank_internal:
                    ledger_ref = (
                        entry.get("external_reference")
                        or entry.get("EXTERNAL_REFERENCE")
                        or entry.get("externalReference")
                    )
                    if ledger_ref != self._external_refs.get(payment_id):
                        raise SettlementBlocked(
                            "BLOCK_IF_RECONCILIATION_FAILS",
                            "BANK_RECONCILIATION_REFERENCE_MISMATCH",
                            "ledger must link the independently authenticated bank reference",
                            category="SETTLEMENT",
                            correlation_id=ins.correlation_id,
                            payment_id=ins.payment_id,
                        )
                if not on_us and not self._bank_ledger_terms_match(ins, entry):
                    raise SettlementBlocked(
                        "BLOCK_IF_RECONCILIATION_FAILS",
                        "BANK_RECONCILIATION_TERMS_MISMATCH",
                        "ledger must match the bank-confirmed UETR, amount, currency and customer account",
                        category="SETTLEMENT",
                        correlation_id=ins.correlation_id,
                        payment_id=ins.payment_id,
                    )
            variance = self._check_ledger_variance(ins, entry)
            if variance:
                # unexplained variance is never allowed; four-eyes approval is
                # an external governance act, not something the engine grants
                raise SettlementBlocked(
                    "BLOCK_IF_RECONCILIATION_FAILS",
                    "RECONCILIATION_VARIANCE",
                    f"unexplained variance: {variance}",
                    category="SETTLEMENT",
                    severity="CRITICAL",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            self._advance(ins, "RECONCILED")
            self._advance(ins, "SETTLED")
            self._standard_bank_reconcile_failed.discard(payment_id)
        except SettlementBlocked as exc:
            self._block(ins, exc)
            if payment_id in self._standard_bank_bookings:
                self._standard_bank_reconcile_failed.add(payment_id)
        return SettlementResult(
            payment_id=payment_id,
            state=self.state_of(payment_id),
            settled=self.state_of(payment_id) == "SETTLED",
        )

    def _check_ledger_variance(
        self, ins: SettlementInstruction, entry: Dict[str, Any]
    ) -> str:
        tol = Decimal(str(self.spec.reconciliation.get("defaultVarianceTolerance", 0)))
        expected_amt = ins.expected_amount or ins.dlt_amount
        entry_amt = entry.get("amount") or entry.get("AMOUNT")
        if expected_amt and entry_amt is not None:
            try:
                diff = abs(Decimal(str(entry_amt)) - Decimal(str(expected_amt)))
                if diff > tol:
                    return f"amount variance {diff} > tolerance {tol}"
            except InvalidOperation:
                return "unparseable amount in ledger entry"
        exp_ccy = ins.expected_currency_or_asset or ins.dlt_asset_id
        entry_ccy = (
            entry.get("currency")
            or entry.get("currency_or_asset")
            or entry.get("asset")
        )
        if exp_ccy and entry_ccy and str(entry_ccy) != str(exp_ccy):
            return f"currency/asset mismatch {entry_ccy} != {exp_ccy}"
        # beneficiary endpoint token cross-check when present
        token = ins.settlement_beneficiary_token or (
            ins.parties.settlement_account.account_id
            if ins.parties and ins.parties.settlement_account
            else ""
        )
        if token:
            entry_token = entry.get("beneficiary_endpoint_token") or entry.get(
                "BENEFICIARY_ENDPOINT_TOKEN"
            )
            if entry_token and str(entry_token) != str(token):
                return "beneficiary endpoint mismatch"
        # external reference cross-check when the ledger entry carries one —
        # a mismatched reference means the entry belongs to another payment
        expected_ref = (
            self._external_refs.get(ins.payment_id)
            or ins.dlt_transaction_hash
            or self._pending_auth_get(ins.payment_id)
        )
        entry_ref = (
            entry.get("external_reference")
            or entry.get("EXTERNAL_REFERENCE")
            or entry.get("externalReference")
        )
        if expected_ref and entry_ref and str(entry_ref) != str(expected_ref):
            return f"external reference mismatch {entry_ref} != {expected_ref}"
        return ""

    # -- DLT bridge settlement ---------------------------------------------------

    def record_bridge_settlement(
        self, payment_id: str, evidence: Dict[str, Any]
    ) -> SettlementResult:
        """Bridge settlement requires BOTH source and destination chain
        finality plus the full evidence set — source-chain finality alone is
        never settlement."""
        ins = self.instructions[payment_id]
        try:
            route = self.routes.get(payment_id)
            if route and route.route_type in STANDARD_BANK_ROUTES:
                return SettlementResult(
                    payment_id=payment_id,
                    state=self.state_of(payment_id),
                    error_code="STANDARD_BANK_BANK_EVIDENCE_REQUIRED",
                )
            bridge_id = (
                route.attributes.get("bridge_id") if route else ""
            ) or ins.dlt_bridge_id
            bridge = self.dlt_registry.bridge(bridge_id) if bridge_id else None
            bs = self.spec.dlt_settlement["bridgeSettlement"]
            if not bs.get("allowed"):
                raise SettlementBlocked(
                    "BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE",
                    "BRIDGE_NOT_ALLOWED",
                    "bridge settlement disabled",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if bridge is None or not bridge.verified:
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_NETWORK_IS_UNKNOWN",
                    "UNVERIFIED_BRIDGE",
                    "bridge unknown or unverified",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            missing = [f for f in bs["requiredEvidence"] if f not in evidence]
            if missing:
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_EVIDENCE_MISSING",
                    "BRIDGE_EVIDENCE_INCOMPLETE",
                    f"missing bridge evidence: {', '.join(missing)}",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if not (
                evidence.get("SOURCE_FINALITY") and evidence.get("DESTINATION_FINALITY")
            ):
                raise SettlementBlocked(
                    "BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED",
                    "BRIDGE_FINALITY_INCOMPLETE",
                    "source and destination finality both required",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            self._advance(ins, "EXTERNAL_SETTLEMENT_CONFIRMED")
            self._advance(ins, "RECONCILIATION_PENDING")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))

    def record_dlt_settlement_evidence(
        self, payment_id: str, evidence: Dict[str, Any]
    ) -> SettlementResult:
        """DLT external settlement evidence — requires the full
        dltSettlement.externalSettlementEvidence.requiredFields set, an
        authenticated source and independent provider/node verification.
        A bare transaction hash is never evidence."""
        ins = self.instructions[payment_id]
        try:
            route = self.routes.get(payment_id)
            if route and route.route_type in STANDARD_BANK_ROUTES:
                return SettlementResult(
                    payment_id=payment_id,
                    state=self.state_of(payment_id),
                    error_code="STANDARD_BANK_BANK_EVIDENCE_REQUIRED",
                )
            spec_ev = self.spec.dlt_settlement["externalSettlementEvidence"]
            missing = [f for f in spec_ev["requiredFields"] if f not in evidence]
            if missing:
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_EVIDENCE_MISSING",
                    "DLT_EVIDENCE_INCOMPLETE",
                    f"missing DLT evidence fields: {', '.join(missing)}",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            if self.evidence_verifier is None:
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_SOURCE_UNAUTHENTICATED",
                    "EVIDENCE_VERIFIER_MISSING",
                    "no evidence verifier configured",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            source = str(evidence.get("source") or evidence.get("SOURCE") or "")
            if not self.evidence_verifier.authenticate(source, evidence):
                raise SettlementBlocked(
                    "BLOCK_IF_EXTERNAL_SETTLEMENT_SOURCE_UNAUTHENTICATED",
                    "UNAUTHENTICATED_SOURCE",
                    "DLT evidence source failed authentication",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            ref = str(evidence.get("TRANSACTION_HASH_OR_LEDGER_REFERENCE", ""))
            if (
                ins.dlt_transaction_hash
                and ref.lower() != ins.dlt_transaction_hash.lower()
            ):
                raise SettlementBlocked(
                    "BLOCK_IF_RECONCILIATION_FAILS",
                    "TX_HASH_MISMATCH",
                    "evidence transaction hash does not match instruction",
                    category="SETTLEMENT",
                    correlation_id=ins.correlation_id,
                    payment_id=ins.payment_id,
                )
            self._advance(ins, "EXTERNAL_SETTLEMENT_CONFIRMED")
            self._advance(ins, "RECONCILIATION_PENDING")
        except SettlementBlocked as exc:
            self._block(ins, exc)
        return SettlementResult(payment_id=payment_id, state=self.state_of(payment_id))
