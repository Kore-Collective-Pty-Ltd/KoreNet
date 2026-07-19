"""Shared fixtures for Regulatory Reporting Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("REG_LICK_ALLOW_DEV_KEY", "true")

from reg.config import Settings  # noqa: E402
from reg.models import Filing, FilingStatus, Obligation  # noqa: E402
from reg.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def obligations():
    # CLEAR: two on-time, fully complete filings, no coverage gaps.
    clear = Obligation(
        obligation="obl-clear",
        coverageGaps=0,
        filings=[
            Filing(
                id="f-clear-1",
                framework="BASEL_III",
                status=FilingStatus.FILED,
                reportedAmount=Decimal("500"),
                fieldsExpected=10,
                fieldsPresent=10,
                dueDay=5,
                filedDay=5,
                jurisdiction="ZA",
            ),
            Filing(
                id="f-clear-2",
                framework="CRS",
                status=FilingStatus.FILED,
                reportedAmount=Decimal("200"),
                fieldsExpected=8,
                fieldsPresent=8,
                dueDay=6,
                filedDay=4,
                jurisdiction="ZA",
            ),
        ],
    )
    # ALERT: 4 filed-but-late, half-complete filings + declared submission gaps.
    # completeness-shortfall(35) + late-submission(25) + submission-gap(30) = 90.
    alert = Obligation(
        obligation="obl-alert",
        regimePriority="critical",
        coverageGaps=4,
        filings=[
            Filing(
                id=f"f-alert-{i}",
                framework="MIFIR",
                status=FilingStatus.FILED,
                reportedAmount=Decimal("2000000"),
                fieldsExpected=10,
                fieldsPresent=5,
                dueDay=5,
                filedDay=10,
                jurisdiction="ZA",
            )
            for i in range(4)
        ],
    )
    # MONITOR: two missing filings across two distinct jurisdictions.
    # coverage-gap(30) only.
    monitor = Obligation(
        obligation="obl-monitor",
        coverageGaps=0,
        filings=[
            Filing(
                id="f-mon-1",
                framework="FATCA",
                status=FilingStatus.MISSING,
                fieldsExpected=0,
                fieldsPresent=0,
                dueDay=3,
                jurisdiction="US",
            ),
            Filing(
                id="f-mon-2",
                framework="CRS",
                status=FilingStatus.MISSING,
                fieldsExpected=0,
                fieldsPresent=0,
                dueDay=3,
                jurisdiction="GB",
            ),
        ],
    )
    return [clear, alert, monitor]
