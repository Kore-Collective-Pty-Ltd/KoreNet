"""Unit tests for the Workstream D bank federation readiness report."""

import copy
import importlib.util
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "build_bank_federation_readiness.py"
spec = importlib.util.spec_from_file_location("bank_federation_readiness", SCRIPT)
readiness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readiness)

GATES = readiness._load(readiness.GATES_FILE)
REGISTRY = readiness._load(ROOT / GATES["registry"])
CLASSES = readiness.scan_connector_package(ROOT / GATES["connectorPackage"])
REGISTERED = readiness.statement_registered_classes(ROOT / GATES["dispatcher"])


def _node(node_id):
    return copy.deepcopy(next(n for n in REGISTRY["nodes"] if n["id"] == node_id))


def _evaluate(node, spec=None):
    spec = copy.deepcopy(GATES["banks"][node["id"]] if spec is None else spec)
    return readiness.evaluate_bank(node, spec or {}, CLASSES, REGISTERED)


def _all_evidence():
    return [
        {"kind": "INSTITUTION_AGREEMENT", "authority": "BANK", "ref": "t"},
        {"kind": "BANK_STATEMENT", "authority": "BANK", "ref": "t"},
        {"kind": "PRODUCTION_ACCEPTANCE", "authority": "BANK", "ref": "t"},
        {"kind": "GOVERNANCE_APPROVAL", "authority": "OPERATOR", "ref": "t"},
    ]


class BankFederationReadinessTests(TestCase):
    def test_committed_outputs_are_current(self):
        self.assertEqual(readiness.main(["--check"]), 0)

    def test_gates_file_is_valid_and_covers_every_institutional_node(self):
        self.assertEqual(readiness.validate_gates(GATES, REGISTRY), [])

    def test_registry_only_institutions_stay_ineligible_without_connectors(self):
        for node_id in (
            "SN-BANK-ZA-DISCOVERY",
            "SN-BANK-ZA-EML-MUTUAL",
            "SN-BANK-ZA-GRINDROD",
            "SN-BANK-ZA-RMB",
            "SN-BANK-ZA-SASFIN",
            "SN-BANK-ZA-UBANK",
        ):
            node = _node(node_id)
            if node["status"] != "CONNECTOR_MISSING":
                continue
            with self.subTest(node=node_id):
                spec = GATES["banks"][node_id]
                self.assertIsNone(spec.get("connector"))
                self.assertFalse(spec.get("hosts"))
                bank = _evaluate(node)
                self.assertEqual(bank["gates"]["CONNECTOR_CODE"]["state"], "FAIL")
                self.assertEqual(bank["readActivation"], "NOT_ELIGIBLE")
                self.assertEqual(bank["paymentActivation"], "OUT_OF_SCOPE")
                self.assertEqual(bank["settlementActivation"], "OUT_OF_SCOPE")

    def test_stanlib_static_connector_does_not_establish_acceptance(self):
        node = _node("SN-BANK-ZA-STANLIB")
        spec = GATES["banks"][node["id"]]
        self.assertEqual(spec["connector"]["class"], "StanlibConnector")
        bank = _evaluate(node)
        self.assertEqual(bank["readActivation"], "NOT_ELIGIBLE")
        self.assertEqual(bank["paymentActivation"], "OUT_OF_SCOPE")
        self.assertEqual(bank["settlementActivation"], "OUT_OF_SCOPE")

    def test_missing_institutional_entry_is_rejected(self):
        gates = copy.deepcopy(GATES)
        del gates["banks"]["SN-BANK-ZA-NEDBANK"]
        errors = readiness.validate_gates(gates, REGISTRY)
        self.assertTrue(any("SN-BANK-ZA-NEDBANK" in e for e in errors), errors)

    def test_blocker_without_owner_is_rejected(self):
        gates = copy.deepcopy(GATES)
        gates["banks"]["SN-BANK-ZA-NEDBANK"]["blockers"] = [{"requirement": "x"}]
        self.assertTrue(readiness.validate_gates(gates, REGISTRY))

    def test_no_bank_is_eligible_today_and_none_is_bank_resident(self):
        report = readiness.build()
        self.assertEqual(report["summary"]["readActivationEligible"], 0)
        self.assertEqual(report["summary"]["bankResident"], 0)
        for bank in report["banks"]:
            self.assertEqual(bank["paymentActivation"], "OUT_OF_SCOPE")
            self.assertEqual(bank["settlementActivation"], "OUT_OF_SCOPE")

    def test_fnb_qa_statement_is_only_partial_technical_acceptance(self):
        bank = _evaluate(_node("SN-BANK-ZA-FNB"))
        self.assertEqual(bank["gates"]["TECHNICAL_ACCEPTANCE"]["state"], "PARTIAL")
        self.assertEqual(bank["gates"]["INSTITUTIONAL_APPROVAL"]["state"], "BLOCKED")
        self.assertEqual(bank["readActivation"], "NOT_ELIGIBLE")

    def test_internal_evidence_cannot_satisfy_bank_gates(self):
        node = _node("SN-BANK-ZA-NEDBANK")
        node["evidence"] = [
            {"kind": k, "authority": "INTERNAL", "ref": "t"}
            for k in (
                "INSTITUTION_AGREEMENT",
                "BANK_STATEMENT",
                "PRODUCTION_ACCEPTANCE",
                "GOVERNANCE_APPROVAL",
            )
        ]
        bank = _evaluate(node)
        for gate in (
            "INSTITUTIONAL_APPROVAL",
            "TECHNICAL_ACCEPTANCE",
            "BANK_PRODUCTION_ACCEPTANCE",
            "OWNER_ACTIVATION_APPROVAL",
        ):
            self.assertNotEqual(bank["gates"][gate]["state"], "PASS", gate)
        self.assertEqual(bank["readActivation"], "NOT_ELIGIBLE")

    def test_dns_resolution_alone_does_not_pass_network(self):
        bank = _evaluate(_node("SN-BANK-ZA-CAPITEC-BUSINESS"))
        self.assertEqual(bank["gates"]["NETWORK_PATH"]["state"], "NOT_EVIDENCED")

    def test_ok_connector_probe_passes_network(self):
        node = _node("SN-BANK-ZA-NEDBANK")
        node["evidence"] = [
            {
                "kind": "CONNECTOR_PROBE",
                "authority": "INTERNAL",
                "result": "OK",
                "ref": "t",
            }
        ]
        bank = _evaluate(node)
        self.assertEqual(bank["gates"]["NETWORK_PATH"]["state"], "PASS")

    def test_nxdomain_default_host_fails_network(self):
        bank = _evaluate(_node("SN-BANK-ZA-BANKZERO"))
        self.assertEqual(bank["gates"]["NETWORK_PATH"]["state"], "FAIL")

    def test_full_bank_and_owner_evidence_makes_read_eligible(self):
        node = _node("SN-BANK-ZA-NEDBANK")
        node["evidence"] = _all_evidence()
        bank = _evaluate(node)
        self.assertEqual(
            bank["readActivation"], "READ_ACTIVATION_ELIGIBLE", bank["gates"]
        )
        self.assertEqual(bank["paymentActivation"], "OUT_OF_SCOPE")

    def test_caveat_blocks_eligibility_even_with_full_evidence(self):
        node = _node("SN-BANK-ZA-FNB")
        node["evidence"] = _all_evidence()
        self.assertEqual(_evaluate(node)["firstFailingGate"], "TECHNICAL_ACCEPTANCE")

    def test_missing_connector_fails_code_gate(self):
        bank = _evaluate(_node("SN-BANK-ZA-ITHALA"))
        self.assertEqual(bank["gates"]["CONNECTOR_CODE"]["state"], "FAIL")
        self.assertEqual(bank["firstFailingGate"], "CONNECTOR_CODE")

    def test_h2h_connectors_are_registered_statement_readers(self):
        for node_id in (
            "SN-BANK-ZA-NEDBANK",
            "SN-BANK-ZA-TYMEBANK",
            "SN-BANK-ZA-BANKZERO",
        ):
            bank = _evaluate(_node(node_id))
            self.assertEqual(bank["gates"]["CONNECTOR_CODE"]["state"], "PASS", node_id)
            self.assertIn("H2HStatementMixin", bank["interfaces"]["statements"])
