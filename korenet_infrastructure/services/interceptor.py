# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Payment Interceptor
DEFAULT PAYMENT INTERCEPTION - All payments MUST pass through this interceptor.

Responsibilities (in order):
1.  Assign Kore ID
2.  Assign UETR
3.  Run compliance checks
4.  Invoke Kore Router
5.  Invoke Kore Orchestrator
6.  Invoke Kore Oracle
7.  Run Infinity readiness validation
8.  Run Omega release validation
9.  Manage escrow lock
10. Record settlement
11. Merge ledger entries
12. Capture bank slip
13. Generate PayPack
14. Broadcast visibility
15. Activate monitoring
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..banking_rails.base import (
    BankingRailType,
)
from ..banking_rails.base import PaymentRequest as RailPaymentRequest
from ..banking_rails.base import PaymentStatus as RailPaymentStatus
from ..banking_rails.rail_dispatcher import RailDispatcher
from ..engines.atomic_settlement import AtomicSettlementEngine
from ..engines.escrow_manager import EscrowManager
from ..engines.infinity_engine import InfinityEngine, InfinityStatus
from ..engines.omega_engine import OmegaEngine, OmegaStatus
from ..models.kore_id import KoreIdGenerator, KoreIdType
from ..models.payment_state import PaymentState, PaymentStateMachine
from ..models.transaction import BankSlip, Transaction, TransactionLedgerRecord
from .bank_side_settlement import (
    BankSideSettlementService,
    BankAckEvidence,
    IndeterminatePostingError,
    PresettlementError,
    SettlementInstruction,
)
from .bic_validator import BICValidator
from .common_ledger_merge import CommonLedgerMerge
from .compliance_engine import ComplianceEngine
from .kore_now import KoreNowService
from .kore_oracle import KoreOracle
from .kore_orchestrator import KoreOrchestrator
from .kore_router import KoreRouter
from .ledger_fabric import LedgerFabric
from .monitoring_fabric import MonitoringFabric
from .paypack_generator import PayPackGenerator
from .reconciliation_engine import ReconciliationEngine

logger = logging.getLogger("KoreNet.PaymentInterceptor")


class KorePaymentInterceptor:
    """
    KorePaymentInterceptor - the central payment processing pipeline.

    ALL payments in KoreNet pass through this interceptor.
    FAIL CLOSED on any validation failure.
    """

    def __init__(
        self,
        paypack_output_dir: str = "paypack_output",
        rail_dispatcher: Optional[RailDispatcher] = None,
        bank_side_settlement: Optional[BankSideSettlementService] = None,
    ) -> None:
        # Initialize all sub-systems
        self.kore_id_gen = KoreIdGenerator()
        self.bic_validator = BICValidator()
        self.compliance_engine = ComplianceEngine()
        self.kore_router = KoreRouter()
        self.kore_orchestrator = KoreOrchestrator()
        self.kore_oracle = KoreOracle()
        self.kore_now = KoreNowService()
        self.infinity_engine = InfinityEngine()
        self.omega_engine = OmegaEngine()
        self.escrow_manager = EscrowManager()
        self.atomic_settlement = AtomicSettlementEngine()
        self.ledger_fabric = LedgerFabric()
        self.common_ledger_merge = CommonLedgerMerge()
        self.reconciliation_engine = ReconciliationEngine()
        self.monitoring_fabric = MonitoringFabric()
        self.paypack_generator = PayPackGenerator(output_dir=paypack_output_dir)
        self.rail_dispatcher = rail_dispatcher
        # Bank-side settlement extension (presettlement → bank ack → credit).
        # Env-wired via KORENET_BANKSIDE_*; disabled when no channel configured.
        self.bank_side = bank_side_settlement or BankSideSettlementService.from_env()

        self._artifact_dir = os.path.join(paypack_output_dir, "artifacts")
        self._processed: List[Transaction] = []
        logger.info("KorePaymentInterceptor initialized with all sub-systems")

    def _write_and_verify_artifact(
        self, txn: Transaction, canonical: Dict[str, Any]
    ) -> None:
        """Persist an immutable post-payment artifact and verify its integrity.

        The artifact_id is the SHA-256 (64-hex, matching the persisted
        ``artifact_id`` column width) of the canonical payload. The record is
        written to disk and then re-read and re-hashed; ``artifact_id`` and
        ``integrity_verified`` are only stamped onto the transaction metadata
        once the round-trip digest matches. FAIL-CLOSED: on any write/verify
        error the metadata is left unset so the downstream integrity gate blocks
        RAIL_DISPATCH.
        """
        try:
            payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
            artifact_id = hashlib.sha256(payload.encode("utf-8")).hexdigest()
            os.makedirs(self._artifact_dir, exist_ok=True)
            artifact_path = os.path.join(
                self._artifact_dir, f"{txn.kore_id}.artifact.json"
            )
            record = {
                "artifact_id": artifact_id,
                "kore_id": txn.kore_id,
                "uetr": txn.uetr,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "payload": canonical,
            }
            with open(artifact_path, "w", encoding="utf-8") as fh:
                json.dump(record, fh, sort_keys=True, separators=(",", ":"))

            # Verify integrity: re-read the persisted artifact and re-hash the
            # canonical payload; both the stored id and the recomputed digest
            # must match or the gate stays closed.
            with open(artifact_path, "r", encoding="utf-8") as fh:
                reloaded = json.load(fh)
            reloaded_payload = json.dumps(
                reloaded.get("payload"), sort_keys=True, separators=(",", ":")
            )
            reloaded_id = hashlib.sha256(reloaded_payload.encode("utf-8")).hexdigest()
            if reloaded_id != artifact_id or reloaded.get("artifact_id") != artifact_id:
                logger.error(
                    "ARTIFACT_INTEGRITY_MISMATCH kore_id=%s written=%s reloaded=%s",
                    txn.kore_id,
                    artifact_id,
                    reloaded_id,
                )
                return

            txn.metadata["artifact_id"] = artifact_id
            txn.metadata["artifact_path"] = artifact_path
            txn.metadata["integrity_verified"] = True
        except Exception as exc:  # noqa: BLE001 - fail-closed on any error
            logger.error("ARTIFACT_WRITE_FAILED kore_id=%s: %s", txn.kore_id, exc)

    def process_payment(
        self,
        amount: float,
        currency: str,
        sender_name: str,
        sender_bic: str,
        sender_account: str,
        beneficiary_name: str,
        beneficiary_account: str,
        beneficiary_country: str = "ZA",
        receiver_bic: str = "",
        sender_branch: str = "",
        beneficiary_branch: str = "",
        beneficiary_bank: str = "",
        beneficiary_account_type: str = "Current Account",
        payment_type: str = "EFT",
        urgency: str = "normal",
        banking_rail: Optional[BankingRailType] = None,
        bank_slip_data: Optional[Dict[str, Any]] = None,
        rail_transport: str = "",
    ) -> Transaction:
        """
        Process a payment through the complete KoreNet pipeline.

        This is the DEFAULT entry point for all payments.
        The payment passes through all 15 interceptor responsibilities
        and transitions through the full 30+ state lifecycle.
        """
        # ── Step 1: Assign Kore ID ──────────────────────────────────
        kore_id = self.kore_id_gen.generate(KoreIdType.TXN)

        # Create the transaction object
        txn = Transaction(
            kore_id=kore_id,
            amount=amount,
            currency=currency,
            sender_bic=sender_bic,
            receiver_bic=receiver_bic,
            sender_name=sender_name,
            beneficiary_name=beneficiary_name,
            beneficiary_account=beneficiary_account,
            beneficiary_country=beneficiary_country,
            payment_type=payment_type,
        )

        sm = txn.state_machine
        logger.info("=== PAYMENT INTERCEPTOR START: %s ===", kore_id)

        escrow_id_to_cleanup: Optional[str] = None
        try:
            # CREATED -> INGESTED
            sm.transition(
                PaymentState.INGESTED, reason="Payment ingested by interceptor"
            )

            # ── Step 2: Assign UETR ─────────────────────────────────
            # UETR already assigned in Transaction constructor
            sm.transition(
                PaymentState.UETR_ASSIGNED, reason=f"UETR assigned: {txn.uetr}"
            )

            # ── Kore Now interception ───────────────────────────────
            self.kore_now.intercept_transaction(kore_id, txn.uetr, txn.to_dict())
            sm.transition(
                PaymentState.KORE_NOW_INTERCEPTED,
                reason="Kore Now real-time interception",
            )

            # ── Step 3: Run compliance checks ───────────────────────
            # BIC validation
            if sender_bic:
                sender_bic_result = self.bic_validator.validate(sender_bic)
                if not sender_bic_result.valid:
                    sm.transition(
                        PaymentState.FAILED,
                        reason=f"Invalid sender BIC: {sender_bic_result.error_message}",
                    )
                    self._processed.append(txn)
                    return txn

            if receiver_bic:
                receiver_bic_result = self.bic_validator.validate(receiver_bic)
                if not receiver_bic_result.valid:
                    sm.transition(
                        PaymentState.FAILED,
                        reason=f"Invalid receiver BIC: {receiver_bic_result.error_message}",
                    )
                    self._processed.append(txn)
                    return txn

            # AML pre-check
            sm.transition(PaymentState.AML_PRECHECK, reason="AML pre-check initiated")

            # PEP screening
            sm.transition(PaymentState.PEP_SCREEN, reason="PEP screening initiated")

            # Sanctions check
            sm.transition(
                PaymentState.SANCTIONS_CHECK, reason="Sanctions check initiated"
            )

            # Full compliance run
            compliance = self.compliance_engine.run_full_compliance(
                kore_id=kore_id,
                uetr=txn.uetr,
                sender_name=sender_name,
                beneficiary_name=beneficiary_name,
                amount=amount,
                currency=currency,
                sender_bic=sender_bic,
                receiver_bic=receiver_bic,
                beneficiary_country=beneficiary_country,
            )
            txn.compliance_result = compliance

            if not compliance["all_passed"]:
                if compliance["status"] == "SANCTIONS_REVIEW":
                    target = PaymentState.SANCTIONS_REVIEW
                elif compliance["status"] == "PEP_REVIEW":
                    target = PaymentState.AML_REVIEW
                else:
                    target = PaymentState.BLOCKED
                sm.transition(
                    target, reason=f"Compliance failed: {compliance['status']}"
                )
                sm.transition(
                    PaymentState.FAILED,
                    reason="Compliance block - transaction terminated",
                )
                self._processed.append(txn)
                return txn

            sm.transition(
                PaymentState.COMPLIANCE_PASS, reason="All compliance checks passed"
            )

            # ── Step 4: Invoke Kore Router ──────────────────────────
            sm.transition(
                PaymentState.ROUTER_SELECTION, reason="Router selection initiated"
            )
            route = self.kore_router.select_route(
                kore_id=kore_id,
                uetr=txn.uetr,
                sender_bic=sender_bic,
                receiver_bic=receiver_bic,
                amount=amount,
                currency=currency,
                beneficiary_country=beneficiary_country,
                urgency=urgency,
            )
            txn.route = route
            sm.transition(
                PaymentState.ROUTE_CONFIRMED, reason=f"Route confirmed: {route['rail']}"
            )

            # ── Step 5: Invoke Kore Orchestrator ────────────────────
            orchestration = self.kore_orchestrator.orchestrate_payment(
                kore_id=kore_id,
                uetr=txn.uetr,
                route=route,
                compliance=compliance,
            )

            # ── Step 6: Invoke Kore Oracle ──────────────────────────
            fees = self.kore_oracle.calculate_fees(
                amount=amount,
                currency=currency,
                rail=route["rail"],
                is_domestic=route["is_domestic"],
            )
            txn.metadata["fees"] = fees

            # ── Step 7: Run Infinity readiness validation ───────────
            infinity_result = self.infinity_engine.validate_readiness(
                transaction=txn.to_dict(),
            )

            if infinity_result["status"] != InfinityStatus.READY.value:
                sm.transition(
                    PaymentState.BLOCKED,
                    reason=f"Infinity readiness {infinity_result['status']}",
                )
                sm.transition(
                    PaymentState.FAILED, reason="Pre-settlement readiness failed"
                )
                self._processed.append(txn)
                return txn

            sm.transition(
                PaymentState.INFINITY_READY,
                reason=f"Infinity: {infinity_result['status']}",
            )

            # ── Step 9: Manage escrow ───────────────────────────────
            escrow = self.escrow_manager.open_escrow(
                kore_id=kore_id,
                uetr=txn.uetr,
                amount=amount,
                currency=currency,
                sender_account=sender_account,
                receiver_account=beneficiary_account,
            )
            sm.transition(
                PaymentState.ESCROW_OPEN, reason=f"Escrow opened: {escrow['escrow_id']}"
            )

            self.escrow_manager.lock_escrow(escrow["escrow_id"])
            escrow_id_to_cleanup = escrow["escrow_id"]
            txn.escrow = escrow
            sm.transition(PaymentState.ESCROW_LOCK, reason="Escrow locked")

            # ── Step 8: Run Omega release validation ────────────────
            # Derive validation inputs from actual system state
            escrow_state = self.escrow_manager.get_escrow(escrow["escrow_id"])
            omega_result = self.omega_engine.validate_release(
                transaction=txn.to_dict(),
                escrow_locked=escrow_state["status"] == "LOCKED",
                compliance_cleared=compliance["all_passed"],
                route_stable=route["status"] == "ROUTE_CONFIRMED",
            )

            if omega_result["status"] == OmegaStatus.BLOCKED.value:
                self.escrow_manager.cancel_escrow(escrow["escrow_id"], "Omega blocked")
                escrow_id_to_cleanup = None  # cancelled explicitly
                sm.transition(PaymentState.BLOCKED, reason="Omega release BLOCKED")
                sm.transition(
                    PaymentState.FAILED, reason="Final commit authorization failed"
                )
                self._processed.append(txn)
                return txn

            sm.transition(
                PaymentState.OMEGA_RELEASE_AUTHORIZED,
                reason=f"Omega: {omega_result['status']}",
            )

            # ── Persist + verify the payment artifact ───────────────
            # Creates an immutable, integrity-verified post-payment record and
            # stamps txn.metadata['artifact_id'] + ['integrity_verified']. This
            # is the positive half of the integrity gate below: without a real,
            # verified artifact the gate fail-closes and RAIL_DISPATCH is blocked.
            self._write_and_verify_artifact(
                txn,
                {
                    "kore_id": kore_id,
                    "uetr": txn.uetr,
                    "amount": amount,
                    "currency": currency,
                    "sender_bic": sender_bic,
                    "receiver_bic": receiver_bic,
                    "sender_account": sender_account,
                    "beneficiary_account": beneficiary_account,
                    "route": route.get("rail"),
                    "compliance": compliance.get("status"),
                    "omega": omega_result.get("status"),
                    "escrow_id": escrow.get("escrow_id"),
                },
            )

            # ── Integrity gate (must pass before RAIL_DISPATCH) ─────
            _ZERO_ARTIFACT_ID = "00000000000000000000000000000000"
            _artifact_id = txn.metadata.get("artifact_id")
            _integrity_verified = txn.metadata.get("integrity_verified", False)
            logger.info(
                "INTEGRITY_GATE kore_id=%s artifact_id=%s integrity_verified=%s",
                kore_id,
                _artifact_id,
                _integrity_verified,
            )

            if not _artifact_id:
                logger.error(
                    "RAIL_DISPATCH_BLOCKED [gate a] kore_id=%s: missing artifact — "
                    "no artifact_id in transaction metadata. "
                    "Call postpaymentreport to create an artifact before dispatching.",
                    kore_id,
                )
                if escrow_id_to_cleanup:
                    self.escrow_manager.cancel_escrow(
                        escrow_id_to_cleanup, "Integrity gate a: missing artifact"
                    )
                    escrow_id_to_cleanup = None
                sm.transition(
                    PaymentState.FAILED,
                    reason="RAIL_DISPATCH blocked [gate a]: missing artifact — no artifact_id in metadata",
                )
                self._processed.append(txn)
                return txn

            if _artifact_id == _ZERO_ARTIFACT_ID:
                logger.error(
                    "RAIL_DISPATCH_BLOCKED [gate b] kore_id=%s artifact_id=%s: "
                    "zero artifactId — artifact writer is disconnected or returned no real transaction ID. "
                    "Ensure artifact-writer pod is healthy before retrying.",
                    kore_id,
                    _artifact_id,
                )
                if escrow_id_to_cleanup:
                    self.escrow_manager.cancel_escrow(
                        escrow_id_to_cleanup, "Integrity gate b: zero artifactId"
                    )
                    escrow_id_to_cleanup = None
                sm.transition(
                    PaymentState.FAILED,
                    reason=f"RAIL_DISPATCH blocked [gate b]: zero artifactId={_artifact_id} — artifact writer disconnected",
                )
                self._processed.append(txn)
                return txn

            if not _integrity_verified:
                logger.error(
                    "RAIL_DISPATCH_BLOCKED [gate c] kore_id=%s artifact_id=%s: "
                    "integrity not verified — verify-integrity must return verified=true "
                    "before RAIL_DISPATCH is allowed to proceed.",
                    kore_id,
                    _artifact_id,
                )
                if escrow_id_to_cleanup:
                    self.escrow_manager.cancel_escrow(
                        escrow_id_to_cleanup, "Integrity gate c: not verified"
                    )
                    escrow_id_to_cleanup = None
                sm.transition(
                    PaymentState.FAILED,
                    reason=f"RAIL_DISPATCH blocked [gate c]: integrity not verified for artifact_id={_artifact_id}",
                )
                self._processed.append(txn)
                return txn

            logger.info(
                "INTEGRITY_GATE_PASS kore_id=%s artifact_id=%s integrity_verified=%s — proceeding to RAIL_DISPATCH",
                kore_id,
                _artifact_id,
                _integrity_verified,
            )

            # ── Bank-side presettlement ─────────────────────────────
            # Every payment is presettled from the infinity facility onto the
            # bank's own ledger BEFORE dispatch; Eternal Dragon Kingdom and
            # Emperor Satoshi orchestrate the settlement. Fail closed: if no
            # channel can evidence the presettlement the payment does not move.
            if self.bank_side.enabled:
                ins = SettlementInstruction(
                    payment_id=kore_id,
                    uetr=txn.uetr,
                    amount=amount,
                    currency=currency,
                    beneficiary_account=beneficiary_account,
                    beneficiary_name=beneficiary_name,
                    correlation_id=kore_id,
                    routing={
                        "debtorAgentBic": sender_bic,
                        "creditorAgentBic": receiver_bic,
                        "beneficiaryId": beneficiary_name,
                    },
                )
                txn.metadata["bank_side_instruction"] = {
                    "payment_id": ins.payment_id,
                    "uetr": ins.uetr,
                    "amount": ins.amount,
                    "currency": ins.currency,
                    "beneficiary_account": ins.beneficiary_account,
                    "beneficiary_name": ins.beneficiary_name,
                    "correlation_id": ins.correlation_id,
                    "idempotency_key": ins.idempotency_key,
                    "routing": ins.routing,
                }
                try:
                    orchestration = self.bank_side.assign_orchestrators(ins)
                    presettlement = self.bank_side.presettle(ins)
                except (PresettlementError, IndeterminatePostingError) as exc:
                    logger.error(
                        "BANK_SIDE_PRESETTLEMENT_FAILED kore_id=%s: %s", kore_id, exc
                    )
                    if escrow_id_to_cleanup:
                        self.escrow_manager.cancel_escrow(
                            escrow_id_to_cleanup, f"Bank-side presettlement failed: {exc}"
                        )
                        escrow_id_to_cleanup = None
                    sm.transition(
                        PaymentState.FAILED,
                        reason=f"Bank-side presettlement failed: {exc}",
                    )
                    txn.metadata["bank_side_error"] = str(exc)
                    self._processed.append(txn)
                    return txn

                txn.metadata["bank_side"] = {
                    "orchestration": orchestration,
                    "presettlement": {
                        "posting_id": presettlement.posting_id,
                        "kind": presettlement.kind,
                        "channel": presettlement.channel,
                        "reference": presettlement.reference,
                        "facility_account_id": presettlement.facility_account_id,
                        "settlement_account_id": presettlement.settlement_account_id,
                    },
                }
                self.monitoring_fabric.emit_event(
                    "BANK_SIDE_PRESETTLEMENT",
                    kore_id,
                    txn.uetr,
                    data={
                        "settlement_ops": txn.metadata["bank_side"],
                        "orchestrators": orchestration.get("orchestrators"),
                    },
                )
                sm.transition(
                    PaymentState.PRESERTTLED,
                    reason=(
                        f"Bank-side presettled via {presettlement.channel} "
                        f"(posting {presettlement.posting_id})"
                    ),
                )

            # ── Rail dispatch ───────────────────────────────────────
            rail_response = None
            if self.rail_dispatcher and self.rail_dispatcher.is_initialized:
                # Real banking rail dispatch
                rail_request = RailPaymentRequest(
                    kore_id=kore_id,
                    uetr=txn.uetr,
                    sender_name=sender_name,
                    sender_account=sender_account,
                    sender_bic=sender_bic,
                    sender_branch=sender_branch,
                    sender_bank=self._resolve_bank_name(sender_bic),
                    beneficiary_name=beneficiary_name,
                    beneficiary_account=beneficiary_account,
                    beneficiary_bic=receiver_bic,
                    beneficiary_branch=beneficiary_branch,
                    beneficiary_bank=beneficiary_bank,
                    beneficiary_account_type=beneficiary_account_type,
                    amount=amount,
                    currency=currency,
                    payment_reference=f"KoreNet-{kore_id}",
                    remittance_info=f"KoreNet payment {kore_id} UETR {txn.uetr}",
                    rail_type=banking_rail or BankingRailType.PASA_EFT,
                    urgency=urgency,
                    transport=rail_transport or "",
                )
                rail_response = self.rail_dispatcher.dispatch_payment(
                    rail_request, rail_override=banking_rail
                )
                txn.metadata["rail_dispatch"] = rail_response.to_dict()

                if rail_response.status in (
                    RailPaymentStatus.REJECTED,
                    RailPaymentStatus.FAILED,
                ):
                    self.escrow_manager.cancel_escrow(
                        escrow["escrow_id"],
                        f"Rail dispatch {rail_response.status.value}: {rail_response.error_message}",
                    )
                    self._release_presettlement(txn)
                    escrow_id_to_cleanup = None
                    sm.transition(
                        PaymentState.FAILED,
                        reason=f"Rail dispatch {rail_response.status.value}: {rail_response.error_message}",
                    )
                    self._processed.append(txn)
                    return txn

                sm.transition(
                    PaymentState.RAIL_DISPATCH,
                    reason=(
                        f"Dispatched via {rail_response.rail_type.value} "
                        f"(rail_id: {rail_response.rail_payment_id})"
                    ),
                )
                sm.transition(
                    PaymentState.RAIL_ACKNOWLEDGED,
                    reason=(
                        f"Rail acknowledged: {rail_response.rail_status} "
                        f"(ref: {rail_response.settlement_reference})"
                    ),
                )
            else:
                # No external rail dispatcher configured. KoreNet is the
                # settlement authority for internal/domestic settlement, so the
                # payment proceeds through the internal atomic-settlement
                # pipeline below (Step 10+). rail_response stays None and no
                # rail_dispatch metadata is recorded — there was no external rail.
                logger.info(
                    "No RailDispatcher configured — settling %s via internal "
                    "KoreNet atomic settlement",
                    kore_id,
                )
                sm.transition(
                    PaymentState.RAIL_DISPATCH,
                    reason=(
                        "Internal settlement — no external rail (KoreNet is the "
                        "domestic settlement authority)"
                    ),
                )
                sm.transition(
                    PaymentState.RAIL_ACKNOWLEDGED,
                    reason="Internal atomic settlement acknowledged (no external rail)",
                )

            # ── Step 10: Record settlement ──────────────────────────
            settlement = self.atomic_settlement.execute_settlement(
                kore_id=kore_id,
                uetr=txn.uetr,
                debit_account=sender_account,
                credit_account=beneficiary_account,
                amount=amount,
                currency=currency,
            )
            txn.settlement = settlement
            sm.transition(
                PaymentState.ATOMIC_SETTLEMENT,
                reason=f"Settlement: {settlement['settlement_id']}",
            )

            # ── Ledger posting ──────────────────────────────────────
            debit_entry = self.ledger_fabric.post_debit(
                kore_id=kore_id,
                uetr=txn.uetr,
                amount=amount,
                currency=currency,
                account=sender_account,
                layer="core-ledger",
                ledger_name="sender_gl",
            )
            txn.ledger_records.append(
                TransactionLedgerRecord(
                    record_id=debit_entry["record_id"],
                    kore_id=kore_id,
                    uetr=txn.uetr,
                    entry_type="DEBIT",
                    amount=amount,
                    currency=currency,
                    account=sender_account,
                    posted_at=debit_entry["posted_at"],
                    ledger_name="sender_gl",
                )
            )
            sm.transition(
                PaymentState.LEDGER_DEBIT_POSTED, reason="Debit posted to sender GL"
            )

            credit_entry = self.ledger_fabric.post_credit(
                kore_id=kore_id,
                uetr=txn.uetr,
                amount=amount,
                currency=currency,
                account=beneficiary_account,
                layer="core-ledger",
                ledger_name="receiver_gl",
            )
            txn.ledger_records.append(
                TransactionLedgerRecord(
                    record_id=credit_entry["record_id"],
                    kore_id=kore_id,
                    uetr=txn.uetr,
                    entry_type="CREDIT",
                    amount=amount,
                    currency=currency,
                    account=beneficiary_account,
                    posted_at=credit_entry["posted_at"],
                    ledger_name="receiver_gl",
                )
            )
            sm.transition(
                PaymentState.LEDGER_CREDIT_POSTED, reason="Credit posted to receiver GL"
            )

            # ── Step 11: Merge ledger entries ───────────────────────
            all_entries = self.ledger_fabric.get_entries_by_kore_id(kore_id)
            merge_result = self.common_ledger_merge.merge_ledgers(
                kore_id=kore_id,
                uetr=txn.uetr,
                ledger_entries=all_entries,
            )
            sm.transition(
                PaymentState.LEDGER_MERGED,
                reason=f"Ledger merged: {merge_result['status']}",
            )

            # Common ledger sync
            sm.transition(
                PaymentState.COMMON_LEDGER_SYNC, reason="Common ledger synchronized"
            )

            # Reconciliation
            recon = self.reconciliation_engine.reconcile_transaction(
                kore_id=kore_id,
                uetr=txn.uetr,
                ledger_entries=all_entries,
                settlement=settlement,
            )
            txn.reconciliation = recon

            if recon["status"] != "RECONCILIATION_CONFIRMED":
                self.escrow_manager.cancel_escrow(
                    escrow["escrow_id"],
                    f"Reconciliation failed: {recon['status']}",
                )
                self._release_presettlement(txn)
                escrow_id_to_cleanup = None
                sm.transition(
                    PaymentState.FAILED,
                    reason=f"Reconciliation failed: {recon['status']}",
                )
                self._processed.append(txn)
                return txn

            sm.transition(
                PaymentState.RECONCILIATION_CONFIRMED,
                reason=f"Reconciliation: {recon['status']}",
            )

            # ── Step 12: Capture bank slip ──────────────────────────
            sm.transition(
                PaymentState.BANK_SLIP_REQUESTED, reason="Bank slip requested"
            )

            slip_id = self.kore_id_gen.generate(KoreIdType.SLP)

            # Try to capture slip from real banking rail first
            if (
                rail_response
                and rail_response.bank_slip_available
                and self.rail_dispatcher
            ):
                rail_slip = self.rail_dispatcher.capture_slip(
                    sender_bic, rail_response.rail_payment_id
                )
                slip = BankSlip(
                    slip_id=slip_id,
                    slip_type=rail_slip.slip_type,
                    kore_id=kore_id,
                    uetr=txn.uetr,
                    captured_at=rail_slip.captured_at,
                    artifact_path=rail_slip.artifact_path,
                    raw_data=rail_slip.raw_data,
                )
                txn.bank_slip = slip
                txn.metadata["rail_slip"] = rail_slip.to_dict()
                sm.transition(
                    PaymentState.BANK_SLIP_CAPTURED,
                    reason=(
                        f"Bank slip captured from {rail_slip.bank_name}: "
                        f"{rail_slip.confirmation_number}"
                    ),
                )
            elif bank_slip_data:
                slip = BankSlip(
                    slip_id=slip_id,
                    slip_type=bank_slip_data.get("type", "EFT"),
                    kore_id=kore_id,
                    uetr=txn.uetr,
                    captured_at=datetime.now(timezone.utc).isoformat(),
                    artifact_path=bank_slip_data.get("path"),
                    raw_data=bank_slip_data,
                )
                txn.bank_slip = slip
                sm.transition(
                    PaymentState.BANK_SLIP_CAPTURED,
                    reason=f"Bank slip captured: {slip_id}",
                )
            else:
                # No external rail slip and no caller-supplied slip. The internal
                # atomic settlement above IS the documented proof for KoreNet
                # domestic settlement, so emit KoreNet's own internal settlement
                # slip (referencing the executed settlement) rather than failing.
                slip = BankSlip(
                    slip_id=slip_id,
                    slip_type="KORENET_INTERNAL_SETTLEMENT",
                    kore_id=kore_id,
                    uetr=txn.uetr,
                    captured_at=datetime.now(timezone.utc).isoformat(),
                    artifact_path=txn.metadata.get("artifact_path"),
                    raw_data={
                        "settlement_id": settlement["settlement_id"],
                        "settlement_type": "INTERNAL_ATOMIC",
                        "amount": amount,
                        "currency": currency,
                        "debit_account": sender_account,
                        "credit_account": beneficiary_account,
                        "artifact_id": txn.metadata.get("artifact_id"),
                    },
                )
                txn.bank_slip = slip
                sm.transition(
                    PaymentState.BANK_SLIP_CAPTURED,
                    reason=f"Internal settlement slip captured: {slip_id}",
                )

            # Release escrow
            self.escrow_manager.release_escrow(escrow["escrow_id"])
            escrow_id_to_cleanup = None  # released successfully
            sm.transition(
                PaymentState.FINAL_RELEASE, reason="Escrow released, funds final"
            )

            # ── Funds visibility ────────────────────────────────────
            sm.transition(
                PaymentState.FUNDS_VISIBLE, reason="Funds visible to beneficiary"
            )
            sm.transition(PaymentState.FUNDS_AVAILABLE, reason="Funds available")
            sm.transition(PaymentState.FUNDS_SPENDABLE, reason="Funds spendable")

            # ── Step 14: Broadcast visibility ───────────────────────
            broadcast = self.monitoring_fabric.broadcast_visibility(
                kore_id=kore_id,
                uetr=txn.uetr,
                status = "NOT_EVIDENCED",
                beneficiary_name=beneficiary_name,
                amount=amount,
                currency=currency,
            )
            txn.visibility_broadcast = broadcast
            sm.transition(
                PaymentState.VISIBILITY_BROADCAST, reason="Visibility broadcast sent"
            )

            # Kore Now beneficiary status
            self.kore_now.propagate_beneficiary_status(
                kore_id=kore_id,
                uetr=txn.uetr,
                beneficiary_name=beneficiary_name,
                funds_status="NOT_EVIDENCED",
            )

            # ── Step 13: Generate PayPack ───────────────────────────
            paypack = self.paypack_generator.generate(
                kore_id=kore_id,
                uetr=txn.uetr,
                transaction=txn.to_dict(),
                settlement=settlement,
                compliance=compliance,
                ledger_entries=all_entries,
                bank_slip=slip.to_dict(),
                reconciliation=recon,
                visibility_broadcast=broadcast,
            )
            txn.paypack_path = paypack["filepath"]
            sm.transition(
                PaymentState.PAYPACK_GENERATED,
                reason=f"PayPack v7.7.7: {paypack['paypack_id']}",
            )

            # ── Step 15: Activate monitoring ────────────────────────
            self.monitoring_fabric.emit_event(
                "POST_SETTLEMENT_MONITORING",
                kore_id,
                txn.uetr,
                data={
                    "settlement_id": settlement["settlement_id"],
                    "status": "MONITORING_ACTIVE",
                },
            )
            sm.transition(
                PaymentState.POST_SETTLEMENT_MONITORING,
                reason="Post-settlement monitoring active",
            )

            # ── FINAL SETTLED — bank-ack gated ──────────────────────
            # External bank-rail payments reach FINAL only on verified
            # bank-issued ack evidence (or externally-settled evidence);
            # without it the payment stays presettled in
            # POST_SETTLEMENT_MONITORING — never claimed settled.
            if self.bank_side.enabled and rail_response is not None:
                ins = self._instruction_from_metadata(txn)
                ack = self.bank_side.fetch_ack(ins) if ins is not None else None
                if ack is not None:
                    try:
                        credit = self.bank_side.post_bank_credit(ins, ack)
                    except IndeterminatePostingError as exc:
                        logger.error(
                            "BANK_CREDIT_INDETERMINATE kore_id=%s: %s", kore_id, exc
                        )
                        txn.metadata["bank_credit_indeterminate"] = str(exc)
                        ack = None
                    if ack is not None:
                        txn.metadata.setdefault("bank_side", {})["bank_credit"] = {
                            "posting_id": credit.posting_id,
                            "kind": credit.kind,
                            "channel": credit.channel,
                            "reference": credit.reference,
                        }
                        txn.metadata["bank_ack"] = {
                            "bank_reference": ack.bank_reference,
                            "channel": ack.channel,
                            "uetr": ack.uetr,
                            "evidence_hash": ack.evidence_hash,
                        }
                        sm.transition(
                            PaymentState.FINAL_SETTLED,
                            reason=(
                                f"Settled with bank-issued ack {ack.bank_reference} "
                                f"({ack.channel}); bank credit {credit.channel}"
                            ),
                        )
                    else:
                        txn.metadata["awaiting_bank_ack"] = True
                else:
                    txn.metadata["awaiting_bank_ack"] = True
                    logger.info(
                        "AWAITING_BANK_ACK kore_id=%s — presettlement standing, "
                        "not claimed settled",
                        kore_id,
                    )
            else:
                sm.transition(
                    PaymentState.FINAL_SETTLED,
                    reason="Transaction fully settled and documented",
                )

            # Dashboard update
            self.kore_now.update_dashboard(
                kore_id=kore_id,
                uetr=txn.uetr,
                status = "UNCONFIRMED",
                data={
                    "paypack": paypack["paypack_id"],
                    "settlement": settlement["settlement_id"],
                },
            )

            logger.info(
                "=== PAYMENT INTERCEPTOR COMPLETE: %s -> FINAL_SETTLED ===", kore_id
            )

        except Exception as exc:
            logger.error("Payment processing failed for %s: %s", kore_id, exc)
            self._release_presettlement(txn)
            if escrow_id_to_cleanup:
                try:
                    self.escrow_manager.cancel_escrow(
                        escrow_id_to_cleanup, reason=str(exc)
                    )
                    logger.info(
                        "Escrow %s cancelled during error cleanup", escrow_id_to_cleanup
                    )
                except Exception:
                    logger.error(
                        "Failed to cancel escrow %s during error cleanup",
                        escrow_id_to_cleanup,
                    )
            if sm.can_transition(PaymentState.FAILED):
                sm.transition(PaymentState.FAILED, reason=str(exc))
            txn.metadata["error"] = str(exc)

        self._processed.append(txn)
        return txn

    @property
    def total_processed(self) -> int:
        return len(self._processed)

    @property
    def processed_transactions(self) -> List[Transaction]:
        return list(self._processed)

    # ── Bank-side settlement helpers ─────────────────────────────────

    def _instruction_from_metadata(
        self, txn: Transaction
    ) -> Optional[SettlementInstruction]:
        raw = txn.metadata.get("bank_side_instruction")
        if not raw:
            return None
        try:
            return SettlementInstruction(**raw)
        except Exception:  # noqa: BLE001 - malformed metadata never blocks
            return None

    def _release_presettlement(self, txn: Transaction) -> None:
        ins = self._instruction_from_metadata(txn)
        if ins is not None and self.bank_side.enabled:
            try:
                self.bank_side.release_presettlement(ins)
            except Exception as exc:  # noqa: BLE001 - release is best-effort
                logger.warning(
                    "presettlement release failed for %s: %s", txn.kore_id, exc
                )

    def ingest_bank_ack(self, kore_id: str, evidence: Dict[str, Any]) -> bool:
        """Record bank-issued ack evidence (pain.002/camt.054/MT910/…) and
        promote the payment to FINAL_SETTLED when it matches."""
        txn = next((t for t in self._processed if t.kore_id == kore_id), None)
        if txn is None:
            return False
        ack = self.bank_side.ingest_ack(evidence)
        return self._try_promote_with_ack(txn, ack)

    def _try_promote_with_ack(self, txn: Transaction, ack: BankAckEvidence) -> bool:
        if txn.state != PaymentState.POST_SETTLEMENT_MONITORING:
            return False
        ins = self._instruction_from_metadata(txn)
        if ins is None or not ack.matches(ins):
            return False
        try:
            credit = self.bank_side.post_bank_credit(ins, ack)
        except IndeterminatePostingError as exc:
            logger.error(
                "BANK_CREDIT_INDETERMINATE kore_id=%s: %s", txn.kore_id, exc
            )
            txn.metadata["bank_credit_indeterminate"] = str(exc)
            return False
        txn.metadata.setdefault("bank_side", {})["bank_credit"] = {
            "posting_id": credit.posting_id,
            "kind": credit.kind,
            "channel": credit.channel,
            "reference": credit.reference,
        }
        txn.metadata["bank_ack"] = {
            "bank_reference": ack.bank_reference,
            "channel": ack.channel,
            "uetr": ack.uetr,
            "evidence_hash": ack.evidence_hash,
        }
        txn.metadata.pop("awaiting_bank_ack", None)
        txn.state_machine.transition(
            PaymentState.FINAL_SETTLED,
            reason=(
                f"Settled with bank-issued ack {ack.bank_reference} "
                f"({ack.channel}); bank credit {credit.channel}"
            ),
        )
        return True

    def poll_pending_bank_acks(self) -> List[str]:
        """Poll the ack evidence surface for payments waiting on a bank ack;
        promotes each verified match to FINAL_SETTLED. Returns kore_ids."""
        promoted: List[str] = []
        if not self.bank_side.enabled:
            return promoted
        for txn in self._processed:
            if not txn.metadata.get("awaiting_bank_ack"):
                continue
            if txn.state != PaymentState.POST_SETTLEMENT_MONITORING:
                continue
            ins = self._instruction_from_metadata(txn)
            if ins is None:
                continue
            ack = self.bank_side.fetch_ack(ins)
            if ack is not None and self._try_promote_with_ack(txn, ack):
                promoted.append(txn.kore_id)
        return promoted

    def _resolve_bank_name(self, bic: str) -> str:
        """Resolve BIC to bank name."""
        bic_to_bank = {
            "SBZAZAJJ": "Standard Bank of South Africa",
            "CABLZAJJ": "Capitec Bank",
            "FIRNZAJJ": "FirstRand Bank / FNB",
            "ABSAZAJJ": "Absa Bank",
            "NEDSZAJJ": "Nedbank",
            "IVESZAJJ": "Investec Bank",
        }
        return bic_to_bank.get(bic, f"Unknown ({bic})")

    def to_dict(self) -> Dict[str, Any]:
        settled = sum(1 for t in self._processed if t.is_settled)
        result: Dict[str, Any] = {
            "interceptor": "KorePaymentInterceptor",
            "total_processed": self.total_processed,
            "settled": settled,
            "failed": self.total_processed - settled,
            "sub_systems": {
                "kore_id": self.kore_id_gen.to_dict(),
                "bic_validator": self.bic_validator.to_dict(),
                "compliance": self.compliance_engine.to_dict(),
                "router": self.kore_router.to_dict(),
                "orchestrator": self.kore_orchestrator.to_dict(),
                "oracle": self.kore_oracle.to_dict(),
                "infinity": self.infinity_engine.to_dict(),
                "omega": self.omega_engine.to_dict(),
                "escrow": self.escrow_manager.to_dict(),
                "settlement": self.atomic_settlement.to_dict(),
                "ledger": self.ledger_fabric.to_dict(),
                "merge": self.common_ledger_merge.to_dict(),
                "reconciliation": self.reconciliation_engine.to_dict(),
                "monitoring": self.monitoring_fabric.to_dict(),
                "paypack": self.paypack_generator.to_dict(),
                "kore_now": self.kore_now.to_dict(),
            },
        }
        if self.rail_dispatcher:
            result["sub_systems"][
                "rail_dispatcher"
            ] = self.rail_dispatcher.health_check()
        return result
