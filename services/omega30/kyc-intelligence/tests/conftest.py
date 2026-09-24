"""Shared pytest fixtures for the kyc-intelligence service."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("KYC_LICK_ALLOW_DEV_KEY", "true")

from kyc.config import Settings  # noqa: E402
from kyc.models import KycCase, KycDocument, KycSnapshot, RiskRating  # noqa: E402
from kyc.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        lick_allow_dev_key=True,
        review_cycle_high_days=365,
        review_cycle_medium_days=730,
        review_cycle_low_days=1095,
        review_warn_days=30,
        doc_expiry_warn_days=30,
    )


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def snapshot() -> KycSnapshot:
    return KycSnapshot(
        cases=[
            # Healthy: mid-cycle, docs valid, no EDD.
            KycCase(
                customer="cust-ok",
                riskRating=RiskRating.MEDIUM,
                lastReviewedDaysAgo=100,
                documents=[KycDocument(docType="passport", expiresInDays=400)],
            ),
            # Re-KYC due within warn window (HIGH cycle 365, 340 elapsed => 25 left).
            KycCase(
                customer="cust-review-due",
                riskRating=RiskRating.HIGH,
                lastReviewedDaysAgo=340,
                documents=[KycDocument(docType="passport", expiresInDays=400)],
            ),
            # Re-KYC overdue (HIGH cycle 365, 400 elapsed).
            KycCase(
                customer="cust-review-overdue",
                riskRating=RiskRating.HIGH,
                lastReviewedDaysAgo=400,
                documents=[KycDocument(docType="passport", expiresInDays=400)],
            ),
            # Document expiring within warn window.
            KycCase(
                customer="cust-doc-expiring",
                riskRating=RiskRating.MEDIUM,
                lastReviewedDaysAgo=10,
                documents=[KycDocument(docType="id_card", expiresInDays=15)],
            ),
            # Document expired.
            KycCase(
                customer="cust-doc-expired",
                riskRating=RiskRating.MEDIUM,
                lastReviewedDaysAgo=10,
                documents=[KycDocument(docType="id_card", expiresInDays=-5)],
            ),
            # EDD pending (dominates all other states).
            KycCase(
                customer="cust-edd",
                riskRating=RiskRating.HIGH,
                lastReviewedDaysAgo=10,
                documents=[KycDocument(docType="passport", expiresInDays=400)],
                eddTriggers=["pep", "adverse_media"],
                eddCompleted=False,
            ),
            # Risk elevated MEDIUM->HIGH but otherwise clean => OK + risk_elevated flag.
            KycCase(
                customer="cust-risk-elevated",
                riskRating=RiskRating.HIGH,
                priorRiskRating=RiskRating.MEDIUM,
                lastReviewedDaysAgo=10,
                documents=[KycDocument(docType="passport", expiresInDays=400)],
            ),
        ]
    )
