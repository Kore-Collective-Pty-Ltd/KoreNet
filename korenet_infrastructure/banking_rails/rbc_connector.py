"""
KoreNet Royal Bank of Canada (RBC) Banking Rail Connector.

Royal Bank of Canada (Canada — Big Six):
- Lynx (Bank of Canada high-value RTGS, real-time final), ACSS (retail batch
  clearing via Payments Canada), Interac e-Transfer (real-time retail),
  SWIFT gpi / ISO 20022 pacs.008 (cross-border).
- BIC: ROYCCAT2XXX · Institution number: 003 · API: RBC Express / RBC Payments.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.RBC")

RBC_BIC = "ROYCCAT2XXX"
RBC_SWIFT = "ROYCCAT2"
RBC_COUNTRY = "CA"
RBC_CURRENCY = "CAD"
RBC_INSTITUTION = "003"
RBC_API_BASE = os.environ.get("RBC_API_BASE", "https://api.rbc.com/payments/v1")
RBC_AUTH_URL = os.environ.get("RBC_AUTH_URL", "https://api.rbc.com/oauth2/token")

RBC_CHANNELS = {
    "RBC_EXPRESS": "RBC Express",
    "PAYMENTS_API": "RBC Payments API",
    "SWIFT_ALLIANCE": "RBC SWIFT Alliance Access",
}


class RBCConnector(H2HStatementMixin, InternationalConnector):
    """Royal Bank of Canada connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "RBC"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="Royal Bank of Canada",
            bic=RBC_BIC,
            country=RBC_COUNTRY,
            currency=RBC_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = RBC_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = RBC_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to RBC (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
