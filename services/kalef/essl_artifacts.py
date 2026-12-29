"""Shared paired-artifact normalization, used by the lab and worker."""

from __future__ import annotations

import json
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from typing import Any

from essl_evaluation import (
    ENGINES,
    EvaluationError,
    Scope,
    _decimal,
    _fields,
    _format,
    _hash,
    _identifier,
)

BUNDLE_SCHEMA = "essl/kalef-paired-artifacts/v1"
MAX_CASES = 100
MAX_METRICS = 50  # two evaluator metrics per policy metric: mean and worst case


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _numbers(value: Any, label: str) -> dict[str, str]:
    if not isinstance(value, dict) or not 1 <= len(value) <= MAX_METRICS:
        raise EvaluationError(f"{label}: invalid measurement map")
    return {
        _identifier(k, label): _format(_decimal(v, label))
        for k, v in sorted(value.items())
    }


def build_manifest(bundle: dict[str, Any], scope: Scope) -> dict[str, Any]:
    """Derive a v1 evaluation manifest from matched per-case output artifacts.

    All evidence digests are computed from the supplied canonical documents,
    not trusted as caller assertions. Independent provenance remains unverified.
    """
    _fields(
        bundle,
        {
            "schema",
            "classification",
            "scope",
            "engine",
            "runId",
            "scenarioVersion",
            "hypothesisRef",
            "holdout",
            "policy",
            "baseline",
            "candidate",
        },
        "bundle",
    )
    if (
        bundle["schema"] != BUNDLE_SCHEMA
        or bundle["classification"] != "SIMULATED"
        or bundle["scope"] != scope.as_dict()
    ):
        raise EvaluationError("unsupported or out-of-scope simulation bundle")
    engine = _identifier(bundle["engine"], "engine")
    if engine not in ENGINES:
        raise EvaluationError("unsupported engine")
    _identifier(bundle["runId"], "runId")
    scenario = _identifier(bundle["scenarioVersion"], "scenarioVersion")
    _identifier(bundle["hypothesisRef"], "hypothesisRef")
    holdout = bundle["holdout"]
    if not isinstance(holdout, list) or not 1 <= len(holdout) <= MAX_CASES:
        raise EvaluationError("holdout: expected 1 to 100 cases")
    cases = {}
    for item in holdout:
        _fields(item, {"caseId", "features"}, "case")
        case_id = _identifier(item["caseId"], "caseId")
        if case_id in cases:
            raise EvaluationError("duplicate holdout case")
        cases[case_id] = _numbers(item["features"], "features")

    policy = bundle["policy"]
    if not isinstance(policy, dict) or not 1 <= len(policy) <= MAX_METRICS:
        raise EvaluationError("policy: invalid metric count")
    checked_policy = {}
    for metric, rule in sorted(policy.items()):
        _identifier(metric, "metricId")
        if metric.startswith("guard:") or len(metric) > 90:
            raise EvaluationError("metricId uses reserved guard prefix or is too long")
        _fields(rule, {"direction", "maxRegression", "minImprovement"}, "policy")
        if rule["direction"] not in ("lower", "higher"):
            raise EvaluationError("invalid metric direction")
        maximum = _decimal(rule["maxRegression"], "maxRegression")
        minimum = _decimal(rule["minImprovement"], "minImprovement")
        if maximum < 0 or minimum <= 0:
            raise EvaluationError("invalid thresholds")
        checked_policy[metric] = {
            "direction": rule["direction"],
            "maxRegression": _format(maximum),
            "minImprovement": _format(minimum),
        }

    dataset_digest = _hash(
        {"scenarioVersion": scenario, "scope": scope.as_dict(), "cases": cases}
    )
    artifacts, values, by_case = {}, {}, {}
    for role in ("baseline", "candidate"):
        record = _fields(bundle[role], {"version", "caseResults"}, role)
        version = _identifier(record["version"], f"{role}.version")
        rows = record["caseResults"]
        if not isinstance(rows, list) or len(rows) != len(cases):
            raise EvaluationError(
                "candidate and baseline must cover every holdout case"
            )
        normalized = {}
        for row in rows:
            _fields(row, {"caseId", "metrics"}, "result")
            case_id = _identifier(row["caseId"], "caseId")
            if case_id not in cases or case_id in normalized:
                raise EvaluationError("unknown or duplicate result case")
            measured = _numbers(row["metrics"], "metrics")
            if set(measured) != set(checked_policy):
                raise EvaluationError("result metrics differ from the policy")
            normalized[case_id] = measured
        if set(normalized) != set(cases):
            raise EvaluationError("incomplete case coverage")
        by_case[role] = normalized
        with localcontext(Context(prec=40, rounding=ROUND_HALF_EVEN)):
            values[role] = {
                metric: _format(
                    (
                        sum(Decimal(row[metric]) for row in normalized.values())
                        / Decimal(len(cases))
                    ).quantize(Decimal("0.00000001"))
                )
                for metric in checked_policy
            }
        artifacts[role] = {
            "version": version,
            "evidenceDigest": _hash(
                {
                    "engine": engine,
                    "scope": scope.as_dict(),
                    "datasetDigest": dataset_digest,
                    "version": version,
                    "results": normalized,
                }
            ),
        }

    metrics = []
    with localcontext(Context(prec=40, rounding=ROUND_HALF_EVEN)):
        for metric, rule in checked_policy.items():
            metrics.append(
                {
                    "metricId": metric,
                    "split": "holdout",
                    **rule,
                    "baseline": values["baseline"][metric],
                    "candidate": values["candidate"][metric],
                }
            )

            # A favorable mean cannot hide a severe individual stress case.
            def signed_delta(case_id):
                baseline = Decimal(by_case["baseline"][case_id][metric])
                candidate = Decimal(by_case["candidate"][case_id][metric])
                return (
                    candidate - baseline
                    if rule["direction"] == "higher"
                    else baseline - candidate
                )

            worst = min(sorted(cases), key=signed_delta)
            metrics.append(
                {
                    "metricId": "guard:" + metric,
                    "split": "holdout",
                    **rule,
                    "baseline": by_case["baseline"][worst][metric],
                    "candidate": by_case["candidate"][worst][metric],
                }
            )
    return {
        "schema": "essl/kalef-evaluation/v1",
        "classification": "SIMULATED",
        "scope": scope.as_dict(),
        "engine": engine,
        "runId": bundle["runId"],
        "scenarioVersion": scenario,
        "hypothesisRef": bundle["hypothesisRef"],
        "datasetDigest": dataset_digest,
        **artifacts,
        "metrics": metrics,
    }

