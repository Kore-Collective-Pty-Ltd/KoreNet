"""Executable, isolated ESSL/RCE and native ALIE simulation artifact producer.

This runtime computes hypothetical scenarios, not live financial or institutional
facts. It has no network client or execution surface. Scope is supplied separately.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services/kalef"))

from essl_artifacts import BUNDLE_SCHEMA, MAX_CASES, _json, build_manifest  # noqa: E402
from essl_evaluation import (  # noqa: E402
    ENGINES,
    MAX_BYTES,
    PROFILES,
    EvaluationError,
    Scope,
    _decimal,
    _fields,
    _format,
    _hash,
    _identifier,
    _unique_keys,
    evaluate,
    load_manifest,
)

SCHEMA = "essl/scenario-run/v1"
LANES = ("financial", "environmental", "enterprise")
# Fixed, explicitly illustrative directed influence coefficients.
COUPLING = (
    ("0", "0.14", "0.23"),
    ("0.12", "0", "0.16"),
    ("0.19", "0.18", "0"),
)
METRICS = {
    "ESSL": tuple(lane + "-stress" for lane in LANES) + ("peak-stress",),
    "RCE": tuple(lane + "-goal-gap" for lane in LANES) + ("weighted-goal-gap",),
    "ALIE": ("probability-mean", "probability-peak", "impact-peak"),
}
MODEL = {"ESSL": "essl-cascade-v1", "RCE": "rce-goal-v1", "ALIE": "alie-pred-risk-v1"}


def number(value):
    return _format(value.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_EVEN))


def unit_map(value, keys, label):
    _fields(value, set(keys), label)
    result = {key: _decimal(value[key], label) for key in keys}
    if any(not 0 <= value <= 1 for value in result.values()):
        raise EvaluationError(f"{label}: values must be normalized to 0..1")
    return result


def _features(engine):
    if engine == "ALIE":
        return ("volatility",)
    fields = tuple(lane + "Shock" for lane in LANES)
    if engine == "RCE":
        fields += tuple(lane + "Goal" for lane in LANES)
        fields += tuple(lane + "Weight" for lane in LANES)
    return fields


def _controls(engine):
    return ("volatilityMitigation",) if engine == "ALIE" else LANES


def cascade(features, controls):
    """Six deterministic cross-lane stress rounds; no stochastic/live inputs."""
    shocks = [features[lane + "Shock"] for lane in LANES]
    risks = [shock * (1 - controls[lane]) for shock, lane in zip(shocks, LANES)]
    for _ in range(6):
        risks = [
            min(
                Decimal(1),
                (shocks[i] + sum(Decimal(COUPLING[i][j]) * risks[j] for j in range(3)))
                * (1 - controls[LANES[i]]),
            )
            for i in range(3)
        ]
    return risks


def metrics(engine, features, controls):
    risks = cascade(features, controls)
    if engine == "ESSL":
        values = risks + [max(risks)]
    else:
        gaps = [
            max(Decimal(0), features[lane + "Goal"] - (1 - risk))
            for lane, risk in zip(LANES, risks)
        ]
        weights = [features[lane + "Weight"] for lane in LANES]
        if sum(weights) != 1:
            raise EvaluationError("RCE goal weights must sum to one")
        values = gaps + [sum(gap * weight for gap, weight in zip(gaps, weights))]
    return {key: number(value) for key, value in zip(METRICS[engine], values)}


def native_alie(cases, controls, driver):
    if driver is None or not driver.is_file():
        raise EvaluationError("approved native ALIE driver is required; no substitute")
    payload = {
        "classification": "SIMULATED",
        "cases": cases,
        "controls": {
            role: {k: number(v) for k, v in values.items()}
            for role, values in controls.items()
        },
    }
    try:
        process = subprocess.run(
            [str(driver.resolve())],
            input=_json(payload),
            text=True,
            capture_output=True,
            timeout=30,
            check=True,
        )
        if len(process.stdout.encode("utf-8")) > MAX_BYTES:
            raise EvaluationError("native output exceeds limit")
        result = json.loads(process.stdout, object_pairs_hook=_unique_keys)
        return _fields(result, {"baseline", "candidate"}, "native result")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise EvaluationError("native ALIE driver failed") from exc


def run_scenario(request, scope, *, alie_driver=None):
    _fields(
        request,
        {
            "schema",
            "classification",
            "scope",
            "engine",
            "runId",
            "scenarioVersion",
            "hypothesisRef",
            "context",
            "holdout",
            "baseline",
            "candidate",
        },
        "request",
    )
    if (
        request["schema"] != SCHEMA
        or request["classification"] != "SIMULATED"
        or request["scope"] != scope.as_dict()
        or not isinstance(request["engine"], str)
        or request["engine"] not in ENGINES
    ):
        raise EvaluationError("only scoped simulation requests are permitted")
    engine = request["engine"]
    for key in ("runId", "scenarioVersion", "hypothesisRef"):
        _identifier(request[key], key)
    context = _fields(
        request["context"], {"region", "industry", "goal", "product"}, "context"
    )
    for key, value in context.items():
        _identifier(value, key)
    if (
        not isinstance(request["holdout"], list)
        or not 1 <= len(request["holdout"]) <= MAX_CASES
    ):
        raise EvaluationError("invalid holdout count")
    with localcontext(Context(prec=40, rounding=ROUND_HALF_EVEN)):
        cases, seen, features = [], set(), {}
        for case in request["holdout"]:
            _fields(case, {"caseId", "features"}, "case")
            case_id = _identifier(case["caseId"], "caseId")
            if case_id in seen:
                raise EvaluationError("duplicate case")
            seen.add(case_id)
            values = unit_map(case["features"], _features(engine), "features")
            if engine == "RCE" and sum(values[lane + "Weight"] for lane in LANES) != 1:
                raise EvaluationError("RCE goal weights must sum to one")
            features[case_id] = values
            cases.append(
                {
                    "caseId": case_id,
                    "features": {k: number(v) for k, v in values.items()},
                }
            )
        cases.sort(key=lambda case: case["caseId"])
        controls, versions = {}, {}
        for role in ("baseline", "candidate"):
            arm = _fields(request[role], {"version", "controls"}, role)
            _identifier(arm["version"], "version")
            values = unit_map(arm["controls"], _controls(engine), "controls")
            if engine != "ALIE" and sum(values.values()) > 1:
                raise EvaluationError("illustrative control budget exceeds one")
            controls[role] = values
            versions[role] = (
                MODEL[engine]
                + ":"
                + _hash(
                    {
                        "version": arm["version"],
                        "controls": {k: number(v) for k, v in values.items()},
                    }
                )[7:]
            )
        if request["baseline"]["version"] == request["candidate"]["version"]:
            raise EvaluationError("distinct candidate and baseline versions required")
        if controls["baseline"] == controls["candidate"]:
            raise EvaluationError("candidate must change at least one control")
        if engine == "ALIE":
            rows = native_alie(cases, controls, alie_driver)
        else:
            rows = {
                role: [
                    {
                        "caseId": case["caseId"],
                        "metrics": metrics(engine, features[case["caseId"]], values),
                    }
                    for case in cases
                ]
                for role, values in controls.items()
            }
    # Verify returned result domain as well as shape (including native output).
    for role, records in rows.items():
        if not isinstance(records, list) or len(records) != len(cases):
            raise EvaluationError("invalid source result coverage")
        for record in records:
            _fields(record, {"caseId", "metrics"}, role)
            unit_map(record["metrics"], METRICS[engine], "computed metrics")
    # Context and model version are anchored in the scenario version digest.
    scenario = (
        "scenario:"
        + _hash(
            {
                "context": context,
                "version": request["scenarioVersion"],
                "model": MODEL[engine],
            }
        )[7:]
    )
    bundle = {
        "schema": BUNDLE_SCHEMA,
        "classification": "SIMULATED",
        "scope": scope.as_dict(),
        "engine": engine,
        "runId": request["runId"],
        "scenarioVersion": scenario,
        "hypothesisRef": request["hypothesisRef"],
        "holdout": cases,
        "policy": {
            metric: {
                "direction": "lower",
                "maxRegression": "0.01",
                "minImprovement": "0.01",
            }
            for metric in METRICS[engine]
        },
        **{
            role: {"version": versions[role], "caseResults": rows[role]}
            for role in ("baseline", "candidate")
        },
    }
    # A compiled but malformed source adapter cannot enter the worker.
    evaluate(build_manifest(bundle, scope), scope)
    if len(_json(bundle).encode("utf-8")) > MAX_BYTES:
        raise EvaluationError("artifact exceeds inbox size limit")
    return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--profile", required=True, choices=sorted(PROFILES))
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--compartment", required=True)
    parser.add_argument("--alie-driver", type=Path)
    args = parser.parse_args()
    try:
        result = run_scenario(
            load_manifest(args.request),
            Scope(args.profile, args.tenant, args.compartment),
            alie_driver=args.alie_driver,
        )
    except (ValueError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))
    print(_json(result))


if __name__ == "__main__":
    main()
