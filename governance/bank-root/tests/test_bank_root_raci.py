"""Tests for the Bank Root RACI loader, validator and enforcement facade."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_root_raci import (  # noqa: E402
    ACTION_ACTIVATE_PRODUCTION_ROUTE,
    ACTION_APPROVE_RECONCILIATION,
    ACTION_AUTHORIZE_ROUTE_OVERRIDE,
    ACTION_CREATE_SETTLEMENT_EVIDENCE,
    BankRootRac,
    GATE_RESULT_DENIED,
    RacConfigError,
    load_raci,
    validate_raci,
    verification_result,
)

CONFIG = (
    Path(__file__).resolve().parents[3]
    / "config"
    / "governance"
    / "korenet-bank-root-raci.json"
)


def passing_statuses() -> dict[str, str]:
    return {
        "bankIdentity": "VERIFIED",
        "bankRegulatoryStatus": "VERIFIED",
        "compliance": "APPROVED",
        "sanctions": "CLEAR",
        "bankAccount": "VERIFIED",
        "networkRoute": "VERIFIED",
        "cryptographicTrust": "VERIFIED",
        "connectivityTest": "PASSED",
        "settlementTest": "PASSED",
        "reconciliation": "MATCHED",
        "securityReview": "PASSED",
        "qaCertification": "PASSED",
        "releaseApproval": "APPROVED",
    }


class LoadAndValidateTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_raci(CONFIG)
        self.rac = BankRootRac(self.cfg)

    def test_config_loads_and_validates_clean(self):
        self.assertEqual(validate_raci(self.cfg), [])

    def test_every_workstream_has_exactly_one_accountable(self):
        for ws in self.cfg["workstreams"]:
            self.assertEqual(len(ws["A"]), 1, ws["id"])

    def test_all_role_references_resolve(self):
        roles = set(self.cfg["roles"])
        for ws in self.cfg["workstreams"]:
            for key in ("R", "A", "C", "I"):
                for role in ws.get(key, []):
                    self.assertIn(role, roles, f"{ws['id']}.{key}")

    def test_rejects_duplicate_workstream_id(self):
        bad = copy.deepcopy(self.cfg)
        bad["workstreams"].append(copy.deepcopy(bad["workstreams"][0]))
        self.assertTrue(any("duplicate" in e for e in validate_raci(bad)))

    def test_rejects_unknown_role_reference(self):
        bad = copy.deepcopy(self.cfg)
        bad["workstreams"][0]["R"].append("NOT_A_ROLE")
        self.assertTrue(any("unknown role" in e for e in validate_raci(bad)))

    def test_rejects_missing_accountable(self):
        bad = copy.deepcopy(self.cfg)
        bad["workstreams"][0]["A"] = []
        self.assertTrue(validate_raci(bad))

    def test_rejects_disabled_separation_of_duties(self):
        bad = copy.deepcopy(self.cfg)
        bad["separationOfDuties"]["enabled"] = False
        self.assertTrue(any("separationOfDuties" in e for e in validate_raci(bad)))

    def test_rejects_silent_errors(self):
        bad = copy.deepcopy(self.cfg)
        bad["errorPolicy"]["silentErrorsAllowed"] = True
        self.assertTrue(validate_raci(bad))

    def test_rejects_production_autoroute(self):
        bad = copy.deepcopy(self.cfg)
        bad["productionPolicy"]["automaticRouteActivationAllowed"] = True
        self.assertTrue(validate_raci(bad))

    def test_invalid_config_raises(self):
        bad = copy.deepcopy(self.cfg)
        bad["configurationType"] = "WRONG"
        with self.assertRaises(RacConfigError):
            BankRootRac(bad)


class ActivationGateTests(unittest.TestCase):
    def setUp(self):
        self.rac = BankRootRac(load_raci(CONFIG))

    def test_all_checks_pass_enables_routing(self):
        result = self.rac.evaluate_activation_gate(passing_statuses())
        self.assertTrue(result.enabled)
        self.assertEqual(result.result, "ROUTING_ENABLED")
        self.assertEqual(result.failures, {})

    def test_missing_check_denies(self):
        statuses = passing_statuses()
        del statuses["reconciliation"]
        result = self.rac.evaluate_activation_gate(statuses)
        self.assertFalse(result.enabled)
        self.assertEqual(result.result, GATE_RESULT_DENIED)
        self.assertIn("reconciliation", result.failures)

    def test_wrong_status_denies(self):
        statuses = passing_statuses()
        statuses["sanctions"] = "BLOCKED"
        result = self.rac.evaluate_activation_gate(statuses)
        self.assertFalse(result.enabled)
        self.assertIn("sanctions", result.failures)

    def test_empty_statuses_denies_everything(self):
        result = self.rac.evaluate_activation_gate({})
        self.assertFalse(result.enabled)
        self.assertEqual(len(result.failures), 13)


class SeparationOfDutiesTests(unittest.TestCase):
    def setUp(self):
        self.rac = BankRootRac(load_raci(CONFIG))

    def test_technical_lead_cannot_self_activate(self):
        d = self.rac.separation_of_duties_check(
            ACTION_ACTIVATE_PRODUCTION_ROUTE, "BRYAN_TECHNICAL_LEAD"
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "TECHNICAL_LEAD_CANNOT_SELF_ACTIVATE")

    def test_release_authority_can_activate(self):
        d = self.rac.separation_of_duties_check(
            ACTION_ACTIVATE_PRODUCTION_ROUTE, "RELEASE_AUTHORITY"
        )
        self.assertTrue(d.allowed)

    def test_treasury_with_release_authority_can_activate(self):
        d = self.rac.separation_of_duties_check(
            ACTION_ACTIVATE_PRODUCTION_ROUTE,
            "TREASURY_SETTLEMENT",
            co_approver_roles=["RELEASE_AUTHORITY"],
        )
        self.assertTrue(d.allowed)

    def test_reconciliation_cannot_activate(self):
        d = self.rac.separation_of_duties_check(
            ACTION_ACTIVATE_PRODUCTION_ROUTE,
            "KORELEDGER_RECONCILIATION",
            co_approver_roles=["RELEASE_AUTHORITY"],
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "RECONCILIATION_CANNOT_ACTIVATE_ROUTE")

    def test_compliance_cannot_create_settlement_evidence(self):
        d = self.rac.separation_of_duties_check(
            ACTION_CREATE_SETTLEMENT_EVIDENCE, "COMPLIANCE_AML"
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "COMPLIANCE_CANNOT_CREATE_SETTLEMENT_EVIDENCE")

    def test_banking_cannot_approve_reconciliation(self):
        d = self.rac.separation_of_duties_check(
            ACTION_APPROVE_RECONCILIATION, "BANKING_INTEGRATION"
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "BANKING_CANNOT_APPROVE_RECONCILIATION")

    def test_treasury_cannot_override_compliance(self):
        d = self.rac.separation_of_duties_check(
            ACTION_AUTHORIZE_ROUTE_OVERRIDE,
            "TREASURY_SETTLEMENT",
            compliance_status="PENDING",
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "TREASURY_CANNOT_OVERRIDE_COMPLIANCE")

    def test_treasury_can_authorize_when_compliance_clear(self):
        d = self.rac.separation_of_duties_check(
            ACTION_AUTHORIZE_ROUTE_OVERRIDE,
            "TREASURY_SETTLEMENT",
            compliance_status="CLEAR",
        )
        self.assertTrue(d.allowed)

    def test_unknown_role_denied(self):
        d = self.rac.separation_of_duties_check(
            ACTION_ACTIVATE_PRODUCTION_ROUTE, "MADE_UP_ROLE"
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "UNKNOWN_ROLE")

    def test_prohibited_automatic_action_denied(self):
        d = self.rac.separation_of_duties_check(
            "AUTO_PRODUCTION_ACTIVATION", "RELEASE_AUTHORITY"
        )
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "PROHIBITED_AUTOMATIC_ACTION")

    def test_unknown_action_denied(self):
        d = self.rac.separation_of_duties_check("FLY_TO_MOON", "RELEASE_AUTHORITY")
        self.assertFalse(d.allowed)
        self.assertEqual(d.rule, "UNKNOWN_ACTION")


class CombinedActivationTests(unittest.TestCase):
    def setUp(self):
        self.rac = BankRootRac(load_raci(CONFIG))

    def test_full_pass_allows_activation(self):
        d = self.rac.authorize_production_activation(
            "RELEASE_AUTHORITY", gate_statuses=passing_statuses()
        )
        self.assertTrue(d["allowed"])
        self.assertEqual(d["result"], "ROUTING_ENABLED")

    def test_gate_failure_blocks_even_release_authority(self):
        d = self.rac.authorize_production_activation(
            "RELEASE_AUTHORITY", gate_statuses={}
        )
        self.assertFalse(d["allowed"])
        self.assertEqual(d["result"], GATE_RESULT_DENIED)

    def test_sod_failure_blocks_even_with_gate(self):
        d = self.rac.authorize_production_activation(
            "BRYAN_TECHNICAL_LEAD", gate_statuses=passing_statuses()
        )
        self.assertFalse(d["allowed"])
        self.assertEqual(d["sod"]["rule"], "TECHNICAL_LEAD_CANNOT_SELF_ACTIVATE")


class VerificationResultTests(unittest.TestCase):
    def test_verification_result_matches_expected(self):
        rac = BankRootRac(load_raci(CONFIG))
        result = verification_result(rac)
        expected = rac._cfg["verificationCommand"]["expectedResult"]
        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
