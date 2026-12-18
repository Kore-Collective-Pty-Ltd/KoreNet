"""
KoreNet Desjardins Group Banking Rail Connector.

Fédération des caisses Desjardins du Québec — Desjardins Group (Canada's largest
co-operative financial group, a Payments Canada direct clearer):
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: CCDQCAMMXXX · Institution number: 815 · API: AccesD Affaires.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.Desjardins")

DESJ_BIC = "CCDQCAMMXXX"
DESJ_SWIFT = "CCDQCAMM"
DESJ_COUNTRY = "CA"
DESJ_CURRENCY = "CAD"
DESJ_INSTITUTION = "815"
DESJ_API_BASE = os.environ.get(
    "DESJARDINS_API_BASE", "https://api.desjardins.com/payments/v1"
)
DESJ_AUTH_URL = os.environ.get(
    "DESJARDINS_AUTH_URL", "https://api.desjardins.com/oauth2/token"
)

DESJ_CHANNELS = {
    "ACCESD_AFFAIRES": "AccesD Affaires",
    "PAYMENTS_API": "Desjardins Payments API",
    "SWIFT_ALLIANCE": "Desjardins SWIFT Alliance Access",
}


class DesjardinsConnector(H2HStatementMixin, InternationalConnector):
    """Desjardins Group connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "DESJARDINS"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="Fédération des caisses Desjardins du Québec",
            bic=DESJ_BIC,
            country=DESJ_COUNTRY,
            currency=DESJ_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = DESJ_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = DESJ_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Desjardins (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
