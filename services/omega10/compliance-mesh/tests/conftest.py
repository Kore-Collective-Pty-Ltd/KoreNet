"""Shared fixtures for ACM tests."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

os.environ.setdefault("ACM_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("ACM_AUTH_ENFORCE", "false")

from acm.models import (  # noqa: E402
    ComplianceSnapshot,
    Direction,
    ListType,
    ObligationState,
    Party,
    PartyType,
    RegulatoryObligation,
    Transaction,
    WatchlistEntry,
)

_FULL_KYC = {
    "legal_name": True,
    "date_of_birth_or_incorporation": True,
    "address": True,
    "identification_document": True,
    "beneficial_ownership": True,
    "source_of_funds": True,
    "tax_id": True,
}


@pytest.fixture
def snapshot() -> ComplianceSnapshot:
    base = datetime(2026, 7, 17, 9, 0, 0, tzinfo=timezone.utc)
    transactions = [
        # THRESHOLD + ROUND (party p3)
        Transaction(
            id="t1",
            partyId="p3",
            amount=Decimal("20000"),
            currency="USD",
            corridor="US-US",
            counterpartyCountry="US",
            direction=Direction.OUTBOUND,
            timestamp=base,
        ),
        # STRUCTURING (party p3): three sub-threshold summing above threshold
        Transaction(
            id="s1",
            partyId="p3",
            amount=Decimal("6000"),
            currency="USD",
            corridor="US-US",
            counterpartyCountry="US",
            timestamp=base + timedelta(minutes=1),
        ),
        Transaction(
            id="s2",
            partyId="p3",
            amount=Decimal("6000"),
            currency="USD",
            corridor="US-US",
            counterpartyCountry="US",
            timestamp=base + timedelta(minutes=2),
        ),
        Transaction(
            id="s3",
            partyId="p3",
            amount=Decimal("6000"),
            currency="USD",
            corridor="US-US",
            counterpartyCountry="US",
            timestamp=base + timedelta(minutes=3),
        ),
        # HIGH_RISK_JURISDICTION (party p2, sanctioned)
        Transaction(
            id="h1",
            partyId="p2",
            amount=Decimal("3000"),
            currency="USD",
            corridor="US-RU",
            counterpartyCountry="RU",
            timestamp=base,
        ),
    ]
    # VELOCITY: 12 small txns for p4 within the window
    for i in range(12):
        transactions.append(
            Transaction(
                id=f"v{i}",
                partyId="p4",
                amount=Decimal("100"),
                currency="USD",
                corridor="US-US",
                counterpartyCountry="US",
                timestamp=base + timedelta(minutes=i),
            )
        )
    return ComplianceSnapshot(
        parties=[
            Party(
                id="p1",
                name="John Smith",
                type=PartyType.INDIVIDUAL,
                country="US",
                pep=False,
                kycFields=dict(_FULL_KYC),
            ),
            Party(
                id="p2",
                name="Vladimir Ivanov",
                type=PartyType.INDIVIDUAL,
                country="RU",
                pep=True,
                kycFields={"legal_name": True, "address": True},
            ),  # incomplete
            Party(
                id="p3",
                name="Acme Trading Ltd",
                type=PartyType.ORGANIZATION,
                country="US",
                pep=False,
                kycFields=dict(_FULL_KYC),
            ),
            Party(
                id="p4",
                name="Fast Mover Inc",
                type=PartyType.ORGANIZATION,
                country="US",
                pep=False,
                kycFields=dict(_FULL_KYC),
            ),
        ],
        watchlist=[
            WatchlistEntry(
                id="ofac-1",
                name="Vladimir Ivanov",
                listType=ListType.OFAC_SDN,
                aliases=["V. Ivanov", "Vlad Ivanov"],
                country="RU",
            ),
        ],
        transactions=transactions,
        obligations=[
            RegulatoryObligation(
                id="o1",
                name="SARB Quarterly Return",
                regulator="SARB",
                dueDate=base + timedelta(days=30),
                state=ObligationState.PENDING,
            ),
            RegulatoryObligation(
                id="o2",
                name="FATF STR",
                regulator="FATF",
                dueDate=base - timedelta(days=2),
                state=ObligationState.PENDING,
            ),
        ],
    )
