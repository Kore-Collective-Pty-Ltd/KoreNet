"""Offline Eswatini task-input contract tests (no bank/cloud access)."""

import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eswatini_rollout_task_input", ROOT / "Scripts/eswatini_rollout_task_input.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
PREFLIGHT_SPEC = importlib.util.spec_from_file_location(
    "usettl_route_preflight", ROOT / "Scripts/usettl_route_preflight.py"
)
PREFLIGHT = importlib.util.module_from_spec(PREFLIGHT_SPEC)
PREFLIGHT_SPEC.loader.exec_module(PREFLIGHT)


class EswatiniTaskInputTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(
            (ROOT / "config/onboarding/eswatini-task-input.v1.json").read_text(
                encoding="utf-8"
            )
        )

    def test_all_institutions_all_nine_phases(self):
        result = MODULE.expand_tasks(self.manifest)
        self.assertEqual(result["generatedTaskCount"], 54)
        self.assertEqual(len({t["institutionId"] for t in result["tasks"]}), 6)
        self.assertEqual(len({t["taskId"] for t in result["tasks"]}), 54)
        self.assertTrue(all(t["status"] == "BLOCKED_EVIDENCE_REQUIRED"
                            for t in result["tasks"]))
        self.assertTrue(all(t["taskSubmissionStatus"] == "NOT_SUBMITTED"
                            for t in result["tasks"]))
        self.assertTrue(all(not t["authorizedToExecute"] and not t["mayMoveMoney"]
                            and not t["mayIssueFiat"] for t in result["tasks"]))

    def test_dependencies_maintain_institution_boundary(self):
        tasks = MODULE.expand_tasks(self.manifest)["tasks"]
        ids = {t["taskId"]: t for t in tasks}
        for task in tasks:
            for predecessor in task["dependencies"]:
                self.assertEqual(ids[predecessor]["institutionId"],
                                 task["institutionId"])

    def test_no_central_bank_route_is_created(self):
        result = MODULE.route_inputs(self.manifest)
        self.assertEqual(len(result["routes"]), 20)
        self.assertTrue(all(r["institutionId"] != "SZ-CBE-SWAZSZMB"
                            for r in result["routes"]))
        self.assertTrue(all(r["input"]["evidence"] == {}
                            for r in result["routes"]))

    def test_existing_route_preflight_blocks_all_candidate_routes(self):
        for entry in MODULE.route_inputs(self.manifest)["routes"]:
            result = PREFLIGHT.evaluate(entry["runbookId"], entry["input"])
            self.assertEqual(result["status"], "BLOCKED")
            self.assertFalse(result["activationPerformed"])
            self.assertTrue(result["missingEvidence"])

    def test_live_activation_flag_is_rejected(self):
        self.manifest["productionActivationAuthorized"] = True
        with self.assertRaises(ValueError):
            MODULE.expand_tasks(self.manifest)

    def test_submitted_tasks_flag_is_rejected(self):
        self.manifest["tasksAreNotSubmitted"] = False
        with self.assertRaises(ValueError):
            MODULE.expand_tasks(self.manifest)

    def test_missing_phase_rejected(self):
        self.manifest["taskPhases"].pop()
        with self.assertRaises(ValueError):
            MODULE.expand_tasks(self.manifest)

    def test_unknown_institution_rejected(self):
        with self.assertRaises(ValueError):
            MODULE.expand_tasks(self.manifest, "SZ-UNKNOWN")


if __name__ == "__main__":
    unittest.main()
