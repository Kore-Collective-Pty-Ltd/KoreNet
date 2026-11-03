"""Unit tests for the Part XXI SuperNode certification matrix generator."""

import copy
import importlib.util
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "build_supernode_certification_matrix.py"
spec = importlib.util.spec_from_file_location("supernode_cert", SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

REGISTRY = gen.registry_validator._load(gen.registry_validator.DEFAULT_REGISTRY)


def _node(reg, node_id):
    return copy.deepcopy(next(n for n in reg["nodes"] if n["id"] == node_id))


class CertificationMatrixTests(TestCase):
    def test_committed_outputs_are_current(self):
        json_text, md_text = gen.render(REGISTRY)
        self.assertEqual(gen.JSON_OUT.read_text(encoding="utf-8"), json_text)
        self.assertEqual(gen.MD_OUT.read_text(encoding="utf-8"), md_text)

    def test_output_is_deterministic(self):
        self.assertEqual(gen.render(REGISTRY), gen.render(copy.deepcopy(REGISTRY)))

    def test_every_dimension_is_scored(self):
        for row in gen.build(REGISTRY)["nodes"]:
            self.assertEqual(list(row["dimensions"]), list(gen.DIMENSIONS))

    def test_nothing_is_certified_without_evidence(self):
        matrix = gen.build(REGISTRY)
        self.assertEqual(
            matrix["summary"]["byCertification"],
            {"NOT_CERTIFIED": len(REGISTRY["nodes"])},
        )

    def test_external_general_benjii_fails_identity_and_federation(self):
        cells = gen.evaluate(_node(REGISTRY, "SN-AI-GENERAL-BENJII-EXTERNAL"))
        self.assertEqual(cells["Identity"], gen.FAIL)
        self.assertEqual(cells["Federation"], gen.FAIL)
        self.assertEqual(cells["Memory"], gen.FAIL)

    def test_internal_balance_is_not_settlement_evidence(self):
        cells = gen.evaluate(_node(REGISTRY, "SN-TREASURY-KOREVAULTS"))
        self.assertEqual(cells["Settlement"], gen.INTERNAL_ASSERTION)

    def test_bank_statement_is_partial_banking_not_pass(self):
        cells = gen.evaluate(_node(REGISTRY, "SN-BANK-ZA-FNB"))
        self.assertEqual(cells["Banking"], gen.PARTIAL)
        self.assertEqual(cells["Security"], gen.PASS)

    def test_bic_drift_is_partial_identity(self):
        cells = gen.evaluate(_node(REGISTRY, "SN-BANK-ZA-BANKZERO"))
        self.assertEqual(cells["Identity"], gen.PARTIAL)

    def test_health_probe_is_not_ai_capability(self):
        cells = gen.evaluate(_node(REGISTRY, "SN-AI-BENJII-PRIME"))
        self.assertEqual(cells["AI"], gen.NOT_EVIDENCED)
        self.assertEqual(cells["Networking"], gen.PARTIAL)

    def test_full_evidence_certifies(self):
        node = _node(REGISTRY, "SN-CORE-KOREID")
        kinds = [
            "ENROLLMENT",
            "CREDENTIAL_VALIDATION",
            "BIDIRECTIONAL_CONNECTIVITY",
            "TRUST_RELATIONSHIP",
            "SERVICE_INTEGRATION",
            "DATA_CONTRACT",
            "EVENT_DELIVERY",
            "AUDIT_TRAIL",
            "OBSERVABILITY",
            "FAILOVER_TEST",
            "GOVERNANCE_APPROVAL",
        ]
        node["evidence"] += [
            {"kind": k, "authority": "INTERNAL", "ref": k} for k in kinds
        ]
        node["evidence"].append(
            {"kind": "PRODUCTION_ACCEPTANCE", "authority": "OPERATOR", "ref": "signoff"}
        )
        cells = gen.evaluate(node)
        self.assertEqual(cells["Omega"], gen.PASS, cells)

    def test_internal_production_acceptance_not_enough(self):
        node = _node(REGISTRY, "SN-CORE-KOREID")
        node["evidence"].append(
            {"kind": "PRODUCTION_ACCEPTANCE", "authority": "INTERNAL", "ref": "self"}
        )
        self.assertEqual(gen.evaluate(node)["Production"], gen.NOT_EVIDENCED)

    def test_invalid_registry_is_rejected(self):
        reg = copy.deepcopy(REGISTRY)
        reg["nodes"][0]["certification"] = {"status": "CERTIFIED"}
        with self.assertRaises(ValueError):
            gen.build(reg)

    def test_blockers_have_owners(self):
        for b in gen.build(REGISTRY)["blockers"]:
            self.assertTrue(b["owner"] and b["requirement"])
