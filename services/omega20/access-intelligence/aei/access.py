"""Deterministic access/entitlement analysis (exact Decimal scoring).

Each identity is assessed for over-privilege (granted minus used permissions),
dormancy (inactivity vs threshold), RBAC drift (roles vs baseline), and MFA
gaps (privileged without MFA). The risk score is an exact-Decimal points total
(0..100, higher = worse).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import Identity, IdentityRisk, IdentityStatus

_R4 = Decimal("0.0001")


def _ratio(unused: int, granted: int) -> Decimal:
    if granted <= 0:
        return Decimal("0")
    return (Decimal(unused) / Decimal(granted)).quantize(_R4, rounding=ROUND_HALF_UP)


def assess_identity(idn: Identity, settings: Settings) -> IdentityRisk:
    granted = set(idn.granted_permissions)
    used = set(idn.used_permissions)
    unused = sorted(granted - used)
    unused_ratio = _ratio(len(unused), len(granted))

    over_privileged = len(granted) > 0 and unused_ratio >= Decimal(
        str(settings.overprivilege_ratio)
    )
    dormant = idn.last_active_days_ago >= settings.dormant_days
    mfa_gap = (
        idn.privileged and settings.require_mfa_for_privileged and not idn.mfa_enabled
    )

    baseline = set(idn.baseline_roles)
    roles = set(idn.roles)
    extra_roles = sorted(roles - baseline) if baseline else []
    missing_roles = sorted(baseline - roles) if baseline else []

    points = int(unused_ratio * Decimal(40))
    if dormant:
        points += 30
    if mfa_gap:
        points += 25
    points += 10 * len(extra_roles)
    if idn.privileged and over_privileged:
        points += 15
    risk_score = Decimal(min(100, points))

    if dormant or mfa_gap or (idn.privileged and over_privileged):
        status = IdentityStatus.FAIL
    elif over_privileged or extra_roles:
        status = IdentityStatus.WARN
    else:
        status = IdentityStatus.OK

    bits: List[str] = []
    if over_privileged:
        bits.append(
            f"{len(unused)}/{len(granted)} granted permissions unused "
            f"({(unused_ratio * 100).quantize(Decimal('0.1'))}%)"
        )
    if dormant:
        bits.append(f"inactive {idn.last_active_days_ago}d (dormant)")
    if mfa_gap:
        bits.append("privileged identity without MFA")
    if extra_roles:
        bits.append("roles beyond baseline: " + ", ".join(extra_roles))
    rationale = "; ".join(bits) if bits else "Least-privilege posture within bounds."

    return IdentityRisk(
        name=idn.name,
        type=idn.type,
        status=status,
        riskScore=risk_score,
        unusedPermissions=unused,
        unusedRatio=unused_ratio,
        overPrivileged=over_privileged,
        dormant=dormant,
        daysInactive=idn.last_active_days_ago,
        mfaGap=mfa_gap,
        extraRoles=extra_roles,
        missingRoles=missing_roles,
        privileged=idn.privileged,
        rationale=rationale,
    )


def assess_identities(
    identities: List[Identity], settings: Settings
) -> List[IdentityRisk]:
    out = [assess_identity(i, settings) for i in identities]
    out.sort(key=lambda r: r.risk_score, reverse=True)
    return out
