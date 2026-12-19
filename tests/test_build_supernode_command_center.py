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

    def test_account_numbers_are_masked(self):
        text = json.dumps(_build(), ensure_ascii=False)
        self.assertIsNone(re.search(r"\d{6,}", text.replace(SHA, "")))
        self.assertEqual(
            cc._redact("STMT-63002389385"), "STMT-\u2022\u2022\u2022\u20229385"
        )
        self.assertEqual(cc._redact("7 pending accounts"), "7 pending accounts")
