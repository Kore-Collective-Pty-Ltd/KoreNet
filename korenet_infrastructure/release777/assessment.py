"""Independent assessment of a chain-head receipt.

A receipt's own ``PASS`` is necessary but not sufficient: where the manifest
defines what the evidence means (drift, health, digests, double-counting,
payroll controls, cross-site sync) the content is re-validated here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional

from korenet_infrastructure.release777.canonical import DIGEST_PATTERN
from korenet_infrastructure.release777.domain import check_mirror_no_double_count
from korenet_infrastructure.release777.receipts import FAIL, REVOKED, Receipt

SATISFIED = "PASS"
FAILED = "FAIL"
MISSING = "MISSING"


@dataclass(frozen=True)
class Assessment:
    state: str
    reason: str
    receiptId: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"state": self.state, "reason": self.reason, "receiptId": self.receiptId}


def _digest_ok(value: Any) -> bool:
    return isinstance(value, str) and bool(DIGEST_PATTERN.match(value))


def _runtime_health(evidence: Mapping[str, Any], _: Mapping[str, Any]) -> Optional[str]:
    return None if evidence.get("ready") is True else "runtime health is not ready"


def _drift(evidence: Mapping[str, Any], _: Mapping[str, Any]) -> Optional[str]:
    drift = evidence.get("sourceRuntimeDrift")
    if not isinstance(drift, int) or isinstance(drift, bool):
        return "sourceRuntimeDrift must be an integer"
    if drift != 0:
        return f"sourceRuntimeDrift is {drift}, must be 0"
    if not _digest_ok(evidence.get("runtimeDigest")):
        return "runtimeDigest must be sha256:<64 hex>"
    return None


def _artifact_digest(
    evidence: Mapping[str, Any], _: Mapping[str, Any]
) -> Optional[str]:
    return (
        None
        if _digest_ok(evidence.get("artifactDigest"))
        else "artifactDigest must be sha256:<64 hex>"
    )


def _zero_double_count(
    evidence: Mapping[str, Any], _: Mapping[str, Any]
) -> Optional[str]:
    positions = evidence.get("positions")
    if not isinstance(positions, list):
        return "positions list is required to recompute the mirror rule"
    result = check_mirror_no_double_count(positions)
    return (
        None
        if result.passed
        else "mirror rule violated: " + "; ".join(result.violations)
    )


def _payroll_readiness(
    evidence: Mapping[str, Any], manifest: Mapping[str, Any]
) -> Optional[str]:
    controls = evidence.get("controls")
    if not isinstance(controls, Mapping):
        return "controls object is required"
    failing = [
        c for c in manifest["kcm"]["kcm1Controls"] if controls.get(c) is not True
    ]
    return None if not failing else "KCM1 controls not passing: " + ", ".join(failing)


def _treasury_readback(
    evidence: Mapping[str, Any], manifest: Mapping[str, Any]
) -> Optional[str]:
    expected = manifest["treasuryWorkflowArtifact"]["artifactId"]
    return (
        None
        if evidence.get("artifactId") == expected
        else f"readback artifactId must be {expected}"
    )


def _cross_system_sync(
    evidence: Mapping[str, Any], manifest: Mapping[str, Any]
) -> Optional[str]:
    synced = evidence.get("sites")
    if not isinstance(synced, list):
        return "sites list is required"
    missing = [site for site in manifest["targets"] if site not in synced]
    return None if not missing else "sites not synchronised: " + ", ".join(missing)


_CONTENT_CHECKS: Dict[
    str, Callable[[Mapping[str, Any], Mapping[str, Any]], Optional[str]]
] = {
    "runtime-health": _runtime_health,
    "drift-reports": _drift,
    "artifact-digests": _artifact_digest,
    "treasury-zero-double-count-check": _zero_double_count,
    "payroll-readiness-readback": _payroll_readiness,
    "treasury-workflow-readback": _treasury_readback,
    "cross-system-sync": _cross_system_sync,
}


def assess(head: Optional[Receipt], manifest: Mapping[str, Any]) -> Assessment:
    if head is None:
        return Assessment(MISSING, "no receipt recorded")
    if head.status == REVOKED:
        return Assessment(MISSING, f"revoked: {head.reason}", head.receiptId)
    if head.status == FAIL:
        return Assessment(FAILED, head.reason or "receipt reports FAIL", head.receiptId)
    check = _CONTENT_CHECKS.get(head.kind)
    problem = check(head.evidence, manifest) if check else None
    if problem:
        return Assessment(FAILED, problem, head.receiptId)
    return Assessment(SATISFIED, "verified", head.receiptId)
