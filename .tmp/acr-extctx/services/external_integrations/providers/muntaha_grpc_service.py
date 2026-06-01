#!/usr/bin/env python3
"""
Muntaha Deposit Rail gRPC Service for KoreNet
Exposes the Muntaha M1 deposit rail operations via gRPC for internal
module-to-module communication through Fabric.

This service is the Python-side gRPC counterpart to the proto definition
at Fabric.Data/Protos/muntaha_deposit_rail.proto and serves as the
bridge between KoreNet's internal gRPC mesh and the Muntaha REST API.

gRPC Endpoint: fabric-grpc.korenet-prod.svc.cluster.local:50051 (internal)
               fabric.korenet.cloud:443 (external)
"""

import asyncio
import json
import logging
import os
import uuid
from concurrent import futures
from datetime import datetime, timezone
from typing import Dict, Any, Optional

import grpc

from .muntaha_deposit_rail import (
    MuntahaDepositRailClient,
    MuntahaDepositRequest,
    MuntahaLedgerState,
)
from .muntaha_vale_bridge import MuntahaValeBridge
from . import muntaha_deposit_rail_pb2 as pb2
from . import muntaha_deposit_rail_pb2_grpc as pb2_grpc


logger = logging.getLogger(__name__)


class MuntahaDepositRailServicer(pb2_grpc.MuntahaDepositRailServicer):
    """
    gRPC servicer for the Muntaha System M1 Deposit Rail.
    Implements the fabric.muntaha.v1.MuntahaDepositRail service.

    This servicer wraps the MuntahaValeBridge for Fabric-audited operations,
    and falls back to the direct MuntahaDepositRailClient when needed.
    """

    def __init__(
        self,
        vale_bridge: Optional[MuntahaValeBridge] = None,
        direct_client: Optional[MuntahaDepositRailClient] = None,
    ):
        self.vale_bridge = vale_bridge
        self.direct_client = direct_client or MuntahaDepositRailClient()
        self.logger = logging.getLogger(__name__)

    async def ExecuteFullDeposit(self, request, context):
        """Execute the full deposit lifecycle (Record -> Verify -> Post -> Complete)."""
        uetr = request.uetr
        amount = request.amount
        currency = request.currency or "EUR"
        to_account_number = request.to_account_number or "VAULT_EUR"

        self.logger.info(
            "gRPC ExecuteFullDeposit: uetr=%s, amount=%s %s",
            uetr, amount, currency,
        )

        try:
            if self.vale_bridge:
                result = await self.vale_bridge.deposit_m1_funds(
                    uetr=uetr,
                    amount=amount,
                    currency=currency,
                    to_account_number=to_account_number,
                )
            else:
                deposit = MuntahaDepositRequest(
                    uetr=uetr,
                    amount=amount,
                    currency=currency,
                    to_account_number=to_account_number,
                )
                result = await self.direct_client.execute_full_deposit_lifecycle(deposit)

            return self._build_full_deposit_response(result, uetr)

        except Exception as e:
            self.logger.error("gRPC ExecuteFullDeposit error: %s", e)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return self._build_full_deposit_response(
                {"success": False, "error": str(e)}, uetr
            )

    async def RecordReceipt(self, request, context):
        """Record a receipt in the Muntaha ledger (creates Pending entry)."""
        uetr = request.uetr
        amount = request.amount
        currency = request.currency or "EUR"
        to_account_number = request.to_account_number or "VAULT_EUR"

        self.logger.info(
            "gRPC RecordReceipt: uetr=%s, amount=%s %s", uetr, amount, currency
        )

        try:
            if self.vale_bridge:
                result = await self.vale_bridge.record_receipt(
                    uetr=uetr,
                    amount=amount,
                    currency=currency,
                    to_account_number=to_account_number,
                )
            else:
                deposit = MuntahaDepositRequest(
                    uetr=uetr,
                    amount=amount,
                    currency=currency,
                    to_account_number=to_account_number,
                )
                result = await self.direct_client.record_receipt(deposit)

            return pb2.MuntahaRecordReceiptResponse(
                success=result.get("success", False),
                status=result.get("status") or "",
                tx_id=result.get("tx_id") or "",
                created_at=result.get("created_at") or "",
                uetr=uetr,
                ledger_state=result.get("ledger_state") or "",
                error=result.get("error") or "",
            )

        except Exception as e:
            self.logger.error("gRPC RecordReceipt error: %s", e)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return pb2.MuntahaRecordReceiptResponse(
                success=False, uetr=uetr, error=str(e)
            )

    async def VerifyReceipt(self, request, context):
        """Verify a receipt (compliance confirmation)."""
        return await self._execute_stage("verify", request.uetr, context)

    async def PostReceipt(self, request, context):
        """Post a receipt (balance update stage)."""
        return await self._execute_stage("post", request.uetr, context)

    async def CompleteReceipt(self, request, context):
        """Complete a receipt (final settlement state)."""
        return await self._execute_stage("complete", request.uetr, context)

    async def CheckBalance(self, request, context):
        """Check the posted fund balance."""
        self.logger.info("gRPC CheckBalance called")

        try:
            if self.vale_bridge:
                result = await self.vale_bridge.check_balance()
            else:
                result = await self.direct_client.check_balance()

            return pb2.MuntahaBalanceResponse(
                success=result.get("success", False),
                balance=result.get("balance") or "",
                currency=result.get("currency") or "",
                account_reference=result.get("account_reference") or "",
                timestamp=result.get("timestamp") or "",
                error=result.get("error") or "",
            )

        except Exception as e:
            self.logger.error("gRPC CheckBalance error: %s", e)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return pb2.MuntahaBalanceResponse(success=False, error=str(e))

    async def GetEntryStatus(self, request, context):
        """Get the status of a Muntaha ledger entry by UETR."""
        uetr = request.uetr
        self.logger.info("gRPC GetEntryStatus: uetr=%s", uetr)

        try:
            if self.vale_bridge:
                result = await self.vale_bridge.get_entry_status(uetr)
            else:
                result = self.direct_client.get_entry_status(uetr)

            return pb2.MuntahaStatusResponse(
                success="error" not in result,
                uetr=result.get("uetr") or uetr,
                tx_id=result.get("tx_id") or "",
                amount=result.get("amount") or "",
                currency=result.get("currency") or "",
                to_account_number=result.get("to_account_number") or "",
                state=result.get("state") or "",
                created_at=result.get("created_at") or "",
                verified_at=result.get("verified_at") or "",
                posted_at=result.get("posted_at") or "",
                completed_at=result.get("completed_at") or "",
                error=result.get("error") or "",
            )

        except Exception as e:
            self.logger.error("gRPC GetEntryStatus error: %s", e)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return pb2.MuntahaStatusResponse(
                success=False, uetr=uetr, error=str(e)
            )

    # ─── Private Helpers ──────────────────────────────────────────────

    async def _execute_stage(self, stage: str, uetr: str, context):
        """Execute an individual stage operation via the bridge or direct client."""
        self.logger.info("gRPC %s: uetr=%s", stage, uetr)

        try:
            if self.vale_bridge:
                if stage == "verify":
                    result = await self.vale_bridge.verify_receipt(uetr)
                elif stage == "post":
                    result = await self.vale_bridge.post_receipt(uetr)
                elif stage == "complete":
                    result = await self.vale_bridge.complete_receipt(uetr)
                else:
                    result = {"success": False, "error": f"Unknown stage: {stage}"}
            else:
                if stage == "verify":
                    result = await self.direct_client.verify_receipt(uetr)
                elif stage == "post":
                    result = await self.direct_client.post_receipt(uetr)
                elif stage == "complete":
                    result = await self.direct_client.complete_receipt(uetr)
                else:
                    result = {"success": False, "error": f"Unknown stage: {stage}"}

            return pb2.MuntahaStageResponse(
                success=result.get("success", False),
                operation=stage,
                uetr=uetr,
                ledger_state=result.get("ledger_state") or "",
                error=result.get("error") or "",
                timestamp=datetime.now(timezone.utc).isoformat(),
            )

        except Exception as e:
            self.logger.error("gRPC %s error: %s", stage, e)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return pb2.MuntahaStageResponse(
                success=False,
                operation=stage,
                uetr=uetr,
                error=str(e),
                timestamp=datetime.now(timezone.utc).isoformat(),
            )

    @staticmethod
    def _build_full_deposit_response(
        result: Dict[str, Any], uetr: str
    ) -> pb2.MuntahaFullDepositResponse:
        """Build a full deposit response protobuf from a lifecycle result."""
        stages = result.get("stages", {})

        def _build_stage_result(stage_data: Dict[str, Any]) -> pb2.MuntahaStageResult:
            return pb2.MuntahaStageResult(
                success=stage_data.get("success", False),
                operation=stage_data.get("operation") or "",
                ledger_state=stage_data.get("ledger_state") or "",
                error=stage_data.get("error") or "",
                timestamp=stage_data.get("timestamp") or "",
            )

        return pb2.MuntahaFullDepositResponse(
            success=result.get("success", False),
            lifecycle_id=result.get("lifecycle_id") or "",
            uetr=uetr,
            tx_id=result.get("tx_id") or "",
            final_state=result.get("final_state") or "",
            kore_id=result.get("kore_id") or "",
            error=result.get("error") or "",
            timestamp=result.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            record_result=_build_stage_result(stages.get("record_receipt", {})),
            verify_result=_build_stage_result(stages.get("verify_receipt", {})),
            post_result=_build_stage_result(stages.get("post_receipt", {})),
            complete_result=_build_stage_result(stages.get("complete_receipt", {})),
        )


def create_muntaha_grpc_servicer(
    fabric_channel_manager=None,
    config: Optional[Dict[str, Any]] = None,
) -> MuntahaDepositRailServicer:
    """
    Factory function to create a MuntahaDepositRailServicer
    with optional Vale bridge integration.
    """
    vale_bridge = None
    if fabric_channel_manager:
        vale_bridge = MuntahaValeBridge(
            fabric_channel_manager=fabric_channel_manager,
            config=config,
        )

    direct_client = MuntahaDepositRailClient(config=config)

    return MuntahaDepositRailServicer(
        vale_bridge=vale_bridge,
        direct_client=direct_client,
    )
