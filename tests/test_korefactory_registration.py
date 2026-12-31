"""Test deterministic registration review and fail-closed conflict handling."""
import importlib.util
import sys
import unittest
from pathlib import Path

from test_korefactory_nexus import fixture, n

sys.modules["korefactory_nexus"] = n
spec = importlib.util.spec_from_file_location(
    "korefactory_registration",
    Path(__file__).resolve().parents[1] / "Scripts" / "korefactory_registration.py",
)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        plan, families = fixture()
        self.report = n.reconcile(
            plan, families, lambda _: "a" * 40, "b" * 40, "requester", "owner"
        )
        self.rows = self.report["missionReviewOrder"]
        self.snapshot = {
            "program": None,
            "missions": {row["missionId"]: None for row in self.rows},
            "programMissionIds": [],
        }

    def prepare(self):
        return r.prepare(self.report, self.snapshot, "requester", "owner")

    def program(self):
        self.snapshot["program"] = {
            "programId": n.CAMPAIGN,
            "programName": r.PROGRAM_NAME,
            "description": r.PROGRAM_DESCRIPTION,
            "accountableOwner": "owner",
            "status": "ACTIVE",
        }

    def existing(self, row, status="PROPOSED"):
        mid = row["missionId"]
        self.snapshot["missions"][mid] = {
            **row["proposedRegistration"],
            "executionStatus": status,
            "dependencies": list(row["dependencies"]),
        }
        self.snapshot["programMissionIds"].append(mid)
        return self.snapshot["missions"][mid]

    def test_empty_registry_delta(self):
        result = self.prepare()
        self.assertEqual(result, self.prepare())
        ops = result["candidateOperations"]
        self.assertEqual(ops[0]["operation"], "PROPOSE_PROGRAM_CREATE")
        self.assertEqual(len(ops), 20)
        self.assertEqual(
            [op["body"]["missionId"] for op in ops[1:11]],
            [row["missionId"] for row in self.rows],
        )
        self.assertTrue(
            all(op["operation"] == "PROPOSE_DEPENDENCY_CREATE" for op in ops[11:])
        )
        self.assertFalse(result["submissionAuthorized"])
        self.assertEqual(result["snapshotTrust"], "OPERATOR_EXPORT_UNVERIFIED")
        digest = result.pop("bundleSha256")
        self.assertEqual(digest, n.digest(result))

    def test_exact_existing_registry_no_operations(self):
        self.program()
        for row in self.rows:
            self.existing(row, "COMPLETED")
        result = self.prepare()
        self.assertEqual(result["candidateOperations"], [])
        self.assertEqual(len(result["retainedMissionIds"]), 10)

    def test_partial_registry_does_not_recreate(self):
        self.program()
        self.existing(self.rows[0])
        result = self.prepare()
        self.assertEqual(len(result["candidateOperations"]), 18)
        self.assertEqual(result["retainedMissionIds"], [self.rows[0]["missionId"]])

    def test_partial_dependency_repair_only_for_proposed(self):
        self.program()
        self.existing(self.rows[0])
        record = self.existing(self.rows[1])
        record["dependencies"] = []
        self.assertEqual(len(self.prepare()["candidateOperations"]), 17)
        record["executionStatus"] = "EXECUTING"
        with self.assertRaisesRegex(n.InvalidInventory, "non-proposed"):
            self.prepare()

    def test_program_conflict_rejected(self):
        self.program()
        self.snapshot["program"]["accountableOwner"] = "different"
        with self.assertRaisesRegex(n.InvalidInventory, "no upsert"):
            self.prepare()

    def test_missing_observation_rejected(self):
        self.snapshot["missions"].pop(self.rows[0]["missionId"])
        with self.assertRaisesRegex(n.InvalidInventory, "every stable"):
            self.prepare()

    def test_unexpected_program_membership_rejected(self):
        self.snapshot["programMissionIds"] = ["unplanned"]
        with self.assertRaisesRegex(n.InvalidInventory, "membership"):
            self.prepare()

    def test_mission_conflict_rejected(self):
        self.program()
        record = self.existing(self.rows[0])
        record["accountableOwner"] = "other"
        with self.assertRaisesRegex(n.InvalidInventory, "identity"):
            self.prepare()

    def test_existing_dependency_conflict_rejected(self):
        self.program()
        record = self.existing(self.rows[0])
        record["dependencies"] = ["unknown"]
        with self.assertRaisesRegex(n.InvalidInventory, "dependency conflict"):
            self.prepare()

    def test_report_tampering_rejected(self):
        self.report["missionReviewOrder"][0]["proposedRegistration"]["missionName"] = (
            "Changed"
        )
        with self.assertRaisesRegex(n.InvalidInventory, "digest mismatch"):
            self.prepare()

    def test_requester_mismatch_rejected(self):
        with self.assertRaisesRegex(n.InvalidInventory, "invalid proposal"):
            r.prepare(self.report, self.snapshot, "other", "owner")


if __name__ == "__main__":
    unittest.main()
