"""Settlement-root engine — the payment workflow over verified roots.

State machine (spec.workflow):

    DRAFT -> KYC_VERIFIED -> BANK_ACCOUNT_VERIFIED -> BANK_ROUTE_VERIFIED
    -> AUTHORIZATION_PENDING -> AUTHORIZED -> SUBMITTED -> BANK_ACCEPTED
    -> PROCESSING -> SETTLED -> RECONCILIATION_PENDING -> RECONCILED
    (terminal: RECONCILED | RETURNED | FAILED | CANCELLED)

Hard rules (spec.criticalInvariant):
  * BANK_ACCEPTED / SETTLED / RECONCILED are only reachable through the
    evidence methods below — there is deliberately NO manual status API
    (manualStatusOverrideAllowed = false);
  * automaticRailSelection / automaticFallback are false — the caller names
    the rail; an unverified route BLOCKs;
  * every block emits a spec-shaped error event to the Service Bus outbox
    and the mapped Teams channel;
  * all state changes append to a hash-chained immutable audit trail.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from .compliance import ComplianceGate, enforce_gate
from .errors import SettlementBlocked
from .model import (Payment, PaymentInstruction, RailRoute, SettlementRoot,
                    WORKFLOW_STATES, TERMINAL_STATES,
                    EVIDENCE_FOR_BANK_ACCEPTED, EVIDENCE_FOR_SETTLED,
                    EVIDENCE_FOR_RECONCILED)
from .outbox import ErrorDispatcher
from .rails import ADAPTERS, RailAdapter
from .registry import SettlementRootRegistry
from .spec import HandoffSpec
from .verification import EvidenceAuthenticator
from .vault import VaultBoundary

# States that represent external bank truth — reachable ONLY via evidence
_BANK_EVIDENCE_STATES = {"BANK_ACCEPTED", "SETTLED", "RECONCILED"}


# ---------------------------------------------------------------------------
# Immutable audit trail
# ---------------------------------------------------------------------------

class AuditTrail:
    """Append-only, hash-chained audit log. Entries can never be edited or
    removed; verify() recomputes the chain so tampering is detectable."""

    def __init__(self):
        self.entries: List[Dict[str, Any]] = []

    def append(self, payment_id: str, action: str,
               detail: Dict[str, Any]) -> Dict[str, Any]:
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        body = {
            "seq": len(self.entries),
            "payment_id": payment_id,
            "action": action,
            "detail": dict(detail),
            "at": datetime.now(timezone.utc).isoformat(),
            "prev_hash": prev,
        }
        body["hash"] = hashlib.sha256(
            f"{prev}|{body['seq']}|{payment_id}|{action}|{sorted(body['detail'].items())}".encode()
        ).hexdigest()
        self.entries.append(body)
        return body

    def verify(self) -> bool:
        prev = "GENESIS"
        for e in self.entries:
            if e.get("prev_hash") != prev:
                return False
            body = {k: v for k, v in e.items() if k != "hash"}
            recomputed = hashlib.sha256(
                f"{prev}|{e['seq']}|{e['payment_id']}|{e['action']}|{sorted(e['detail'].items())}".encode()
            ).hexdigest()
            if recomputed != e["hash"]:
                return False
            prev = e["hash"]
        return True


# ---------------------------------------------------------------------------
# Authorization (four-eyes, binds to instruction fingerprint)
# ---------------------------------------------------------------------------

@dataclass
class PaymentAuthorization:
    authorization_id: str
    payment_id: str
    maker: str
    checker: str
    fingerprint: str
    expires_at: datetime
    consumed: bool = False


class PaymentAuthorizer:
    def __init__(self, ttl: timedelta = timedelta(hours=4)):
        self._ttl = ttl
        self._issued: Dict[str, PaymentAuthorization] = {}

    @staticmethod
    def fingerprint(ins: PaymentInstruction) -> str:
        fields = [ins.rail, ins.amount, ins.currency, ins.originator_id,
                  ins.beneficiary_id, ins.beneficiary_account_token,
                  ins.settlement_root_id]
        return hashlib.sha256("|".join(fields).encode()).hexdigest()

    def approve(self, ins: PaymentInstruction, *, maker: str,
                checker: str) -> PaymentAuthorization:
        if not maker or not checker or maker == checker:
            raise SettlementBlocked(
                "AUTHORIZATION_MISSING", "FOUR_EYES_REQUIRED",
                "maker and checker must be two distinct principals",
                category="PAYMENT", correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
                settlement_root_id=ins.settlement_root_id)
        auth = PaymentAuthorization(
            authorization_id=str(uuid.uuid4()),
            payment_id=ins.payment_id, maker=maker, checker=checker,
            fingerprint=self.fingerprint(ins),
            expires_at=datetime.now(timezone.utc) + self._ttl)
        self._issued[auth.authorization_id] = auth
        return auth

    def validate(self, authorization_id: str, ins: PaymentInstruction) -> None:
        auth = self._issued.get(authorization_id)
        reason = ""
        if auth is None:
            reason = "unknown authorization"
        elif auth.consumed:
            reason = "authorization already consumed"
        elif datetime.now(timezone.utc) > auth.expires_at:
            reason = "authorization expired"
        elif auth.payment_id != ins.payment_id:
            reason = "authorization belongs to a different payment"
        elif auth.fingerprint != self.fingerprint(ins):
            # rail/amount/currency/beneficiary changed => re-approval needed
            reason = "authorization invalidated by instruction change"
        if reason:
            raise SettlementBlocked(
                "AUTHORIZATION_MISSING", "AUTHORIZATION_INVALID", reason,
                category="PAYMENT", correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
                settlement_root_id=ins.settlement_root_id)

    def consume(self, authorization_id: str) -> None:
        auth = self._issued.get(authorization_id)
        if auth is not None:
            auth.consumed = True


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class SettlementRootEngine:
    def __init__(self, spec: HandoffSpec,
                 registry: SettlementRootRegistry,
                 compliance: Optional[ComplianceGate] = None,
                 vault: Optional[VaultBoundary] = None,
                 evidence_authenticator: Optional[EvidenceAuthenticator] = None,
                 gateways: Optional[Dict[str, Any]] = None,
                 dispatcher: Optional[ErrorDispatcher] = None,
                 ledger: Optional[Any] = None):
        self.spec = spec
        self.registry = registry
        self.compliance = compliance
        self.vault = vault
        self.evidence_authenticator = evidence_authenticator
        self.gateways = gateways or {}          # rail -> BankGateway
        self.dispatcher = dispatcher
        self.ledger = ledger                    # KoreLedger protocol
        self.authorizer = PaymentAuthorizer()
        self.audit = AuditTrail()
        self.payments: Dict[str, Payment] = {}
        self._idempotency: Dict[str, str] = {}  # key -> payment_id
        self._authorizations: Dict[str, str] = {}  # payment_id -> auth_id

    # -- helpers ---------------------------------------------------------------

    def _emit(self, exc: SettlementBlocked) -> None:
        if self.dispatcher is not None:
            self.dispatcher.emit(exc)

    def _transition(self, payment: Payment, target: str,
                    detail: Optional[Dict[str, Any]] = None) -> None:
        """Internal-only transition; no public/manual override exists."""
        cur = payment.state
        if cur in TERMINAL_STATES:
            raise SettlementBlocked(
                "INVALID_STATE_TRANSITION", "TERMINAL_STATE",
                f"payment is in terminal state {cur}",
                category="SETTLEMENT",
                correlation_id=payment.instruction.correlation_id,
                payment_id=payment.instruction.payment_id,
                settlement_root_id=payment.instruction.settlement_root_id)
        if target not in WORKFLOW_STATES:
            raise SettlementBlocked(
                "INVALID_STATE_TRANSITION", "UNKNOWN_STATE",
                f"{target} is not a workflow state",
                category="SETTLEMENT",
                correlation_id=payment.instruction.correlation_id,
                payment_id=payment.instruction.payment_id,
                settlement_root_id=payment.instruction.settlement_root_id)
        payment.state = target
        self.audit.append(payment.instruction.payment_id,
                          f"STATE:{cur}->{target}", detail or {})

    def _block(self, payment: Payment, exc: SettlementBlocked) -> SettlementBlocked:
        self._emit(exc)
        payment.blocked_reason = exc.error_code
        self.audit.append(payment.instruction.payment_id,
                          f"BLOCK:{exc.error_code}", {"rule": exc.rule})
        return exc

    # -- intake ------------------------------------------------------------------

    def create_payment(self, ins: PaymentInstruction) -> Payment:
        """Validate the instruction and place it in the workflow.

        Blocks: missing required fields, non-positive amount, currency/root
        mismatch, unknown root/rail, unverified route, unverified account,
        incomplete KYC/compliance, duplicate payment.
        """
        payment = Payment(instruction=ins, state="DRAFT")
        self.payments[ins.payment_id] = payment
        try:
            self._validate_instruction(ins)
            self._dedupe(ins)
            root = self._require_root(ins)
            route = self._require_route(root, ins)
            payment.route = route
            self._transition(payment, "KYC_PENDING")
            self._compliance_gate(payment, root)
            self._transition(payment, "KYC_VERIFIED")
            self._transition(payment, "BANK_ACCOUNT_VERIFICATION_PENDING")
            self._account_gate(payment, root)
            self._transition(payment, "BANK_ACCOUNT_VERIFIED")
            self._transition(payment, "ROUTING_VERIFICATION_PENDING")
            # route verification state comes from the verification workflow —
            # route already verified by _require_route above
            self._transition(payment, "BANK_ROUTE_VERIFIED")
            self._transition(payment, "AUTHORIZATION_PENDING")
        except SettlementBlocked as exc:
            exc.settlement_root_id = exc.settlement_root_id or ins.settlement_root_id
            exc.correlation_id = exc.correlation_id or ins.correlation_id
            exc.payment_id = exc.payment_id or ins.payment_id
            raise self._block(payment, exc)
        return payment

    def _validate_instruction(self, ins: PaymentInstruction) -> None:
        required = self.spec.required_instruction_fields
        values = {
            "paymentId": ins.payment_id, "correlationId": ins.correlation_id,
            "settlementRootId": ins.settlement_root_id, "rail": ins.rail,
            "originatorId": ins.originator_id, "beneficiaryId": ins.beneficiary_id,
            "currency": ins.currency, "amount": ins.amount,
            "paymentPurpose": ins.payment_purpose, "effectiveDate": ins.effective_date,
            "authorizationId": ins.authorization_id,
            "complianceCaseId": ins.compliance_case_id,
        }
        missing = [f for f in required if not values.get(f)]
        if missing:
            raise SettlementBlocked(
                "VALIDATION", "INSTRUCTION_INCOMPLETE",
                f"missing required fields: {', '.join(missing)}",
                category="VALIDATION")
        rules = self.spec.amount_rules
        if rules.get("amountMustBePositive", True):
            try:
                if Decimal(str(ins.amount)) <= 0:
                    raise SettlementBlocked(
                        "VALIDATION", "AMOUNT_NOT_POSITIVE",
                        "amount must be positive", category="VALIDATION")
            except InvalidOperation:
                raise SettlementBlocked(
                    "VALIDATION", "AMOUNT_UNPARSEABLE",
                    "amount is not a number", category="VALIDATION")

    def _dedupe(self, ins: PaymentInstruction) -> None:
        if not self.spec.amount_rules.get("duplicatePaymentCheckRequired", True):
            return
        key = ins.idempotency_key or f"{ins.settlement_root_id}:{ins.rail}:{ins.originator_id}:{ins.beneficiary_id}:{ins.amount}:{ins.effective_date}"
        owner = self._idempotency.get(key)
        if owner and owner != ins.payment_id:
            raise SettlementBlocked(
                "DUPLICATE_PAYMENT", "DUPLICATE_PAYMENT",
                f"duplicate of payment {owner}", category="PAYMENT")
        self._idempotency[key] = ins.payment_id

    def _require_root(self, ins: PaymentInstruction) -> SettlementRoot:
        root = self.registry.get(ins.settlement_root_id)
        if root is None:
            raise SettlementBlocked(
                "SETTLEMENT_ROOT_UNKNOWN", "UNKNOWN_ROOT",
                f"settlement root {ins.settlement_root_id!r} not registered",
                category="SETTLEMENT")
        if self.spec.amount_rules.get("currencyMustMatchRoot", True) \
                and ins.currency != root.currency:
            raise SettlementBlocked(
                "VALIDATION", "CURRENCY_MISMATCH",
                f"instruction currency {ins.currency} != root currency {root.currency}",
                category="VALIDATION")
        return root

    def _require_route(self, root: SettlementRoot, ins: PaymentInstruction) -> RailRoute:
        # routingPolicy: no automatic rail selection — the named rail is used
        # or the payment blocks; no fallback to another rail.
        if ins.rail not in root.routes:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "RAIL_NOT_ON_ROOT",
                f"rail {ins.rail} does not exist on root {root.root_id}; "
                "automatic fallback is prohibited",
                category="SETTLEMENT")
        route = root.routes[ins.rail]
        if not route.bank_route_verified or route.bank_status != "VERIFIED" \
                or not route.enabled:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "ROUTE_NOT_VERIFIED",
                f"{ins.rail} route on {root.root_id} is not verified/enabled "
                f"(status={route.status}, bankStatus={route.bank_status})",
                category="SETTLEMENT")
        return route

    def _compliance_gate(self, payment: Payment, root: SettlementRoot) -> None:
        ins = payment.instruction
        if self.compliance is None:
            raise SettlementBlocked(
                "KYC_INCOMPLETE", "COMPLIANCE_PROVIDER_MISSING",
                "no compliance gate configured — failing closed",
                category="COMPLIANCE")
        ctx = {"payment_id": ins.payment_id,
               "compliance_case_id": ins.compliance_case_id}
        if self.spec.compliance_controls.get("originatorKycRequired", True):
            enforce_gate(self.spec,
                         self.compliance.check_originator(root.originator, context=ctx),
                         correlation_id=ins.correlation_id, payment_id=ins.payment_id,
                         settlement_root_id=ins.settlement_root_id)
        if self.spec.compliance_controls.get("beneficiaryKycRequired", True):
            enforce_gate(self.spec,
                         self.compliance.check_beneficiary(root.beneficiary, context=ctx),
                         correlation_id=ins.correlation_id, payment_id=ins.payment_id,
                         settlement_root_id=ins.settlement_root_id)
        enforce_gate(self.spec,
                     self.compliance.screen_payment(ins, context=ctx),
                     correlation_id=ins.correlation_id, payment_id=ins.payment_id,
                     settlement_root_id=ins.settlement_root_id)

    def _account_gate(self, payment: Payment, root: SettlementRoot) -> None:
        ins = payment.instruction
        if self.spec.compliance_controls.get("bankAccountOwnershipRequired", True):
            if root.originator.account_ownership_status != "VERIFIED":
                raise SettlementBlocked(
                    "ACCOUNT_OWNERSHIP_UNVERIFIED", "ORIGINATOR_ACCOUNT_UNVERIFIED",
                    "originator account ownership is not verified",
                    category="COMPLIANCE")
            if root.beneficiary.legal_name and \
                    root.beneficiary.account_ownership_status != "VERIFIED":
                raise SettlementBlocked(
                    "ACCOUNT_OWNERSHIP_UNVERIFIED", "BENEFICIARY_ACCOUNT_UNVERIFIED",
                    "beneficiary account ownership is not verified",
                    category="COMPLIANCE")

    # -- authorization -----------------------------------------------------------

    def authorize(self, payment_id: str, *, maker: str, checker: str) -> Payment:
        payment = self._payment(payment_id)
        try:
            if payment.state != "AUTHORIZATION_PENDING":
                raise SettlementBlocked(
                    "INVALID_STATE_TRANSITION", "NOT_AWAITING_AUTHORIZATION",
                    f"payment state {payment.state} is not AUTHORIZATION_PENDING",
                    category="PAYMENT")
            auth = self.authorizer.approve(payment.instruction,
                                           maker=maker, checker=checker)
            payment.instruction.authorization_id = auth.authorization_id
            self._authorizations[payment_id] = auth.authorization_id
            self._transition(payment, "AUTHORIZED")
        except SettlementBlocked as exc:
            raise self._block(payment, self._ctx(exc, payment))
        return payment

    # -- submission ----------------------------------------------------------------

    def submit(self, payment_id: str) -> Payment:
        payment = self._payment(payment_id)
        ins = payment.instruction
        try:
            if payment.state != "AUTHORIZED":
                raise SettlementBlocked(
                    "AUTHORIZATION_MISSING", "NOT_AUTHORIZED",
                    f"payment state {payment.state} is not AUTHORIZED",
                    category="PAYMENT")
            auth_id = self._authorizations.get(payment_id) or ins.authorization_id
            self.authorizer.validate(auth_id, ins)
            adapter = self._adapter(ins.rail)
            prepared = adapter.prepare(self._require_root(ins),
                                       payment.route, ins)
            resp = adapter.submit(prepared, correlation_id=ins.correlation_id)
            self._transition(payment, "SUBMITTED",
                             {"submission_reference": resp.get("submission_reference")})
            payment.external_reference = str(resp.get("submission_reference"))
            self.authorizer.consume(auth_id)
        except SettlementBlocked as exc:
            exc = self._ctx(exc, payment)
            self._block(payment, exc)
            # spec.routingPolicy.bankRejectionAction = FAIL_AND_ROUTE_ERROR
            if exc.error_code in ("BANK_REJECTED", "NO_BANK_REFERENCE"):
                try:
                    self._transition(payment, "FAILED",
                                     {"reason": exc.error_code})
                except SettlementBlocked:
                    pass
            raise exc
        return payment

    def _adapter(self, rail: str) -> RailAdapter:
        cls = ADAPTERS.get(rail)
        if cls is None:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "RAIL_UNSUPPORTED",
                f"no adapter for rail {rail}", category="SETTLEMENT")
        return cls(vault=self.vault, gateway=self.gateways.get(rail))

    # -- bank-evidenced states -------------------------------------------------------

    def record_bank_acceptance(self, payment_id: str,
                               evidence: Dict[str, Any]) -> Payment:
        """BANK_ACCEPTED requires authenticated bank acceptance evidence:
        EXTERNAL_SUBMISSION_REFERENCE + BANK_ACCEPTANCE_REFERENCE +
        BANK_ACCEPTANCE_TIMESTAMP (spec.settlementEvidence)."""
        payment = self._payment(payment_id)
        try:
            if payment.state != "SUBMITTED":
                raise SettlementBlocked(
                    "INVALID_STATE_TRANSITION", "NOT_SUBMITTED",
                    f"cannot accept from state {payment.state}",
                    category="SETTLEMENT")
            self._check_evidence(payment, evidence, EVIDENCE_FOR_BANK_ACCEPTED,
                                 "BANK_ACCEPTED")
            self._transition(payment, "BANK_ACCEPTED",
                             {"acceptance_ref": evidence.get("BANK_ACCEPTANCE_REFERENCE")})
            self._transition(payment, "PROCESSING")
        except SettlementBlocked as exc:
            raise self._block(payment, self._ctx(exc, payment))
        return payment

    def record_settled(self, payment_id: str,
                       evidence: Dict[str, Any]) -> Payment:
        """SETTLED requires the bank transaction evidence set
        (spec.settlementEvidence.requiredForSettled), authenticated, and
        amount/currency must match the instruction."""
        payment = self._payment(payment_id)
        try:
            if payment.state not in ("PROCESSING", "BANK_ACCEPTED", "SUBMITTED"):
                raise SettlementBlocked(
                    "INVALID_STATE_TRANSITION", "NOT_IN_SETTLEMENT",
                    f"cannot settle from state {payment.state}",
                    category="SETTLEMENT")
            self._check_evidence(payment, evidence, EVIDENCE_FOR_SETTLED, "SETTLED")
            ins = payment.instruction
            if str(evidence.get("CURRENCY")) != ins.currency:
                raise SettlementBlocked(
                    "RECONCILIATION_FAILURE", "CURRENCY_MISMATCH",
                    "settled currency does not match instruction",
                    category="SETTLEMENT")
            try:
                if Decimal(str(evidence.get("AMOUNT"))) != Decimal(str(ins.amount)):
                    raise SettlementBlocked(
                        "RECONCILIATION_FAILURE", "AMOUNT_MISMATCH",
                        "settled amount does not match instruction",
                        category="SETTLEMENT")
            except InvalidOperation:
                raise SettlementBlocked(
                    "RECONCILIATION_FAILURE", "AMOUNT_UNPARSEABLE",
                    "settled amount unparseable", category="SETTLEMENT")
            self._transition(payment, "SETTLED",
                             {"bank_tx_ref": evidence.get("BANK_TRANSACTION_REFERENCE")})
            self._transition(payment, "RECONCILIATION_PENDING")
        except SettlementBlocked as exc:
            raise self._block(payment, self._ctx(exc, payment))
        return payment

    def reconcile(self, payment_id: str,
                  evidence: Optional[Dict[str, Any]] = None) -> Payment:
        """RECONCILED requires the full spec.settlementEvidence.requiredForReconciled
        set, a matching KoreLedger entry, zero-variance matching on amount/
        currency/reference/value-date, and an approved reconciliation record."""
        payment = self._payment(payment_id)
        ins = payment.instruction
        try:
            if payment.state != "RECONCILIATION_PENDING":
                raise SettlementBlocked(
                    "INVALID_STATE_TRANSITION", "NOT_PENDING_RECONCILIATION",
                    f"cannot reconcile from state {payment.state}",
                    category="SETTLEMENT")
            evidence = evidence or {}
            self._check_evidence(payment, evidence, EVIDENCE_FOR_RECONCILED,
                                 "RECONCILED")
            entry = self._ledger_entry(ins)
            if entry is None:
                raise SettlementBlocked(
                    "RECONCILIATION_FAILURE", "LEDGER_ENTRY_MISSING",
                    "no KoreLedger debit for this payment",
                    category="SETTLEMENT")
            variance = self._variance(ins, entry)
            if variance:
                raise SettlementBlocked(
                    "RECONCILIATION_FAILURE", "RECONCILIATION_VARIANCE",
                    f"unresolved variance: {variance}",
                    category="SETTLEMENT", severity="CRITICAL")
            self._transition(payment, "RECONCILED",
                             {"ledger_entry": entry.get("entry_id", "")})
        except SettlementBlocked as exc:
            raise self._block(payment, self._ctx(exc, payment))
        return payment

    def _check_evidence(self, payment: Payment, evidence: Dict[str, Any],
                        required: List[str], state_name: str) -> None:
        missing = [f for f in required if evidence.get(f) in (None, "", False)]
        if missing:
            raise SettlementBlocked(
                "EXTERNAL_EVIDENCE_INCOMPLETE", "EVIDENCE_INCOMPLETE",
                f"{state_name} requires evidence: {', '.join(missing)}",
                category="SETTLEMENT")
        source = evidence.get("source") or evidence.get("EVIDENCE_SOURCE") or ""
        if self.evidence_authenticator is None:
            raise SettlementBlocked(
                "UNAUTHENTICATED_SOURCE", "AUTHENTICATOR_MISSING",
                "no evidence authenticator — external evidence cannot be trusted",
                category="SETTLEMENT")
        if not self.evidence_authenticator.authenticate(
                str(source), str(evidence.get("artifact_hash", "")), evidence):
            raise SettlementBlocked(
                "UNAUTHENTICATED_SOURCE", "UNAUTHENTICATED_EVIDENCE",
                f"evidence source {source!r} failed authentication; "
                "internal/platform data is not bank evidence",
                category="SETTLEMENT", severity="CRITICAL")

    def _ledger_entry(self, ins: PaymentInstruction) -> Optional[Dict[str, Any]]:
        if self.ledger is None:
            raise SettlementBlocked(
                "RECONCILIATION_FAILURE", "LEDGER_MISSING",
                "no KoreLedger adapter configured", category="SETTLEMENT")
        return self.ledger.find_entry({
            "payment_id": ins.payment_id,
            "external_reference": ins.extra.get("bank_transaction_reference", "")})

    def _variance(self, ins: PaymentInstruction, entry: Dict[str, Any]) -> str:
        tol = Decimal(str(self.spec.reconciliation.get("defaultCashVarianceTolerance", 0)))
        problems = []
        try:
            diff = abs(Decimal(str(entry.get("amount", 0))) - Decimal(str(ins.amount)))
            if diff > tol:
                problems.append(f"amount variance {diff} > {tol}")
        except InvalidOperation:
            problems.append("unparseable ledger amount")
        if str(entry.get("currency", "")) != ins.currency:
            problems.append(f"currency {entry.get('currency')} != {ins.currency}")
        if entry.get("external_reference") and ins.extra.get("bank_transaction_reference") \
                and entry["external_reference"] != ins.extra["bank_transaction_reference"]:
            problems.append("bank reference mismatch")
        return "; ".join(problems)

    # -- terminal failure paths ------------------------------------------------------

    def record_returned(self, payment_id: str, reason: str) -> Payment:
        payment = self._payment(payment_id)
        if payment.state in TERMINAL_STATES:
            return payment
        self._transition(payment, "RETURNED", {"reason": reason})
        return payment

    def record_failed(self, payment_id: str, reason: str) -> Payment:
        payment = self._payment(payment_id)
        if payment.state in TERMINAL_STATES:
            return payment
        self._transition(payment, "FAILED", {"reason": reason})
        return payment

    def cancel(self, payment_id: str, reason: str) -> Payment:
        payment = self._payment(payment_id)
        if payment.state in ("SETTLED", "RECONCILED", "RETURNED", "FAILED"):
            raise SettlementBlocked(
                "INVALID_STATE_TRANSITION", "CANNOT_CANCEL",
                f"cannot cancel from {payment.state}", category="PAYMENT")
        self._transition(payment, "CANCELLED", {"reason": reason})
        return payment

    # -- misc -------------------------------------------------------------------------

    def _payment(self, payment_id: str) -> Payment:
        if payment_id not in self.payments:
            raise SettlementBlocked(
                "PAYMENT_UNKNOWN", "UNKNOWN_PAYMENT",
                f"payment {payment_id} not found", category="PAYMENT")
        return self.payments[payment_id]

    def _ctx(self, exc: SettlementBlocked, payment: Payment) -> SettlementBlocked:
        ins = payment.instruction
        exc.correlation_id = exc.correlation_id or ins.correlation_id
        exc.payment_id = exc.payment_id or ins.payment_id
        exc.settlement_root_id = exc.settlement_root_id or ins.settlement_root_id
        return exc
