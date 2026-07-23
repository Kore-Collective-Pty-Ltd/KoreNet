"""Shared test fixtures for PCR."""

from __future__ import annotations

from typing import Dict, List, Optional

import pytest
from pcr.config import Settings
from pcr.models import ConfirmationEvidence, PendingPayment


@pytest.fixture(autouse=True)
def disable_external_alert_delivery(monkeypatch):
    monkeypatch.setattr(
        "pcr.events.send_teams_alert", lambda *_args, **_kwargs: (True, "")
    )


class FakeSources:
    """In-memory Sources implementation for tests."""

    def __init__(
        self,
        pending: Optional[List[PendingPayment]] = None,
        evidence: Optional[Dict[str, ConfirmationEvidence]] = None,
    ) -> None:
        self._pending = pending or []
        self._evidence = evidence or {}

    def get_pending_payments(
        self,
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]:
        return self._pending[:max_batch]

    def get_evidence(
        self,
        uetr: str,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Optional[ConfirmationEvidence]:
        return self._evidence.get(uetr)

    def get_historical_unconfirmed_payments(
        self,
        bank_bics: List[str],
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]:
        allowed = {bic.upper() for bic in bank_bics}
        return [
            payment
            for payment in self._pending
            if (payment.beneficiary_bic or "").upper() in allowed
        ][:max_batch]


@pytest.fixture
def settings() -> Settings:
    return Settings()
