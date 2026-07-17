"""Pull-request risk scoring.

Deterministic, explainable weighted score in [0, 1] from four factors:
  * size risk       — normalised change size (additions + deletions).
  * coverage/test   — tests not passing (or unknown) raises risk.
  * review risk     — few/no reviews or not approved raises risk.
  * spread risk     — many files touched raises risk.
Band: CRITICAL / HIGH / MEDIUM / LOW via configurable thresholds.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import PrRisk, PullRequest, RiskBand

# Factor weights (sum to 1.0).
_W_SIZE = 0.30
_W_TEST = 0.30
_W_REVIEW = 0.25
_W_SPREAD = 0.15


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def _size_risk(pr: PullRequest, settings: Settings) -> float:
    lines = pr.additions + pr.deletions
    return _clamp01(lines / float(max(1, settings.pr_large_change_lines)))


def _test_risk(pr: PullRequest) -> float:
    if pr.tests_passed is True:
        return 0.0
    if pr.tests_passed is False:
        return 1.0
    return 0.5  # unknown


def _review_risk(pr: PullRequest) -> float:
    if pr.approved and pr.review_count >= 2:
        return 0.0
    if pr.approved and pr.review_count >= 1:
        return 0.25
    if pr.review_count >= 1:
        return 0.6
    return 1.0  # no review


def _spread_risk(pr: PullRequest) -> float:
    # 1 file -> ~0; 20+ files -> saturates.
    return _clamp01((pr.changed_files - 1) / 20.0)


def score_pr(pr: PullRequest, settings: Settings) -> PrRisk:
    size = _size_risk(pr, settings)
    test = _test_risk(pr)
    review = _review_risk(pr)
    spread = _spread_risk(pr)
    score = _clamp01(
        _W_SIZE * size + _W_TEST * test + _W_REVIEW * review + _W_SPREAD * spread
    )

    if score >= settings.pr_risk_high and (test >= 1.0 or review >= 1.0):
        band = RiskBand.CRITICAL
    elif score >= settings.pr_risk_high:
        band = RiskBand.HIGH
    elif score >= settings.pr_risk_medium:
        band = RiskBand.MEDIUM
    else:
        band = RiskBand.LOW

    if band == RiskBand.CRITICAL:
        rec = "Block/hold: high overall risk with failing/absent tests or review."
    elif band == RiskBand.HIGH:
        rec = "Require senior review and green tests before merge."
    elif band == RiskBand.MEDIUM:
        rec = "Ensure review coverage and passing tests."
    else:
        rec = "Low risk; standard review applies."

    return PrRisk(
        number=pr.number,
        riskScore=round(score, 6),
        band=band,
        factors={
            "sizeRisk": round(size, 6),
            "testRisk": round(test, 6),
            "reviewRisk": round(review, 6),
            "spreadRisk": round(spread, 6),
        },
        recommendation=rec,
    )


def score_prs(prs: List[PullRequest], settings: Settings) -> List[PrRisk]:
    risks = [score_pr(pr, settings) for pr in prs if pr.merged_at is None]
    risks.sort(key=lambda r: r.risk_score, reverse=True)
    return risks
