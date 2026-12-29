"""Offline ESSL/ALIE/RCE evaluation and non-executing K-ALEF review handoff.

No network or production credentials are used. The trusted local caller
supplies the scope separately from the evaluation manifest. Managed profiles
must bind that scope to their authenticated tenant context before invocation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Any

PROFILES = frozenset(("standalone", "saas", "sovereign", "hybrid"))
ENGINES = frozenset(("ESSL", "ALIE", "RCE"))
SCHEMA = "essl/kalef-evaluation/v1"
MAX_BYTES = 131072
MAX_METRICS = 100
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}\Z")
_HASH = re.compile(r"sha256:[a-f0-9]{64}\Z")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?\Z")


class EvaluationError(ValueError):
    """Invalid or out-of-scope evaluation input."""


def _fields(value: Any, keys: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise EvaluationError(f"{label}: unexpected or missing fields")
    return value


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise EvaluationError(f"{label}: invalid identifier")
    return value


def _digest(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _HASH.fullmatch(value):
        raise EvaluationError(f"{label}: expected sha256 digest")
    return value


def _decimal(value: Any, label: str) -> Decimal:
    if not isinstance(value, str) or not _NUMBER.fullmatch(value):
        raise EvaluationError(f"{label}: bounded decimal string required")
    return Decimal(value)


def _format(value: Decimal) -> str:
    if not value:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _hash(value: Any) -> str:
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Scope:
    profile: str
    tenant_id: str
    compartment_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.profile, str) or self.profile not in PROFILES:
            raise EvaluationError("unknown profile")
        _identifier(self.tenant_id, "tenantId")
        _identifier(self.compartment_id, "compartmentId")

    def as_dict(self) -> dict[str, str]:
        return {
            "profile": self.profile,
            "tenantId": self.tenant_id,
            "compartmentId": self.compartment_id,
        }


def evaluate(manifest: dict[str, Any], scope: Scope) -> dict[str, Any]:
    """Return a deterministic, local-only review receipt for paired holdout metrics.

    Digests are caller-supplied references, not independently attested proofs.
    A positive benchmark delta is not a verified outcome or promotion approval.
    """
    _fields(
        manifest,
        {
            "schema",
            "classification",
            "scope",
            "engine",
            "runId",
            "scenarioVersion",
            "datasetDigest",
            "hypothesisRef",
            "baseline",
            "candidate",
            "metrics",
        },
        "manifest",
    )
    if manifest["schema"] != SCHEMA or manifest["classification"] != "SIMULATED":
        raise EvaluationError("only the v1 SIMULATED contract is accepted")
    _fields(manifest["scope"], {"profile", "tenantId", "compartmentId"}, "scope")
    if manifest["scope"] != scope.as_dict():
        raise EvaluationError("evaluation scope mismatch")
    engine = _identifier(manifest["engine"], "engine")
    if engine not in ENGINES:
        raise EvaluationError("unsupported engine")
    run_id = _identifier(manifest["runId"], "runId")
    scenario = _identifier(manifest["scenarioVersion"], "scenarioVersion")
    hypothesis = _identifier(manifest["hypothesisRef"], "hypothesisRef")
    dataset = _digest(manifest["datasetDigest"], "datasetDigest")
    versions = {}
    for role in ("baseline", "candidate"):
        record = _fields(manifest[role], {"version", "evidenceDigest"}, role)
        versions[role] = {
            "version": _identifier(record["version"], f"{role}.version"),
            "evidenceDigest": _digest(
                record["evidenceDigest"], f"{role}.evidenceDigest"
            ),
        }
    if versions["baseline"]["version"] == versions["candidate"]["version"]:
        raise EvaluationError("baseline and candidate versions must differ")
    if (
        versions["baseline"]["evidenceDigest"]
        == versions["candidate"]["evidenceDigest"]
    ):
        raise EvaluationError("baseline and candidate evidence references must differ")

    raw_metrics = manifest["metrics"]
    if not isinstance(raw_metrics, list) or not 1 <= len(raw_metrics) <= MAX_METRICS:
        raise EvaluationError("metrics: expected 1 to 100 paired measurements")
    normalized, results, seen = [], [], set()
    for item in raw_metrics:
        m = _fields(
            item,
            {
                "metricId",
                "split",
                "direction",
                "baseline",
                "candidate",
                "maxRegression",
                "minImprovement",
            },
            "metric",
        )
        metric_id = _identifier(m["metricId"], "metricId")
        if metric_id in seen:
            raise EvaluationError("duplicate metricId")
        seen.add(metric_id)
        if m["split"] != "holdout" or m["direction"] not in ("higher", "lower"):
            raise EvaluationError(
                "only paired holdout metrics with a direction are accepted"
            )
        base, cand, tolerance, threshold = (
            _decimal(m[k], k)
            for k in ("baseline", "candidate", "maxRegression", "minImprovement")
        )
        if tolerance < 0 or threshold <= 0:
            raise EvaluationError(
                "maxRegression must be nonnegative; minImprovement positive"
            )
        # Bound precision independently of the caller's Decimal context.
        with localcontext(Context(prec=32)):
            delta = cand - base if m["direction"] == "higher" else base - cand
            if delta < -tolerance:
                status = "REGRESSION"
            elif delta >= threshold:
                status = "IMPROVEMENT"
            else:
                status = "NO_MATERIAL_CHANGE"
        entry = {
            "metricId": metric_id,
            "split": "holdout",
            "direction": m["direction"],
            "baseline": _format(base),
            "candidate": _format(cand),
            "maxRegression": _format(tolerance),
            "minImprovement": _format(threshold),
        }
        normalized.append(entry)
        results.append(
            {"metricId": metric_id, "signedDelta": _format(delta), "status": status}
        )

    normalized.sort(key=lambda m: m["metricId"])
    results.sort(key=lambda m: m["metricId"])
    statuses = {m["status"] for m in results}
    if "REGRESSION" in statuses:
        decision = "REGRESSION"
    elif "IMPROVEMENT" in statuses:
        decision = "CANDIDATE_IMPROVEMENT"
    else:
        decision = "NO_MATERIAL_CHANGE"
    canonical = {
        "schema": SCHEMA,
        "classification": "SIMULATED",
        "scope": scope.as_dict(),
        "engine": engine,
        "runId": run_id,
        "scenarioVersion": scenario,
        "hypothesisRef": hypothesis,
        "datasetDigest": dataset,
        **versions,
        "metrics": normalized,
    }
    input_digest = _hash(canonical)
    receipt: dict[str, Any] = {
        "schema": "essl/kalef-evaluation-receipt/v1",
        "classification": "SIMULATED",
        "scope": scope.as_dict(),
        "engine": engine,
        "runId": run_id,
        "scenarioVersion": scenario,
        "hypothesisRef": hypothesis,
        "datasetDigest": dataset,
        **versions,
        "inputDigest": input_digest,
        "decision": decision,
        "metrics": results,
        "independentlyVerified": False,
        "holdoutIndependenceVerified": False,
        "externalSubmissionAllowed": False,
        "productionPromotionAllowed": False,
        "status": "SIMULATION_REVIEW_ONLY",
    }
    receipt["receiptDigest"] = _hash(receipt)
    # An incomplete draft matching the canonical FeedbackSubmitRequest fields.
    # The authenticated receiving service must bind agentId and submittedBy;
    # this offline module cannot grant that authority or submit anything.
    receipt["kalefReviewDraft"] = {
        "channel": "telemetry",
        "sentiment": "REQUIRES_REVIEW",
        "outcomeClass": None,
        "subjectRef": "simulation:" + run_id,
        "detail": "SIMULATED local benchmark: " + decision + "; review required",
        "evidenceRefs": [receipt["receiptDigest"]],
        "idempotencyKey": receipt["receiptDigest"],
    }
    return receipt


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvaluationError("duplicate JSON field")
        result[key] = value
    return result


def load_manifest(path: Path) -> dict[str, Any]:
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise EvaluationError("manifest exceeds size bound")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise EvaluationError("invalid JSON manifest") from exc
    if not isinstance(result, dict):
        raise EvaluationError("manifest must be an object")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--compartment", required=True)
    args = parser.parse_args()
    try:
        receipt = evaluate(
            load_manifest(args.manifest),
            Scope(args.profile, args.tenant, args.compartment),
        )
    except (EvaluationError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(receipt, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
