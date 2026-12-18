"""
KoreNet Bank of Montreal (BMO) Banking Rail Connector.

Bank of Montreal (Canada — Big Six):
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: BOFMCAM2XXX · Institution number: 001 · API: BMO Online Banking for Business.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.BMO")

BMO_BIC = "BOFMCAM2XXX"
BMO_SWIFT = "BOFMCAM2"
BMO_COUNTRY = "CA"
BMO_CURRENCY = "CAD"
BMO_INSTITUTION = "001"
BMO_API_BASE = os.environ.get("BMO_API_BASE", "https://api.bmo.com/payments/v1")
BMO_AUTH_URL = os.environ.get("BMO_AUTH_URL", "https://api.bmo.com/oauth2/token")

BMO_CHANNELS = {
    "BMO_OBB": "BMO Online Banking for Business",
    "PAYMENTS_API": "BMO Payments API",
    "SWIFT_ALLIANCE": "BMO SWIFT Alliance Access",
}


class BMOConnector(H2HStatementMixin, InternationalConnector):
    """Bank of Montreal connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "BMO"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="Bank of Montreal",
            bic=BMO_BIC,
            country=BMO_COUNTRY,
            currency=BMO_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = BMO_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = BMO_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to BMO (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
