"""
KoreNet Bank Zero South Africa Banking Rail Connector.

Bank Zero Mutual Bank (South Africa) — digital mutual bank:
- PASA EFT / Same-Day EFT
- PayShap (real-time low-value)
- BankservAfrica RTC (Real-Time Clearing)
- SAMOS RTGS (SARB high-value real-time)

Bank Zero API:
- Base URL: https://api.bankzero.co.za/v1
- Auth: OAuth2 client credentials + mutual TLS

Bank Zero:
- BIC: ZERMZAJJ
- Universal Branch Code: 888000

Extends SARailConnector. FAIL CLOSED: any validation failure blocks the payment.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .sa_rail_connector import SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.BankZero")

BANKZERO_API_BASE = os.environ.get(
    "BANK_ZERO_API_BASE", "https://api.bankzero.co.za/v1"
)
BANKZERO_AUTH_URL = os.environ.get(
    "BANK_ZERO_AUTH_URL", "https://api.bankzero.co.za/oauth2/token"
)
BANKZERO_BIC = "ZERMZAJJ"
BANKZERO_BRANCH = "888000"

BANKZERO_CHANNELS = {
    "APP": "Bank Zero App Banking",
    "API_GATEWAY": "Bank Zero API Gateway",
    "SWIFT_ALLIANCE": "Bank Zero SWIFT Alliance Access",
}


class BankZeroConnector(H2HStatementMixin, SARailConnector):
    """Bank Zero Mutual Bank connector — EFT / PayShap / RTC / SAMOS RTGS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "BANK_ZERO"

    def __init__(self, rail_type: BankingRailType = BankingRailType.SAMOS_RTGS) -> None:
        super().__init__(
            bank_name="Bank Zero Mutual Bank", bic=BANKZERO_BIC, rail_type=rail_type
        )
        self._api_base_url = BANKZERO_API_BASE
        self._auth_url = BANKZERO_AUTH_URL
        self._channel = "API_GATEWAY"
        self._branch_code = BANKZERO_BRANCH

    def connect(self, credentials: Dict[str, Any]) -> bool:
        self._channel = credentials.get(
            "channel", os.environ.get("BANK_ZERO_H2H_CHANNEL", "API_GATEWAY")
        )
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("auth_url"):
            self._auth_url = str(credentials["auth_url"]).strip()
        credentials = dict(credentials)
        credentials.setdefault("token_url", self._auth_url)
        credentials.setdefault("api_base_url", self._api_base_url)
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Bank Zero (%s): rail=%s, status=%s, channel=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
                self._channel,
            )
        return connected
