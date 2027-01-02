"""Regression tests for the read-only factory reconciliation compiler."""

import copy
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "korefactory_nexus",
    Path(__file__).resolve().parents[1] / "Scripts" / "korefactory_nexus.py",
)
n = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n)


def fixture():
    source = [
        {
            "id": f"e{i}",
            "path": f"source/{i}.py",
            "blobSha": "a" * 40,
            "runtimeStatus": "UNVERIFIED",
        }
        for i in range(8)
    ]
    reuse = [
        {"path": f"reuse/{i}.py", "blobSha": "a" * 40, "runtimeStatus": "UNVERIFIED"}
        for i in range(4)
    ]
    targets = [
        {
            "name": name,
            "priority": "P0" if i < 12 else "P1" if i < 25 else "P2",
            "candidateEvidenceIds": ["e0"],
            "status": "RECONCILIATION_REQUIRED",
        }
        for i, name in enumerate(n.CANDIDATES)
    ]
    mids = [f"{n.CAMPAIGN}-M{i:02}" for i in range(1, 11)]
    missions = [
        {
            "missionId": mid,
            "title": f"Mission {i}",
            "acceptanceEvidence": "Reviewed tests",
            "dependencies": mids[i - 1 : i] if i else [],
            "status": "PLANNED",
            "workerBinding": None,
            "receipts": [],
        }
        for i, mid in enumerate(mids)
    ]
    plan = {
        "kind": "PREPARED_CAMPAIGN_PLAN_NOT_RUNTIME_API_PAYLOAD",
        "campaignId": n.CAMPAIGN,
        "version": "1.0.0",
        "status": "PLANNED",
        "runtimeBinding": None,
        "sourceEvidence": source,
        "reuseReferences": reuse,
        "targets": targets,
        "missions": missions,
    }
    families = {
        "familyCount": 100,
        "families": [
            {"familyId": f"F{i:02}", "familyName": f"Family {i}"} for i in range(1, 101)
        ],
    }
    return plan, families


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.plan, self.families = fixture()

    def report(self, observed=None, blob=None):
        return n.reconcile(
            self.plan,
            self.families,
            blob or (lambda _: "a" * 40),
            "b" * 40,
            "test-requester",
            "test-owner",
            observed,
        )

    def test_counts_order_and_determinism(self):
        report = self.report()
        self.assertEqual(report, self.report())
        self.assertEqual(len(report["capabilities"]), 32)
        self.assertEqual(len(report["sourceEvidence"]), 12)
        self.assertEqual(len(report["existingOmegaPrimeSource"]), 7)
        seen = set()
        for row in report["missionReviewOrder"]:
            self.assertTrue(set(row["dependencies"]) <= seen)
            seen.add(row["missionId"])
        self.assertEqual(len(seen), 10)
        digest = report.pop("reportSha256")
        self.assertEqual(digest, n.digest(report))

    def test_no_activation_or_approval(self):
        report = self.report()
        self.assertFalse(report["publicationAuthorized"])
        self.assertEqual(report["runtimeStatus"], "UNVERIFIED")
        for row in report["missionReviewOrder"]:
            proposal = row["proposedRegistration"]
            self.assertFalse(row["submissionAuthorized"])
            self.assertEqual(row["registryObservation"], "NOT_CHECKED")
            for key in (
                "approvedBy",
                "approvalReference",
                "assignedAgent",
                "executionStatus",
                "workType",
            ):
                self.assertNotIn(key, proposal)

    def test_source_drift_fails_closed(self):
        with self.assertRaisesRegex(n.InvalidInventory, "source drift"):
            self.report(blob=lambda _: "c" * 40)

    def test_unknown_family_fails_closed(self):
        self.families["families"].pop()
        with self.assertRaises(n.InvalidInventory):
            self.report()

    def test_duplicate_capability_fails_closed(self):
        self.plan["targets"].append(copy.deepcopy(self.plan["targets"][0]))
        with self.assertRaisesRegex(n.InvalidInventory, "duplicate"):
            self.report()

    def test_unknown_evidence_fails_closed(self):
        self.plan["targets"][0]["candidateEvidenceIds"] = ["missing"]
        with self.assertRaisesRegex(n.InvalidInventory, "unknown evidence"):
            self.report()

    def test_dependency_cycle_fails_closed(self):
        self.plan["missions"][0]["dependencies"] = [
            self.plan["missions"][-1]["missionId"]
        ]
        with self.assertRaisesRegex(n.InvalidInventory, "cycle"):
            self.report()

    def test_missing_dependency_fails_closed(self):
        self.plan["missions"][1]["dependencies"] = ["not-a-mission"]
        with self.assertRaisesRegex(n.InvalidInventory, "unknown dependency"):
            self.report()

    def test_existing_mission_not_reproposed(self):
        mission = self.plan["missions"][0]
        snapshot = {
            "missions": [
                {
                    "missionId": mission["missionId"],
                    "programId": n.CAMPAIGN,
                    "missionName": mission["title"],
                    "executionStatus": "EXECUTING",
                }
            ]
        }
        report = self.report(snapshot)
        item = report["missionReviewOrder"][0]
        self.assertIsNone(item["proposedRegistration"])
        self.assertEqual(item["observedExecutionStatus"], "EXECUTING")
        self.assertEqual(report["registrySnapshotStatus"], "OPERATOR_EXPORT_UNVERIFIED")
        self.assertEqual(report["runtimeStatus"], "UNVERIFIED")

    def test_conflicting_registry_id(self):
        key = self.plan["missions"][0]["missionId"]
        report = self.report(
            {
                "missions": [
                    {"missionId": key, "programId": "OTHER", "missionName": "Other"}
                ]
            }
        )
        self.assertEqual(report["registryConflicts"], [key])
        self.assertIsNone(report["missionReviewOrder"][0]["proposedRegistration"])

    def test_duplicate_snapshot_id_fails_closed(self):
        record = {"missionId": self.plan["missions"][0]["missionId"]}
        with self.assertRaisesRegex(n.InvalidInventory, "duplicate"):
            self.report({"missions": [record, record]})

    def test_runtime_binding_or_receipt_rejected(self):
        self.plan["missions"][0]["receipts"] = ["unsupported"]
        with self.assertRaisesRegex(n.InvalidInventory, "planning-only"):
            self.report()

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaisesRegex(n.InvalidInventory, "duplicate JSON"):
            n.parse_json(b'{"key":1,"key":2}')

    def test_unsafe_path_rejected(self):
        self.plan["sourceEvidence"][0]["path"] = "../outside"
        with self.assertRaises(n.InvalidInventory):
            self.report()


class GitSnapshotTests(unittest.TestCase):
    def test_reads_committed_blob_not_worktree_and_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return (
                    subprocess.run(
                        ["git", "-C", tmp, *args], check=True, capture_output=True
                    )
                    .stdout.decode()
                    .strip()
                )

            git("init", "-q")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "user.name", "Fixture")
            (root / "file.json").write_text('{"value":1}')
            (root / "link").symlink_to("file.json")
            git("add", ".")
            git("commit", "-qm", "fixture")
            snap = n.GitSnapshot(root)
            sha = git("rev-parse", "HEAD:file.json")
            (root / "file.json").write_text('{"value":2}')
            self.assertEqual(snap.blob("file.json"), sha)
            self.assertEqual(snap.json("file.json"), {"value": 1})
            for path in ("link", "../other", "missing"):
                with self.assertRaises(n.InvalidInventory):
                    snap.blob(path)
            with self.assertRaises(n.InvalidInventory):
                n.GitSnapshot(root, "--help")


if __name__ == "__main__":
    unittest.main()
