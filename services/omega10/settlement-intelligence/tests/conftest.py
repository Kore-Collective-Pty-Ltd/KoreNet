"""Shared fixtures for SIE tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

# Allow the dev LICK key so authoritative outputs can be signed in tests.
os.environ.setdefault("SIE_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("SIE_AUTH_ENFORCE", "false")

from sie.models import (  # noqa: E402
    AgingBucket,
    ExceptionSummary,
    ObservabilitySnapshot,
    PendingQueue,
    PendingSettlement,
    ReconciliationBreak,
    ReconciliationSummary,
    SettlementException,
    SettlementTotals,
    SlaStatus,
)


@pytest.fixture
def snapshot() -> ObservabilitySnapshot:
    pending = PendingQueue(
        window="2026-07-17T09:00Z/PT1H",
        totalPending=4,
        totalValue=Decimal("42000000"),
        agingBuckets=[
            AgingBucket(
                label="0-15m", count=1, value=Decimal("2000000"), maxAgeMinutes=15
            ),
            AgingBucket(
                label=">4h", count=1, value=Decimal("30000000"), maxAgeMinutes=600
            ),
        ],
        items=[
            PendingSettlement(
                settlementId="S1",
                corridor="ZA-US",
                currency="USD",
                amount=Decimal("2000000"),
                ageMinutes=5,
                rail="FEDWIRE",
                counterpartyBic="IRVTUS3N",
                retries=0,
            ),
            PendingSettlement(
                settlementId="S2",
                corridor="ZA-US",
                currency="USD",
                amount=Decimal("30000000"),
                ageMinutes=600,
                rail="SWIFT_GPI",
                counterpartyBic=None,
                retries=3,
            ),
            PendingSettlement(
                settlementId="S3",
                corridor="EU-EU",
                currency="EUR",
                amount=Decimal("5000000"),
                ageMinutes=1,
                rail="SEPA_INSTANT",
                counterpartyBic="DEUTDEFF",
                retries=0,
            ),
            PendingSettlement(
                settlementId="S4",
                corridor="UK-EU",
                currency="GBP",
                amount=Decimal("5000000"),
                ageMinutes=200,
                rail="CHAPS",
                counterpartyBic="BARCGB22",
                retries=1,
            ),
        ],
    )
    recon = ReconciliationSummary(
        window=pending.window,
        matched=980,
        unmatched=5,
        stpRate=0.994,
        totalBreakValue=Decimal("125000"),
        breaks=[
            ReconciliationBreak(
                breakId="B1",
                corridor="ZA-US",
                currency="USD",
                ourAmount=Decimal("100000"),
                theirAmount=Decimal("0"),
                ageMinutes=30,
                reference="UETR-1",
            ),
            ReconciliationBreak(
                breakId="B2",
                corridor="EU-EU",
                currency="EUR",
                ourAmount=Decimal("50000"),
                theirAmount=Decimal("49000"),
                ageMinutes=90,
                reference="UETR-2",
            ),
            ReconciliationBreak(
                breakId="B3",
                corridor="UK-EU",
                currency="GBP",
                ourAmount=Decimal("20000"),
                theirAmount=Decimal("20000"),
                ageMinutes=15,
                reference=None,
            ),
            ReconciliationBreak(
                breakId="B4",
                corridor="US-US",
                currency="USD",
                ourAmount=Decimal("40000"),
                theirAmount=Decimal("20000"),
                ageMinutes=45,
                reference="UETR-4",
            ),
        ],
    )
    exceptions = ExceptionSummary(
        window=pending.window,
        total=5,
        byType={"REPAIR": 3, "COMPLIANCE": 2},
        exceptions=[
            SettlementException(
                exceptionId="E1",
                type="REPAIR",
                corridor="ZA-US",
                rail="SWIFT_GPI",
                ageMinutes=30,
                reasonCode="RC01",
            ),
            SettlementException(
                exceptionId="E2",
                type="REPAIR",
                corridor="ZA-US",
                rail="SWIFT_GPI",
                ageMinutes=40,
                reasonCode="RC01",
            ),
            SettlementException(
                exceptionId="E3",
                type="REPAIR",
                corridor="ZA-US",
                rail="SWIFT_GPI",
                ageMinutes=25,
                reasonCode="AC01",
            ),
            SettlementException(
                exceptionId="E4",
                type="COMPLIANCE",
                corridor="EU-EU",
                rail="SEPA",
                ageMinutes=120,
                reasonCode="RR04",
            ),
            SettlementException(
                exceptionId="E5",
                type="COMPLIANCE",
                corridor="EU-EU",
                rail="SEPA",
                ageMinutes=130,
                reasonCode="RR04",
            ),
        ],
    )
    sla = SlaStatus(
        window=pending.window,
        targetMinutes=60,
        actualP50Minutes=20.0,
        actualP95Minutes=250.0,
        breached=2,
        atRisk=3,
        total=1000,
        complianceRate=0.98,
    )
    totals = SettlementTotals(
        window=pending.window,
        totalVolume=1000,
        totalValue=Decimal("42000000"),
        corridors=[],
    )
    return ObservabilitySnapshot(
        window=pending.window,
        totals=totals,
        pending=pending,
        reconciliation=recon,
        exceptions=exceptions,
        sla=sla,
    )
