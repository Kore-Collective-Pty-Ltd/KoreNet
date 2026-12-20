# W17-TRUTH-EXCEPTION: this module is the upstream evidence surface the
# W17 header itself carves out ("unless explicitly evidenced upstream").
# The six-layer pipeline fail-closes unless source lock/burn evidence,
# destination execution evidence, oracle quorum, finality confirmations
# and drift bounds all verify (oracle.verify raises on any breach) — so a
# receipt that reaches construction is explicitly evidenced and reports
# SETTLED honestly. Do not bulk-relabel these positions UNCONFIRMED;
# doing so breaks the finality projection (record_bridge_settled) that
# consumes SETTLED receipts.
"""Six-layer settlement / escrow pipeline for the L.I.F.E. Bridge.

Layers (each must emit ``confirmCompletion`` AND anchor to KoreChain before the
next begins):

  0. Account Validation
  1. Settlement Posting
  2. Ledger Posting        (writes the 5-layer L.I.F.E. ledger)
  3. Merge & Reconcile     (balance check + oracle attestation gather)
  4. Payment Execution     (source lock + destination mint/release + proof verify)
  5. Product Integration   (final lifecycle events + final anchor)

Any failure halts the pipeline (fail-closed). Once the ledger has been posted
(layer 2), failures trigger *compensating* ledger entries - never mutation.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import List, Optional

logger = logging.getLogger("korenet.life_bridge.settlement")

from korenet_infrastructure.api.business_module_base import utc_now

from .chain import ChainExecutor, to_wei
from .channels import (
    KRPT_CHANNEL,
    NOTIFICATION_CHANNEL,
    ORACLE_CHANNEL,
    SETTLEMENT_CHANNEL,
    BridgeEventPublisher,
    anchor_to_korechain,
)
from .config import AssetDefinition, CorridorPolicy, LifeBridgeConfig
from .ledger import LedgerPosting, LifeLedger
from .models import (
    BridgeDirection,
    BridgeError,
    BridgeErrorCode,
    BridgeLane,
    BridgeReceipt,
    BridgeRequest,
    ChainTx,
    OracleProof,
    SettlementLayerResult,
)
from .oracle import BridgeOracle, compute_drift_bps, compute_value_hash
from .state import BridgeTransferStatus, get_state_store


class SixLayerSettlement:
    def __init__(
        self,
        *,
        config: LifeBridgeConfig,
        ledger: LifeLedger,
        oracle: BridgeOracle,
        publisher: BridgeEventPublisher,
        executor: ChainExecutor,
        htlc_executor: object = None,
        escrow: object = None,
        exchange_executor: object = None,
    ) -> None:
        self._config = config
        self._ledger = ledger
        self._oracle = oracle
        self._publisher = publisher
        self._executor = executor
        self._htlc = htlc_executor
        self._escrow = escrow
        self._exchange = exchange_executor
        self._state = get_state_store()

    @staticmethod
    def _gate(result: SettlementLayerResult) -> None:
        """Enforce that the prior layer confirmed completion AND anchored."""
        if not result.confirm_completion or not result.anchor_ref:
            raise BridgeError(
                BridgeErrorCode.LAYER_GATE_VIOLATION,
                f"Layer {result.layer_no} ({result.name}) did not emit "
                f"confirmCompletion+anchor; refusing to advance.",
                http_status=500,
                context={"layer": result.layer_no},
            )

    def _anchor(
        self, request: BridgeRequest, layer_no: int, name: str, artifacts: dict
    ) -> str:
        return anchor_to_korechain(
            kore_id=request.kore_id,
            uetr=request.transfer_id,
            pid=f"{request.transfer_id}:L{layer_no}",
            artifacts={"layer": layer_no, "name": name, **artifacts},
        )

    def execute(
        self,
        request: BridgeRequest,
        *,
        asset: AssetDefinition,
        corridor: CorridorPolicy,
        lane: BridgeLane,
    ) -> BridgeReceipt:
        layer_results: List[SettlementLayerResult] = []
        anchor_refs: List[str] = []
        event_ids: List[str] = []
        chain_txs: List[ChainTx] = []
        posting: Optional[LedgerPosting] = None
        oracle_proof: Optional[OracleProof] = None
        escrow_id: Optional[str] = None
        exchange_evidence: dict = {}
        transfer_record = self._state.init_from_request(request, lane=lane)
        self._publisher.publish(
            SETTLEMENT_CHANNEL,
            "bridge.request.received",
            {"transferId": request.transfer_id, "lane": lane.value},
        )
        self._state.transition(request.transfer_id, BridgeTransferStatus.AUTHENTICATED)
        self._state.transition(request.transfer_id, BridgeTransferStatus.AUTHORIZED)
        self._state.transition(request.transfer_id, BridgeTransferStatus.QUOTED)

        source_account, dest_account = self._accounts(request, asset)

        try:
            # ---- Layer 0: Account Validation -------------------------------
            self._validate_accounts(request, asset, corridor)
            ref = self._anchor(
                request,
                0,
                "Account Validation",
                {
                    "asset": asset.symbol,
                    "corridor": corridor.corridor,
                },
            )
            anchor_refs.append(ref)
            layer_results.append(
                self._confirmed(
                    0,
                    "Account Validation",
                    ref,
                    {
                        "sourceAccount": source_account,
                        "destAccount": dest_account,
                    },
                )
            )

            # ---- Layer 1: Settlement Posting -------------------------------
            self._gate(layer_results[-1])
            eid = self._publisher.publish(
                SETTLEMENT_CHANNEL,
                "bridge.settlement.posted",
                {
                    "transferId": request.transfer_id,
                    "koreId": request.kore_id,
                    "direction": request.direction.value,
                    "lane": lane.value,
                    "asset": asset.symbol,
                    "amount": f"{request.amount:f}",
                },
                consistency_critical=True,
            )
            event_ids.append(eid)
            # Pair escrow with the bridge: hold the value under escrow for the
            # transfer's lifecycle (locked here, released at layer 5).
            if self._escrow is not None:
                escrow = self._escrow.open_and_lock(
                    request,
                    amount=request.amount,
                    currency=asset.symbol,
                    source_account=source_account,
                    dest_account=dest_account,
                )
                escrow_id = escrow["escrow_id"]
                e_eid = self._publisher.publish(
                    SETTLEMENT_CHANNEL,
                    "bridge.escrow.locked",
                    {"transferId": request.transfer_id, "escrowId": escrow_id},
                    consistency_critical=True,
                )
                event_ids.append(e_eid)
            ref = self._anchor(
                request,
                1,
                "Settlement Posting",
                {"eventId": eid, "escrowId": escrow_id},
            )
            anchor_refs.append(ref)
            layer_results.append(
                self._confirmed(
                    1,
                    "Settlement Posting",
                    ref,
                    {"eventId": eid, "escrowId": escrow_id},
                )
            )

            # ---- Layer 2: Ledger Posting (5-layer L.I.F.E.) ----------------
            self._gate(layer_results[-1])
            posting = self._ledger.post_settlement(
                request,
                source_account=source_account,
                dest_account=dest_account,
                amount=request.amount,
                currency=asset.symbol,
            )
            eid = self._publisher.publish(
                SETTLEMENT_CHANNEL,
                "bridge.ledger.posted",
                {
                    "transferId": request.transfer_id,
                    "merkleRoot": posting.merkle_root,
                    "ledgerEventId": posting.event_id,
                },
                consistency_critical=True,
            )
            event_ids.append(eid)
            ref = self._anchor(
                request,
                2,
                "Ledger Posting",
                {
                    "merkleRoot": posting.merkle_root,
                    "ledgerEventId": posting.event_id,
                },
            )
            anchor_refs.append(ref)
            layer_results.append(
                self._confirmed(
                    2,
                    "Ledger Posting",
                    ref,
                    {
                        "merkleRoot": posting.merkle_root,
                    },
                )
            )
            self._state.transition(
                request.transfer_id, BridgeTransferStatus.LIFE_POSTED
            )

            # ---- Layer 3: Merge & Reconcile (balance + oracle attest) ------
            self._gate(layer_results[-1])
            LifeLedger.assert_balanced(posting.entries)
            value_hash = compute_value_hash(
                transfer_id=request.transfer_id,
                direction=request.direction.value,
                asset_symbol=asset.symbol,
                amount=request.amount,
                source_account=source_account,
                dest_account=dest_account,
                source_evidence={"merkleRoot": posting.merkle_root},
                dest_evidence={"intent": "1:1"},
            )
            attestations = self._oracle.attest_all(value_hash)
            eid = self._publisher.publish(
                ORACLE_CHANNEL,
                "bridge.oracle.attested",
                {
                    "transferId": request.transfer_id,
                    "valueHash": value_hash,
                    "attestors": [a.signer_id for a in attestations],
                },
                consistency_critical=True,
            )
            event_ids.append(eid)
            ref = self._anchor(
                request, 3, "Merge & Reconcile", {"valueHash": value_hash}
            )
            anchor_refs.append(ref)
            layer_results.append(
                self._confirmed(
                    3,
                    "Merge & Reconcile",
                    ref,
                    {
                        "valueHash": value_hash,
                        "attestations": len(attestations),
                    },
                )
            )

            # ---- Layer 4: Payment Execution (lane-specific, fail-closed) ----
            self._gate(layer_results[-1])
            amount_wei = to_wei(request.amount, asset.decimals)
            source_tx_for_exchange: Optional[ChainTx] = None

            exchange_evidence: dict = {}
            if lane == BridgeLane.VALE_EXCHANGE:
                if self._exchange is None:
                    raise BridgeError(
                        BridgeErrorCode.CHAIN_UNCONFIGURED,
                        "VALE_EXCHANGE lane is not provisioned "
                        "(configure EXCHANGE_LIQUIDITY_URL); "
                        "refusing to fall back to lock-and-mint.",
                        http_status=503,
                        context={"lane": lane.value, "transferId": request.transfer_id},
                    )
                self._state.transition(
                    request.transfer_id, BridgeTransferStatus.SOURCE_LOCK_PENDING
                )
                source_token = asset.korechain_token
                source_tx_for_exchange = self._executor.lock_source(
                    request, amount_wei=amount_wei, token=source_token
                )
                chain_txs.append(source_tx_for_exchange)
                self._state.transition(
                    request.transfer_id,
                    BridgeTransferStatus.SOURCE_LOCKED,
                    updates={"source_tx_hash": source_tx_for_exchange.tx_hash},
                )
                self._publisher.publish(
                    SETTLEMENT_CHANNEL,
                    "bridge.source.locked",
                    {
                        "transferId": request.transfer_id,
                        "sourceTxHash": source_tx_for_exchange.tx_hash,
                    },
                    consistency_critical=True,
                )

            self._state.transition(
                request.transfer_id, BridgeTransferStatus.SETTLEMENT_PENDING
            )

            if lane == BridgeLane.HTLC_ATOMIC_SWAP:
                if self._htlc is None:
                    raise BridgeError(
                        BridgeErrorCode.CHAIN_UNCONFIGURED,
                        "HTLC atomic-swap execution path is not provisioned "
                        "(set KORECHAIN_ATOMICSWAP_URL / KORECHAIN_ENDPOINT); "
                        "refusing to fall back to lock-and-mint.",
                        http_status=503,
                        context={"lane": lane.value, "transferId": request.transfer_id},
                    )
                swap_tx = self._htlc.htlc_swap(
                    request, amount_wei=amount_wei, asset_symbol=asset.symbol
                )
                chain_txs.append(swap_tx)
                confirmations = self._htlc.confirmations(swap_tx)
                drift_bps = 0
                exec_evidence = {
                    "swapTx": swap_tx.to_dict(),
                    "confirmations": confirmations,
                }
                anchor_evidence = {
                    "swapTxHash": swap_tx.tx_hash,
                    "swapId": swap_tx.evidence.get("swapId"),
                    "oracleProof": None,
                }
                reorg = bool(swap_tx.evidence.get("reorg", False))
            elif lane == BridgeLane.VALE_EXCHANGE:
                ex_result = self._exchange.execute(
                    request,
                    source_lock_tx=source_tx_for_exchange,
                    target_asset=request.target_asset or "ETH",
                    network=request.destination_network or "ethereum",
                )
                source_tx = ex_result["sourceTx"]
                dest_tx = ex_result["destTx"]
                chain_txs.append(dest_tx)
                confirmations = ex_result["confirmations"]
                drift_bps = ex_result["driftBps"]
                exchange_evidence = ex_result["evidence"]
                exec_evidence = {
                    "sourceTx": source_tx.to_dict(),
                    "destTx": dest_tx.to_dict(),
                    "exchange": exchange_evidence,
                    "confirmations": confirmations,
                    "driftBps": drift_bps,
                }
                anchor_evidence = {
                    "sourceTxHash": source_tx.tx_hash,
                    "destTxHash": dest_tx.tx_hash,
                    "exchangeEvidence": exchange_evidence,
                }
                reorg = False
            else:
                source_token = (
                    asset.korechain_token
                    if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
                    else asset.ethereum_token
                )
                source_tx = self._executor.lock_source(
                    request, amount_wei=amount_wei, token=source_token
                )
                chain_txs.append(source_tx)
                dest_tx = self._executor.execute_destination(
                    request, amount_wei=amount_wei, source_tx=source_tx
                )
                chain_txs.append(dest_tx)
                confirmations = self._executor.confirmations(dest_tx)
                dest_amount_wei = int(dest_tx.evidence.get("amountWei", amount_wei))
                drift_bps = compute_drift_bps(
                    Decimal(amount_wei), Decimal(dest_amount_wei)
                )
                exec_evidence = {
                    "sourceTx": source_tx.to_dict(),
                    "destTx": dest_tx.to_dict(),
                    "driftBps": drift_bps,
                    "confirmations": confirmations,
                }
                anchor_evidence = {
                    "sourceTxHash": source_tx.tx_hash,
                    "destTxHash": dest_tx.tx_hash,
                }
                reorg = bool(dest_tx.evidence.get("reorg", False))

            self._state.transition(
                request.transfer_id, BridgeTransferStatus.PROOF_PENDING
            )
            oracle_proof = self._oracle.verify(
                expected_value_hash=value_hash,
                attestations=attestations,
                finality_confirmations=confirmations,
                min_finality_confirmations=corridor.min_finality_confirmations,
                drift_bps=drift_bps,
                drift_threshold_bps=corridor.drift_threshold_bps,
                reorg_detected=reorg,
            )
            self._state.transition(
                request.transfer_id, BridgeTransferStatus.PROOF_VERIFIED
            )
            self._publisher.publish(
                ORACLE_CHANNEL,
                "oracle.bridge.proven",
                {
                    "transferId": request.transfer_id,
                    "valueHash": value_hash,
                    "quorumMet": oracle_proof.quorum_met,
                },
                consistency_critical=True,
            )
            eid = self._publisher.publish(
                SETTLEMENT_CHANNEL,
                "bridge.payment.executed",
                {
                    "transferId": request.transfer_id,
                    "lane": lane.value,
                    **exec_evidence,
                },
                consistency_critical=True,
            )
            event_ids.append(eid)
            anchor_evidence["oracleProof"] = oracle_proof.to_dict()
            ref = self._anchor(request, 4, "Payment Execution", anchor_evidence)
            anchor_refs.append(ref)
            self._state.transition(request.transfer_id, BridgeTransferStatus.RECONCILED)
            self._publisher.publish(
                SETTLEMENT_CHANNEL,
                "bridge.reconciliation.completed",
                {"transferId": request.transfer_id, "driftBps": drift_bps},
                consistency_critical=True,
            )
            layer_results.append(
                self._confirmed(
                    4,
                    "Payment Execution",
                    ref,
                    {
                        "destTxHash": chain_txs[-1].tx_hash,
                        "lane": lane.value,
                        "driftBps": drift_bps,
                    },
                )
            )

            # ---- Layer 5: Product Integration ------------------------------
            self._gate(layer_results[-1])
            if self._escrow is not None and escrow_id:
                self._escrow.release(escrow_id)
                event_ids.append(
                    self._publisher.publish(
                        SETTLEMENT_CHANNEL,
                        "bridge.escrow.released",
                        {"transferId": request.transfer_id, "escrowId": escrow_id},
                        consistency_critical=True,
                    )
                )
            n_eid = self._publisher.publish(
                NOTIFICATION_CHANNEL,
                "bridge.completed",
                {
                    "transferId": request.transfer_id,
                    "koreId": request.kore_id,
                    "status": "SETTLED",
                    "asset": asset.symbol,
                    "amount": f"{request.amount:f}",
                    "creditor": {
                        "name": request.creditor_name,
                        "account": request.creditor_account,
                        "bic": request.creditor_bic,
                        "ultimateCreditor": request.ultimate_creditor,
                    },
                },
            )
            k_eid = self._publisher.publish(
                KRPT_CHANNEL,
                "bridge.anchor.completed",
                {"transferId": request.transfer_id, "status": "SETTLED"},
            )
            k_vis = self._publisher.publish(
                KRPT_CHANNEL,
                "bridge.krpt.visibility",
                {"transferId": request.transfer_id, "status": "SETTLED"},
            )
            event_ids.extend([n_eid, k_eid, k_vis])
            self._state.transition(request.transfer_id, BridgeTransferStatus.ANCHORED)
            self._state.transition(request.transfer_id, BridgeTransferStatus.RELEASED)
            self._state.transition(request.transfer_id, BridgeTransferStatus.COMPLETED)
            ref = self._anchor(
                request,
                5,
                "Product Integration",
                {
                    "status": "SETTLED",
                    "ledgerRoot": posting.merkle_root,
                },
            )
            anchor_refs.append(ref)
            layer_results.append(
                self._confirmed(
                    5,
                    "Product Integration",
                    ref,
                    {
                        "status": "SETTLED",
                    },
                )
            )

        except BridgeError as exc:
            try:
                self._state.transition(
                    request.transfer_id,
                    BridgeTransferStatus.FAILED,
                    updates={
                        "failure_code": exc.code.value,
                        "failure_reason": exc.message,
                    },
                )
            except BridgeError as state_exc:
                logger.error(
                    "bridge.failed state-transition publish failed transfer=%s: %s",
                    request.transfer_id,
                    state_exc,
                )
            try:
                self._publisher.publish(
                    NOTIFICATION_CHANNEL,
                    "bridge.failed",
                    {
                        "transferId": request.transfer_id,
                        "code": exc.code.value,
                        "message": exc.message,
                    },
                )
            except BridgeError as pub_exc:
                # The event channel itself is down — this failure notification
                # is now invisible. Log loudly (error-routing floor); the outer
                # raise still propagates the primary BridgeError.
                logger.error(
                    "bridge.failed event publish failed transfer=%s: %s",
                    request.transfer_id,
                    pub_exc,
                )
            # Cancel any held escrow on the fail-closed path.
            if self._escrow is not None and escrow_id:
                self._escrow.cancel(escrow_id, exc.code.value)
                try:
                    self._publisher.publish(
                        SETTLEMENT_CHANNEL,
                        "bridge.escrow.cancelled",
                        {
                            "transferId": request.transfer_id,
                            "escrowId": escrow_id,
                            "reason": exc.code.value,
                        },
                    )
                except BridgeError as pub_exc:
                    logger.error(
                        "bridge.escrow.cancelled publish failed transfer=%s: %s",
                        request.transfer_id,
                        pub_exc,
                    )
            # Compensate the ledger if value was posted, publish + anchor the failure.
            if posting is not None:
                comp = self._ledger.compensate(request, posting, reason=exc.code.value)
                try:
                    self._publisher.publish(
                        SETTLEMENT_CHANNEL,
                        "bridge.compensated",
                        {
                            "transferId": request.transfer_id,
                            "reason": exc.code.value,
                            "compensationEventId": comp.event_id,
                            "compensationRoot": comp.merkle_root,
                        },
                    )
                except BridgeError as pub_exc:
                    logger.error(
                        "bridge.compensated publish failed transfer=%s: %s",
                        request.transfer_id,
                        pub_exc,
                    )
            raise

        transfer_record = self._state.get(request.transfer_id)
        return BridgeReceipt(
            transfer_id=request.transfer_id,
            correlation_id=request.correlation_id,
            kore_id=request.kore_id,
            status="SETTLED",
            direction=request.direction,
            lane=lane,
            asset_symbol=asset.symbol,
            amount=request.amount,
            ledger_root=posting.merkle_root if posting else "",
            layer_results=layer_results,
            oracle_proof=oracle_proof,
            chain_txs=chain_txs,
            anchor_refs=anchor_refs,
            event_ids=event_ids,
            created_at=utc_now(),
            transfer_record=transfer_record,
            exchange_evidence=(
                exchange_evidence if lane == BridgeLane.VALE_EXCHANGE else {}
            ),
        )

    # -- helpers ----------------------------------------------------------

    @staticmethod
    def _confirmed(
        layer_no: int, name: str, anchor_ref: str, detail: dict
    ) -> SettlementLayerResult:
        return SettlementLayerResult(
            layer_no=layer_no,
            name=name,
            status="CONFIRMED",
            confirm_completion=True,
            anchor_ref=anchor_ref,
            detail=detail,
            timestamp=utc_now(),
        )

    def _accounts(self, request: BridgeRequest, asset: AssetDefinition):
        """Derive canonical source/destination ledger account identifiers."""
        if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM:
            source = f"korechain:{request.from_address}:{asset.symbol}"
            dest = f"ethereum:{request.to_address}:{asset.symbol}"
        else:
            source = f"ethereum:{request.from_address}:{asset.symbol}"
            dest = f"korechain:{request.to_address}:{asset.symbol}"
        return source, dest

    def _validate_accounts(
        self, request: BridgeRequest, asset: AssetDefinition, corridor: CorridorPolicy
    ) -> None:
        if not asset.enabled:
            raise BridgeError(
                BridgeErrorCode.ASSET_DISABLED,
                f"Asset {asset.symbol} is disabled.",
                http_status=403,
            )
        if not corridor.enabled:
            raise BridgeError(
                BridgeErrorCode.CORRIDOR_DISABLED,
                f"Corridor {corridor.corridor} is disabled.",
                http_status=403,
            )
        if corridor.paused:
            raise BridgeError(
                BridgeErrorCode.CORRIDOR_PAUSED,
                f"Corridor {corridor.corridor} is paused.",
                http_status=423,
            )
        if corridor.max_amount > 0 and request.amount > corridor.max_amount:
            raise BridgeError(
                BridgeErrorCode.AMOUNT_OVER_LIMIT,
                f"Amount {request.amount} exceeds corridor limit {corridor.max_amount}.",
                http_status=403,
            )
        for label, addr in (
            ("fromAddress", request.from_address),
            ("toAddress", request.to_address),
        ):
            if not addr or not str(addr).strip():
                raise BridgeError(
                    BridgeErrorCode.ACCOUNT_VALIDATION_FAILED,
                    f"{label} is required.",
                    http_status=422,
                )
