"""
KoreNet Toronto-Dominion Bank (TD Canada) Banking Rail Connector.

The Toronto-Dominion Bank (Canada — Big Six). Distinct from TD Bank, N.A. (the
US subsidiary, BIC TDOMUS33XXX) handled by TDBankUSConnector:
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: TDOMCATTXXX · Institution number: 004 · API: TD Commercial / TD APIs.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.TDCanada")

TDCA_BIC = "TDOMCATTXXX"
TDCA_SWIFT = "TDOMCATT"
TDCA_COUNTRY = "CA"
TDCA_CURRENCY = "CAD"
TDCA_INSTITUTION = "004"
TDCA_API_BASE = os.environ.get("TD_CANADA_API_BASE", "https://api.td.com/payments/v1")
TDCA_AUTH_URL = os.environ.get("TD_CANADA_AUTH_URL", "https://api.td.com/oauth2/token")

TDCA_CHANNELS = {
    "TD_COMMERCIAL": "TD Commercial Banking",
    "PAYMENTS_API": "TD Payments API",
    "SWIFT_ALLIANCE": "TD SWIFT Alliance Access",
}


class TDCanadaConnector(H2HStatementMixin, InternationalConnector):
    """The Toronto-Dominion Bank (Canada) connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "TD_CANADA"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="The Toronto-Dominion Bank",
            bic=TDCA_BIC,
            country=TDCA_COUNTRY,
            currency=TDCA_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = TDCA_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = TDCA_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to TD Canada (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
