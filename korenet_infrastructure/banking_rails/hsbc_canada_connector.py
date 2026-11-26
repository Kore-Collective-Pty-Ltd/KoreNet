"""
KoreNet HSBC Bank Canada Banking Rail Connector.

HSBC Bank Canada (Canada — major). Retained per canada_topology.py; note that
HSBC Bank Canada's retail/commercial operations were acquired by RBC (transaction
closed 28 March 2024), so live routing on this BIC may fall back to correspondent
SWIFT until re-mapped. Rails:
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: HKBCCATTXXX · Institution number: 016 · API: HSBCnet.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.HSBCCanada")

HSBCCA_BIC = "HKBCCATTXXX"
HSBCCA_SWIFT = "HKBCCATT"
HSBCCA_COUNTRY = "CA"
HSBCCA_CURRENCY = "CAD"
HSBCCA_INSTITUTION = "016"
HSBCCA_API_BASE = os.environ.get(
    "HSBC_CANADA_API_BASE", "https://api.hsbc.ca/payments/v1"
)
HSBCCA_AUTH_URL = os.environ.get(
    "HSBC_CANADA_AUTH_URL", "https://api.hsbc.ca/oauth2/token"
)

HSBCCA_CHANNELS = {
    "HSBCNET": "HSBCnet",
    "PAYMENTS_API": "HSBC Canada Payments API",
    "SWIFT_ALLIANCE": "HSBC SWIFT Alliance Access",
}


class HSBCCanadaConnector(H2HStatementMixin, InternationalConnector):
    """HSBC Bank Canada connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "HSBC_CANADA"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="HSBC Bank Canada",
            bic=HSBCCA_BIC,
            country=HSBCCA_COUNTRY,
            currency=HSBCCA_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = HSBCCA_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = HSBCCA_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to HSBC Canada (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
