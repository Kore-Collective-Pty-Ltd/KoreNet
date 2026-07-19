"""Shared test fixtures for PCR."""

from __future__ import annotations

from typing import Dict, List, Optional

import pytest
from pcr.config import Settings
from pcr.models import ConfirmationEvidence, PendingPayment


class FakeSources:
    """In-memory Sources implementation for tests."""

    def __init__(
        self,
        pending: Optional[List[PendingPayment]] = None,
        evidence: Optional[Dict[str, ConfirmationEvidence]] = None,
    ) -> None:
        self._pending = pending or []
        self._evidence = evidence or {}

    def get_pending_payments(self, max_batch: int) -> List[PendingPayment]:
        return self._pending[:max_batch]

    def get_evidence(self, uetr: str) -> Optional[ConfirmationEvidence]:
        return self._evidence.get(uetr)


@pytest.fixture
def settings() -> Settings:
    return Settings()
