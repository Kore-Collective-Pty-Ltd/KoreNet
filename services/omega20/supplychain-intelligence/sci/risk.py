"""Deterministic supply-chain risk assessment (exact Decimal scoring).

Each component is assessed for CVE exposure (counts by severity + KEV),
license risk (deny/warn lists), and provenance attestation. The risk score is
an exact-Decimal points total (0..100, higher = worse). SBOM diff compares the
current component set against a baseline.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List

from .config import Settings
from .models import (
    BaselineEntry,
    Component,
    ComponentRisk,
    ComponentStatus,
    LicenseStatus,
    SbomDiff,
    Severity,
)

_SEVERITY_ORDER = {
    Severity.CRITICAL: 4,
    Severity.HIGH: 3,
    Severity.MEDIUM: 2,
    Severity.LOW: 1,
    Severity.UNKNOWN: 0,
}
_SEVERITY_POINTS = {
    Severity.CRITICAL: 40,
    Severity.HIGH: 20,
    Severity.MEDIUM: 8,
    Severity.LOW: 2,
    Severity.UNKNOWN: 0,
}


def _license_status(license_id: str, settings: Settings) -> LicenseStatus:
    if license_id in settings.license_denylist:
        return LicenseStatus.DENIED
    if license_id in settings.license_warnlist:
        return LicenseStatus.WARN
    return LicenseStatus.ALLOWED


def assess_component(c: Component, settings: Settings) -> ComponentRisk:
    counts = {s: 0 for s in Severity}
    kev = False
    fixable = False
    max_sev = Severity.UNKNOWN
    for v in c.vulnerabilities:
        counts[v.severity] += 1
        if v.kev:
            kev = True
        if v.fixed_version and v.severity in (Severity.CRITICAL, Severity.HIGH):
            fixable = True
        if _SEVERITY_ORDER[v.severity] > _SEVERITY_ORDER[max_sev]:
            max_sev = v.severity

    license_status = _license_status(c.license, settings)

    points = sum(_SEVERITY_POINTS[s] * counts[s] for s in Severity)
    if kev:
        points += 25
    if license_status == LicenseStatus.DENIED:
        points += 30
    elif license_status == LicenseStatus.WARN:
        points += 10
    if settings.require_attestation and not c.attested:
        points += 15
    risk_score = Decimal(min(100, points))

    fails = (
        counts[Severity.CRITICAL] > settings.max_critical_cves
        or counts[Severity.HIGH] > settings.max_high_cves
        or license_status == LicenseStatus.DENIED
        or (settings.require_attestation and not c.attested)
        or kev
    )
    warns = (
        license_status == LicenseStatus.WARN
        or counts[Severity.MEDIUM] > 0
        or not c.attested
    )
    if fails:
        status = ComponentStatus.FAIL
    elif warns:
        status = ComponentStatus.WARN
    else:
        status = ComponentStatus.OK

    bits: List[str] = []
    if counts[Severity.CRITICAL] or counts[Severity.HIGH]:
        bits.append(
            f"{counts[Severity.CRITICAL]} critical / {counts[Severity.HIGH]} high CVEs"
        )
    if kev:
        bits.append("known-exploited (KEV) present")
    if license_status != LicenseStatus.ALLOWED:
        bits.append(f"license {c.license} is {license_status.value}")
    if settings.require_attestation and not c.attested:
        bits.append("missing provenance attestation")
    rationale = "; ".join(bits) if bits else "No material supply-chain risk."

    return ComponentRisk(
        name=c.name,
        version=c.version,
        status=status,
        riskScore=risk_score,
        maxSeverity=max_sev,
        criticalCount=counts[Severity.CRITICAL],
        highCount=counts[Severity.HIGH],
        mediumCount=counts[Severity.MEDIUM],
        lowCount=counts[Severity.LOW],
        kev=kev,
        licenseStatus=license_status,
        attested=c.attested,
        fixable=fixable,
        rationale=rationale,
    )


def assess_components(
    components: List[Component], settings: Settings
) -> List[ComponentRisk]:
    out = [assess_component(c, settings) for c in components]
    out.sort(key=lambda r: r.risk_score, reverse=True)
    return out


def diff_sbom(components: List[Component], baseline: List[BaselineEntry]) -> SbomDiff:
    current: Dict[str, str] = {c.name: c.version for c in components}
    base: Dict[str, str] = {b.name: b.version for b in baseline}
    added = sorted(name for name in current if name not in base)
    removed = sorted(name for name in base if name not in current)
    version_changed = sorted(
        f"{name}:{base[name]}->{current[name]}"
        for name in current
        if name in base and base[name] != current[name]
    )
    return SbomDiff(added=added, removed=removed, versionChanged=version_changed)
