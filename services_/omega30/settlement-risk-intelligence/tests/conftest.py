"""Shared fixtures for Settlement & Payment Risk Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("SETRISK_LICK_ALLOW_DEV_KEY", "true")

from setrisk.config import Settings  # noqa: E402
from setrisk.models import Obligation, SettlementMethod  # noqa: E402
from setrisk.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def obligations():
    # OK: CLS (PvP) settled, confirmed + affirmed, no gap.
    ok = Obligation(
        reference="OK-1",
        payCurrency="USD",
        receiveCurrency="EUR",
        payAmount=Decimal("500000"),
        receiveAmount=Decimal("460000"),
        counterparty="db",
        method=SettlementMethod.CLS,
        clsEligiblePair=True,
        counterpartyClsMember=True,
        confirmed=True,
        affirmed=True,
        hoursToPayCutoff=20,
        timingGapHours=0,
    )
    # CRITICAL: correspondent (non-PvP), material principal (2,000,000) at risk
    # across a 6h window; also a CLS gap (eligible + member but not CLS).
    critical = Obligation(
        reference="HERSTATT-1",
        payCurrency="USD",
        receiveCurrency="JPY",
        payAmount=Decimal("2000000"),
        receiveAmount=Decimal("300000000"),
        counterparty="mufg",
        method=SettlementMethod.CORRESPONDENT,
        clsEligiblePair=True,
        counterpartyClsMember=True,
        confirmed=True,
        affirmed=True,
        hoursToPayCutoff=8,
        timingGapHours=6,
    )
    # AT_RISK (fail MEDIUM): correspondent, small principal, unconfirmed with
    # 10h to cutoff (<= warn 12h), no CLS eligibility.
    at_risk = Obligation(
        reference="FAILWARN-1",
        payCurrency="GBP",
        receiveCurrency="ZAR",
        payAmount=Decimal("50000"),
        receiveAmount=Decimal("1150000"),
        counterparty="absa",
        method=SettlementMethod.CORRESPONDENT,
        clsEligiblePair=False,
        counterpartyClsMember=False,
        confirmed=False,
        affirmed=False,
        hoursToPayCutoff=10,
        timingGapHours=0,
    )
    # CRITICAL (fail HIGH): unconfirmed with 1h to cutoff.
    fail_high = Obligation(
        reference="FAILHIGH-1",
        payCurrency="EUR",
        receiveCurrency="USD",
        payAmount=Decimal("100000"),
        receiveAmount=Decimal("108000"),
        counterparty="bnp",
        method=SettlementMethod.ONUS,
        clsEligiblePair=False,
        counterpartyClsMember=False,
        confirmed=False,
        affirmed=False,
        hoursToPayCutoff=1,
        timingGapHours=0,
    )
    return [ok, critical, at_risk, fail_high]
