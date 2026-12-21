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
        node = _node(REGISTRY, "SN-BANK-ZA-BANKZERO")
        self.assertEqual(gen.evaluate(node)["Identity"], gen.PASS)
        node["knownDrift"] = {"wiringBic": "ZERBZAJJ"}
        self.assertEqual(gen.evaluate(node)["Identity"], gen.PARTIAL)

    def test_health_probe_is_not_ai_capability(self):
        cells = gen.evaluate(_node(REGISTRY, "SN-AI-BENJII-PRIME"))
        self.assertEqual(cells["AI"], gen.NOT_EVIDENCED)
        self.assertEqual(cells["Networking"], gen.PARTIAL)

    FULL_KINDS = (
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
    )

    def _fully_evidenced(self, node_id="SN-CORE-KOREID", authority="INTERNAL"):
        node = _node(REGISTRY, node_id)
        node["evidence"] += [
            {"kind": k, "authority": authority, "ref": k} for k in self.FULL_KINDS
        ]
        node["evidence"] += [
            {"kind": "GOVERNANCE_APPROVAL", "authority": "OPERATOR", "ref": "owner"},
            {"kind": "PRODUCTION_ACCEPTANCE", "authority": "OPERATOR", "ref": "ok"},
        ]
        return node

    def test_full_evidence_certifies(self):
        cells = gen.evaluate(self._fully_evidenced())
        self.assertEqual(cells["Omega"], gen.PASS, cells)

    def test_wrong_authority_evidence_does_not_certify(self):
        node = self._fully_evidenced(authority="PUBLIC_PROBE")
        cells = gen.evaluate(node)
        self.assertEqual(cells["Enrollment"], gen.NOT_EVIDENCED)
        self.assertEqual(cells["Omega"], gen.FAIL)
        reg = copy.deepcopy(REGISTRY)
        reg["nodes"] = [n if n["id"] != node["id"] else node for n in reg["nodes"]]
        with self.assertRaises(ValueError):
            gen.build(reg)

    def test_internal_governance_approval_not_enough(self):
        node = self._fully_evidenced()
        for ev in node["evidence"]:
            if ev["kind"] == "GOVERNANCE_APPROVAL":
                ev["authority"] = "INTERNAL"
        self.assertEqual(gen.evaluate(node)["Governance"], gen.NOT_EVIDENCED)

    def test_blocked_node_cannot_certify_with_full_evidence(self):
        node = self._fully_evidenced()
        node["blockers"] = [{"owner": "Bank", "requirement": "API subscription"}]
        self.assertEqual(gen.evaluate(node)["Omega"], gen.FAIL)
        node = self._fully_evidenced()
        node["status"] = "EXTERNALLY_BLOCKED"
        self.assertEqual(gen.evaluate(node)["Omega"], gen.FAIL)

    def test_failed_probe_is_not_evidence(self):
        mirror = _node(REGISTRY, "SN-AI-BENJII-MIRROR")
        mirror["status"] = "UNCLAIMED"
        mirror["evidence"] = [
            ev for ev in mirror["evidence"] if ev.get("result") == "FAILED"
        ]
        cells = gen.evaluate(mirror)
        self.assertEqual(cells["Observability"], gen.NOT_EVIDENCED)
        node = _node(REGISTRY, "SN-CORE-KOREID")
        node["status"] = "REPO_ONLY"
        node["evidence"] = [
            {
                "kind": "HTTP_PROBE",
                "authority": "PUBLIC_PROBE",
                "result": "FAILED",
                "ref": "400",
            }
        ]
        cells = gen.evaluate(node)
        self.assertEqual(cells["Discovery"], gen.PARTIAL)
        self.assertEqual(cells["Networking"], gen.NOT_EVIDENCED)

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

    def test_remediation_queue_matches_all_nodes_without_promoting_any(self):
        matrix = gen.build(REGISTRY)
        remediation = matrix["remediation"]
        expected_nodes = {n["id"] for n in REGISTRY["nodes"]}
        external_count = sum(
            n["hosting"] == "EXTERNAL_OPERATOR" for n in REGISTRY["nodes"]
        )
        self.assertEqual(remediation["mode"], "EVIDENCE_ONLY")
        self.assertEqual(
            remediation["summary"],
            {
                "pending": len(expected_nodes),
                "internal": len(expected_nodes) - external_count,
                "externalOperator": external_count,
            },
        )
        self.assertEqual(len(remediation["nodes"]), len(expected_nodes))
        rows = {row["id"]: row for row in remediation["nodes"]}
        self.assertEqual(set(rows), expected_nodes)
        bank = rows["SN-BANK-ZA-FNB"]
        self.assertEqual(bank["track"], "BANK_FACING")
        self.assertIn("Settlement", bank["independentEvidenceDimensions"])
        self.assertNotIn("Settlement", bank["engineeringEvidenceDimensions"])
        external = rows["SN-AI-GENERAL-BENJII-EXTERNAL"]
        self.assertEqual(external["track"], "EXTERNAL_OPERATOR")
        self.assertEqual(external["engineeringEvidenceDimensions"], [])
        self.assertIn("Federation", external["independentEvidenceDimensions"])
        self.assertEqual(
            matrix["summary"]["byCertification"], {"NOT_CERTIFIED": len(expected_nodes)}
        )

    def test_mqsga_audits_are_not_inferred_from_registry(self):
        matrix = gen.build(REGISTRY)
        count = len(REGISTRY["nodes"])
        self.assertEqual(
            matrix["mqsga"]["summary"],
            {"required": count, "notEvidenced": count, "independentlyVerified": 0},
        )
        self.assertEqual(
            list(gen.registry_validator.MQSGA_GATES), matrix["mqsga"]["gates"]
        )
        for row in matrix["nodes"]:
            audit = row["mqsga"]
            self.assertEqual(audit["subjectId"], row["id"])
            self.assertEqual(audit["requiredGateCount"], 16)
            self.assertTrue(all(v == "NOT_RUN" for v in audit["gateVerdicts"].values()))
            self.assertIsNone(audit["auditId"])
            self.assertFalse(audit["sealVerified"])
            self.assertEqual(row["certification"], "NOT_CERTIFIED")

    def test_omega_part_xxi_pass_does_not_bypass_independent_mqsga(self):
        reg = copy.deepcopy(REGISTRY)
        node = self._fully_evidenced()
        self.assertEqual(gen.evaluate(node)["Omega"], gen.PASS)
        reg["nodes"] = [node if n["id"] == node["id"] else n for n in reg["nodes"]]
        row = next(r for r in gen.build(reg)["nodes"] if r["id"] == node["id"])
        self.assertEqual(row["certification"], "NOT_CERTIFIED")
        self.assertEqual(row["mqsga"]["status"], "NOT_EVIDENCED")
