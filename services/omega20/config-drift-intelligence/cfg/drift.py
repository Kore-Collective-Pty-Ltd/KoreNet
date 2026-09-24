"""Config drift analysis engine — desired-vs-actual diffing + state scoring.

Pure, deterministic. No I/O, no side effects. Resources are compared as
flattened dotted-key maps. The drift fraction uses exact
:class:`~decimal.Decimal` arithmetic.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    ChangeType,
    ConfigResource,
    DriftState,
    FieldDrift,
    ResourceAssessment,
    Severity,
)

_RATIO_Q = Decimal("0.0001")


def _is_sensitive(field: str, sensitive_fields: List[str]) -> bool:
    segments = field.split(".")
    for sf in sensitive_fields:
        if sf == field or field.startswith(sf + ".") or sf in segments:
            return True
    return False


def _diff_fields(
    resource: ConfigResource, sensitive_fields: List[str]
) -> List[FieldDrift]:
    drifts: List[FieldDrift] = []
    keys = sorted(set(resource.desired) | set(resource.actual))
    for key in keys:
        in_desired = key in resource.desired
        in_actual = key in resource.actual
        if in_desired and in_actual:
            if resource.desired[key] != resource.actual[key]:
                drifts.append(
                    FieldDrift(
                        field=key,
                        change_type=ChangeType.CHANGED,
                        desired=resource.desired[key],
                        actual=resource.actual[key],
                        sensitive=_is_sensitive(key, sensitive_fields),
                    )
                )
        elif in_desired and not in_actual:
            drifts.append(
                FieldDrift(
                    field=key,
                    change_type=ChangeType.MISSING,
                    desired=resource.desired[key],
                    actual=None,
                    sensitive=_is_sensitive(key, sensitive_fields),
                )
            )
        else:  # in actual, not desired
            drifts.append(
                FieldDrift(
                    field=key,
                    change_type=ChangeType.EXTRA,
                    desired=None,
                    actual=resource.actual[key],
                    sensitive=_is_sensitive(key, sensitive_fields),
                )
            )
    return drifts


def assess_resource(resource: ConfigResource, settings: Settings) -> ResourceAssessment:
    reasons: List[str] = []
    total = len(set(resource.desired) | set(resource.actual))

    reconcile_sla = resource.reconcile_sla_days or settings.default_reconcile_sla_days
    days_since = resource.last_reconciled_days_ago
    reconcile_stale_ratio = None
    reconcile_stale = False
    if days_since is None:
        reconcile_stale = True
    elif reconcile_sla > 0:
        reconcile_stale_ratio = (Decimal(days_since) / Decimal(reconcile_sla)).quantize(
            _RATIO_Q, rounding=ROUND_HALF_UP
        )
        reconcile_stale = reconcile_stale_ratio >= Decimal(
            str(settings.reconcile_stale_ratio)
        )

    unmanaged = resource.managed_by.strip().lower() in settings.unmanaged_markers

    drifts = _diff_fields(resource, settings.sensitive_fields)
    drifted = len(drifts)
    sensitive_drift = any(d.sensitive for d in drifts)
    fraction = Decimal(0)
    if total > 0:
        fraction = (Decimal(drifted) / Decimal(total)).quantize(
            _RATIO_Q, rounding=ROUND_HALF_UP
        )

    warn = Decimal(str(settings.drift_warn_fraction))
    critical = Decimal(str(settings.drift_critical_fraction))

    # State resolution in strict severity order.
    state = DriftState.OK
    severity = Severity.OK

    if unmanaged:
        state = DriftState.UNMANAGED
        severity = Severity.WARNING
        reasons.append(f"not under IaC control (managed_by={resource.managed_by!r})")
        if drifted > 0:
            reasons.append(f"{drifted} field(s) differ from any provided baseline")
    elif drifted > 0:
        state = DriftState.DRIFTED
        if sensitive_drift or fraction >= critical:
            severity = Severity.CRITICAL
        elif fraction >= warn:
            severity = Severity.WARNING
        else:
            severity = Severity.WARNING
        reasons.append(f"{drifted}/{total} field(s) drifted (fraction {fraction})")
        if sensitive_drift:
            sens = sorted({d.field for d in drifts if d.sensitive})
            reasons.append(f"sensitive field drift: {', '.join(sens)}")
    elif reconcile_stale:
        state = DriftState.RECONCILE_STALE
        severity = Severity.WARNING
        if days_since is None:
            reasons.append("no reconcile on record")
        else:
            reasons.append(
                f"{days_since} day(s) since reconcile vs {reconcile_sla}d SLA "
                f"(ratio {reconcile_stale_ratio})"
            )
    else:
        reasons.append(f"in sync with desired ({total} field(s)), reconcile within SLA")

    return ResourceAssessment(
        name=resource.name,
        kind=resource.kind,
        namespace=resource.namespace,
        managed_by=resource.managed_by,
        state=state,
        severity=severity,
        drifted_field_count=drifted,
        total_field_count=total,
        drift_fraction=fraction,
        sensitive_drift=sensitive_drift,
        days_since_reconcile=days_since,
        reconcile_sla_days=reconcile_sla,
        reconcile_stale_ratio=reconcile_stale_ratio,
        drifts=drifts,
        reasons=reasons,
    )


def assess_resources(
    resources: List[ConfigResource], settings: Settings
) -> List[ResourceAssessment]:
    return [assess_resource(r, settings) for r in resources]
