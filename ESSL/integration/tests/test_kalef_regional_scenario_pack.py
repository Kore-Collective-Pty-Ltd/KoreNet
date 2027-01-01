"""Regional fixture regressions for the actual ESSL/ALIE/RCE and K-ALEF path."""

import copy
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from regional_scenario_pack import ENGINES, REGIONS, build_request  # noqa: E402
from scenario_runtime import (  # noqa: E402
    PROFILES,
    EvaluationError,
    Scope,
    build_manifest,
    evaluate,
    run_scenario,
)


def fixture_scope(request):
    scope = request["scope"]
    return Scope(scope["profile"], scope["tenantId"], scope["compartmentId"])


class RegionalScenarioPackTests(unittest.TestCase):
    def assert_simulation_receipt(self, region, engine, profile, driver=None):
        request = build_request(region, engine, profile)
        scope = fixture_scope(request)
        self.assertEqual(request, build_request(region, engine, profile))
        bundle = run_scenario(request, scope, alie_driver=driver)
        self.assertEqual(bundle, run_scenario(request, scope, alie_driver=driver))
        self.assertEqual(bundle["scope"], scope.as_dict())
        self.assertEqual(bundle["classification"], "SIMULATED")
        self.assertEqual(len(bundle["holdout"]), 3)
        receipt = evaluate(build_manifest(bundle, scope), scope)
        self.assertEqual(receipt["classification"], "SIMULATED")
        self.assertEqual(receipt["status"], "SIMULATION_REVIEW_ONLY")
        self.assertFalse(receipt["productionPromotionAllowed"])
        self.assertFalse(receipt["externalSubmissionAllowed"])
        self.assertFalse(receipt["independentlyVerified"])
        self.assertFalse(receipt["holdoutIndependenceVerified"])
        return receipt

    def test_all_regions_and_profiles_essl_rce(self):
        for region in REGIONS:
            for engine in ("ESSL", "RCE"):
                for profile in sorted(PROFILES):
                    with self.subTest(region=region, engine=engine, profile=profile):
                        self.assert_simulation_receipt(region, engine, profile)

    def test_region_and_scope_are_distinct(self):
        for engine in ("ESSL", "RCE"):
            with self.subTest(engine=engine):
                receipts = [
                    self.assert_simulation_receipt(region, engine, "standalone")
                    for region in REGIONS
                ]
                for key in ("scenarioVersion", "datasetDigest", "receiptDigest"):
                    self.assertEqual(len({r[key] for r in receipts}), len(REGIONS))

    def test_rejected_live_and_cross_scope_requests(self):
        for region in REGIONS:
            request = build_request(region, "ESSL")
            scope = fixture_scope(request)
            for key, value in (
                ("classification", "LIVE"),
                (
                    "scope",
                    {
                        "profile": "saas",
                        "tenantId": "foreign",
                        "compartmentId": "foreign",
                    },
                ),
            ):
                with self.subTest(region=region, field=key):
                    altered = copy.deepcopy(request)
                    altered[key] = value
                    with self.assertRaises(EvaluationError):
                        run_scenario(altered, scope)

    def test_invalid_pack_identifiers_are_rejected(self):
        for args in (
            ("unknown", "ESSL", "standalone"),
            ("za-banking", "UNKNOWN", "standalone"),
            ("nl-banking", "RCE", "production"),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                build_request(*args)

    def test_alie_never_substitutes_for_native_driver(self):
        for region in REGIONS:
            request = build_request(region, "ALIE")
            with self.subTest(region=region), self.assertRaises(EvaluationError):
                run_scenario(request, fixture_scope(request))

    @unittest.skipUnless(
        os.getenv("ESSL_TEST_ALIE_DRIVER"), "native driver built in CI"
    )
    def test_native_alie_all_regions_profiles(self):
        driver = Path(os.environ["ESSL_TEST_ALIE_DRIVER"])
        for region in REGIONS:
            for profile in sorted(PROFILES):
                with self.subTest(region=region, profile=profile):
                    self.assert_simulation_receipt(region, "ALIE", profile, driver)

    def test_requests_are_fresh_objects(self):
        for region in REGIONS:
            for engine in ENGINES:
                request = build_request(region, engine)
                request["holdout"].clear()
                self.assertEqual(len(build_request(region, engine)["holdout"]), 3)


if __name__ == "__main__":
    unittest.main()
