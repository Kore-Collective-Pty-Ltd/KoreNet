import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parents[1] / "services/kalef"))

from essl_artifacts import _json, build_manifest  # noqa: E402
from essl_bindings import EngineBinding  # noqa: E402
from essl_evaluation import (  # noqa: E402
    ENGINES,
    PROFILES,
    EvaluationError,
    Scope,
    evaluate,
)
from essl_worker import SqlInbox, configured_inbox, process_one  # noqa: E402

EXAMPLE = ROOT / "examples" / "kalef-paired-artifacts.json"


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("standalone", "synthetic-bank-lab", "za-banking")
        self.bundle = json.loads(EXAMPLE.read_text())

    def job(self, bundle=None, scope=None):
        bundle = bundle or self.bundle
        scope = scope or self.scope
        receipt = evaluate(build_manifest(bundle, scope), scope)
        return {
            "digest": receipt["receiptDigest"],
            "engine": bundle["engine"],
            "bundle": _json(bundle),
            "attempts": 1,
            "leaseToken": "b-test-lease",
            "reviewerRef": "sql:" + "a" * 64,
        }

    def inbox(self, job):
        inbox = MagicMock(scope=self.scope)
        inbox.scope = self.scope
        inbox.claim.return_value = job
        if job is not None:
            inbox.finish.return_value = {"digest": job["digest"], "state": "RECORDED"}
        return inbox

    def test_every_engine_scope_uses_canonical_neutral_review(self):
        for profile in sorted(PROFILES):
            for engine in sorted(ENGINES):
                with self.subTest(profile=profile, engine=engine):
                    bundle = copy.deepcopy(self.bundle)
                    bundle["engine"] = engine
                    bundle["scope"]["profile"] = profile
                    scope = Scope(
                        profile, self.scope.tenant_id, self.scope.compartment_id
                    )
                    job = self.job(bundle, scope)
                    inbox = self.inbox(job)
                    inbox.scope = scope
                    self.assertEqual(process_one(inbox)["status"], "RECORDED")
                    result = inbox.finish.call_args.kwargs["result"]
                    self.assertEqual(result["engine"], engine)
                    self.assertEqual(result["scope"], scope.as_dict())
                    self.assertFalse(result["productionPromotionAllowed"])
                    self.assertFalse(result["externalSubmissionAllowed"])
                    self.assertFalse(result["independentlyVerified"])
                    self.assertEqual(
                        result["canonicalPreview"]["sentiment"], "REQUIRES_REVIEW"
                    )
                    self.assertEqual(result["canonicalPreview"]["outcomeCount"], 0)

    def test_no_claim_no_write(self):
        inbox = self.inbox(None)
        self.assertEqual(process_one(inbox), {"status": "IDLE"})
        inbox.finish.assert_not_called()

    def test_invalid_claims_never_reach_canonical_pipeline(self):
        variants = (
            {"digest": "sha256:" + "f" * 64},
            {"engine": "RCE"},
            {"reviewerRef": "asserted-operator"},
            {"bundle": '{"engine":"ALIE","engine":"RCE"}'},
            {"bundle": _json({**self.bundle, "classification": "LIVE"})},
            {
                "bundle": _json(
                    {
                        **self.bundle,
                        "scope": {**self.bundle["scope"], "tenantId": "other"},
                    }
                )
            },
        )
        for variant in variants:
            with (
                self.subTest(variant=variant),
                patch("essl_worker.record_neutral_review") as bridge,
            ):
                job = {**self.job(), **variant}
                inbox = self.inbox(job)
                inbox.finish.return_value = {
                    "digest": job["digest"],
                    "state": "DEAD_LETTER",
                }
                self.assertEqual(process_one(inbox)["status"], "DEAD_LETTER")
                inbox.finish.assert_called_once_with(job, failure="INVALID_ARTIFACT")
                bridge.assert_not_called()

    def test_bridge_exception_is_retryable_without_promoting(self):
        job = self.job()
        inbox = self.inbox(job)
        inbox.finish.return_value = {"digest": job["digest"], "state": "READY"}
        with patch("essl_worker.record_neutral_review", side_effect=RuntimeError):
            self.assertEqual(process_one(inbox)["status"], "READY")
        inbox.finish.assert_called_once_with(job, failure="RETRYABLE")

    def test_unknown_completion_is_not_resubmitted(self):
        job = self.job()
        inbox = self.inbox(job)
        inbox.finish.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            process_one(inbox)
        self.assertEqual(inbox.finish.call_count, 1)

    def test_unverified_result_is_not_reported_recorded(self):
        inbox = self.inbox(self.job())
        inbox.finish.return_value = {"state": "RECORDED", "digest": "wrong"}
        with self.assertRaises(RuntimeError):
            process_one(inbox)

    def test_sql_contract_uses_explicit_engine_and_scope(self):
        conn = MagicMock()
        cur = conn.cursor.return_value
        cur.description = [("digest",), ("state",)]
        cur.fetchone.return_value = ("accepted", "PENDING_REVIEW")
        inbox = SqlInbox(self.scope, connect=lambda: conn)
        self.assertEqual(
            EngineBinding("ALIE", inbox).submit(self.bundle)["state"], "PENDING_REVIEW"
        )
        args = cur.execute.call_args.args
        self.assertEqual(
            args[:5],
            (
                "EXEC kalef.essl_enqueue ?,?,?,?,?,?",
                "standalone",
                "synthetic-bank-lab",
                "za-banking",
                "ALIE",
            ),
        )
        self.assertEqual(args[5], self.job()["digest"])
        self.assertEqual(json.loads(args[6]), self.bundle)
        cur.execute.reset_mock()
        with self.assertRaises(EvaluationError):
            EngineBinding("RCE", inbox).submit(self.bundle)
        cur.execute.assert_not_called()

    def test_worker_disabled_default_and_fail_closed_on_missing_config(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(configured_inbox())
        with patch.dict(os.environ, {"KALEF_ESSL_WORKER_ENABLED": "1"}, clear=True):
            with self.assertRaises(RuntimeError):
                configured_inbox()
        with patch.dict(
            os.environ,
            {"KALEF_ESSL_WORKER_ENABLED": "1", "KALEF_REQUIRE_MSSQL": "1"},
            clear=True,
        ):
            with self.assertRaises(KeyError):
                configured_inbox()

    def test_explicit_review_and_status_bindings(self):
        conn = MagicMock()
        cur = conn.cursor.return_value
        cur.description = [("digest",), ("state",)]
        digest = self.job()["digest"]
        cur.fetchone.return_value = (digest, "READY")
        inbox = SqlInbox(self.scope, connect=lambda: conn)
        inbox.review("ALIE", digest, True)
        self.assertEqual(cur.execute.call_args.args[-3:], ("ALIE", digest, True))
        with self.assertRaises(EvaluationError):
            inbox.review("ALIE", digest, "APPROVE")
        inbox.status("ALIE", digest)
        self.assertEqual(cur.execute.call_args.args[-2:], ("ALIE", digest))


if __name__ == "__main__":
    unittest.main()
