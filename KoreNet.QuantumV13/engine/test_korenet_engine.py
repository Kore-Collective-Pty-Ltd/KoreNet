"""Tests for the v13 settlement engine simulation. Run: python -m unittest"""

import unittest
from decimal import Decimal
from pathlib import Path

from korenet_engine import (
    BankRegistry,
    ComplianceEngine,
    Instruction,
    KoreVault,
    QuantumRouter,
    TxState,
)

SPEC = Path(__file__).resolve().parent.parent / "spec" / "korenet-master-file-v13.json"


def make_router(deny_list=None) -> QuantumRouter:
    registry = BankRegistry.load(SPEC)
    return QuantumRouter(registry, ComplianceEngine(deny_list=deny_list), KoreVault())


def bofa_to_enbd(**overrides) -> Instruction:
    args = dict(
        sender_swift="BOFAUS3N",
        receiver_swift="EBILAEAD",
        amount=Decimal("50000000.00"),
        currency="USD",
        collateral_amount=Decimal("52500000.00"),
    )
    args.update(overrides)
    return Instruction(**args)


class RegistryTests(unittest.TestCase):
    def test_loads_all_regions_despite_mixed_shapes(self):
        registry = BankRegistry.load(SPEC)
        self.assertEqual(len(registry), 10)

    def test_nested_north_america_normalizes(self):
        bank = BankRegistry.load(SPEC).by_swift("CHASUS33")
        self.assertEqual(bank.country, "usa")
        self.assertEqual(bank.kore_vault_id, "JPM-QVAULT-001")
        self.assertIn(
            ("routingNumber", "021000021"), [(r.type, r.code) for r in bank.rails]
        )

    def test_flat_region_normalizes_rails(self):
        bank = BankRegistry.load(SPEC).by_swift("ICBKCNBJ")
        self.assertIn(("cips", "CIPS1001"), [(r.type, r.code) for r in bank.rails])


class SettlementTests(unittest.TestCase):
    def test_happy_path_settles(self):
        result = make_router().settle(bofa_to_enbd())
        self.assertEqual(result.state, TxState.SETTLED)
        self.assertEqual(result.path, ["BOFAUS3N", "EBILAEAD"])
        self.assertEqual(
            [e["step"] for e in result.events],
            ["ROUTE_RESOLVED", "COMPLIANCE_SCREENED", "VAULT_LOCKED", "SETTLED"],
        )

    def test_latency_is_measured_not_zero(self):
        result = make_router().settle(bofa_to_enbd())
        self.assertGreater(result.latency_ms, 0)

    def test_fee_matches_spec_bps(self):
        result = make_router().settle(bofa_to_enbd())
        self.assertEqual(result.fee, Decimal("50000.00000000"))  # 0.001% of 50M

    def test_idempotent_replay(self):
        router = make_router()
        first = router.settle(bofa_to_enbd())
        second = router.settle(bofa_to_enbd())
        self.assertIs(first, second)

    def test_insufficient_collateral_fails_closed(self):
        result = make_router().settle(bofa_to_enbd(collateral_amount=Decimal("100")))
        self.assertEqual(result.state, TxState.FAILED)
        self.assertIn("collateral", result.failure_reason)

    def test_sanctioned_receiver_blocks_before_lock(self):
        router = make_router(deny_list={"EBILAEAD"})
        result = router.settle(bofa_to_enbd())
        self.assertEqual(result.state, TxState.FAILED)
        self.assertIn("EBILAEAD", result.failure_reason)
        self.assertIsNone(router.vault.get(result.tx_id))

    def test_sanctioned_intermediary_blocks(self):
        router = make_router(deny_list={"CHASUS33"})
        result = router.settle(bofa_to_enbd(intermediaries=("CHASUS33",)))
        self.assertEqual(result.state, TxState.FAILED)

    def test_unknown_bank_fails(self):
        result = make_router().settle(bofa_to_enbd(receiver_swift="XXXXXX99"))
        self.assertEqual(result.state, TxState.FAILED)

    def test_cross_region_flags_travel_rule(self):
        result = make_router().settle(bofa_to_enbd())
        self.assertTrue(result.compliance.travel_rule_required)
        self.assertTrue(result.compliance.collateral_filing_required)

    def test_settle_by_reference_anchors_tx_id(self):
        router = make_router()
        ref = "PMT-2026-00417"
        first = router.settle(bofa_to_enbd(payment_reference=ref))
        self.assertTrue(first.tx_id.startswith("KORE-REF-"))
        # Same reference, different amount -> same tx (idempotent replay)
        second = router.settle(
            bofa_to_enbd(payment_reference=ref, amount=Decimal("999"))
        )
        self.assertIs(first, second)

    def test_beneficiary_account_carried_to_result(self):
        result = make_router().settle(
            bofa_to_enbd(beneficiary_account="KORECOLLECTIVE-KORECHAIN")
        )
        self.assertEqual(result.beneficiary_account, "KORECOLLECTIVE-KORECHAIN")
        # And it participates in tx-id derivation
        other = make_router().settle(bofa_to_enbd())
        self.assertNotEqual(result.tx_id, other.tx_id)

    def test_all_parties_screened(self):
        result = make_router().settle(bofa_to_enbd(intermediaries=("CHASUS33",)))
        self.assertEqual(
            result.compliance.screened_parties, ("BOFAUS3N", "EBILAEAD", "CHASUS33")
        )


if __name__ == "__main__":
    unittest.main()
