"""Service tests: capture -> persist -> idempotency; gpi fail-closed."""

from __future__ import annotations

import pytest
from ici.config import Settings
from ici.models import AckSource
from ici.service import capture_gpi, capture_message

from .conftest import CAMT054_SAMPLE, MT910_SAMPLE

UETR = "8280f2a7-90b7-4a52-ae41-afe56f2b1d3f"


def test_capture_mt910_persists_and_is_idempotent(settings: Settings, store):
    r1 = capture_message(
        settings, store, source=AckSource.MT910, raw=MT910_SAMPLE, correlation_id="c1"
    )
    assert r1.is_new is True
    assert store.get(UETR).bank_reference == "INWARD-SB-000481"
    # Same message again -> not new (idempotent on uetr/source/bank_reference).
    r2 = capture_message(
        settings, store, source=AckSource.MT910, raw=MT910_SAMPLE, correlation_id="c2"
    )
    assert r2.is_new is False


def test_capture_camt054_persists(settings: Settings, store):
    r = capture_message(
        settings,
        store,
        source=AckSource.CAMT_054,
        raw=CAMT054_SAMPLE,
        correlation_id="c3",
    )
    assert r.is_new is True
    ev = store.get(UETR).evidence_dict()
    assert ev["bankReference"] == "INWARD-SB-000481"
    assert ev["source"] == "camt.054"


def test_gpi_poll_fail_closed_when_unconfigured(settings: Settings, store):
    class _Tracker:
        def poll(self, uetr):  # not configured -> returns None
            return None

    result = capture_gpi(settings, store, _Tracker(), uetr=UETR, correlation_id="c4")
    assert result is None
    assert store.get(UETR) is None  # nothing fabricated


def test_gpi_poll_captures_real_confirmation(settings: Settings, store):
    from ici.models import BankRole, InwardConfirmation

    class _Tracker:
        def poll(self, uetr):
            return InwardConfirmation(
                uetr=uetr,
                bank_reference="GPI-ACCC-77",
                source=AckSource.GPI,
                bank_role=BankRole.BENEFICIARY,
                ack_status="ACCC",
            )

    result = capture_gpi(settings, store, _Tracker(), uetr=UETR, correlation_id="c5")
    assert result is not None
    assert result.confirmation.bank_reference == "GPI-ACCC-77"
    assert store.get(UETR).source == AckSource.GPI
