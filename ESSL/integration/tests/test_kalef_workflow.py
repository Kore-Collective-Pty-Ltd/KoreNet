import copy
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kalef_evaluation import (  # noqa: E402
    ENGINES,
    PROFILES,
    EvaluationError,
    Scope,
    evaluate,
)
from kalef_workflow import BRIDGE, ReviewJournal, build_manifest  # noqa: E402

EXAMPLE = ROOT / "examples" / "kalef-paired-artifacts.json"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.bundle = json.loads(EXAMPLE.read_text())
        self.scope = Scope("standalone", "synthetic-bank-lab", "za-banking")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "reviews.sqlite"

    def journal(self):
        return ReviewJournal(self.path, self.scope)

    def approved(self):
        journal = self.journal()
        initial = journal.ingest(self.bundle)
        digest = initial["receipt"]["receiptDigest"]
        journal.decide(digest, "local-operator", "APPROVE_LOCAL_REVIEW")
        return journal, digest

    def test_artifacts_derive_evidence_and_metrics(self):
        manifest = build_manifest(self.bundle, self.scope)
        receipt = evaluate(manifest, self.scope)
        self.assertEqual(receipt["decision"], "CANDIDATE_IMPROVEMENT")
        self.assertEqual(receipt["metrics"][0]["signedDelta"], "0.04")
        self.assertNotEqual(
            manifest["baseline"]["evidenceDigest"],
            manifest["candidate"]["evidenceDigest"],
        )
        changed = copy.deepcopy(self.bundle)
        changed["holdout"][0]["features"]["outflowRate"] = "0.16"
        self.assertNotEqual(
            build_manifest(changed, self.scope)["datasetDigest"],
            manifest["datasetDigest"],
        )
        transformed = copy.deepcopy(self.bundle)
        transformed["candidate"]["caseResults"].reverse()
        transformed["baseline"]["caseResults"].reverse()
        transformed["holdout"].reverse()
        self.assertEqual(build_manifest(transformed, self.scope), manifest)

    def test_partial_duplicate_or_unmatched_cases_denied(self):
        variants = []
        bad = copy.deepcopy(self.bundle)
        bad["candidate"]["caseResults"].pop()
        variants.append(bad)
        bad = copy.deepcopy(self.bundle)
        bad["candidate"]["caseResults"][1]["caseId"] = "outflow-shock"
        variants.append(bad)
        bad = copy.deepcopy(self.bundle)
        bad["baseline"]["caseResults"][0]["metrics"].pop("recovery-score")
        variants.append(bad)
        bad = copy.deepcopy(self.bundle)
        bad["holdout"][0]["features"]["rawCustomer"] = "not-a-number"
        variants.append(bad)
        for data in variants:
            with self.assertRaises(EvaluationError):
                build_manifest(data, self.scope)

    def test_all_engines_and_profiles(self):
        for profile in PROFILES:
            for engine in ENGINES:
                data = copy.deepcopy(self.bundle)
                data["engine"] = engine
                data["scope"]["profile"] = profile
                scope = Scope(profile, self.scope.tenant_id, self.scope.compartment_id)
                manifest = build_manifest(data, scope)
                self.assertEqual(evaluate(manifest, scope)["engine"], engine)
                journal = ReviewJournal(
                    Path(self.temp.name) / f"{profile}-{engine}.sqlite", scope
                )
                digest = journal.ingest(data)["receipt"]["receiptDigest"]
                journal.decide(digest, "test-local-reviewer", "APPROVE_LOCAL_REVIEW")
                recorded = journal.record(digest)
                self.assertEqual(recorded["state"], "LOCAL_REVIEW_RECORDED")
                self.assertEqual(recorded["localFeedback"]["verifiedPositive"], 0)
                self.assertFalse(recorded["localFeedback"]["externalSubmissionAllowed"])

    def test_case_regression_cannot_be_hidden_by_improved_mean(self):
        data = copy.deepcopy(self.bundle)
        data["candidate"]["caseResults"][0]["metrics"]["buffer-breach-rate"] = "0.18"
        data["candidate"]["caseResults"][1]["metrics"]["buffer-breach-rate"] = "0"
        receipt = evaluate(build_manifest(data, self.scope), self.scope)
        results = {
            metric["metricId"]: metric["status"] for metric in receipt["metrics"]
        }
        self.assertEqual(results["buffer-breach-rate"], "IMPROVEMENT")
        self.assertEqual(results["guard:buffer-breach-rate"], "REGRESSION")
        self.assertEqual(receipt["decision"], "REGRESSION")

    def test_journal_idempotency_and_scope_after_restart(self):
        created = self.journal().ingest(self.bundle)
        digest = created["receipt"]["receiptDigest"]
        retrieved = self.journal().ingest(self.bundle)
        self.assertEqual(retrieved, created)
        self.assertEqual(self.journal().get(digest), created)
        self.assertEqual(self.journal().status()["count"], 1)
        with self.assertRaises(EvaluationError):
            ReviewJournal(self.path, Scope("standalone", "other", "za-banking"))
        with self.assertRaises(EvaluationError):
            ReviewJournal(self.path, Scope("saas", "synthetic-bank-lab", "za-banking"))

    def test_requires_explicit_local_review_and_review_rejection_is_terminal(self):
        journal = self.journal()
        digest = journal.ingest(self.bundle)["receipt"]["receiptDigest"]
        with self.assertRaises(EvaluationError):
            journal.record(digest)
        rejected = journal.decide(digest, "local-operator", "REJECT")
        self.assertEqual(rejected["state"], "REJECTED")
        with self.assertRaises(EvaluationError):
            journal.record(digest)
        with self.assertRaises(EvaluationError):
            journal.decide(digest, "other", "APPROVE_LOCAL_REVIEW")

    def test_canonical_feedback_pipeline_and_idempotent_replay(self):
        journal, digest = self.approved()
        recorded = journal.record(digest)
        self.assertEqual(recorded["state"], "LOCAL_REVIEW_RECORDED")
        feedback = recorded["localFeedback"]
        self.assertEqual(feedback["canonicalFeedbackStatus"], "CLASSIFIED")
        self.assertEqual(feedback["sentiment"], "REQUIRES_REVIEW")
        self.assertEqual(feedback["verifiedPositive"], 0)
        self.assertEqual(feedback["outcomeCount"], 0)
        self.assertFalse(feedback["productionPromotionAllowed"])
        self.assertFalse(feedback["externalSubmissionAllowed"])
        self.assertIn("kalef.feedback.received", feedback["canonicalEventTypes"])
        self.assertEqual(len(recorded["history"]), 3)
        self.assertEqual(recorded, self.journal().record(digest))

    def test_bridge_failure_preserves_review_checkpoint(self):
        journal, digest = self.approved()
        with patch(
            "kalef_workflow.subprocess.run",
            side_effect=subprocess.TimeoutExpired("bridge", 1),
        ):
            with self.assertRaises(EvaluationError):
                journal.record(digest)
        self.assertEqual(self.journal().get(digest)["state"], "REVIEW_APPROVED_LOCAL")

    def test_corrupted_receipt_denied(self):
        journal, digest = self.approved()
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE evaluations SET receipt=? WHERE digest=?", ("{}", digest)
            )
        with self.assertRaises(EvaluationError):
            journal.record(digest)

    def test_canonical_bridge_denies_positive_or_tampered_feedback(self):
        journal, digest = self.approved()
        receipt = journal.get(digest)["receipt"]
        for key, value in [
            ("sentiment", "HELPFUL"),
            ("outcomeClass", "VERIFIED_SUCCESS"),
            ("submittedBy", "production-operator"),
        ]:
            altered = copy.deepcopy(receipt)
            altered["kalefReviewDraft"][key] = value
            response = subprocess.run(
                [sys.executable, str(BRIDGE)],
                input=json.dumps({"receipt": altered, "reviewer": "local-operator"}),
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(response.returncode, 0)

    def test_cli_round_trip(self):
        opts = [
            sys.executable,
            str(ROOT / "kalef_workflow.py"),
            "--journal",
            str(self.path),
            "--profile",
            "standalone",
            "--tenant",
            self.scope.tenant_id,
            "--compartment",
            self.scope.compartment_id,
        ]
        initial = json.loads(
            subprocess.check_output(opts + ["ingest", str(EXAMPLE)], text=True)
        )
        digest = initial["receipt"]["receiptDigest"]
        subprocess.check_call(
            opts
            + [
                "review",
                digest,
                "--reviewer",
                "operator",
                "--decision",
                "APPROVE_LOCAL_REVIEW",
            ],
            stdout=subprocess.DEVNULL,
        )
        result = json.loads(
            subprocess.check_output(opts + ["record", digest], text=True)
        )
        self.assertEqual(result["state"], "LOCAL_REVIEW_RECORDED")


if __name__ == "__main__":
    unittest.main()
