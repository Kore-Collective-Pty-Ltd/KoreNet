"""
KoreNet Bank of America Banking Rail Connector.

Dedicated connector for Bank of America (BIC: BOFAUS3NXXX).
Uses the international connector foundation with explicit US defaults
so BofA is handled via a dedicated route in the dispatcher.
"""

import logging
from typing import Any, Dict

from .base import BankingRailType
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.BankOfAmerica")

BOFA_BIC = "BOFAUS3NXXX"
BOFA_COUNTRY = "US"
BOFA_CURRENCY = "USD"


class BofaConnector(InternationalConnector):
    """
    Bank of America dedicated connector.

    Provides explicit BofA dispatch identity while reusing the validated
    international rail implementation for payment execution.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.FEDWIRE,
    ) -> None:
        super().__init__(
            bank_name="Bank of America",
            bic=BOFA_BIC,
            country=BOFA_COUNTRY,
            currency=BOFA_CURRENCY,
            rail_type=rail_type,
        )

    def connect(self, credentials: Dict[str, Any]) -> bool:
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Bank of America: rail=%s, status=%s",
                self.rail_type.value,
                self.connectivity_status,
            )
        return connected
