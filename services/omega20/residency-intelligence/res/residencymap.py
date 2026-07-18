"""Region-to-jurisdiction mapping and per-data-store residency conformance.

Each data store is mapped to the jurisdiction of its hosting region and scored
against the dataset's residency policy: region conformance (region in the
allowed set), replication-region conformance (every replica region allowed),
and sovereignty-class conformance (regulated/sovereign data must stay in the
policy's home jurisdiction). Risk scores use exact Decimal arithmetic.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Tuple

from .config import Settings
from .models import (
    ConformanceState,
    DataStore,
    Finding,
    ResidencyPolicy,
    SovereigntyViolation,
    StoreConformance,
)

_R6 = Decimal("0.000001")

# Azure region -> ISO 3166-1 alpha-2 jurisdiction code.
REGION_JURISDICTION: Dict[str, str] = {
    "southafricanorth": "ZA",
    "southafricawest": "ZA",
    "uksouth": "GB",
    "ukwest": "GB",
    "eastus": "US",
    "eastus2": "US",
    "westus": "US",
    "westus2": "US",
    "westus3": "US",
    "centralus": "US",
    "westeurope": "NL",
    "northeurope": "IE",
    "germanywestcentral": "DE",
    "francecentral": "FR",
    "swedencentral": "SE",
    "australiaeast": "AU",
    "australiasoutheast": "AU",
    "canadacentral": "CA",
    "canadaeast": "CA",
    "brazilsouth": "BR",
    "uaenorth": "AE",
    "japaneast": "JP",
    "koreacentral": "KR",
    "centralindia": "IN",
    "southeastasia": "SG",
}

# Jurisdiction -> regulatory bloc. Crossing a bloc boundary is a stronger
# residency signal than crossing a mere national border within one bloc.
JURISDICTION_BLOC: Dict[str, str] = {
    "ZA": "SADC",
    "GB": "UK",
    "US": "US",
    "NL": "EU",
    "IE": "EU",
    "DE": "EU",
    "FR": "EU",
    "SE": "EU",
    "AU": "AU",
    "CA": "CA",
    "BR": "BR",
    "AE": "GCC",
    "JP": "JP",
    "KR": "KR",
    "IN": "IN",
    "SG": "ASEAN",
}


def region_to_jurisdiction(region: str) -> str:
    if not region:
        return ""
    return REGION_JURISDICTION.get(region.strip().lower(), "")


def jurisdiction_to_bloc(jurisdiction: str) -> str:
    if not jurisdiction:
        return ""
    return JURISDICTION_BLOC.get(jurisdiction.strip().upper(), jurisdiction)


def _effective_regions(policy: ResidencyPolicy | None, settings: Settings) -> List[str]:
    if policy is not None and policy.allowed_regions:
        return [r.strip().lower() for r in policy.allowed_regions]
    return list(settings.default_allowed_regions)


def _effective_replication_regions(
    policy: ResidencyPolicy | None, allowed_regions: List[str]
) -> List[str]:
    if policy is not None and policy.allowed_replication_regions:
        return [r.strip().lower() for r in policy.allowed_replication_regions]
    return list(allowed_regions)


def _effective_regulated_classes(
    policy: ResidencyPolicy | None, settings: Settings
) -> List[str]:
    if policy is not None and policy.sovereignty_classes:
        return [c.strip().lower() for c in policy.sovereignty_classes]
    return list(settings.regulated_classes)


def _home_jurisdiction(
    policy: ResidencyPolicy | None, allowed_regions: List[str]
) -> str:
    if policy is not None and policy.home_jurisdiction:
        return policy.home_jurisdiction.strip().upper()
    if allowed_regions:
        return region_to_jurisdiction(allowed_regions[0])
    return ""


def analyze_conformance(
    stores: List[DataStore],
    policies: List[ResidencyPolicy],
    settings: Settings,
) -> Tuple[List[StoreConformance], List[Finding], List[SovereigntyViolation]]:
    policy_by_dataset: Dict[str, ResidencyPolicy] = {p.dataset: p for p in policies}

    conformances: List[StoreConformance] = []
    findings: List[Finding] = []
    violations: List[SovereigntyViolation] = []

    for store in stores:
        policy = policy_by_dataset.get(store.dataset)
        allowed_regions = _effective_regions(policy, settings)
        allowed_repl = _effective_replication_regions(policy, allowed_regions)
        regulated_classes = _effective_regulated_classes(policy, settings)
        home_juris = _home_jurisdiction(policy, allowed_regions)

        region = store.region.strip().lower()
        jurisdiction = region_to_jurisdiction(region)

        region_conformant = region in allowed_regions
        bad_replicas = [
            r.strip().lower()
            for r in store.replica_regions
            if r.strip().lower() not in allowed_repl
        ]
        replication_conformant = not bad_replicas

        store_regulated = sorted(
            {c.strip().lower() for c in store.data_classes}
            & set(regulated_classes)
        )
        sovereignty_violated = (
            bool(store_regulated)
            and home_juris != ""
            and jurisdiction != ""
            and jurisdiction != home_juris
        )

        if policy is None:
            findings.append(
                Finding(
                    code="MISSING_POLICY",
                    target=store.name,
                    dataset=store.dataset,
                    severity="MEDIUM",
                    detail=(
                        f"No residency policy is defined for dataset "
                        f"'{store.dataset}'; default allowed regions "
                        f"{allowed_regions} were applied."
                    ),
                )
            )
        if not region_conformant:
            findings.append(
                Finding(
                    code="REGION_NOT_ALLOWED",
                    target=store.name,
                    dataset=store.dataset,
                    severity="HIGH",
                    detail=(
                        f"Store hosted in '{region or 'unknown'}' which is not in "
                        f"the allowed regions {allowed_regions}."
                    ),
                )
            )
        if bad_replicas:
            findings.append(
                Finding(
                    code="REPLICATION_REGION_NOT_ALLOWED",
                    target=store.name,
                    dataset=store.dataset,
                    severity="MEDIUM",
                    detail=(
                        f"Replica regions {bad_replicas} are outside the allowed "
                        f"replication regions {allowed_repl}."
                    ),
                )
            )

        if sovereignty_violated:
            for cls in store_regulated:
                violations.append(
                    SovereigntyViolation(
                        target=store.name,
                        dataset=store.dataset,
                        dataClass=cls,
                        region=region,
                        jurisdiction=jurisdiction,
                        homeJurisdiction=home_juris,
                        rationale=(
                            f"'{cls}'-class data for dataset '{store.dataset}' is "
                            f"hosted in jurisdiction {jurisdiction} but must remain "
                            f"in home jurisdiction {home_juris}."
                        ),
                    )
                )

        risk = Decimal("0")
        if sovereignty_violated:
            risk = Decimal("1.0")
        if not region_conformant and risk < Decimal("0.5"):
            risk = Decimal("0.5")
        if not replication_conformant and risk < Decimal("0.25"):
            risk = Decimal("0.25")
        risk = risk.quantize(_R6, rounding=ROUND_HALF_UP)

        if sovereignty_violated:
            state = ConformanceState.VIOLATING
            rationale = (
                f"Sovereignty violation: regulated classes {store_regulated} "
                f"hosted in {jurisdiction or 'unknown'} outside home "
                f"jurisdiction {home_juris}."
            )
        elif not region_conformant or not replication_conformant:
            state = ConformanceState.DEGRADED
            parts = []
            if not region_conformant:
                parts.append(f"region '{region or 'unknown'}' not in allowed set")
            if not replication_conformant:
                parts.append(f"replicas {bad_replicas} not allowed")
            rationale = "Residency drift: " + "; ".join(parts) + "."
        else:
            state = ConformanceState.CONFORMANT
            rationale = (
                f"Store is region-conformant in {jurisdiction or region or 'unknown'} "
                f"with no replication drift or sovereignty violation."
            )

        conformances.append(
            StoreConformance(
                name=store.name,
                dataset=store.dataset,
                region=region,
                jurisdiction=jurisdiction,
                regionConformant=region_conformant,
                replicationConformant=replication_conformant,
                riskScore=risk,
                state=state,
                rationale=rationale,
            )
        )

    conformances.sort(key=lambda c: c.risk_score, reverse=True)
    return conformances, findings, violations
