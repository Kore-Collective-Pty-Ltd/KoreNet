import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "kalef_evaluation", ROOT / "kalef_evaluation.py"
)
kalef = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = kalef
SPEC.loader.exec_module(kalef)
EXAMPLE = ROOT / "examples" / "kalef-south-africa-banking.json"


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text())
        self.scope = kalef.Scope("standalone", "synthetic-bank-lab", "za-banking")

    def test_reproducible_positive_candidate_is_not_verified_outcome(self):
        first = kalef.evaluate(self.data, self.scope)
        self.assertEqual(first, kalef.evaluate(copy.deepcopy(self.data), self.scope))
        self.assertEqual(first["decision"], "CANDIDATE_IMPROVEMENT")
        self.assertEqual(first["metrics"][0]["signedDelta"], "0.04")
        self.assertFalse(first["independentlyVerified"])
        self.assertFalse(first["holdoutIndependenceVerified"])
        self.assertFalse(first["productionPromotionAllowed"])
        self.assertFalse(first["externalSubmissionAllowed"])
        draft = first["kalefReviewDraft"]
        self.assertEqual(draft["sentiment"], "REQUIRES_REVIEW")
        self.assertIsNone(draft["outcomeClass"])
        self.assertNotIn("agentId", draft)
        self.assertNotIn("submittedBy", draft)
        self.assertEqual(draft["evidenceRefs"], [first["receiptDigest"]])

    def test_metric_order_and_decimal_representation_are_canonical(self):
        modified = copy.deepcopy(self.data)
        modified["metrics"].reverse()
        modified["metrics"][0]["candidate"] = "0.8200"
        self.assertEqual(
            kalef.evaluate(self.data, self.scope), kalef.evaluate(modified, self.scope)
        )

    def test_callers_decimal_context_does_not_change_result(self):
        self.data["metrics"][0]["baseline"] = "100.12345678"
        self.data["metrics"][0]["candidate"] = "100.12345677"
        expected = kalef.evaluate(self.data, self.scope)
        with localcontext() as ctx:
            ctx.prec = 2
            self.assertEqual(expected, kalef.evaluate(self.data, self.scope))

    def test_any_regression_blocks_improvement(self):
        self.data["metrics"][0]["candidate"] = "0.14"
        self.assertEqual(
            kalef.evaluate(self.data, self.scope)["decision"], "REGRESSION"
        )

    def test_exact_threshold_and_tolerance(self):
        self.data["metrics"][0]["candidate"] = "0.10"
        self.data["metrics"][1]["candidate"] = "0.74"
        self.assertEqual(
            kalef.evaluate(self.data, self.scope)["decision"], "CANDIDATE_IMPROVEMENT"
        )
        self.data["metrics"][0]["candidate"] = "0.11"
        self.assertEqual(
            kalef.evaluate(self.data, self.scope)["decision"], "NO_MATERIAL_CHANGE"
        )

    def test_all_four_profiles_are_local_and_scoped(self):
        for profile in kalef.PROFILES:
            data = copy.deepcopy(self.data)
            data["scope"]["profile"] = profile
            receipt = kalef.evaluate(
                data, kalef.Scope(profile, "synthetic-bank-lab", "za-banking")
            )
            self.assertFalse(receipt["externalSubmissionAllowed"])
            self.assertFalse(receipt["productionPromotionAllowed"])

    def test_cross_tenant_compartment_profile_denied(self):
        for scope in [
            kalef.Scope("standalone", "other", "za-banking"),
            kalef.Scope("standalone", "synthetic-bank-lab", "other"),
            kalef.Scope("saas", "synthetic-bank-lab", "za-banking"),
        ]:
            with self.assertRaises(kalef.EvaluationError):
                kalef.evaluate(self.data, scope)

    def test_production_and_extra_authority_fields_denied(self):
        for key, value in [
            ("classification", "OBSERVED"),
            ("approvalRef", "forged"),
            ("productionPromotionAllowed", True),
            ("actor", "forged"),
        ]:
            data = copy.deepcopy(self.data)
            data[key] = value
            with self.assertRaises(kalef.EvaluationError):
                kalef.evaluate(data, self.scope)

    def test_non_holdout_duplicate_and_invalid_metrics_denied(self):
        for changes in [
            {"split": "training"},
            {"direction": []},
            {"candidate": "NaN"},
            {"candidate": 1.0},
            {"candidate": "1e9"},
            {"maxRegression": "-1"},
            {"minImprovement": "0"},
            {"minImprovement": "0.000000001"},
        ]:
            data = copy.deepcopy(self.data)
            data["metrics"][0].update(changes)
            with self.assertRaises(kalef.EvaluationError):
                kalef.evaluate(data, self.scope)
        self.data["metrics"].append(copy.deepcopy(self.data["metrics"][0]))
        with self.assertRaises(kalef.EvaluationError):
            kalef.evaluate(self.data, self.scope)

    def test_versions_evidence_and_shape_denied(self):
        for change in [
            {"version": "baseline-v1"},
            {"evidenceDigest": self.data["baseline"]["evidenceDigest"]},
            {"evidenceDigest": "fake"},
            {"extra": "payload"},
        ]:
            data = copy.deepcopy(self.data)
            data["candidate"].update(change)
            with self.assertRaises(kalef.EvaluationError):
                kalef.evaluate(data, self.scope)

    def test_duplicate_json_keys_and_size_bound(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "manifest.json"
            for raw in [b'{"scope":{}, "scope":{}}', b" " * (kalef.MAX_BYTES + 1)]:
                f.write_bytes(raw)
                with self.assertRaises(kalef.EvaluationError):
                    kalef.load_manifest(f)

    def test_cli_offline(self):
        command = [
            sys.executable,
            str(ROOT / "kalef_evaluation.py"),
            str(EXAMPLE),
            "--profile",
            "standalone",
            "--tenant",
            "synthetic-bank-lab",
            "--compartment",
            "za-banking",
        ]
        proc = subprocess.run(command, check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(proc.stdout), kalef.evaluate(self.data, self.scope))


if __name__ == "__main__":
    unittest.main()
