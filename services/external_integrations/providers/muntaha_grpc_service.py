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


# ---------------------------------------------------------------------------
# Fail-closed settlement gate (BYPASS remediation)
#
# VerifyReceipt / PostReceipt / CompleteReceipt / ExecuteFullDeposit drive an
# EXTERNAL ledger through its settlement lifecycle — post updates the balance,
# complete is final settlement. Previously any caller that could reach this
# gRPC endpoint could run a deposit end-to-end to COMPLETED with no KoreNet
# governance at all, and the direct REST client silently bypassed the
# Fabric-audited vale bridge.
#
# Now, for every settlement-stage RPC:
#   * MUNTAHA_SETTLEMENT_MUTATIONS_ENABLED must be "true" — the platform must
#     explicitly arm settlement mutation on this surface (default: blocked).
#   * The caller must present ``x-kore-decision-ref`` metadata naming the
#     durable governed decision (runbook-executor approval / durable outcome
#     decision) that authorises the mutation. The ref is logged on every call
#     for the audit trail.
# For balance-affecting and terminal stages (post, complete, full lifecycle)
# the Fabric-audited vale bridge is REQUIRED; the unaudited direct REST path
# is refused unless MUNTAHA_ALLOW_UNAUDITED_DIRECT_RAIL=true is set
# explicitly (loud operator opt-in, logged as such).
# ---------------------------------------------------------------------------

_SETTLEMENT_MUTATION_ENABLED = (
    os.getenv("MUNTAHA_SETTLEMENT_MUTATIONS_ENABLED", "").strip().lower() == "true"
)
_ALLOW_UNAUDITED_DIRECT = (
    os.getenv("MUNTAHA_ALLOW_UNAUDITED_DIRECT_RAIL", "").strip().lower() == "true"
)
_DECISION_REF_METADATA = "x-kore-decision-ref"


def _metadata_value(context: Any, key: str) -> Optional[str]:
    try:
        for k, v in context.invocation_metadata():
            if k.lower() == key:
                return v
    except Exception:
        return None
    return None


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

    # ─── Settlement gate ──────────────────────────────────────────────

    def _settlement_gate_failure(
        self, context, capability: str, *, requires_audit: bool
    ) -> Optional[str]:
        """Return a block reason string, or None when the call may proceed.

        Sets the gRPC status code/details on ``context`` when blocked so the
        caller receives an explicit governance refusal, never a silent
        fallthrough.
        """
        if not _SETTLEMENT_MUTATION_ENABLED:
            reason = (
                f"{capability} blocked: MUNTAHA_SETTLEMENT_MUTATIONS_ENABLED "
                "is not 'true' — settlement mutation on this rail requires "
                "explicit platform arming."
            )
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(reason)
            self.logger.warning("muntaha gate block: %s", reason)
            return reason

        decision_ref = (_metadata_value(context, _DECISION_REF_METADATA) or "").strip()
        if not decision_ref:
            reason = (
                f"{capability} blocked: gRPC metadata "
                f"'{_DECISION_REF_METADATA}' is required and must name the "
                "durable governed decision (runbook-executor approval / "
                "outcome-decision record) authorising this settlement stage."
            )
            context.set_code(grpc.StatusCode.PERMISSION_DENIED)
            context.set_details(reason)
            self.logger.warning("muntaha gate block: %s", reason)
            return reason

        if requires_audit and self.vale_bridge is None and not _ALLOW_UNAUDITED_DIRECT:
            reason = (
                f"{capability} blocked: no Fabric-audited vale bridge is "
                "bound, and the unaudited direct rail path is refused for "
                "balance-affecting/terminal stages. Dependency: a configured "
                "fabric_channel_manager, or explicit "
                "MUNTAHA_ALLOW_UNAUDITED_DIRECT_RAIL=true (operator opt-in)."
            )
            context.set_code(grpc.StatusCode.UNAVAILABLE)
            context.set_details(reason)
            self.logger.warning("muntaha gate block: %s", reason)
            return reason

        self.logger.info(
            "muntaha gate pass: capability=%s decisionRef=%s audited=%s",
            capability,
            decision_ref,
            self.vale_bridge is not None,
        )
        return None

    async def ExecuteFullDeposit(self, request, context):
        """Execute the full deposit lifecycle (Record -> Verify -> Post -> Complete)."""
        uetr = request.uetr
        amount = request.amount
        currency = request.currency or "EUR"
        to_account_number = request.to_account_number or "VAULT_EUR"

        blocked = self._settlement_gate_failure(
            context, "ExecuteFullDeposit", requires_audit=True
        )
        if blocked:
            return self._build_full_deposit_response(
                {"success": False, "error": blocked, "blocked": True}, uetr
            )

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

    # Stages that mutate settlement state. ``post`` updates the ledger balance
    # and ``complete`` is final settlement — both additionally require the
    # Fabric-audited vale bridge (unaudited direct rail refused).
    _STAGE_REQUIRES_AUDIT = {"post": True, "complete": True, "verify": False}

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
        blocked = self._settlement_gate_failure(
            context,
            f"{stage.title()}Receipt",
            requires_audit=self._STAGE_REQUIRES_AUDIT.get(stage, True),
        )
        if blocked:
            return pb2.MuntahaStageResponse(
                success=False,
                operation=stage,
                uetr=uetr,
                error=blocked,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )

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
