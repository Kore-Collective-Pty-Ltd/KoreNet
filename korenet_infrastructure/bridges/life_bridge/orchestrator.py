"""L.I.F.E. Bridge orchestrator - the single unified KoreBridge surface.

Flow (fail-closed at every step):
  1. Fail-gate the request payload (no mock/stub/sample content).
  2. PNR preflight (GO-LIVE must be Armed, killSwitch clear).
  3. Resolve asset + corridor policy + governance.
  4. Select the execution lane (policy/asset-driven).
  5. Run the six-layer settlement pipeline (ledger, oracle, chain, anchor, events).
  6. Return a signed receipt; on any failure compensate + route an error event.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from korenet_infrastructure.api._sovereign_gate import emit_error_event, pnr_preflight
from korenet_infrastructure.api.business_module_base import (
    FailGateError,
    assert_not_stubbed,
)

from .chain import ChainExecutor, build_chain_executor
from .channels import BridgeEventPublisher, build_fabric_broadcaster
from .config import LifeBridgeConfig, load_config
from .escrow import BridgeEscrowAdapter
from .lanes import select_lane
from .ledger import LifeLedger
from .models import (
    BridgeError,
    BridgeErrorCode,
    BridgeLane,
    BridgeQuote,
    BridgeReceipt,
    BridgeRequest,
)
from .channels import SETTLEMENT_CHANNEL, NOTIFICATION_CHANNEL
from .oracle import BridgeOracle
from .settlement import SixLayerSettlement
from .exchange import ValeExchangeExecutor
from .governance import enforce_bridge_governance
from . import metrics as bridge_metrics
from .finality_bridge import record_bridge_settled
from .sovereign_stack_integration import record_settlement_cross_integration
from .vale import BridgeValeAdapter

logger = logging.getLogger("KoreNet.LifeBridge.Orchestrator")


class LifeBridgeOrchestrator:
    """Production orchestration surface for the KoreChain?Ethereum bridge."""

    def __init__(
        self,
        config: Optional[LifeBridgeConfig] = None,
        *,
        publisher: Optional[BridgeEventPublisher] = None,
        ledger: Optional[LifeLedger] = None,
        chain_executor: Optional[ChainExecutor] = None,
        htlc_executor: object = None,
        escrow: Optional[BridgeEscrowAdapter] = None,
        vale: Optional[BridgeValeAdapter] = None,
        exchange_executor: Optional[ValeExchangeExecutor] = None,
    ) -> None:
        self._config = config or load_config()
        # Wire Fabric to the bridge (and escrow): events broadcast to the
        # canonical channels when a FabricChannelManager is registered.
        self._publisher = publisher or BridgeEventPublisher(build_fabric_broadcaster())
        self._ledger = ledger or LifeLedger()
        # Injected executor is honoured (tests / multi-pair); otherwise the real
        # env-backed executor is constructed lazily at execute() time so the
        # orchestrator can be created without chain credentials.
        self._injected_executor = chain_executor
        self._injected_htlc = htlc_executor
        # Pair escrow with the bridge (always on) and Vale (optional provider).
        self._escrow = escrow or BridgeEscrowAdapter()
        self._vale = vale if vale is not None else BridgeValeAdapter.from_environment()
        self._injected_exchange = exchange_executor

    @property
    def config(self) -> LifeBridgeConfig:
        return self._config

    @property
    def vale_paired(self) -> bool:
        return bool(self._vale and self._vale.available)

    def escrow_snapshot(self) -> dict:
        return self._escrow.snapshot() if self._escrow else {}

    def _resolve(self, request: BridgeRequest):
        asset = self._config.asset(request.asset_symbol)
        if asset is None:
            raise BridgeError(
                BridgeErrorCode.UNKNOWN_ASSET,
                f"Unknown asset '{request.asset_symbol}'.",
                http_status=404,
            )
        corridor = self._config.corridor_policy(request.corridor)
        if corridor is None:
            raise BridgeError(
                BridgeErrorCode.CORRIDOR_DISABLED,
                f"Unknown corridor '{request.corridor}'.",
                http_status=404,
            )
        return asset, corridor

    def _oracle(self, corridor) -> BridgeOracle:
        return BridgeOracle(
            self._config.oracle_signer_keys,
            quorum=corridor.signer_quorum,
            quorum_size=corridor.signer_set_size,
        )

    def quote(self, request: BridgeRequest) -> BridgeQuote:
        """Return a non-binding quote (lane + fee + finality). No value movement."""
        self._failgate(request)
        asset, corridor = self._resolve(request)
        lane = select_lane(request, asset, corridor, self._config)
        # Fee model: 0 by default; corridors may carry a bps fee via metadata in
        # future. We never invent a non-zero fee silently.
        fee = request.amount * 0
        source_chain_id = (
            self._config.korechain_chain_id
            if request.direction.value == "KORECHAIN_TO_ETHEREUM"
            else self._config.ethereum_chain_id
        )
        dest_chain_id = (
            self._config.ethereum_chain_id
            if request.direction.value == "KORECHAIN_TO_ETHEREUM"
            else self._config.korechain_chain_id
        )
        return BridgeQuote(
            transfer_id=request.transfer_id,
            direction=request.direction,
            lane=lane,
            asset_symbol=asset.symbol,
            amount=request.amount,
            fee=fee,
            net_amount=request.amount - fee,
            source_chain_id=source_chain_id,
            dest_chain_id=dest_chain_id,
            min_finality_confirmations=corridor.min_finality_confirmations,
            signer_quorum=corridor.signer_quorum,
            signer_set_size=corridor.signer_set_size,
            drift_threshold_bps=corridor.drift_threshold_bps,
        )

    def execute(self, request: BridgeRequest) -> BridgeReceipt:
        """Execute a bridge transfer end-to-end. Fail-closed; never simulates."""
        start = time.monotonic()
        try:
            self._failgate(request)
            pnr_preflight(request.correlation_id, source="LifeBridge.execute")
            asset, corridor = self._resolve(request)
            lane = select_lane(request, asset, corridor, self._config)
            enforce_bridge_governance(
                request, asset=asset, corridor=corridor, lane=lane, config=self._config
            )
            bridge_metrics.record_request(lane.value, request.direction.value)
            executor = build_chain_executor(self._config, self._injected_executor)
            htlc_executor = self._build_htlc_executor()
            exchange_executor = self._build_exchange_executor(lane)
            pipeline = SixLayerSettlement(
                config=self._config,
                ledger=self._ledger,
                oracle=self._oracle(corridor),
                publisher=self._publisher,
                executor=executor,
                htlc_executor=htlc_executor,
                escrow=self._escrow,
                exchange_executor=exchange_executor,
            )
            receipt = pipeline.execute(
                request, asset=asset, corridor=corridor, lane=lane
            )
            record_settlement_cross_integration(receipt, request)
            # Unified settlement boundary: project the settled bridge transfer
            # into PaymentFinality (Rail=CRYPTO, walked to INTERBANK_SETTLED
            # with authenticated evidence) so bank and DLT transfers share the
            # same final-settlement surface. Best-effort — failures route to
            # the outbox/Service Bus/Teams, never to a silent drop.
            record_bridge_settled(receipt, request)
            bridge_metrics.record_completed(lane.value, time.monotonic() - start)
            return receipt
        except BridgeError as exc:
            bridge_metrics.record_failed(
                str(getattr(exc, "context", {}).get("lane", "unknown")),
                exc.code.value,
            )
            emit_error_event(
                code=exc.code.value,
                message=exc.message,
                category=exc.category,
                correlation_id=request.correlation_id,
                source="LifeBridge.execute",
                severity=(
                    "CRITICAL"
                    if exc.code
                    in (
                        BridgeErrorCode.CHAIN_REORG,
                        BridgeErrorCode.ORACLE_DISAGREEMENT,
                        BridgeErrorCode.ORACLE_BAD_SIGNATURE,
                    )
                    else "HIGH"
                ),
                context={"transferId": request.transfer_id, **exc.context},
            )
            raise

    def _build_htlc_executor(self):
        if self._injected_htlc is not None:
            return self._injected_htlc
        from .htlc import HtlcAtomicSwapExecutor

        return HtlcAtomicSwapExecutor.from_environment(self._config)

    def _build_exchange_executor(self, lane: BridgeLane) -> Optional[ValeExchangeExecutor]:
        if lane != BridgeLane.VALE_EXCHANGE:
            return None
        if self._injected_exchange is not None:
            return self._injected_exchange

        def _publish(event_type: str, data: dict) -> str:
            channel = (
                SETTLEMENT_CHANNEL
                if event_type.startswith("bridge.exchange")
                or event_type.startswith("bridge.route")
                or event_type.startswith("bridge.source")
                or event_type.startswith("bridge.destination")
                else NOTIFICATION_CHANNEL
            )
            return self._publisher.publish(channel, event_type, data)

        return ValeExchangeExecutor(
            self._config,
            event_publisher=_publish,
        )

    def _failgate(self, request: BridgeRequest) -> None:
        try:
            assert_not_stubbed(
                {
                    "asset": request.asset_symbol,
                    "fromAddress": request.from_address,
                    "toAddress": request.to_address,
                    "corridor": request.corridor,
                    "metadata": request.metadata,
                }
            )
        except FailGateError as exc:
            raise BridgeError(
                BridgeErrorCode.FAILGATED_PAYLOAD,
                str(exc),
                http_status=422,
                context={"transferId": request.transfer_id},
            ) from exc


_singleton: Optional[LifeBridgeOrchestrator] = None


def get_orchestrator() -> LifeBridgeOrchestrator:
    """Return the process-wide orchestrator (config loaded from environment)."""
    global _singleton
    if _singleton is None:
        _singleton = LifeBridgeOrchestrator()
    return _singleton
