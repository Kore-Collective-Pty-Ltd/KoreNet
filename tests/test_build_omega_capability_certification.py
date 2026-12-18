"""Unit tests for the Omega capability certification generator (Workstream J)."""

import copy
import importlib.util
import json
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "build_omega_capability_certification.py"
spec = importlib.util.spec_from_file_location("omega_cert", SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

BINDINGS = gen._load_yaml(gen.DEFAULT_BINDINGS)
REGISTRY = gen.registry_validator._load(gen.registry_validator.DEFAULT_REGISTRY)
SNAPSHOT = json.loads((ROOT / BINDINGS["evidenceSnapshot"]).read_text(encoding="utf-8"))
CATALOGUE = gen.parse_catalogue(ROOT / BINDINGS["catalogue"])


def _certified_live(entry):
    return {
        "catalogueId": entry["catalogueId"],
        "name": entry["name"],
        "tier": entry["tier"],
        "state": "Certified",
        "verification": "Verified",
        "evidenceSource": "operator:fixture-submitter",
        "mqsgaAuditId": "fixture-audit",
        "independentVerifierRecorded": True,
        "unmetCriteria": [],
        "externalBlockers": [],
        "complianceFindings": [],
        "failureFindings": [],
    }


class OmegaCertificationTests(TestCase):
    def test_committed_outputs_are_current(self):
        json_text, md_text = gen.render(BINDINGS, REGISTRY, SNAPSHOT)
        self.assertEqual(gen.JSON_OUT.read_text(encoding="utf-8"), json_text)
        self.assertEqual(gen.MD_OUT.read_text(encoding="utf-8"), md_text)

    def test_catalogue_ids_are_unique(self):
        ids = [e["catalogueId"] for e in CATALOGUE]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 94)
        new = [e for e in CATALOGUE if e.get("registeredService", True) is None]
        self.assertEqual(new, [])
        for entry in CATALOGUE[-3:]:
            self.assertEqual(
                gen.certify(entry, None)["certification"], gen.NOT_CERTIFIED
            )

    def test_bindings_are_valid(self):
        self.assertEqual(gen.validate_bindings(BINDINGS, CATALOGUE, REGISTRY), [])

    def test_every_directive_name_resolves(self):
        result = gen.build(BINDINGS, REGISTRY, SNAPSHOT)
        self.assertTrue(all(result["directiveNames"].values()))

    def test_nothing_is_certified_from_operational_probes(self):
        result = gen.build(BINDINGS, REGISTRY, SNAPSHOT)
        self.assertEqual(
            result["summary"]["byCertification"], {"NOT_CERTIFIED": len(CATALOGUE)}
        )

    def test_full_verified_evidence_certifies(self):
        entry = CATALOGUE[0]
        self.assertEqual(
            gen.certify(entry, _certified_live(entry))["certification"], gen.CERTIFIED
        )

    def test_probe_or_missing_provenance_never_certifies(self):
        entry = CATALOGUE[0]
        for source in (
            "probe:fixture:digest",
            "health-probe:fixture",
            "operator:",
            "operator:unknown",
            "untrusted:fixture",
            None,
        ):
            live = _certified_live(entry) | {"evidenceSource": source}
            self.assertEqual(
                gen.certify(entry, live)["certification"], gen.NOT_CERTIFIED, source
            )

    def test_missing_audit_or_independent_verifier_never_certifies(self):
        entry = CATALOGUE[0]
        for missing in (
            {"mqsgaAuditId": None},
            {"mqsgaAuditId": "  "},
            {"independentVerifierRecorded": None},
            {"independentVerifierRecorded": False},
            {"independentVerifierRecorded": "true"},
        ):
            live = _certified_live(entry) | missing
            self.assertEqual(
                gen.certify(entry, live)["certification"], gen.NOT_CERTIFIED, missing
            )

    def test_capture_provenance_requires_distinct_known_identities(self):
        evidence = {
            "source": "operator:fixture-submitter",
            "submittedBy": "fixture-submitter",
            "verifiedBy": "fixture-verifier",
        }
        self.assertTrue(gen.independent_verifier_recorded(evidence))
        for invalid in (
            {"verifiedBy": "FIXTURE-SUBMITTER"},
            {"verifiedBy": "unknown"},
            {"verifiedBy": None},
            {"submittedBy": None},
            {"source": "probe:fixture:digest"},
            {"source": "operator:another-submitter"},
        ):
            self.assertFalse(
                gen.independent_verifier_recorded(evidence | invalid), invalid
            )

    def test_asserted_evidence_never_certifies(self):
        entry = CATALOGUE[0]
        live = _certified_live(entry) | {"verification": "Asserted"}
        self.assertEqual(gen.certify(entry, live)["certification"], gen.NOT_CERTIFIED)

    def test_blockers_and_findings_never_certify(self):
        entry = CATALOGUE[0]
        for field in (
            "unmetCriteria",
            "externalBlockers",
            "complianceFindings",
            "failureFindings",
        ):
            live = _certified_live(entry) | {field: ["x"]}
            self.assertEqual(
                gen.certify(entry, live)["certification"], gen.NOT_CERTIFIED, field
            )

    def test_missing_findings_never_certify(self):
        entry = CATALOGUE[0]
        for field in (
            "unmetCriteria",
            "externalBlockers",
            "complianceFindings",
            "failureFindings",
        ):
            for live in (
                _certified_live(entry) | {field: None},
                {k: v for k, v in _certified_live(entry).items() if k != field},
            ):
                row = gen.certify(entry, live)
                self.assertEqual(row["certification"], gen.NOT_CERTIFIED, field)

    def test_catalogue_drift_never_certifies(self):
        entry = CATALOGUE[0]
        live = _certified_live(entry) | {"name": "Renamed"}
        row = gen.certify(entry, live)
        self.assertEqual(row["certification"], gen.NOT_CERTIFIED)
        self.assertIn("catalogue drift", row["reasons"][0])

    def test_undeployed_entry_is_not_certified(self):
        row = gen.certify(CATALOGUE[0], None)
        self.assertEqual(row["certification"], gen.NOT_CERTIFIED)
        self.assertIsNone(row["liveState"])

    def test_unknown_applicability_node_is_rejected(self):
        bad = copy.deepcopy(BINDINGS)
        bad["applicability"] = {"OMEGA-04": ["SN-DOES-NOT-EXIST"]}
        self.assertTrue(gen.validate_bindings(bad, CATALOGUE, REGISTRY))

    def test_unknown_capability_is_rejected(self):
        bad = copy.deepcopy(BINDINGS)
        bad["applicability"] = {"OMEGA-999": ["SN-CORE-OMEGAPRIME"]}
        self.assertTrue(gen.validate_bindings(bad, CATALOGUE, REGISTRY))

    def test_host_depends_on_every_capability(self):
        host = next(n for n in REGISTRY["nodes"] if n["id"] == BINDINGS["host"]["node"])
        self.assertEqual(
            len(gen.applicable_capabilities(BINDINGS, CATALOGUE, host)), len(CATALOGUE)
        )

    def test_uncertified_capability_fails_supernode_omega_dimension(self):
        matrix_spec = importlib.util.spec_from_file_location(
            "supernode_cert_j",
            ROOT / "Scripts" / "build_supernode_certification_matrix.py",
        )
        matrix = importlib.util.module_from_spec(matrix_spec)
        matrix_spec.loader.exec_module(matrix)
        node = next(n for n in REGISTRY["nodes"] if n["id"] == "SN-CORE-KOREORACLE")
        self.assertEqual(
            matrix.evaluate(node, omega_uncertified=1)["Omega"], matrix.FAIL
        )
        self.assertGreater(gen.uncertified_by_node(REGISTRY)["SN-CORE-KOREORACLE"], 0)

    def test_bindings_grant_no_financial_capability(self):
        text = gen.DEFAULT_BINDINGS.read_text(encoding="utf-8")
        for cap in gen.registry_validator.FINANCIAL_CAPS:
            self.assertNotIn(cap, text)
