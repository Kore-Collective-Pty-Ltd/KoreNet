"""Generate deterministic, synthetic regional requests for the existing runtime.

These are illustrative stress assumptions, not calibrated regional observations.
The command emits a single scoped SIMULATED request; it does not execute it.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scenario_runtime import LANES, PROFILES, SCHEMA, Scope, load_manifest

ROOT = Path(__file__).resolve().parent
ENGINES = ("ESSL", "ALIE", "RCE")
REGIONS = (
    "za-banking",
    "africa-regional-banking",
    "nl-banking",
    "global-infrastructure-hypothesis",
)

# Each tuple is (case ID, financial, environmental, enterprise, ALIE volatility).
# Normalized decimal strings, deliberately hypothetical and not empirical.
SCENARIOS = {
    "africa-regional-banking": {
        "context": ("AFRICA", "banking", "cross-border-resilience", "payment-rails"),
        "tenant": "synthetic-bank-lab",
        "cases": (
            ("corridor-disruption", "0.75", "0.20", "0.55", "0.82"),
            ("power-network-outage", "0.35", "0.85", "0.60", "0.70"),
            ("counterparty-outflow", "0.85", "0.20", "0.40", "0.90"),
        ),
        "controls": ("0.30", "0.30", "0.25"),
        "weight": ("0.40", "0.25", "0.35"),
        "mitigation": "0.35",
    },
    "nl-banking": {
        "context": ("NL", "banking", "continuity", "payment-rails"),
        "tenant": "synthetic-bank-lab",
        "cases": (
            ("flood-infrastructure", "0.25", "0.90", "0.55", "0.65"),
            ("market-outflow", "0.80", "0.10", "0.30", "0.85"),
            ("cyber-processing-outage", "0.30", "0.15", "0.90", "0.73"),
        ),
        "controls": ("0.25", "0.30", "0.30"),
        "weight": ("0.35", "0.30", "0.35"),
        "mitigation": "0.30",
    },
    "global-infrastructure-hypothesis": {
        "context": (
            "GLOBAL",
            "financial-infrastructure",
            "hypothetical-resilience",
            "interoperability",
        ),
        "tenant": "synthetic-infrastructure-lab",
        "cases": (
            ("cross-jurisdiction-refusal", "0.70", "0.20", "0.85", "0.88"),
            ("network-partition", "0.40", "0.75", "0.85", "0.77"),
            ("liquidity-cascade", "0.92", "0.25", "0.65", "0.94"),
        ),
        "controls": ("0.35", "0.20", "0.35"),
        "weight": ("0.40", "0.15", "0.45"),
        "mitigation": "0.38",
    },
}


def build_request(region: str, engine: str, profile: str = "standalone") -> dict:
    """Return a new request without network access, credentials or side effects."""
    if region not in REGIONS or engine not in ENGINES or profile not in PROFILES:
        raise ValueError("unsupported exercise, engine or profile")
    if region == "za-banking":
        request = load_manifest(
            ROOT / "examples" / f"za-banking-{engine.lower()}-run.json"
        )
        request["scope"]["profile"] = profile
        return request

    scenario = SCENARIOS[region]
    scope = Scope(profile, scenario["tenant"], region)
    context = dict(
        zip(("region", "industry", "goal", "product"), scenario["context"])
    )
    cases = []
    for case_id, financial, environmental, enterprise, volatility in scenario["cases"]:
        if engine == "ALIE":
            features = {"volatility": volatility}
        else:
            features = dict(
                zip(
                    (lane + "Shock" for lane in LANES),
                    (financial, environmental, enterprise),
                )
            )
            if engine == "RCE":
                features.update({lane + "Goal": "0.85" for lane in LANES})
                features.update(
                    dict(zip((lane + "Weight" for lane in LANES), scenario["weight"]))
                )
        cases.append({"caseId": case_id, "features": features})
    if engine == "ALIE":
        baseline = {"volatilityMitigation": "0.05"}
        candidate = {"volatilityMitigation": scenario["mitigation"]}
    else:
        baseline = dict.fromkeys(LANES, "0.10")
        candidate = dict(zip(LANES, scenario["controls"]))
    return {
        "schema": SCHEMA,
        "classification": "SIMULATED",
        "scope": scope.as_dict(),
        "context": context,
        "scenarioVersion": region + "-exercise-v1",
        "hypothesisRef": region + "-continuity-hypothesis-v1",
        "baseline": {"version": "baseline-v1", "controls": baseline},
        "candidate": {"version": "candidate-v2", "controls": candidate},
        "engine": engine,
        "runId": region + "-" + engine.lower() + "-v1",
        "holdout": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", choices=REGIONS, required=True)
    parser.add_argument("--engine", choices=ENGINES, required=True)
    parser.add_argument("--profile", choices=sorted(PROFILES), default="standalone")
    args = parser.parse_args()
    print(json.dumps(build_request(args.region, args.engine, args.profile), indent=2))


if __name__ == "__main__":
    main()
