#!/usr/bin/env python3
"""
Black Screen Capture Service for Financial Transfers.

FAIL-CLOSED (remediation 2026-07-17). This service previously FABRICATED
financial state: it synthesised "vault balances" as a multiplier on the
requested transfer amount (balance = amount x10/x9/x2/x3), hardcoded account
"verification": "VERIFIED", and hardcoded "compliance_status": "CLEARED" /
"risk_score": "LOW" — none of it sourced from any bank. Presenting such
synthesised values as a bank/vault "black screen" proof is misrepresentation.

Per KoreNet doctrine (no_fabricated_verification), the service now fails closed:
every method raises rather than fabricate. A compliant implementation MUST
source each figure from a verified live bank-API response (see
korenet_infrastructure/banking_rails/*_connector.py get_account_balance) and
carry that provenance; until such a source exists there is nothing to capture.
"""

from typing import Dict, Any


class FabricationProhibitedError(RuntimeError):
    """Raised when code attempts to synthesise financial state with no verified source."""


class BlackScreenCaptureService:
    def __init__(self, transaction_data: Dict[str, Any]):
        self.transaction_data = transaction_data

    def capture_pre_transfer_state(self) -> Dict[str, Any]:
        """DISABLED — fabricated pre-transfer state. Fails closed."""
        raise FabricationProhibitedError(
            "capture_pre_transfer_state is disabled: it fabricated balances, "
            "verification and compliance/risk status with no verified bank source. "
            "Wire a verified live bank-API source (with provenance) before use."
        )

    def _capture_vault_balances(self) -> Dict[str, Any]:
        """DISABLED — balances were synthesised from a multiplier on the amount."""
        raise FabricationProhibitedError(
            "vault balances must come from a verified bank-API response, "
            "not a multiplier on the requested transfer amount."
        )

    def _capture_account_states(self) -> Dict[str, Any]:
        """DISABLED — verification status was hardcoded to 'VERIFIED'."""
        raise FabricationProhibitedError(
            "account verification status must come from a verified bank-API "
            "response, not a hardcoded 'VERIFIED'."
        )

    def _capture_monitoring_data(self) -> Dict[str, Any]:
        """DISABLED — compliance/risk status was hardcoded to 'CLEARED'/'LOW'."""
        raise FabricationProhibitedError(
            "compliance/risk status must come from a real screening result, "
            "not a hardcoded 'CLEARED'/'LOW'."
        )
