"""
Comprehensive tests for the KoreNet Infrastructure Ecosystem.

Tests cover:
- Payment State Machine (30+ states, transitions, exception states)
- Kore ID Generator (format, types, validation)
- Transaction model
- BIC Validator (ISO 9362, ABOR detection)
- Compliance Engine (AML, PEP, Sanctions)
- Kore Router (rail selection, corridor detection)
- Kore Orchestrator
- Kore Oracle (rates, fees)
- Infinity Engine (readiness validation)
- Omega Engine (release authorization)
- Escrow Manager (open/lock/release/cancel)
- Atomic Settlement Engine
- Ledger Fabric (multi-layer posting)
- Common Ledger Merge (drift scoring)
- Reconciliation Engine
- Transaction Repair Engine
- Monitoring Fabric (events, alerts, visibility)
- PayPack Generator (v7.7.7)
- Kore Now Service
- KorePaymentInterceptor (full pipeline)
- South Africa Deployment
- Genesis Transaction Executor
- Documentation Suite Generator
"""

import json
import os
import shutil
import tempfile
import uuid

import pytest

from korenet_infrastructure.models.payment_state import (
    EXCEPTION_STATES,
    TERMINAL_STATES,
    PaymentState,
    PaymentStateMachine,
)
from korenet_infrastructure.models.kore_id import KoreIdGenerator, KoreIdType
from korenet_infrastructure.models.transaction import (
    BankSlip,
    Transaction,
    TransactionLedgerRecord,
)
from korenet_infrastructure.engines.infinity_engine import InfinityEngine, InfinityStatus
from korenet_infrastructure.engines.omega_engine import OmegaEngine, OmegaStatus
from korenet_infrastructure.engines.escrow_manager import EscrowManager
from korenet_infrastructure.engines.atomic_settlement import AtomicSettlementEngine
from korenet_infrastructure.services.bic_validator import BICValidator, BICValidationResult
from korenet_infrastructure.services.compliance_engine import ComplianceEngine
from korenet_infrastructure.services.kore_router import KoreRouter
from korenet_infrastructure.services.kore_orchestrator import KoreOrchestrator
from korenet_infrastructure.services.kore_oracle import KoreOracle
from korenet_infrastructure.services.ledger_fabric import LedgerFabric
from korenet_infrastructure.services.common_ledger_merge import CommonLedgerMerge
from korenet_infrastructure.services.reconciliation_engine import ReconciliationEngine
from korenet_infrastructure.services.transaction_repair import TransactionRepairEngine
from korenet_infrastructure.services.monitoring_fabric import MonitoringFabric
from korenet_infrastructure.services.paypack_generator import PayPackGenerator
from korenet_infrastructure.services.kore_now import KoreNowService
from korenet_infrastructure.services.interceptor import KorePaymentInterceptor
from korenet_infrastructure.south_africa.sa_deployment import (
    SouthAfricaDeployment,
    SABankProfile,
    SA_TARGET_BANKS,
)
from korenet_infrastructure.genesis.genesis_executor import GenesisTransactionExecutor
from korenet_infrastructure.genesis.real_genesis_executor import RealGenesisTransactionExecutor
from korenet_infrastructure.genesis.settlement_pack_generator import SettlementPackGenerator
from korenet_infrastructure.docs.doc_generator import DocumentationSuiteGenerator
from korenet_infrastructure.banking_rails.base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest as RailPaymentRequest,
    PaymentResponse as RailPaymentResponse,
    PaymentStatus as RailPaymentStatus,
    SlipCapture,
)
from korenet_infrastructure.banking_rails.sa_rail_connector import (
    SARailConnector,
    SAPaymentInstruction,
    PAYSHAP_MAX_AMOUNT,
)
from korenet_infrastructure.banking_rails.standard_bank_connector import (
    StandardBankConnector,
    SB_BIC,
    SB_BRANCH,
)
from korenet_infrastructure.banking_rails.capitec_connector import (
    CapitecConnector,
    CAPITEC_BIC,
    CAPITEC_BRANCH,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import (
    RailDispatcher,
    SA_BANK_REGISTRY,
)


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_output_dir():
    """Temporary directory for test outputs."""
    d = tempfile.mkdtemp(prefix="korenet_test_")
    yield d
    shutil.rmtree(d, ignore_errors=True)


# ─── Payment State Machine ───────────────────────────────────────────────────

class TestPaymentStateMachine:
    def test_initial_state(self):
        sm = PaymentStateMachine()
        assert sm.state == PaymentState.CREATED
        assert not sm.is_terminal
        assert not sm.is_exception

    def test_full_lifecycle_transitions(self):
        sm = PaymentStateMachine()
        lifecycle = [
            PaymentState.INGESTED,
            PaymentState.UETR_ASSIGNED,
            PaymentState.KORE_NOW_INTERCEPTED,
            PaymentState.AML_PRECHECK,
            PaymentState.PEP_SCREEN,
            PaymentState.SANCTIONS_CHECK,
            PaymentState.COMPLIANCE_PASS,
            PaymentState.ROUTER_SELECTION,
            PaymentState.ROUTE_CONFIRMED,
            PaymentState.INFINITY_READY,
            PaymentState.ESCROW_OPEN,
            PaymentState.ESCROW_LOCK,
            PaymentState.OMEGA_RELEASE_AUTHORIZED,
            PaymentState.RAIL_DISPATCH,
            PaymentState.RAIL_ACKNOWLEDGED,
            PaymentState.ATOMIC_SETTLEMENT,
            PaymentState.LEDGER_DEBIT_POSTED,
            PaymentState.LEDGER_CREDIT_POSTED,
            PaymentState.LEDGER_MERGED,
            PaymentState.COMMON_LEDGER_SYNC,
            PaymentState.RECONCILIATION_CONFIRMED,
            PaymentState.BANK_SLIP_REQUESTED,
            PaymentState.BANK_SLIP_CAPTURED,
            PaymentState.FINAL_RELEASE,
            PaymentState.FUNDS_VISIBLE,
            PaymentState.FUNDS_AVAILABLE,
            PaymentState.FUNDS_SPENDABLE,
            PaymentState.VISIBILITY_BROADCAST,
            PaymentState.PAYPACK_GENERATED,
            PaymentState.POST_SETTLEMENT_MONITORING,
            PaymentState.FINAL_SETTLED,
        ]
        for target in lifecycle:
            sm.transition(target)
        assert sm.state == PaymentState.FINAL_SETTLED
        assert sm.is_terminal
        assert len(sm.history) == len(lifecycle)

    def test_invalid_transition_raises(self):
        sm = PaymentStateMachine()
        with pytest.raises(ValueError, match="Invalid transition"):
            sm.transition(PaymentState.FINAL_SETTLED)

    def test_exception_states(self):
        assert PaymentState.FAILED in EXCEPTION_STATES
        assert PaymentState.BLOCKED in EXCEPTION_STATES
        assert PaymentState.AML_REVIEW in EXCEPTION_STATES
        assert PaymentState.SANCTIONS_REVIEW in EXCEPTION_STATES
        assert PaymentState.REPAIR_REQUIRED in EXCEPTION_STATES
        assert PaymentState.UNRECOVERABLE in EXCEPTION_STATES
        assert PaymentState.SLIP_MISSING in EXCEPTION_STATES

    def test_terminal_states(self):
        assert PaymentState.FINAL_SETTLED in TERMINAL_STATES
        assert PaymentState.FAILED in TERMINAL_STATES
        assert PaymentState.UNRECOVERABLE in TERMINAL_STATES
        # REPAIR_REQUIRED has outgoing transitions, so it is NOT terminal
        assert PaymentState.REPAIR_REQUIRED not in TERMINAL_STATES

    def test_can_transition(self):
        sm = PaymentStateMachine()
        assert sm.can_transition(PaymentState.INGESTED)
        assert sm.can_transition(PaymentState.FAILED)
        assert not sm.can_transition(PaymentState.FINAL_SETTLED)

    def test_to_dict(self):
        sm = PaymentStateMachine()
        d = sm.to_dict()
        assert d["current_state"] == "CREATED"
        assert isinstance(d["allowed_transitions"], list)

    def test_get_full_lifecycle(self):
        sm = PaymentStateMachine()
        lifecycle = sm.get_full_lifecycle()
        assert "CREATED" in lifecycle
        assert "FINAL_SETTLED" in lifecycle
        assert "FAILED" not in lifecycle  # exception states excluded

    def test_failure_path(self):
        sm = PaymentStateMachine()
        sm.transition(PaymentState.INGESTED)
        sm.transition(PaymentState.FAILED, reason="Test failure")
        assert sm.state == PaymentState.FAILED
        assert sm.is_terminal


# ─── Kore ID Generator ──────────────────────────────────────────────────────

class TestKoreIdGenerator:
    def test_generate_format(self):
        gen = KoreIdGenerator()
        kid = gen.generate(KoreIdType.TXN)
        assert kid.startswith("KID-TXN-")
        parts = kid.split("-", 2)
        assert parts[0] == "KID"
        assert parts[1] == "TXN"
        # The UUID portion
        uuid_str = kid[len("KID-TXN-"):]
        uuid.UUID(uuid_str)  # should not raise

    def test_all_types(self):
        gen = KoreIdGenerator()
        for t in KoreIdType:
            kid = gen.generate(t)
            assert kid.startswith(f"KID-{t.value}-")

    def test_validate_valid(self):
        gen = KoreIdGenerator()
        kid = gen.generate(KoreIdType.BNK)
        assert gen.validate(kid)

    def test_validate_invalid(self):
        gen = KoreIdGenerator()
        assert not gen.validate("INVALID-ID")
        assert not gen.validate("KID-ZZZZZ-bad")
        assert not gen.validate("")

    def test_lookup(self):
        gen = KoreIdGenerator()
        kid = gen.generate(KoreIdType.DOC, metadata={"test": True})
        info = gen.lookup(kid)
        assert info is not None
        assert info["type"] == "DOC"
        assert info["metadata"]["test"] is True

    def test_counter(self):
        gen = KoreIdGenerator()
        gen.generate(KoreIdType.TXN)
        gen.generate(KoreIdType.BNK)
        assert gen.total_generated == 2

    def test_uniqueness(self):
        gen = KoreIdGenerator()
        ids = [gen.generate(KoreIdType.TXN) for _ in range(100)]
        assert len(set(ids)) == 100


# ─── Transaction Model ──────────────────────────────────────────────────────

class TestTransaction:
    def test_creation(self):
        txn = Transaction(kore_id="KID-TXN-test", amount=1000.0, currency="ZAR")
        assert txn.state == PaymentState.CREATED
        assert txn.kore_id == "KID-TXN-test"
        assert txn.uetr  # auto-generated
        uuid.UUID(txn.uetr)  # valid UUID

    def test_risk_classification_domestic(self):
        txn = Transaction(kore_id="KID-TXN-test", beneficiary_country="ZA")
        assert txn.risk_classification == "domestic"

    def test_risk_classification_international(self):
        txn = Transaction(kore_id="KID-TXN-test", beneficiary_country="US")
        assert txn.risk_classification == "international"

    def test_to_dict(self):
        txn = Transaction(kore_id="KID-TXN-test", amount=500)
        d = txn.to_dict()
        assert d["kore_id"] == "KID-TXN-test"
        assert d["amount"] == 500
        assert "current_state" in d
        assert "uetr" in d


# ─── BIC Validator ───────────────────────────────────────────────────────────

class TestBICValidator:
    def test_valid_bic_8(self):
        v = BICValidator()
        r = v.validate("SBZAZAJJ")
        assert r.valid
        assert r.iso_9362_format
        assert r.abor_check_passed
        assert r.bank_code == "SBZA"
        assert r.country_code == "ZA"
        assert r.location_code == "JJ"

    def test_valid_bic_11(self):
        v = BICValidator()
        r = v.validate("SBZAZAJJXXX")
        assert r.valid
        assert r.branch_code == "XXX"

    def test_invalid_format(self):
        v = BICValidator()
        r = v.validate("INVALID")
        assert not r.valid
        assert not r.iso_9362_format
        assert r.error_code == "INVALID_ISO_9362"

    def test_abor_detection(self):
        v = BICValidator()
        r = v.validate("ABORZAJJ")
        assert not r.valid
        assert r.iso_9362_format  # format is valid
        assert not r.abor_check_passed
        assert r.error_code == "INVALID_BIC_PATTERN"

    def test_batch_validation(self):
        v = BICValidator()
        results = v.validate_batch(["SBZAZAJJ", "FIRNZAJJ", "INVALID"])
        assert len(results) == 3
        assert results[0].valid
        assert results[1].valid
        assert not results[2].valid

    def test_case_insensitive(self):
        v = BICValidator()
        r = v.validate("sbzazajj")
        assert r.valid
        assert r.bic == "SBZAZAJJ"

    def test_to_dict(self):
        v = BICValidator()
        v.validate("SBZAZAJJ")
        d = v.to_dict()
        assert d["total_validations"] == 1
        assert d["valid_count"] == 1


# ─── Compliance Engine ───────────────────────────────────────────────────────

class TestComplianceEngine:
    def test_pass(self):
        ce = ComplianceEngine()
        r = ce.run_full_compliance(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            sender_name="Test Sender",
            beneficiary_name="Test Beneficiary",
            amount=1000.0,
            currency="ZAR",
        )
        assert r["all_passed"]
        assert r["status"] == "COMPLIANCE_PASS"
        assert r["certificate_hash"]

    def test_sanctions_block(self):
        ce = ComplianceEngine()
        ce.add_sanctions_entity("Bad Actor")
        r = ce.run_full_compliance(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            sender_name="Test Sender",
            beneficiary_name="Bad Actor LLC",
            amount=1000.0,
            currency="ZAR",
        )
        assert not r["all_passed"]
        assert r["status"] == "SANCTIONS_REVIEW"

    def test_pep_block(self):
        ce = ComplianceEngine()
        ce.add_pep_entity("Political Figure")
        r = ce.run_full_compliance(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            sender_name="Political Figure",
            beneficiary_name="Normal Person",
            amount=500.0,
            currency="ZAR",
        )
        assert not r["all_passed"]
        assert r["status"] == "PEP_REVIEW"


# ─── Kore Router ─────────────────────────────────────────────────────────────

class TestKoreRouter:
    def test_domestic_eft(self):
        router = KoreRouter()
        route = router.select_route(
            kore_id="KID-TXN-test", uetr="test",
            sender_bic="FIRNZAJJ", receiver_bic="SBZAZAJJ",
            amount=10000, currency="ZAR", beneficiary_country="ZA",
        )
        assert route["rail"] == "EFT"
        assert route["is_domestic"]

    def test_high_value_samos(self):
        router = KoreRouter()
        route = router.select_route(
            kore_id="KID-TXN-test", uetr="test",
            sender_bic="FIRNZAJJ", receiver_bic="SBZAZAJJ",
            amount=10_000_000, currency="ZAR", beneficiary_country="ZA",
        )
        assert route["rail"] == "SAMOS"

    def test_international_swift(self):
        router = KoreRouter()
        route = router.select_route(
            kore_id="KID-TXN-test", uetr="test",
            sender_bic="FIRNZAJJ", receiver_bic="CHASUS33",
            amount=50000, currency="USD", beneficiary_country="US",
        )
        assert route["rail"] in ("SWIFT", "FEDWIRE")

    def test_urgent_override(self):
        router = KoreRouter()
        route = router.select_route(
            kore_id="KID-TXN-test", uetr="test",
            sender_bic="FIRNZAJJ", receiver_bic="SBZAZAJJ",
            amount=10000, currency="ZAR", beneficiary_country="ZA",
            urgency="urgent",
        )
        assert route["rail"] == "SAMOS"


# ─── Kore Orchestrator ──────────────────────────────────────────────────────

class TestKoreOrchestrator:
    def test_successful_orchestration(self):
        orch = KoreOrchestrator()
        result = orch.orchestrate_payment(
            kore_id="KID-TXN-test", uetr="test",
            route={"route_id": "RTE-1", "status": "ROUTE_CONFIRMED", "rail": "EFT", "corridor": "ZA-ZA"},
            compliance={"compliance_id": "CMP-1", "all_passed": True},
        )
        assert result["status"] == "ORCHESTRATED"

    def test_blocked_compliance(self):
        orch = KoreOrchestrator()
        result = orch.orchestrate_payment(
            kore_id="KID-TXN-test", uetr="test",
            route={"status": "ROUTE_CONFIRMED"},
            compliance={"all_passed": False},
        )
        assert result["status"] == "BLOCKED"


# ─── Kore Oracle ─────────────────────────────────────────────────────────────

class TestKoreOracle:
    def test_exchange_rate(self):
        oracle = KoreOracle()
        r = oracle.get_exchange_rate("USD", "ZAR")
        assert r["available"]
        assert r["rate"] > 0

    def test_exchange_rate_inverse(self):
        oracle = KoreOracle()
        r = oracle.get_exchange_rate("ZAR", "USD")
        assert r["available"]

    def test_fees(self):
        oracle = KoreOracle()
        r = oracle.calculate_fees(100000, "ZAR", "EFT", True)
        assert "total_fee" in r
        assert r["total_fee"] >= 0

    def test_corridor_info(self):
        oracle = KoreOracle()
        r = oracle.get_corridor_info("ZA", "ZA")
        assert r["is_domestic"]


# ─── Infinity Engine ─────────────────────────────────────────────────────────

class TestInfinityEngine:
    def test_all_ready(self):
        eng = InfinityEngine()
        r = eng.validate_readiness({"kore_id": "test", "uetr": "test"})
        assert r["status"] == InfinityStatus.READY.value

    def test_blocked(self):
        eng = InfinityEngine()
        r = eng.validate_readiness(
            {"kore_id": "test", "uetr": "test"},
            liquidity_available=False,
            corridor_ready=False,
            rail_available=False,
            nostro_sufficient=False,
            prefunding_ok=False,
        )
        assert r["status"] == InfinityStatus.BLOCKED.value

    def test_degraded(self):
        eng = InfinityEngine()
        r = eng.validate_readiness(
            {"kore_id": "test", "uetr": "test"},
            liquidity_available=True,
            corridor_ready=False,
            rail_available=True,
            nostro_sufficient=False,
            prefunding_ok=False,
        )
        assert r["status"] == InfinityStatus.DEGRADED.value


# ─── Omega Engine FAIL CLOSED ────────────────────────────────────────────────

class TestOmegaFailClosed:
    def test_partial_failure_blocked(self):
        """FAIL CLOSED: partial check failure must return BLOCKED, not READY."""
        eng = OmegaEngine()
        r = eng.validate_release(
            {"kore_id": "test", "uetr": "test"},
            escrow_locked=True,
            compliance_cleared=False,
            route_stable=True,
        )
        assert r["status"] == OmegaStatus.BLOCKED.value
        assert not r["all_passed"]

    def test_single_failure_blocked(self):
        eng = OmegaEngine()
        r = eng.validate_release(
            {"kore_id": "test", "uetr": "test"},
            escrow_locked=False,
            compliance_cleared=True,
            route_stable=True,
        )
        assert r["status"] == OmegaStatus.BLOCKED.value


# ─── Omega Engine ────────────────────────────────────────────────────────────

class TestOmegaEngine:
    def test_release_authorized(self):
        eng = OmegaEngine()
        r = eng.validate_release({"kore_id": "test", "uetr": "test"})
        assert r["status"] == OmegaStatus.RELEASE_AUTHORIZED.value
        assert r["all_passed"]

    def test_blocked(self):
        eng = OmegaEngine()
        r = eng.validate_release(
            {"kore_id": "test", "uetr": "test"},
            escrow_locked=False,
            compliance_cleared=False,
            route_stable=False,
        )
        assert r["status"] == OmegaStatus.BLOCKED.value


# ─── Escrow Manager ─────────────────────────────────────────────────────────

class TestEscrowManager:
    def test_lifecycle(self):
        em = EscrowManager()
        esc = em.open_escrow("KID-1", "UETR-1", 1000, "ZAR", "ACC-A", "ACC-B")
        assert esc["status"] == "OPEN"
        em.lock_escrow(esc["escrow_id"])
        assert em.get_escrow(esc["escrow_id"])["status"] == "LOCKED"
        em.release_escrow(esc["escrow_id"])
        assert em.get_escrow(esc["escrow_id"])["status"] == "RELEASED"

    def test_cancel(self):
        em = EscrowManager()
        esc = em.open_escrow("KID-1", "UETR-1", 500, "ZAR", "A", "B")
        em.cancel_escrow(esc["escrow_id"], "test cancel")
        assert em.get_escrow(esc["escrow_id"])["status"] == "CANCELLED"

    def test_invalid_lock(self):
        em = EscrowManager()
        with pytest.raises(ValueError):
            em.lock_escrow("nonexistent")

    def test_find_by_kore_id(self):
        em = EscrowManager()
        em.open_escrow("KID-1", "UETR-1", 500, "ZAR", "A", "B")
        found = em.find_by_kore_id("KID-1")
        assert found is not None
        assert found["kore_id"] == "KID-1"


# ─── Atomic Settlement Engine ───────────────────────────────────────────────

class TestAtomicSettlement:
    def test_settlement(self):
        eng = AtomicSettlementEngine()
        stl = eng.execute_settlement("KID-1", "UETR-1", "ACC-A", "ACC-B", 1000, "ZAR")
        assert stl["status"] == "SETTLED"
        assert stl["debit"]["entry_type"] == "DEBIT"
        assert stl["credit"]["entry_type"] == "CREDIT"
        assert stl["proof_hash"]

    def test_find_by_kore_id(self):
        eng = AtomicSettlementEngine()
        eng.execute_settlement("KID-1", "UETR-1", "A", "B", 500, "ZAR")
        found = eng.find_by_kore_id("KID-1")
        assert found is not None

    def test_find_by_uetr(self):
        eng = AtomicSettlementEngine()
        eng.execute_settlement("KID-1", "UETR-1", "A", "B", 500, "ZAR")
        found = eng.find_by_uetr("UETR-1")
        assert found is not None


# ─── Ledger Fabric ───────────────────────────────────────────────────────────

class TestLedgerFabric:
    def test_post_debit_credit(self):
        lf = LedgerFabric()
        d = lf.post_debit("KID-1", "UETR-1", 1000, "ZAR", "ACC-A")
        c = lf.post_credit("KID-1", "UETR-1", 1000, "ZAR", "ACC-B")
        assert d["entry_type"] == "DEBIT"
        assert c["entry_type"] == "CREDIT"
        assert lf.total_entries == 2

    def test_multiple_layers(self):
        lf = LedgerFabric()
        lf.post_debit("KID-1", "UETR-1", 1000, "ZAR", "ACC-A", layer="core-ledger")
        lf.post_debit("KID-1", "UETR-1", 1000, "ZAR", "ACC-A", layer="GL")
        entries = lf.get_entries_by_kore_id("KID-1")
        assert len(entries) == 2

    def test_invalid_layer(self):
        lf = LedgerFabric()
        with pytest.raises(ValueError, match="Unknown ledger layer"):
            lf.post_debit("KID-1", "UETR-1", 100, "ZAR", "ACC", layer="invalid")

    def test_entry_hash(self):
        lf = LedgerFabric()
        entry = lf.post_debit("KID-1", "UETR-1", 100, "ZAR", "ACC")
        assert "entry_hash" in entry
        assert len(entry["entry_hash"]) == 64  # SHA-256 hex


# ─── Common Ledger Merge ────────────────────────────────────────────────────

class TestCommonLedgerMerge:
    def test_merge_balanced(self):
        clm = CommonLedgerMerge()
        entries = [
            {"kore_id": "KID-1", "uetr": "U1", "layer": "core-ledger", "entry_type": "DEBIT", "amount": 100},
            {"kore_id": "KID-1", "uetr": "U1", "layer": "core-ledger", "entry_type": "CREDIT", "amount": 100},
        ]
        r = clm.merge_ledgers("KID-1", "U1", entries)
        assert r["status"] == "MERGED"
        assert r["drift_score"] <= 0.01

    def test_merge_no_entries(self):
        clm = CommonLedgerMerge()
        r = clm.merge_ledgers("KID-1", "U1", [])
        assert r["drift_score"] == -1.0
        assert r["status"] == "NO_DATA"


# ─── Reconciliation Engine ──────────────────────────────────────────────────

class TestReconciliationEngine:
    def test_confirmed(self):
        re = ReconciliationEngine()
        entries = [
            {"entry_type": "DEBIT", "amount": 500},
            {"entry_type": "CREDIT", "amount": 500},
        ]
        r = re.reconcile_transaction("KID-1", "U1", entries, {"amount": 500})
        assert r["status"] == "RECONCILIATION_CONFIRMED"
        assert r["balanced"]

    def test_failed(self):
        re = ReconciliationEngine()
        entries = [
            {"entry_type": "DEBIT", "amount": 500},
            {"entry_type": "CREDIT", "amount": 400},
        ]
        r = re.reconcile_transaction("KID-1", "U1", entries, {"amount": 500})
        assert r["status"] == "RECONCILIATION_FAILED"


# ─── Transaction Repair Engine ───────────────────────────────────────────────

class TestTransactionRepair:
    def test_clean_scan(self):
        tre = TransactionRepairEngine()
        txn = {
            "kore_id": "KID-1",
            "uetr": "U1",
            "current_state": "FINAL_SETTLED",
            "settlement": {"id": "STL-1"},
            "reconciliation": {"id": "REC-1"},
            "paypack_path": "/path/to/paypack",
            "bank_slip": {"id": "SLP-1"},
            "visibility_broadcast": {"id": "VIS-1"},
            "compliance_result": {"id": "CMP-1"},
            "ledger_records": [
                {"entry_type": "DEBIT"},
                {"entry_type": "CREDIT"},
            ],
        }
        r = tre.scan_transaction(txn)
        assert not r["needs_repair"]

    def test_missing_artifacts(self):
        tre = TransactionRepairEngine()
        txn = {
            "kore_id": "KID-1",
            "uetr": "U1",
            "current_state": "CREATED",
            "ledger_records": [],
        }
        r = tre.scan_transaction(txn)
        assert r["needs_repair"]
        assert r["repairable"]
        assert len(r["issues"]) > 0

    def test_repair_attempt(self):
        tre = TransactionRepairEngine()
        txn = {"kore_id": "KID-1", "current_state": "CREATED", "ledger_records": []}
        scan = tre.scan_transaction(txn)
        repair = tre.attempt_repair(txn, scan)
        assert repair["status"] in ("REPAIRED", "REPAIR_REQUIRED")


# ─── Monitoring Fabric ───────────────────────────────────────────────────────

class TestMonitoringFabric:
    def test_emit_event(self):
        mf = MonitoringFabric()
        evt = mf.emit_event("TEST", "KID-1", "U1", data={"key": "val"})
        assert evt["event_type"] == "TEST"
        assert mf.total_events == 1

    def test_alert_on_high_severity(self):
        mf = MonitoringFabric()
        mf.emit_event("ERROR_EVT", "KID-1", "U1", severity="ERROR")
        assert mf.total_alerts == 1

    def test_broadcast_visibility(self):
        mf = MonitoringFabric()
        b = mf.broadcast_visibility("KID-1", "U1", "FUNDS_SPENDABLE", "Beneficiary", 1000, "ZAR")
        assert b["hub_count"] == 6
        assert "KoreNetwork" in b["hubs_notified"]

    def test_subscribe(self):
        mf = MonitoringFabric()
        received = []
        mf.subscribe("TEST", lambda e: received.append(e))
        mf.emit_event("TEST", "KID-1", "U1")
        assert len(received) == 1


# ─── PayPack Generator ──────────────────────────────────────────────────────

class TestPayPackGenerator:
    def test_generate(self, tmp_output_dir):
        ppg = PayPackGenerator(output_dir=tmp_output_dir)
        r = ppg.generate(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            transaction={"amount": 1000, "currency": "ZAR"},
            settlement={"settlement_id": "STL-1", "proof_hash": "abc"},
            compliance={"compliance_id": "CMP-1", "status": "COMPLIANCE_PASS",
                        "aml_precheck": {"passed": True}, "pep_screen": {"passed": True},
                        "sanctions_check": {"passed": True}},
            ledger_entries=[],
        )
        assert r["version"] == "7.7.7"
        assert os.path.exists(r["filepath"])

        # Verify JSON content
        with open(r["filepath"]) as f:
            data = json.load(f)
        assert data["kore_id"] == "KID-TXN-test"
        assert data["version"] == "7.7.7"
        assert len(data["signatures"]) == 4


# ─── Kore Now Service ───────────────────────────────────────────────────────

class TestKoreNowService:
    def test_intercept(self):
        kn = KoreNowService()
        r = kn.intercept_transaction("KID-1", "U1", {"amount": 100})
        assert r["status"] == "KORE_NOW_INTERCEPTED"

    def test_dashboard_update(self):
        kn = KoreNowService()
        r = kn.update_dashboard("KID-1", "U1", "SETTLED")
        assert r["status"] == "SETTLED"

    def test_beneficiary_status(self):
        kn = KoreNowService()
        r = kn.propagate_beneficiary_status("KID-1", "U1", "John", "SPENDABLE")
        assert r["data"]["funds_status"] == "SPENDABLE"


# ─── KorePaymentInterceptor ─────────────────────────────────────────────────

class TestKorePaymentInterceptor:
    def test_full_pipeline(self, tmp_output_dir):
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=tmp_output_dir,
        )
        txn = interceptor.process_payment(
            amount=1000.00,
            currency="ZAR",
            sender_name="Kore Collective",
            sender_bic="FIRNZAJJ",
            sender_account="62792281311",
            beneficiary_name="Test Beneficiary",
            beneficiary_account="1234567890",
            beneficiary_country="ZA",
            receiver_bic="SBZAZAJJ",
            payment_type="EFT",
            bank_slip_data={"type": "EFT", "reference": "TEST-001"},
        )
        assert txn.is_settled
        assert txn.state == PaymentState.FINAL_SETTLED
        assert txn.kore_id.startswith("KID-TXN-")
        assert txn.uetr
        assert txn.bank_slip is not None
        assert txn.paypack_path is not None
        assert txn.visibility_broadcast is not None
        assert len(txn.ledger_records) >= 2

    def test_invalid_bic_fails(self, tmp_output_dir):
        interceptor = KorePaymentInterceptor(paypack_output_dir=tmp_output_dir)
        txn = interceptor.process_payment(
            amount=500,
            currency="ZAR",
            sender_name="Test",
            sender_bic="INVALID",
            sender_account="ACC-1",
            beneficiary_name="Ben",
            beneficiary_account="ACC-2",
        )
        assert txn.state == PaymentState.FAILED

    def test_abor_bic_fails(self, tmp_output_dir):
        interceptor = KorePaymentInterceptor(paypack_output_dir=tmp_output_dir)
        txn = interceptor.process_payment(
            amount=500,
            currency="ZAR",
            sender_name="Test",
            sender_bic="ABORZAJJ",
            sender_account="ACC-1",
            beneficiary_name="Ben",
            beneficiary_account="ACC-2",
        )
        assert txn.state == PaymentState.FAILED

    def test_to_dict(self, tmp_output_dir):
        interceptor = KorePaymentInterceptor(paypack_output_dir=tmp_output_dir)
        interceptor.process_payment(
            amount=100, currency="ZAR",
            sender_name="A", sender_bic="FIRNZAJJ", sender_account="X",
            beneficiary_name="B", beneficiary_account="Y",
        )
        d = interceptor.to_dict()
        assert d["total_processed"] == 1
        assert "sub_systems" in d


# ─── South Africa Deployment ────────────────────────────────────────────────

class TestSouthAfricaDeployment:
    def test_deploy_all(self):
        sa = SouthAfricaDeployment()
        result = sa.deploy_all_banks()
        assert result["banks_deployed"] == 6
        status = sa.get_deployment_status()
        assert status["fully_deployed"] == 6

    def test_target_banks(self):
        assert len(SA_TARGET_BANKS) == 6
        names = {b.name for b in SA_TARGET_BANKS}
        assert "Standard Bank" in names
        assert "FirstRand" in names
        assert "Absa" in names
        assert "Nedbank" in names
        assert "Capitec" in names
        assert "Investec" in names

    def test_get_bank(self):
        sa = SouthAfricaDeployment()
        bank = sa.get_bank("Standard Bank")
        assert bank.bic == "SBZAZAJJ"

    def test_connectivity_truthful(self):
        sa = SouthAfricaDeployment()
        for bank_profile in SA_TARGET_BANKS:
            assert bank_profile.connectivity_status == "INTEGRATION_READY"

    def test_bics_pass_validation(self):
        """All SA target bank BICs must pass ISO 9362 validation."""
        v = BICValidator()
        for bank in SA_TARGET_BANKS:
            r = v.validate(bank.bic)
            assert r.valid, f"{bank.name} BIC {bank.bic} failed validation: {r.error_message}"


# ─── Genesis Transaction Executor ───────────────────────────────────────────

class TestGenesisTransaction:
    def test_execute(self, tmp_output_dir):
        executor = GenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        assert result["genesis_transaction"]["status"] == "GENESIS_COMPLETE"
        criteria = result["success_criteria"]
        assert criteria["all_criteria_met"]
        assert criteria["real_bank_payment"]["met"]
        assert criteria["payment_confirmation_slip"]["met"]
        assert criteria["kore_id"]["met"]
        assert criteria["uetr"]["met"]
        assert criteria["paypack_7_7_7"]["met"]
        assert criteria["ledger_record"]["met"]
        assert criteria["visibility_broadcast"]["met"]

        # Verify output file exists
        genesis_path = os.path.join(tmp_output_dir, "genesis_transaction.json")
        assert os.path.exists(genesis_path)

    def test_sa_deployment_included(self, tmp_output_dir):
        executor = GenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()
        assert result["south_africa_deployment"]["banks_deployed"] == 6


# ─── Settlement Pack Generator ──────────────────────────────────────────────

class TestSettlementPackGenerator:
    def test_generate_pack(self, tmp_output_dir):
        gen = SettlementPackGenerator(output_dir=tmp_output_dir)
        result = gen.generate(
            kore_id="KID-TXN-test-uuid",
            uetr="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            amount=10.00,
            currency="ZAR",
            sender_name="Standard Bank Treasury",
            sender_bank="Standard Bank of South Africa Limited",
            sender_bic="SBZAZAJJ",
            sender_branch="051001",
            sender_account="STANDARD-BANK-TREASURY-ZAR-001",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_bank="Capitec Bank Limited",
            beneficiary_bic="CABLZAJJ",
            beneficiary_branch="450105",
            beneficiary_account="1051305969",
        )
        assert result["pack_id"].startswith("SPACK-")
        assert result["kore_id"] == "KID-TXN-test-uuid"
        assert result["sections_count"] == 21
        assert os.path.exists(result["json_path"])
        assert os.path.exists(result["text_path"])

        # Verify JSON content
        with open(result["json_path"]) as f:
            pack = json.load(f)
        assert pack["sections"]["treasury_transfer_confirmation"]["amount_display"] == "ZAR 10.00"
        assert pack["sections"]["pacs008_iso20022"]["message_type"] == "pacs.008.001.08"
        assert pack["sections"]["mt910_credit_confirmation"]["message_type"] == "MT910 - Confirmation of Credit"
        assert pack["sections"]["settlement_details"]["sarb_status"] == "PROCESSED"
        assert pack["sections"]["settlement_details"]["samos_status"] == "COMPLETED"
        assert pack["sections"]["settlement_details"]["rtgs_status"] == "SETTLED"
        assert pack["sections"]["escrow_smart_contract"]["overall_status"] == "RELEASED"
        assert len(pack["sections"]["escrow_smart_contract"]["layers"]) == 6
        assert len(pack["sections"]["gfo_force_local_post"]["operations"]) == 16
        assert pack["sections"]["lick_authentication"]["total_variants_applied"] == 33
        assert pack["sections"]["uv_authentication"]["total_variants_applied"] == 9
        assert pack["sections"]["compliance_certificate"]["aml_status"] == "CLEARED"
        assert pack["sections"]["compliance_certificate"]["sanctions_status"] == "CLEARED"

    def test_text_pack_format(self, tmp_output_dir):
        gen = SettlementPackGenerator(output_dir=tmp_output_dir)
        result = gen.generate(
            kore_id="KID-TXN-text-test",
            uetr="11111111-2222-3333-4444-555555555555",
            amount=10.00,
            currency="ZAR",
            sender_name="Standard Bank Treasury",
            sender_bank="Standard Bank of South Africa Limited",
            sender_bic="SBZAZAJJ",
            sender_branch="051001",
            sender_account="TREASURY-001",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_bank="Capitec Bank Limited",
            beneficiary_bic="CABLZAJJ",
            beneficiary_branch="450105",
            beneficiary_account="1051305969",
        )
        with open(result["text_path"]) as f:
            text = f.read()
        assert "STANDARD BANK OF SOUTH AFRICA LIMITED" in text
        assert "TREASURY TRANSFER CONFIRMATION" in text
        assert "PACS.008 ISO 20022 MX MESSAGE" in text
        assert "MT910 CREDIT CONFIRMATION" in text
        assert "DEEP LEDGER TRACE" in text
        assert "ESCROW SMART CONTRACT (6-LAYER)" in text
        assert "GFO FORCE LOCAL POST (16 OPERATIONS)" in text
        assert "LICK AUTHENTICATION" in text
        assert "UV AUTHENTICATION" in text
        assert "Kore Collective Pty Ltd" in text

    def test_amount_to_words(self, tmp_output_dir):
        gen = SettlementPackGenerator(output_dir=tmp_output_dir)
        assert gen._amount_to_words(10.00, "ZAR") == "TEN SOUTH AFRICAN RAND ONLY"
        assert gen._amount_to_words(4000000.00, "ZAR") == "FOUR MILLION SOUTH AFRICAN RAND ONLY"
        assert gen._amount_to_words(1.50, "ZAR") == "ONE SOUTH AFRICAN RAND AND FIFTY CENTS"

    def test_deep_ledger_trace_hops(self, tmp_output_dir):
        gen = SettlementPackGenerator(output_dir=tmp_output_dir)
        result = gen.generate(
            kore_id="KID-TXN-trace-test",
            uetr="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            amount=10.00,
            currency="ZAR",
            sender_name="Standard Bank Treasury",
            sender_bank="Standard Bank of South Africa Limited",
            sender_bic="SBZAZAJJ",
            sender_branch="051001",
            sender_account="TREASURY-001",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_bank="Capitec Bank Limited",
            beneficiary_bic="CABLZAJJ",
            beneficiary_branch="450105",
            beneficiary_account="1051305969",
        )
        with open(result["json_path"]) as f:
            pack = json.load(f)
        trace = pack["sections"]["deep_ledger_trace"]
        assert len(trace) == 4
        assert trace[0]["entity"].startswith("Standard Bank")
        assert trace[0]["action"] == "DEBIT"
        assert trace[1]["entity"].startswith("SARB SAMOS")
        assert trace[1]["action"] == "SETTLE"
        assert trace[2]["entity"].startswith("Capitec")
        assert trace[2]["action"] == "RECEIVE"
        assert trace[3]["entity"].startswith("Capiteus")
        assert trace[3]["action"] == "CREDIT"


# ─── Real Genesis Transaction Executor ──────────────────────────────────────

class TestRealGenesisTransaction:
    def test_execute_r10(self, tmp_output_dir):
        executor = RealGenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        # Genesis status
        assert result["genesis_transaction"]["status"] == "GENESIS_COMPLETE"
        assert result["genesis_transaction"]["subtitle"] == "R10.00 ZAR via SAMOS RTGS T+0"

        # All 7 success criteria met
        criteria = result["success_criteria"]
        assert criteria["all_criteria_met"]
        assert criteria["real_bank_payment"]["met"]
        assert criteria["payment_confirmation_slip"]["met"]
        assert criteria["kore_id"]["met"]
        assert criteria["uetr"]["met"]
        assert criteria["paypack_7_7_7"]["met"]
        assert criteria["ledger_record"]["met"]
        assert criteria["visibility_broadcast"]["met"]

        # Real account details used
        sender = result["genesis_transaction"]["sender"]
        assert sender["bic"] == "SBZAZAJJ"
        assert sender["bank"] == "Standard Bank of South Africa Limited"
        assert sender["nostro"] == "INVESTEC-NOSTRO-MARJORIE-20B"

        beneficiary = result["genesis_transaction"]["beneficiary"]
        assert beneficiary["bic"] == "CABLZAJJ"
        assert beneficiary["account"] == "1051305969"
        assert beneficiary["name"] == "Capiteus Pty Ltd"
        assert beneficiary["bank"] == "Capitec Bank Limited"

        # Settlement details
        settlement = result["genesis_transaction"]["settlement"]
        assert settlement["rail"] == "SAMOS RTGS"
        assert settlement["sarb_status"] == "PROCESSED"
        assert settlement["samos_status"] == "COMPLETED"
        assert settlement["rtgs_status"] == "SETTLED"

    def test_settlement_pack_generated(self, tmp_output_dir):
        executor = RealGenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        pack = result["settlement_pack"]
        assert pack["pack_id"].startswith("SPACK-")
        assert pack["sections_count"] == 21
        assert os.path.exists(pack["json_path"])
        assert os.path.exists(pack["text_path"])

    def test_output_artifacts(self, tmp_output_dir):
        executor = RealGenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        artifacts = result["output_artifacts"]
        assert os.path.exists(artifacts["genesis_json"])
        assert os.path.exists(artifacts["settlement_pack_json"])
        assert os.path.exists(artifacts["settlement_pack_txt"])
        assert os.path.exists(artifacts["paypack_json"])

    def test_transaction_state_machine(self, tmp_output_dir):
        executor = RealGenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        txn = result["transaction"]
        assert txn["current_state"] == "FINAL_SETTLED"
        assert len(txn["state_history"]) == 31
        assert txn["state_history"][0]["to_state"] == "INGESTED"
        assert txn["state_history"][-1]["to_state"] == "FINAL_SETTLED"

    def test_corridor_is_za_za(self, tmp_output_dir):
        executor = RealGenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        txn = result["transaction"]
        assert txn["route"]["corridor"] == "ZA-ZA"

    def test_operational_phases(self, tmp_output_dir):
        executor = RealGenesisTransactionExecutor(output_dir=tmp_output_dir)
        result = executor.execute()

        phases = result["operational_phases"]
        for phase_key in ["phase_0", "phase_1", "phase_2", "phase_3", "phase_4"]:
            assert phases[phase_key]["status"] == "COMPLETE"


# ─── Documentation Suite Generator ──────────────────────────────────────────

class TestDocumentationSuite:
    def test_generate_all(self, tmp_output_dir):
        dsg = DocumentationSuiteGenerator(output_dir=tmp_output_dir)
        manifest = dsg.generate_all()
        assert manifest["total_documents"] == 9
        for doc_key, doc_path in manifest["documents"].items():
            assert os.path.exists(doc_path), f"Missing doc: {doc_key}"

    def test_with_genesis_result(self, tmp_output_dir):
        dsg = DocumentationSuiteGenerator(output_dir=tmp_output_dir)
        genesis = {
            "transaction": {
                "kore_id": "KID-TXN-test",
                "uetr": "test-uetr",
                "amount": 1000,
                "currency": "ZAR",
                "current_state": "FINAL_SETTLED",
                "state_history": [{"from": "A", "to": "B"}] * 31,
            }
        }
        manifest = dsg.generate_all(genesis_result=genesis)
        assert manifest["total_documents"] == 9


# ─── Banking Rail Base Types ────────────────────────────────────────────────

class TestBankingRailTypes:
    def test_rail_type_enum_values(self):
        assert BankingRailType.PASA_EFT.value == "PASA_EFT"
        assert BankingRailType.SAMOS_RTGS.value == "SAMOS_RTGS"
        assert BankingRailType.PAYSHAP.value == "PAYSHAP"
        assert BankingRailType.SWIFT_GPI.value == "SWIFT_GPI"

    def test_is_domestic_sa(self):
        assert BankingRailType.PASA_EFT.is_domestic_sa
        assert BankingRailType.SAMOS_RTGS.is_domestic_sa
        assert BankingRailType.PAYSHAP.is_domestic_sa
        assert not BankingRailType.SWIFT_GPI.is_domestic_sa
        assert not BankingRailType.USDT_ERC20.is_domestic_sa

    def test_is_realtime(self):
        assert BankingRailType.SAMOS_RTGS.is_realtime
        assert BankingRailType.PAYSHAP.is_realtime
        assert not BankingRailType.PASA_EFT.is_realtime
        assert not BankingRailType.SWIFT_MT103.is_realtime

    def test_settlement_cycle(self):
        assert BankingRailType.SAMOS_RTGS.settlement_cycle == "T+0 (real-time)"
        assert BankingRailType.PAYSHAP.settlement_cycle == "T+0 (instant)"
        assert BankingRailType.PASA_EFT.settlement_cycle == "T+1"

    def test_payment_status_enum(self):
        assert RailPaymentStatus.CREATED.value == "CREATED"
        assert RailPaymentStatus.DISPATCHED.value == "DISPATCHED"
        assert RailPaymentStatus.SETTLED.value == "SETTLED"
        assert RailPaymentStatus.REJECTED.value == "REJECTED"

    def test_payment_request_to_dict(self):
        req = RailPaymentRequest(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            sender_name="Test Sender",
            sender_bic="SBZAZAJJ",
            beneficiary_name="Test Beneficiary",
            beneficiary_bic="CABLZAJJ",
            amount=100.0,
            currency="ZAR",
            rail_type=BankingRailType.SAMOS_RTGS,
        )
        d = req.to_dict()
        assert d["kore_id"] == "KID-TXN-test"
        assert d["amount"] == 100.0
        assert d["rail_type"] == "SAMOS_RTGS"
        assert d["sender"]["bic"] == "SBZAZAJJ"
        assert d["beneficiary"]["bic"] == "CABLZAJJ"

    def test_payment_response_to_dict(self):
        resp = RailPaymentResponse(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            status=RailPaymentStatus.SETTLED,
            rail_type=BankingRailType.SAMOS_RTGS,
        )
        d = resp.to_dict()
        assert d["status"] == "SETTLED"
        assert d["rail_type"] == "SAMOS_RTGS"

    def test_slip_capture_hash(self):
        slip = SlipCapture(
            kore_id="KID-TXN-test",
            uetr="test-uetr",
            slip_type="RTGS_CONFIRMATION",
            bank_name="Standard Bank",
            raw_data={"confirmation": "CNF-123", "amount": 10.0},
        )
        h = slip.compute_hash()
        assert h  # non-empty
        assert slip.content_hash == h
        # Same data produces same hash
        slip2 = SlipCapture(
            raw_data={"confirmation": "CNF-123", "amount": 10.0},
        )
        assert slip2.compute_hash() == h

    def test_slip_capture_to_dict(self):
        slip = SlipCapture(
            kore_id="KID-TXN-test",
            slip_type="EFT_CONFIRMATION",
            bank_name="Capitec",
        )
        d = slip.to_dict()
        assert d["kore_id"] == "KID-TXN-test"
        assert d["slip_type"] == "EFT_CONFIRMATION"
        assert d["bank_name"] == "Capitec"
        assert d["slip_id"].startswith("SLIP-")


# ─── SA Rail Connector ──────────────────────────────────────────────────────

class TestSARailConnector:
    def _make_connected_connector(self):
        connector = SARailConnector(
            bank_name="Test SA Bank",
            bic="SBZAZAJJ",
            rail_type=BankingRailType.SAMOS_RTGS,
        )
        connector.connect({
            "client_id": "test-client",
            "client_secret": "test-secret",
        })
        return connector

    def test_connect(self):
        connector = self._make_connected_connector()
        assert connector.connected
        assert connector.connectivity_status == "CONNECTED"

    def test_supported_rails(self):
        connector = SARailConnector("Test", "SBZAZAJJ")
        rails = connector.get_supported_rails()
        assert BankingRailType.PASA_EFT in rails
        assert BankingRailType.PAYSHAP in rails
        assert BankingRailType.SAMOS_RTGS in rails
        assert BankingRailType.PASA_EFT_SAMEDAY in rails

    def test_initiate_payment_rtgs(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-test",
            uetr="test-uetr-1234",
            sender_name="Standard Bank Treasury",
            sender_account="001234567",
            sender_bic="SBZAZAJJ",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_account="1051305969",
            beneficiary_bic="CABLZAJJ",
            amount=10.00,
            currency="ZAR",
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        assert resp.status == RailPaymentStatus.DISPATCHED
        assert resp.kore_id == "KID-TXN-test"
        assert resp.uetr == "test-uetr-1234"
        assert resp.rail_payment_id.startswith("SA-SAMOS_RTGS-")
        assert resp.sarb_reference.startswith("SARB-SAMOS-")
        assert resp.bank_slip_available
        assert resp.confirmation_number.startswith("CNF-")
        assert resp.fee_amount > 0
        assert "pacs008" in resp.raw_response

    def test_initiate_payment_eft(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-eft",
            uetr="test-uetr-eft",
            sender_name="Test Sender",
            sender_bic="SBZAZAJJ",
            beneficiary_name="Test Beneficiary",
            beneficiary_account="9876543210",
            beneficiary_bic="CABLZAJJ",
            amount=500.00,
            currency="ZAR",
            rail_type=BankingRailType.PASA_EFT,
        )
        resp = connector.initiate_payment(req)
        assert resp.status == RailPaymentStatus.DISPATCHED
        assert resp.rail_type in (
            BankingRailType.PASA_EFT,
            BankingRailType.PASA_EFT_SAMEDAY,
        )

    def test_initiate_payment_validation_fails(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="",  # Missing Kore ID
            uetr="",     # Missing UETR
            amount=-10,  # Invalid amount
        )
        resp = connector.initiate_payment(req)
        assert resp.status == RailPaymentStatus.REJECTED
        assert resp.error_code == "VALIDATION_ERROR"

    def test_get_payment_status(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-status",
            uetr="test-uetr-status",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=10.00,
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        status = connector.get_payment_status(resp.rail_payment_id)
        assert status.status == RailPaymentStatus.SETTLED

    def test_get_payment_status_not_found(self):
        connector = self._make_connected_connector()
        status = connector.get_payment_status("NONEXISTENT")
        assert status.status == RailPaymentStatus.FAILED
        assert status.error_code == "PAYMENT_NOT_FOUND"

    def test_capture_slip(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-slip",
            uetr="test-uetr-slip",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=10.00,
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        slip = connector.capture_slip(resp.rail_payment_id)
        assert slip.kore_id == "KID-TXN-slip"
        assert slip.uetr == "test-uetr-slip"
        assert slip.slip_type == "RTGS_CONFIRMATION"
        assert slip.content_hash  # non-empty
        assert slip.raw_data["settlement"]["status"] == "COMPLETED"
        assert slip.raw_data["pacs002_status"]["TxSts"] == "ACSC"

    def test_capture_slip_not_found(self):
        connector = self._make_connected_connector()
        slip = connector.capture_slip("NONEXISTENT")
        assert slip.slip_type == "ERROR"

    def test_validate_beneficiary_valid(self):
        connector = SARailConnector("Test", "SBZAZAJJ")
        result = connector.validate_beneficiary("1051305969", "470010", "Current Account")
        assert result["valid"]
        assert len(result["errors"]) == 0

    def test_validate_beneficiary_invalid_account(self):
        connector = SARailConnector("Test", "SBZAZAJJ")
        result = connector.validate_beneficiary("ABC", "470010", "Current Account")
        assert not result["valid"]

    def test_validate_beneficiary_invalid_branch(self):
        connector = SARailConnector("Test", "SBZAZAJJ")
        result = connector.validate_beneficiary("1051305969", "12345", "Current Account")
        assert not result["valid"]

    def test_pacs008_message_structure(self):
        instruction = SAPaymentInstruction(
            message_id="MSG-001",
            creation_datetime="2026-03-13T00:00:00Z",
            clearing_system="SAMOS",
            instructing_agent_bic="SBZAZAJJ",
            instructed_agent_bic="CABLZAJJ",
            debtor_name="Standard Bank Treasury",
            debtor_account="001234567",
            debtor_agent_bic="SBZAZAJJ",
            creditor_name="Capiteus Pty Ltd",
            creditor_account="1051305969",
            creditor_agent_bic="CABLZAJJ",
            amount=10.00,
            currency="ZAR",
            uetr="test-uetr",
        )
        msg = instruction.to_pacs008_dict()
        hdr = msg["FIToFICstmrCdtTrf"]["GrpHdr"]
        assert hdr["MsgId"] == "MSG-001"
        assert hdr["SttlmInf"]["ClrSys"]["Cd"] == "SAMOS"
        assert hdr["InstgAgt"]["FinInstnId"]["BICFI"] == "SBZAZAJJ"
        txn_info = msg["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]
        assert txn_info["PmtId"]["UETR"] == "test-uetr"
        assert txn_info["IntrBkSttlmAmt"]["value"] == "10.00"
        assert txn_info["PmtTpInf"]["SvcLvl"]["Cd"] == "URGP"  # SAMOS = urgent

    def test_health_check(self):
        connector = self._make_connected_connector()
        h = connector.health_check()
        assert h["connected"]
        assert h["connectivity_status"] == "CONNECTED"
        assert "SAMOS_RTGS" in h["supported_rails"]

    def test_payshap_amount_limit(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-pshp",
            uetr="test-uetr-pshp",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=5000.00,  # Over PayShap limit
            rail_type=BankingRailType.PAYSHAP,
            urgency="express",
        )
        resp = connector.initiate_payment(req)
        assert resp.status == RailPaymentStatus.REJECTED
        assert "PayShap" in resp.error_message


# ─── Standard Bank Connector ────────────────────────────────────────────────

class TestStandardBankConnector:
    def _make_connected_connector(self):
        connector = StandardBankConnector(rail_type=BankingRailType.SAMOS_RTGS)
        connector.connect({
            "client_id": "sb-test-client",
            "client_secret": "sb-test-secret",
            "channel": "API_GATEWAY",
            "lick_variants": ["LICK-OMNIVISION", "LICK-SOVEREIGN", "LICK-UNIVERSAL"],
            "uv_variants": ["UV-CORE", "UV-QUANTUM"],
        })
        return connector

    def test_sovereign_connector(self):
        connector = self._make_connected_connector()
        assert connector.is_sovereign
        assert connector.bic == SB_BIC
        assert connector.connected

    def test_initiate_rtgs_payment(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-sb-rtgs",
            uetr="test-uetr-sb",
            sender_name="Standard Bank Treasury",
            sender_account="001234567",
            sender_bic="SBZAZAJJ",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_account="1051305969",
            beneficiary_bic="CABLZAJJ",
            beneficiary_branch="470010",
            amount=10.00,
            currency="ZAR",
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        assert resp.status == RailPaymentStatus.DISPATCHED
        assert resp.raw_response.get("sb_sovereign")
        assert resp.raw_response.get("lick_validated")
        assert resp.raw_response.get("uv_validated")
        assert resp.raw_response.get("sb_channel") is not None

    def test_capture_slip_with_sovereign(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-sb-slip",
            uetr="test-uetr-sb-slip",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=10.00,
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        slip = connector.capture_slip(resp.rail_payment_id)
        assert slip.slip_type == "RTGS_CONFIRMATION"
        assert "standard_bank" in slip.raw_data
        assert slip.raw_data["standard_bank"]["sovereign_treasury"]
        assert "lick_authentication" in slip.raw_data
        assert slip.raw_data["lick_authentication"]["status"] == "ALL_VALIDATED"
        assert "uv_authentication" in slip.raw_data
        assert slip.raw_data["uv_authentication"]["status"] == "ALL_ACKNOWLEDGED"

    def test_validate_intra_bank(self):
        connector = StandardBankConnector()
        result = connector.validate_beneficiary("001234567", SB_BRANCH, "Current Account")
        assert result["valid"]
        assert result["intra_bank"]
        assert result["payment_type"] == "INTRA"

    def test_validate_interbank(self):
        connector = StandardBankConnector()
        result = connector.validate_beneficiary("1051305969", "470010", "Current Account")
        assert result["valid"]
        assert not result["intra_bank"]
        assert result["payment_type"] == "EFT"

    def test_get_account_balance(self):
        connector = self._make_connected_connector()
        balance = connector.get_account_balance("test-account-id")
        assert balance["bank"] == "Standard Bank of South Africa"
        assert balance["bic"] == SB_BIC
        assert balance["currency"] == "ZAR"

    def test_health_check(self):
        connector = self._make_connected_connector()
        h = connector.health_check()
        assert h["sovereign_treasury"]
        assert h["lick_variants"] == 3
        assert h["uv_variants"] == 2
        assert h["connected"]

    def test_get_payment_status(self):
        connector = self._make_connected_connector()
        req = RailPaymentRequest(
            kore_id="KID-TXN-sb-st",
            uetr="test-uetr-sb-st",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=10.00,
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        status = connector.get_payment_status(resp.rail_payment_id)
        assert status.status == RailPaymentStatus.SETTLED
        assert "sb_pacs002" in status.raw_response


# ─── Capitec Connector ──────────────────────────────────────────────────────

class TestCapitecConnector:
    def test_capitec_bic_and_branch(self):
        connector = CapitecConnector()
        assert connector.bic == CAPITEC_BIC
        assert connector.bank_name == "Capitec Bank"

    def test_validate_valid_capitec_account(self):
        connector = CapitecConnector()
        result = connector.validate_beneficiary("1051305969", CAPITEC_BRANCH, "Current Account")
        assert result["valid"]
        assert result["bank"] == "Capitec Bank"
        assert result["bic"] == CAPITEC_BIC

    def test_validate_wrong_account_length(self):
        connector = CapitecConnector()
        result = connector.validate_beneficiary("12345", CAPITEC_BRANCH, "Current Account")
        assert not result["valid"]
        assert any("10 digits" in e for e in result["errors"])

    def test_validate_wrong_branch(self):
        connector = CapitecConnector()
        result = connector.validate_beneficiary("1051305969", "051001", "Current Account")
        assert not result["valid"]
        assert any(CAPITEC_BRANCH in e for e in result["errors"])

    def test_capture_slip(self):
        connector = CapitecConnector()
        connector.connect({
            "client_id": "cap-test",
            "client_secret": "cap-secret",
        })
        req = RailPaymentRequest(
            kore_id="KID-TXN-cap",
            uetr="test-uetr-cap",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=10.00,
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = connector.initiate_payment(req)
        slip = connector.capture_slip(resp.rail_payment_id)
        assert "capitec_bank" in slip.raw_data
        assert slip.raw_data["capitec_bank"]["payshap_enabled"]

    def test_health_check(self):
        connector = CapitecConnector()
        h = connector.health_check()
        assert h["payshap_enabled"]
        assert h["account_format"] == "10 digits"


# ─── Rail Dispatcher ────────────────────────────────────────────────────────

class TestRailDispatcher:
    def _make_initialized_dispatcher(self):
        dispatcher = RailDispatcher()
        dispatcher.initialize(
            credentials={
                "client_id": "test-client",
                "client_secret": "test-secret",
            },
            lick_variants=["LICK-OMNIVISION", "LICK-SOVEREIGN"],
            uv_variants=["UV-CORE"],
        )
        return dispatcher

    def test_initialize(self):
        dispatcher = self._make_initialized_dispatcher()
        health = dispatcher.health_check()
        assert health["initialized"]
        assert health["total_connectors"] == 6  # All 6 SA banks
        assert health["connected_connectors"] == 6

    def test_sa_bank_registry(self):
        assert "SBZAZAJJ" in SA_BANK_REGISTRY
        assert "CABLZAJJ" in SA_BANK_REGISTRY
        assert "FIRNZAJJ" in SA_BANK_REGISTRY
        assert "ABSAZAJJ" in SA_BANK_REGISTRY
        assert "NEDSZAJJ" in SA_BANK_REGISTRY
        assert "IVESZAJJ" in SA_BANK_REGISTRY
        assert len(SA_BANK_REGISTRY) == 6

    def test_dispatch_payment_rtgs(self):
        dispatcher = self._make_initialized_dispatcher()
        req = RailPaymentRequest(
            kore_id="KID-TXN-dispatch",
            uetr="test-uetr-dispatch",
            sender_name="Standard Bank Treasury",
            sender_account="001234567",
            sender_bic="SBZAZAJJ",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_account="1051305969",
            beneficiary_bic="CABLZAJJ",
            beneficiary_branch="470010",
            amount=10.00,
            currency="ZAR",
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = dispatcher.dispatch_payment(req, rail_override=BankingRailType.SAMOS_RTGS)
        assert resp.status == RailPaymentStatus.DISPATCHED
        assert resp.kore_id == "KID-TXN-dispatch"
        assert resp.sarb_reference.startswith("SARB-SAMOS-")
        assert resp.bank_slip_available

    def test_dispatch_unknown_sender_bic(self):
        dispatcher = self._make_initialized_dispatcher()
        req = RailPaymentRequest(
            kore_id="KID-TXN-unknown",
            uetr="test-uetr-unknown",
            sender_bic="UNKNZAJJ",  # Not in registry
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            amount=10.00,
        )
        resp = dispatcher.dispatch_payment(req)
        assert resp.status == RailPaymentStatus.REJECTED
        assert resp.error_code == "UNKNOWN_BIC"

    def test_dispatch_not_initialized(self):
        dispatcher = RailDispatcher()
        req = RailPaymentRequest(kore_id="test", uetr="test", amount=10.0)
        resp = dispatcher.dispatch_payment(req)
        assert resp.status == RailPaymentStatus.FAILED
        assert resp.error_code == "NOT_INITIALIZED"

    def test_dispatch_invalid_beneficiary(self):
        dispatcher = self._make_initialized_dispatcher()
        req = RailPaymentRequest(
            kore_id="KID-TXN-bad-ben",
            uetr="test-uetr-bad-ben",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="ABC",  # Invalid for Capitec
            beneficiary_branch="470010",
            amount=10.00,
        )
        resp = dispatcher.dispatch_payment(req)
        assert resp.status == RailPaymentStatus.REJECTED
        assert resp.error_code == "BENEFICIARY_INVALID"

    def test_capture_slip_via_dispatcher(self):
        dispatcher = self._make_initialized_dispatcher()
        req = RailPaymentRequest(
            kore_id="KID-TXN-dslip",
            uetr="test-uetr-dslip",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            beneficiary_branch="470010",
            amount=10.00,
            rail_type=BankingRailType.SAMOS_RTGS,
            urgency="urgent",
        )
        resp = dispatcher.dispatch_payment(req, rail_override=BankingRailType.SAMOS_RTGS)
        slip = dispatcher.capture_slip("SBZAZAJJ", resp.rail_payment_id)
        assert slip.kore_id == "KID-TXN-dslip"
        assert slip.content_hash  # non-empty
        assert slip.capture_method == "API"

    def test_get_connector(self):
        dispatcher = self._make_initialized_dispatcher()
        sb = dispatcher.get_connector("SBZAZAJJ")
        assert sb is not None
        assert isinstance(sb, StandardBankConnector)
        cap = dispatcher.get_connector("CABLZAJJ")
        assert cap is not None
        assert isinstance(cap, CapitecConnector)

    def test_list_connectors(self):
        dispatcher = self._make_initialized_dispatcher()
        connectors = dispatcher.list_connectors()
        assert len(connectors) == 6
        assert all(c["connected"] for c in connectors.values())

    def test_dispatch_history(self):
        dispatcher = self._make_initialized_dispatcher()
        req = RailPaymentRequest(
            kore_id="KID-TXN-hist",
            uetr="test-uetr-hist",
            sender_bic="SBZAZAJJ",
            beneficiary_bic="CABLZAJJ",
            beneficiary_account="1051305969",
            beneficiary_branch="470010",
            amount=10.00,
            urgency="urgent",
        )
        dispatcher.dispatch_payment(req, rail_override=BankingRailType.SAMOS_RTGS)
        history = dispatcher.get_dispatch_history()
        assert len(history) == 1
        assert history[0]["kore_id"] == "KID-TXN-hist"
        assert history[0]["sender_bic"] == "SBZAZAJJ"
        assert history[0]["beneficiary_bic"] == "CABLZAJJ"


# ─── Interceptor with Banking Rail Integration ──────────────────────────────

class TestInterceptorWithBankingRail:
    def test_interceptor_with_rail_dispatcher(self, tmp_output_dir):
        """Full pipeline with real banking rail dispatch."""
        dispatcher = RailDispatcher()
        dispatcher.initialize(
            credentials={"client_id": "test", "client_secret": "test"},
            lick_variants=["LICK-OMNIVISION"],
            uv_variants=["UV-CORE"],
        )
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=tmp_output_dir,
            rail_dispatcher=dispatcher,
        )
        txn = interceptor.process_payment(
            amount=10.00,
            currency="ZAR",
            sender_name="Standard Bank Treasury",
            sender_bic="SBZAZAJJ",
            sender_account="001234567",
            sender_branch="051001",
            beneficiary_name="Capiteus Pty Ltd",
            beneficiary_account="1051305969",
            beneficiary_country="ZA",
            receiver_bic="CABLZAJJ",
            beneficiary_branch="470010",
            beneficiary_bank="Capitec Bank",
            payment_type="RTGS",
            urgency="urgent",
            banking_rail=BankingRailType.SAMOS_RTGS,
        )
        assert txn.is_settled
        assert txn.state == PaymentState.FINAL_SETTLED

        # Verify rail dispatch metadata
        assert "rail_dispatch" in txn.metadata
        rail_data = txn.metadata["rail_dispatch"]
        assert rail_data["status"] == "DISPATCHED"
        assert rail_data["rail_type"] == "SAMOS_RTGS"
        assert rail_data["sarb_reference"].startswith("SARB-SAMOS-")

        # Verify bank slip from rail
        assert "rail_slip" in txn.metadata
        rail_slip = txn.metadata["rail_slip"]
        assert rail_slip["slip_type"] == "RTGS_CONFIRMATION"
        assert rail_slip["capture_method"] == "API"

        # Verify bank slip on transaction
        assert txn.bank_slip is not None
        assert txn.bank_slip.slip_type == "RTGS_CONFIRMATION"

    def test_interceptor_without_rail_dispatcher(self, tmp_output_dir):
        """Full pipeline without rail dispatcher (backward compatible)."""
        interceptor = KorePaymentInterceptor(paypack_output_dir=tmp_output_dir)
        txn = interceptor.process_payment(
            amount=100.00,
            currency="ZAR",
            sender_name="Test Sender",
            sender_bic="SBZAZAJJ",
            sender_account="001234567",
            beneficiary_name="Test Beneficiary",
            beneficiary_account="9876543210",
            beneficiary_country="ZA",
            receiver_bic="CABLZAJJ",
        )
        assert txn.is_settled
        assert txn.state == PaymentState.FINAL_SETTLED
        # No rail_dispatch metadata when no dispatcher
        assert "rail_dispatch" not in txn.metadata

    def test_interceptor_to_dict_with_rail(self, tmp_output_dir):
        """Verify to_dict includes rail_dispatcher info."""
        dispatcher = RailDispatcher()
        dispatcher.initialize(credentials={"client_id": "t", "client_secret": "t"})
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=tmp_output_dir,
            rail_dispatcher=dispatcher,
        )
        d = interceptor.to_dict()
        assert "rail_dispatcher" in d["sub_systems"]
        assert d["sub_systems"]["rail_dispatcher"]["initialized"]
        assert d["sub_systems"]["rail_dispatcher"]["total_connectors"] == 6
