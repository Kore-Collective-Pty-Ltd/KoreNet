"""Deterministic desired-vs-actual config drift detection.

For each resource the desired and actual key/value maps are compared (after
removing ignored keys):
  * a key in desired but missing from actual -> missing (or immutable violation)
  * a key whose value differs                -> changed (or immutable violation)
  * a key in actual but absent from desired  -> extra (unmanaged)
An immutable key that changed or went missing is a hard violation and marks the
resource CRITICAL. Any other difference marks it DRIFTED.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import DriftStatus, Resource, ResourceDrift


def assess_resource(r: Resource, settings: Settings) -> ResourceDrift:
    ignore = set(settings.ignore_keys)
    immutable = set(r.immutable_keys)
    desired = {k: v for k, v in r.desired.items() if k not in ignore}
    actual = {k: v for k, v in r.actual.items() if k not in ignore}

    changed: List[str] = []
    missing: List[str] = []
    extra: List[str] = []
    immutable_violations: List[str] = []

    for k, dv in desired.items():
        if k not in actual:
            (immutable_violations if k in immutable else missing).append(k)
        elif actual[k] != dv:
            (immutable_violations if k in immutable else changed).append(k)

    for k in actual:
        if k not in desired:
            extra.append(k)

    changed.sort()
    missing.sort()
    extra.sort()
    immutable_violations.sort()

    extra_is_drift = settings.treat_extra_as_drift and bool(extra)
    drift_count = (
        len(changed)
        + len(missing)
        + len(immutable_violations)
        + (len(extra) if extra_is_drift else 0)
    )

    if immutable_violations:
        status = DriftStatus.CRITICAL
    elif changed or missing or extra_is_drift:
        status = DriftStatus.DRIFTED
    else:
        status = DriftStatus.IN_SYNC

    bits: List[str] = []
    if immutable_violations:
        bits.append("immutable drift: " + ", ".join(immutable_violations))
    if changed:
        bits.append(f"{len(changed)} changed: " + ", ".join(changed))
    if missing:
        bits.append(f"{len(missing)} missing: " + ", ".join(missing))
    if extra:
        note = "unmanaged" if extra_is_drift else "unmanaged (ignored)"
        bits.append(f"{len(extra)} extra ({note}): " + ", ".join(extra))
    rationale = "; ".join(bits) if bits else "Actual state matches desired."

    return ResourceDrift(
        kind=r.kind,
        name=r.name,
        namespace=r.namespace,
        managedBy=r.managed_by,
        status=status,
        driftCount=drift_count,
        changedKeys=changed,
        missingKeys=missing,
        extraKeys=extra,
        immutableViolations=immutable_violations,
        rationale=rationale,
    )


_STATUS_ORDER = {
    DriftStatus.CRITICAL: 0,
    DriftStatus.DRIFTED: 1,
    DriftStatus.IN_SYNC: 2,
}


def assess_resources(
    resources: List[Resource], settings: Settings
) -> List[ResourceDrift]:
    out = [assess_resource(r, settings) for r in resources]
    out.sort(key=lambda d: (_STATUS_ORDER[d.status], -d.drift_count, d.name))
    return out
