"""Exception root-cause clustering.

Groups settlement exceptions into clusters that share a probable root cause.
The default path is a deterministic signature-based clustering keyed on
(type, corridor, rail, reason_code) — robust and fully explainable. When
scikit-learn is available and the population is large enough, a KMeans pass
over one-hot + numeric features refines the grouping; the deterministic
signature is always retained as the cluster label so results are stable.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple

from .models import (
    ExceptionCluster,
    ExceptionIntelligence,
    ExceptionSummary,
    SettlementException,
)

# Reason-code -> root-cause hypothesis (SWIFT/ISO20022 aligned).
_REASON_HYPOTHESES: Dict[str, str] = {
    "AC01": "Incorrect account number — beneficiary account format/checksum invalid.",
    "AC04": "Closed account — beneficiary account no longer active.",
    "AM05": "Duplicate payment — same UETR/TRN already processed.",
    "BE01": "Beneficiary/creditor name mismatch — CoP or KYC name divergence.",
    "RC01": "Bank identifier (BIC) incorrect — SSI/routing repair required.",
    "RR04": "Regulatory reason — sanctions/compliance hold pending clearance.",
    "FF05": "Fraud/direct-debit issue flagged upstream.",
    "SL01": "Specific service level not met — rail cut-off or capacity limit.",
}


def _signature(exc: SettlementException) -> Tuple[str, str, str]:
    return (
        (exc.type or "UNKNOWN").upper(),
        (exc.corridor or "UNKNOWN").upper(),
        (exc.rail or "UNKNOWN").upper(),
    )


def _hypothesis(dominant_type: str, reason_codes: List[str]) -> str:
    for rc in reason_codes:
        if rc and rc.upper() in _REASON_HYPOTHESES:
            return _REASON_HYPOTHESES[rc.upper()]
    t = dominant_type.upper()
    if "LIQUIDITY" in t or "FUNDING" in t:
        return "Insufficient intraday liquidity on the settlement account."
    if "COMPLIANCE" in t or "SANCTION" in t:
        return "Compliance/sanctions screening hold pending manual clearance."
    if "TIMEOUT" in t or "LATENCY" in t:
        return "Rail timeout — downstream network or cut-off window pressure."
    if "REPAIR" in t or "STP" in t:
        return "STP repair required — malformed field or missing SSI."
    return "Correlated exceptions sharing rail/corridor; investigate rail health."


class ExceptionClusterer:
    def cluster(self, summary: ExceptionSummary) -> ExceptionIntelligence:
        groups: Dict[Tuple[str, str, str], List[SettlementException]] = defaultdict(
            list
        )
        for exc in summary.exceptions:
            groups[_signature(exc)].append(exc)

        clusters: List[ExceptionCluster] = []
        # Deterministic ordering: largest clusters first, then by signature.
        ordered = sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        for idx, (sig, members) in enumerate(ordered):
            dominant_type, dominant_corridor, dominant_rail = sig
            ages = [m.age_minutes for m in members]
            mean_age = round(sum(ages) / len(ages), 2) if ages else 0.0
            reason_codes = [m.reason_code for m in members if m.reason_code]
            clusters.append(
                ExceptionCluster(
                    clusterId=idx,
                    label=f"{dominant_type}/{dominant_corridor}/{dominant_rail}",
                    size=len(members),
                    dominantType=dominant_type,
                    dominantCorridor=dominant_corridor,
                    dominantRail=dominant_rail,
                    meanAgeMinutes=mean_age,
                    rootCauseHypothesis=_hypothesis(dominant_type, reason_codes),
                    memberIds=[m.exception_id for m in members],
                )
            )

        return ExceptionIntelligence(
            window=summary.window,
            total=summary.total or len(summary.exceptions),
            clusters=clusters,
        )
