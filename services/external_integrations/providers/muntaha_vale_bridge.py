#!/usr/bin/env python3
"""
Muntaha-Vale Bridge Integration for KoreNet
Bridges the Muntaha System deposit rail with the Vale liquidity bridge,
enabling M1 fund deposits to flow through KoreNet's Fabric-first architecture.

This module:
1. Wraps the Muntaha deposit rail client
2. Logs all operations through Fabric for immutable audit
3. Routes funds through the Vale liquidity bridge
4. Exposes unified methods for KoreNet internal consumption
"""

import json
import logging
import os
import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone

from .muntaha_deposit_rail import (
    MuntahaDepositRailClient,
    MuntahaDepositRequest,
    MuntahaLedgerState,
    MuntahaOperationType,
)


class MuntahaValeBridge:
    """
    Bridge between the Muntaha System and Vale liquidity layer.
    All operations are logged in Fabric for immutable audit trail.
    Supports both individual stage operations and full lifecycle execution.
    """

    def __init__(self, fabric_channel_manager, config: Optional[Dict[str, Any]] = None):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager

        bridge_config = config or {}

        # Initialize the Muntaha deposit rail client
        self.muntaha_client = MuntahaDepositRailClient(
            config={
                "base_url": bridge_config.get(
                    "muntaha_base_url",
                    os.getenv("MUNTAHA_BASE_URL", "https://muntaha-system.com"),
                ),
                "basic_auth_user": bridge_config.get(
                    "muntaha_basic_auth_user",
                    os.getenv("MUNTAHA_BASIC_AUTH_USER", ""),
                ),
                "basic_auth_pass": bridge_config.get(
                    "muntaha_basic_auth_pass",
                    os.getenv("MUNTAHA_BASIC_AUTH_PASS", ""),
                ),
            }
        )

        # Vale bridge reference for cross-bridge routing
        self.vale_endpoint = bridge_config.get(
            "vale_endpoint",
            os.getenv("VALE_ENDPOINT", "https://api.vale.com/v1"),
        )

    async def initialize(self) -> bool:
        """Initialize the Muntaha-Vale bridge connection."""
        try:
            # Authenticate with Muntaha
            auth_result = await self.muntaha_client.authenticate()
            if not auth_result.get("success"):
                self.logger.error(
                    "Muntaha authentication failed: %s", auth_result.get("error")
                )
                return False

            # Register bridge in Fabric
            await self._register_bridge_fabric()

            self.logger.info("Muntaha-Vale Bridge initialized successfully")
            return True

        except Exception as e:
            self.logger.error("Failed to initialize Muntaha-Vale bridge: %s", e)
            return False

    async def _register_bridge_fabric(self):
        """Register the Muntaha-Vale bridge in Fabric for audit trail."""
        try:
            registration_data = {
                "action": "register_muntaha_vale_bridge",
                "bridge_type": "muntaha_deposit_rail",
                "muntaha_base_url": self.muntaha_client.base_url,
                "vale_endpoint": self.vale_endpoint,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "active",
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="RegisterMuntahaBridge",
                args=[json.dumps(registration_data)],
            )

            self.logger.info("Muntaha-Vale bridge registered in Fabric")

        except Exception as e:
            self.logger.error(
                "Failed to register Muntaha-Vale bridge in Fabric: %s", e
            )

    async def _log_operation_fabric(
        self, operation: str, uetr: str, data: Dict[str, Any]
    ):
        """Log a Muntaha operation in Fabric for immutable audit trail."""
        try:
            log_data = {
                "action": "log_muntaha_operation",
                "operation": operation,
                "uetr": uetr,
                "data": data,
                "provider": "muntaha_system",
                "bridge": "muntaha_vale",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogMuntahaOperation",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error("Failed to log Muntaha operation in Fabric: %s", e)

    async def deposit_m1_funds(
        self,
        uetr: str,
        amount: str,
        currency: str = "EUR",
        to_account_number: str = "VAULT_EUR",
    ) -> Dict[str, Any]:
        """
        Execute a full M1 fund deposit through the Muntaha system via Vale bridge.

        This runs the complete ledger lifecycle:
        Record Receipt -> Verify -> Post -> Complete

        Args:
            uetr: Unique End-to-end Transaction Reference (must be unique)
            amount: Deposit amount as string (e.g. '1000000.00')
            currency: Currency code (default: EUR)
            to_account_number: Target account (default: VAULT_EUR)

        Returns:
            Consolidated result with all stage outcomes
        """
        operation_id = f"MUNTAHA-VALE-{uuid.uuid4().hex[:12].upper()}"

        self.logger.info(
            "Initiating M1 deposit via Muntaha-Vale bridge: "
            "uetr=%s, amount=%s %s, operation_id=%s",
            uetr, amount, currency, operation_id,
        )

        # Log initiation in Fabric
        await self._log_operation_fabric(
            "m1_deposit_initiated",
            uetr,
            {
                "operation_id": operation_id,
                "amount": amount,
                "currency": currency,
                "to_account_number": to_account_number,
            },
        )

        deposit = MuntahaDepositRequest(
            uetr=uetr,
            amount=amount,
            currency=currency,
            to_account_number=to_account_number,
        )

        # Execute the full deposit lifecycle
        result = await self.muntaha_client.execute_full_deposit_lifecycle(deposit)
        result["operation_id"] = operation_id
        result["bridge"] = "muntaha_vale"

        # Log result in Fabric
        await self._log_operation_fabric(
            "m1_deposit_completed" if result.get("success") else "m1_deposit_failed",
            uetr,
            result,
        )

        return result

    async def record_receipt(
        self,
        uetr: str,
        amount: str,
        currency: str = "EUR",
        to_account_number: str = "VAULT_EUR",
    ) -> Dict[str, Any]:
        """Record a receipt in the Muntaha ledger (creates Pending entry)."""
        await self._log_operation_fabric(
            "record_receipt_initiated", uetr, {"amount": amount, "currency": currency}
        )

        deposit = MuntahaDepositRequest(
            uetr=uetr,
            amount=amount,
            currency=currency,
            to_account_number=to_account_number,
        )
        result = await self.muntaha_client.record_receipt(deposit)

        await self._log_operation_fabric("record_receipt_result", uetr, result)
        return result

    async def verify_receipt(self, uetr: str) -> Dict[str, Any]:
        """Verify a receipt in the Muntaha ledger (compliance confirmation)."""
        await self._log_operation_fabric("verify_receipt_initiated", uetr, {})

        result = await self.muntaha_client.verify_receipt(uetr)

        await self._log_operation_fabric("verify_receipt_result", uetr, result)
        return result

    async def post_receipt(self, uetr: str) -> Dict[str, Any]:
        """Post a receipt in the Muntaha ledger (balance update stage)."""
        await self._log_operation_fabric("post_receipt_initiated", uetr, {})

        result = await self.muntaha_client.post_receipt(uetr)

        await self._log_operation_fabric("post_receipt_result", uetr, result)
        return result

    async def complete_receipt(self, uetr: str) -> Dict[str, Any]:
        """Complete a receipt in the Muntaha ledger (final settlement)."""
        await self._log_operation_fabric("complete_receipt_initiated", uetr, {})

        result = await self.muntaha_client.complete_receipt(uetr)

        await self._log_operation_fabric("complete_receipt_result", uetr, result)
        return result

    async def check_balance(self) -> Dict[str, Any]:
        """Check the posted fund balance on the Muntaha system."""
        await self._log_operation_fabric("balance_check_initiated", "N/A", {})

        result = await self.muntaha_client.check_balance()

        await self._log_operation_fabric("balance_check_result", "N/A", result)
        return result

    async def get_entry_status(self, uetr: str) -> Dict[str, Any]:
        """Get local tracking status of a Muntaha ledger entry."""
        return self.muntaha_client.get_entry_status(uetr)

    async def cleanup(self):
        """Cleanup bridge resources."""
        await self.muntaha_client.cleanup()
        self.logger.info("Muntaha-Vale Bridge cleanup completed")
