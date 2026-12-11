"""
KoreNet TymeBank South Africa Banking Rail Connector.

TymeBank Limited (South Africa) — digital retail/SME bank:
- PASA EFT / Same-Day EFT
- PayShap (real-time low-value)
- BankservAfrica RTC (Real-Time Clearing)
- SAMOS RTGS (SARB high-value real-time)

TymeBank API:
- Base URL: https://api.tymebank.co.za/v1
- Auth: OAuth2 client credentials + mutual TLS

TymeBank:
- BIC: CBZAZAJJ
- Universal Branch Code: 678910

Extends SARailConnector. FAIL CLOSED: any validation failure blocks the payment.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .sa_rail_connector import SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.TymeBank")

TYME_API_BASE = os.environ.get("TYME_BANK_API_BASE", "https://api.tymebank.co.za/v1")
TYME_AUTH_URL = os.environ.get(
    "TYME_BANK_AUTH_URL", "https://api.tymebank.co.za/oauth2/token"
)
TYME_BIC = "CBZAZAJJ"
TYME_BRANCH = "678910"

TYME_CHANNELS = {
    "DIGITAL": "TymeBank Digital Banking",
    "API_GATEWAY": "TymeBank API Gateway",
    "SWIFT_ALLIANCE": "TymeBank SWIFT Alliance Access",
}


class TymeBankConnector(H2HStatementMixin, SARailConnector):
    """TymeBank Limited connector — EFT / PayShap / RTC / SAMOS RTGS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "TYME_BANK"

    def __init__(self, rail_type: BankingRailType = BankingRailType.SAMOS_RTGS) -> None:
        super().__init__(
            bank_name="TymeBank Limited", bic=TYME_BIC, rail_type=rail_type
        )
        self._api_base_url = TYME_API_BASE
        self._auth_url = TYME_AUTH_URL
        self._channel = "API_GATEWAY"
        self._branch_code = TYME_BRANCH

    def connect(self, credentials: Dict[str, Any]) -> bool:
        self._channel = credentials.get(
            "channel", os.environ.get("TYME_BANK_H2H_CHANNEL", "API_GATEWAY")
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
                "Connected to TymeBank (%s): rail=%s, status=%s, channel=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
                self._channel,
            )
        return connected
