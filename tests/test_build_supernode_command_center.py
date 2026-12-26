"""Unit tests for the Sentinel OmniView SuperNode Command Center snapshot (Workstream K)."""

import copy
import hashlib
import importlib.util
import json
import re
import tempfile
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "build_supernode_command_center.py"
spec = importlib.util.spec_from_file_location("supernode_command_center", SCRIPT)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

REGISTRY_PATH = cc.registry_validator.DEFAULT_REGISTRY
REGISTRY = cc.registry_validator._load(REGISTRY_PATH)
SHA = hashlib.sha256(REGISTRY_PATH.read_bytes()).hexdigest()


def _build(registry=REGISTRY):
    return cc.build(copy.deepcopy(registry), SHA, None)


class CommandCenterSnapshotTests(TestCase):
    def test_snapshot_is_read_only_and_records_provenance(self):
        snap = _build()
        self.assertEqual(snap["schema"], "korenet.supernode-command-center/v1")
        self.assertEqual(snap["mode"], "READ_ONLY")
        self.assertEqual(snap["controls"]["mutatingControls"], [])
        self.assertFalse(snap["controls"]["approvalsRecordedInConsole"])
        self.assertEqual(snap["source"]["registrySha256"], SHA)

    def test_certification_matches_canonical_matrix(self):
        snap = _build()
        matrix = cc.matrix_gen.build(copy.deepcopy(REGISTRY))
        self.assertEqual(snap["dimensions"], matrix["dimensions"])
        self.assertEqual(
            snap["summary"]["byCertification"], matrix["summary"]["byCertification"]
        )
        for view, row in zip(snap["nodes"], matrix["nodes"]):
            self.assertEqual(view["id"], row["id"])
            self.assertEqual(view["dimensions"], row["dimensions"])
            self.assertEqual(view["certification"], row["certification"])

    def test_committed_matrix_agrees_with_snapshot(self):
        committed = json.loads(cc.matrix_gen.JSON_OUT.read_text(encoding="utf-8"))
        snap = _build()
        self.assertEqual(
            {n["id"]: n["certification"] for n in committed["nodes"]},
            {n["id"]: n["certification"] for n in snap["nodes"]},
        )

    def test_nothing_is_approved_or_verified_without_evidence(self):
        snap = _build()
        self.assertNotIn("APPROVED", snap["summary"]["byApprovalState"])
        self.assertEqual(snap["summary"]["externalIdentitiesVerified"], 0)
        benjii = next(
            n for n in snap["nodes"] if n["id"] == "SN-AI-GENERAL-BENJII-EXTERNAL"
        )
        self.assertFalse(benjii["externalIdentity"]["verified"])
        self.assertTrue(benjii["blockers"])

    def test_every_blocker_is_grouped_under_its_owner(self):
        snap = _build()
        grouped = sorted(
            (item["node"], owner["owner"], item["requirement"])
            for owner in snap["blockersByOwner"]
            for item in owner["items"]
        )
        expected = sorted(
            (n["id"], b["owner"], cc._redact(b["requirement"]))
            for n in REGISTRY["nodes"]
            for b in n.get("blockers") or []
        )
        self.assertEqual(grouped, expected)
        self.assertEqual(snap["summary"]["openBlockers"], len(expected))

    def test_dimension_coverage_counts_every_node(self):
        snap = _build()
        for row in snap["dimensionCoverage"]:
            self.assertEqual(
                sum(row[v] for v in cc.CELL_VALUES), len(snap["nodes"]), row
            )

    def test_approval_state_requires_operator_evidence(self):
        reg = copy.deepcopy(REGISTRY)
        node = next(n for n in reg["nodes"] if n["id"] == "SN-CORE-OMNIVIEW")
        node["blockers"] = []
        approval = next(a for a in _build(reg)["approvals"] if a["node"] == node["id"])
        self.assertNotEqual(approval["state"], "APPROVED")
        kinds = {o["evidenceKind"] for o in approval["outstandingApprovals"]}
        self.assertEqual(kinds, {"GOVERNANCE_APPROVAL", "PRODUCTION_ACCEPTANCE"})
        governance = next(
            o
            for o in approval["outstandingApprovals"]
            if o["dimension"] == "Governance"
        )
        self.assertEqual(governance["acceptedAuthorities"], ["OPERATOR"])

    def test_output_is_deterministic(self):
        self.assertEqual(
            cc.render(REGISTRY_PATH, "abc"), cc.render(REGISTRY_PATH, "abc")
        )

    def test_check_mode_detects_stale_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "snapshot.json"
            self.assertEqual(cc.main(["--check", "--out", str(out)]), 1)
            self.assertEqual(cc.main(["--out", str(out)]), 0)
            self.assertEqual(cc.main(["--check", "--out", str(out)]), 0)
            out.write_text("{}\n", encoding="utf-8")
            self.assertEqual(cc.main(["--check", "--out", str(out)]), 1)

    def test_invalid_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "registry.yaml"
            bad.write_text("schema: wrong\nnodes: []\n", encoding="utf-8")
            out = Path(tmp) / "snapshot.json"
            self.assertEqual(cc.main(["--registry", str(bad), "--out", str(out)]), 1)
            self.assertFalse(out.exists())

    def test_omega_topology_covers_every_supernode_without_inventing_control_planes(
        self,
    ):
        snap = _build()
        topology = snap["omegaTopology"]
        self.assertEqual(topology["schema"], "korenet.omega-topology/v1")
        self.assertEqual(
            topology["evidenceMode"], "BUILD_TIME_DECLARED_AND_SOURCE_EVIDENCE_ONLY"
        )
        planes = {p["id"]: p for p in topology["superPlanes"]}
        self.assertEqual({"SUPER01", "SUPER02", "SUPER03"}, set(planes))
        self.assertNotIn("UNMAPPED", planes)
        self.assertEqual(
            sum(p["nodeCount"] for p in planes.values()), len(snap["nodes"])
        )
        for plane in planes.values():
            self.assertIn("DERIVED_PRESENTATION", plane["evidenceState"])
            self.assertIn("NOT_A_REGISTERED_CONTROL_PLANE", plane["evidenceState"])

    def test_node_desk_topology_is_runbook_evidence_not_runtime_assertion(self):
        node_desk = _build()["omegaTopology"]["nodeDesk"]
        self.assertEqual(node_desk["runbookId"], "RB-RTN-GLOBAL-DESKS-001")
        self.assertEqual(node_desk["deskCount"], 33)
        self.assertEqual(node_desk["usettl"]["memberCount"], 80)
        self.assertEqual(node_desk["contract"]["movesMoney"], False)
        self.assertEqual(node_desk["contract"]["submitsBankInstructions"], False)
        self.assertIn("RUNTIME_NOT_PROBED", node_desk["evidenceState"])
        self.assertTrue(
            all("NOT_RUNTIME_PROBED" in d["evidenceState"] for d in node_desk["desks"])
        )

    def test_kutg_topology_reflects_canonical_source_state_machines(self):
        kutg = _build()["omegaTopology"]["kutg"]
        self.assertTrue(kutg["canonicalIdentity"]["sourcePresent"])
        self.assertEqual(kutg["canonicalIdentity"]["aliasCount"], 21)
        self.assertEqual(kutg["finality"]["stateCount"], 18)
        self.assertEqual(kutg["finality"]["terminalState"], "IrrevocablyFinal")
        self.assertEqual(kutg["settlementStateMachine"]["stateCount"], 7)
        self.assertEqual(
            kutg["settlementStateMachine"]["terminalStates"], ["Settled", "Failed"]
        )
        self.assertTrue(kutg["settlementStateMachine"]["invalidTransitionRejected"])
        self.assertTrue(kutg["finality"]["internalEvidenceNeverFinal"])
        self.assertGreaterEqual(kutg["iso20022"]["modulePathCount"], 1)
        self.assertTrue(kutg["nodeDeskVerification"]["sourcePresent"])

    def test_settlement_connectors_are_declarative_and_quant_is_fail_closed(self):
        connectors = _build()["omegaTopology"]["settlementConnectors"]
        self.assertEqual(connectors["authority"]["executionStage"], "DECLARATION_ONLY")
        self.assertEqual(connectors["bankInstallExamples"]["count"], 17)
        quant = connectors["rails"]["quant"]
        self.assertEqual(quant["status"], "FEATURE_FLAGGED_DISABLED")
        self.assertFalse(quant["enabled"])
        self.assertEqual(quant["executionAuthority"], "NONE")
        self.assertFalse(quant["movesMoney"])
        self.assertEqual(quant["evidenceState"], "FEATURE_FLAGGED_DISABLED_FAIL_CLOSED")
        self.assertIn(
            "NOT_AVAILABLE", connectors["rails"]["tokenizedDeposits"]["evidenceState"]
        )
        self.assertIn(
            "NOT_AVAILABLE",
            connectors["rails"]["eligibleDigitalAssets"]["evidenceState"],
        )
        self.assertTrue(
            all(
                c["verificationState"]
                == "DECLARED_CONFIG_UNVERIFIED_NOT_LIVE_CONNECTIVITY"
                for c in connectors["bankInstallExamples"]["connectors"]
            )
        )

    def test_genesis_topology_is_declared_authority_not_runtime_proof(self):
        genesis = _build()["omegaTopology"]["genesisBlock07"]
        self.assertEqual(
            genesis["evidenceState"], "DECLARED_AUTHORITY_NOT_RUNTIME_PROOF"
        )
        self.assertEqual(genesis["executionStage"], "DECLARATION_ONLY")
        self.assertTrue(genesis["moduleSourcePresent"])
        self.assertTrue(genesis["genesis"]["canFinalise"])
        self.assertGreater(genesis["universalSettlement"]["finalisationGateCount"], 0)

    def test_account_numbers_are_masked(self):
        text = json.dumps(_build(), ensure_ascii=False)
        self.assertIsNone(re.search(r"\d{6,}", text.replace(SHA, "")))
        self.assertEqual(
            cc._redact("STMT-63002389385"), "STMT-\u2022\u2022\u2022\u20229385"
        )
        self.assertEqual(cc._redact("7 pending accounts"), "7 pending accounts")
