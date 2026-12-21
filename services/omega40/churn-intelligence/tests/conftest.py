"""Shared pytest fixtures for Churn & Retention Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("CHURN_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("CHURN_AUTH_ENFORCE", "false")

from churn.config import Settings  # noqa: E402
from churn.engine import ChurnEngine  # noqa: E402
from churn.models import ChurnSnapshot, Cohort, Customer  # noqa: E402
from churn.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def engine(settings: Settings, signer: LickSigner) -> ChurnEngine:
    return ChurnEngine(settings, signer)


@pytest.fixture()
def cust_healthy() -> Customer:
    return Customer(
        customer_id="cust-healthy",
        segment="RETAIL",
        tenure_days=365,
        monetary_value=Decimal("500"),
        days_since_last_activity=0,
        prior_frequency=10,
        recent_frequency=10,
        prior_monetary=Decimal("1000"),
        recent_monetary=Decimal("1000"),
        engagement_score=Decimal("1.0"),
    )


@pytest.fixture()
def cust_dormant_vip() -> Customer:
    """VIP breaching the dormancy baseline -> FAILING (re-engage + escalate)."""
    return Customer(
        customer_id="cust-dormant-vip",
        segment="PRIVATE",
        tenure_days=365,
        monetary_value=Decimal("20000"),
        days_since_last_activity=60,
        prior_frequency=10,
        recent_frequency=8,
        prior_monetary=Decimal("5000"),
        recent_monetary=Decimal("5000"),
        engagement_score=Decimal("0.9"),
    )


@pytest.fixture()
def cust_highrisk() -> Customer:
    """Compound decline pushing churn risk over the ceiling -> FAILING."""
    return Customer(
        customer_id="cust-highrisk",
        segment="RETAIL",
        tenure_days=10,
        monetary_value=Decimal("500"),
        days_since_last_activity=30,
        prior_frequency=10,
        recent_frequency=2,
        prior_monetary=Decimal("1000"),
        recent_monetary=Decimal("200"),
        engagement_score=Decimal("0.2"),
    )


@pytest.fixture()
def cust_declining() -> Customer:
    """Frequency decline over ceiling -> DEGRADED."""
    return Customer(
        customer_id="cust-declining",
        segment="SME",
        tenure_days=365,
        monetary_value=Decimal("500"),
        days_since_last_activity=10,
        prior_frequency=10,
        recent_frequency=4,
        prior_monetary=Decimal("1000"),
        recent_monetary=Decimal("800"),
        engagement_score=Decimal("0.8"),
    )


@pytest.fixture()
def cust_warn() -> Customer:
    """Inactivity approaching the dormancy baseline -> DEGRADED (warn)."""
    return Customer(
        customer_id="cust-warn",
        segment="RETAIL",
        tenure_days=365,
        monetary_value=Decimal("500"),
        days_since_last_activity=40,
        prior_frequency=10,
        recent_frequency=10,
        prior_monetary=Decimal("1000"),
        recent_monetary=Decimal("1000"),
        engagement_score=Decimal("0.9"),
    )


@pytest.fixture()
def cohort_stable() -> Cohort:
    return Cohort(
        cohort_id="coh-stable",
        label="2026-Q1 RETAIL",
        prior_retained=90,
        prior_total=100,
        recent_retained=88,
        recent_total=100,
    )


@pytest.fixture()
def cohort_drift() -> Cohort:
    """Severe retention collapse -> FAILING cohort (review)."""
    return Cohort(
        cohort_id="coh-drift",
        label="2026-Q1 SME",
        prior_retained=90,
        prior_total=100,
        recent_retained=60,
        recent_total=100,
    )


@pytest.fixture()
def snapshot(
    cust_healthy: Customer,
    cust_dormant_vip: Customer,
    cust_highrisk: Customer,
    cust_declining: Customer,
    cust_warn: Customer,
    cohort_stable: Cohort,
    cohort_drift: Cohort,
) -> ChurnSnapshot:
    return ChurnSnapshot(
        customers=[
            cust_healthy,
            cust_dormant_vip,
            cust_highrisk,
            cust_declining,
            cust_warn,
        ],
        cohorts=[cohort_stable, cohort_drift],
    )
