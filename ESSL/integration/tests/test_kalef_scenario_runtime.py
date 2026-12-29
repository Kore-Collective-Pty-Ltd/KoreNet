import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parents[1] / "services/kalef"))

from essl_artifacts import _json, build_manifest  # noqa: E402
from essl_bindings import EngineBinding  # noqa: E402
from essl_evaluation import PROFILES, EvaluationError, Scope, evaluate  # noqa: E402
from essl_worker import SqlInbox, process_one  # noqa: E402
from scenario_runtime import run_scenario  # noqa: E402


class ScenarioRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("standalone", "synthetic-bank-lab", "za-banking")

    def request(self, engine):
        return json.loads(
            (ROOT / "examples" / f"za-banking-{engine.lower()}-run.json").read_text()
        )

    def assert_worker_path(self, bundle, scope):
        receipt = evaluate(build_manifest(bundle, scope), scope)
        job = {
            "digest": receipt["receiptDigest"],
            "engine": bundle["engine"],
            "bundle": _json(bundle),
            "attempts": 1,
            "leaseToken": "lease-fixture",
            "reviewerRef": "sql:" + "a" * 64,
        }
        # Test actual producer entry point and SQL arguments, not a real SQL identity.
        conn = MagicMock()
        cur = conn.cursor.return_value
        cur.description = [("digest",), ("state",)]
        cur.fetchone.return_value = (job["digest"], "PENDING_REVIEW")
        binding = EngineBinding(bundle["engine"], SqlInbox(scope, connect=lambda: conn))
        self.assertEqual(binding.submit(bundle)["digest"], job["digest"])
        self.assertEqual(json.loads(cur.execute.call_args.args[-1]), bundle)
        inbox = MagicMock()
        inbox.scope = scope
        inbox.claim.return_value = job
        inbox.finish.return_value = {"digest": job["digest"], "state": "RECORDED"}
        self.assertEqual(process_one(inbox)["status"], "RECORDED")
        preview = inbox.finish.call_args.kwargs["result"]
        self.assertEqual(preview["receiptDigest"], job["digest"])
        self.assertFalse(preview["productionPromotionAllowed"])

    def test_essl_rce_all_profiles_computed_and_submitted(self):
        for engine in ("ESSL", "RCE"):
            for profile in sorted(PROFILES):
                with self.subTest(engine=engine, profile=profile):
                    req = self.request(engine)
                    req["scope"]["profile"] = profile
                    scope = Scope(
                        profile, self.scope.tenant_id, self.scope.compartment_id
                    )
                    bundle = run_scenario(req, scope)
                    self.assertEqual(bundle, run_scenario(req, scope))
                    self.assertNotEqual(
                        bundle["baseline"]["caseResults"],
                        bundle["candidate"]["caseResults"],
                    )
                    self.assert_worker_path(bundle, scope)

    def test_essl_cross_lane_propagation_and_context_digest(self):
        req = self.request("ESSL")
        first = run_scenario(req, self.scope)
        changed = copy.deepcopy(req)
        changed["holdout"][0]["features"]["financialShock"] = "0.9"
        second = run_scenario(changed, self.scope)
        a = {r["caseId"]: r["metrics"] for r in first["baseline"]["caseResults"]}
        b = {r["caseId"]: r["metrics"] for r in second["baseline"]["caseResults"]}
        self.assertNotEqual(
            a["outflow"]["environmental-stress"], b["outflow"]["environmental-stress"]
        )
        changed = copy.deepcopy(req)
        changed["context"]["region"] = "NL"
        self.assertNotEqual(
            first["scenarioVersion"],
            run_scenario(changed, self.scope)["scenarioVersion"],
        )

    def test_fail_closed_for_scope_live_bad_features_and_budget(self):
        req = self.request("RCE")
        variants = []
        bad = copy.deepcopy(req)
        bad["classification"] = "LIVE"
        variants.append(bad)
        bad = copy.deepcopy(req)
        bad["scope"]["tenantId"] = "other"
        variants.append(bad)
        bad = copy.deepcopy(req)
        bad["holdout"][0]["features"]["financialWeight"] = "0.5"
        variants.append(bad)
        bad = copy.deepcopy(req)
        bad["candidate"]["controls"]["financial"] = "0.99"
        variants.append(bad)
        bad = copy.deepcopy(req)
        bad["holdout"][0]["features"]["accountNumber"] = "0.5"
        variants.append(bad)
        for bad in variants:
            with self.assertRaises(EvaluationError):
                run_scenario(bad, self.scope)

    def test_alie_requires_native_driver(self):
        with self.assertRaises(EvaluationError):
            run_scenario(self.request("ALIE"), self.scope)

    @unittest.skipUnless(
        os.getenv("ESSL_TEST_ALIE_DRIVER"), "native driver built in CI"
    )
    def test_native_alie_all_profiles(self):
        driver = Path(os.environ["ESSL_TEST_ALIE_DRIVER"])
        for profile in sorted(PROFILES):
            req = self.request("ALIE")
            req["scope"]["profile"] = profile
            scope = Scope(profile, self.scope.tenant_id, self.scope.compartment_id)
            bundle = run_scenario(req, scope, alie_driver=driver)
            self.assertEqual(bundle, run_scenario(req, scope, alie_driver=driver))
            baseline = {
                r["caseId"]: r["metrics"] for r in bundle["baseline"]["caseResults"]
            }
            candidate = {
                r["caseId"]: r["metrics"] for r in bundle["candidate"]["caseResults"]
            }
            # Native ALIE formula: peak base 0.20 + 0.80 * 0.95 * 0.10.
            self.assertEqual(baseline["outflow"]["probability-peak"], "0.276")
            self.assertEqual(candidate["outflow"]["probability-peak"], "0.256")
            self.assert_worker_path(bundle, scope)


if __name__ == "__main__":
    unittest.main()
