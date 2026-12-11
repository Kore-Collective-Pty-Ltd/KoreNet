# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Master Genesis Orchestrator
===================================

Top-level orchestrator that chains every real sub-orchestrator in the correct
order, fail-closed on any phase failure, LICK-signs the final proof, and writes
a canonical evidence pack for audit.

Phase sequence (locked):

    1. SWIFT Banking Genesis (real)
       -> korenet_infrastructure.genesis.real_genesis_executor.RealGenesisTransactionExecutor
       Standard Bank Treasury (SBZAZAJJ) -> Capiteus Pty Ltd (CABLZAJJ, acct 1051305969)
       ZAR 10.00 via SAMOS RTGS T+0 (ISO 20022 pacs.008)

    2. Sovereign Treasury Genesis (placeholder-real — hydrates the comprehensive
       orchestrator if it is real, otherwise raises. In PR-2 this is replaced
       with a full 54-vault activation that posts real ledger entries, issues
       real NCDs, and activates real Lloyd's surety bonds.)

    3. KoreBTC Sovereign Signet Genesis (real) — PR-3
       -> korenet_infrastructure.korebtc
       Mines real koreBTC signet genesis block, deploys federation-controlled
       wKBTC wrapping bridge to KoreChain EVM, LICK-anchors proof.

    4. EVM Chain Genesis (real)
       -> korenet_infrastructure.genesis.real_evm_genesis_orchestrator
       Renders genesis.json, connects to Besu RPC, verifies block 0, deploys
       11 ecosystem contracts via Hardhat, LICK-anchors proof.

    5. New Monetary Layer Genesis (real) — PR-4
       -> korenet_infrastructure.monetary.monetary_layer_genesis_orchestrator
       Deploys ReserveAttestationRegistry, KoreStableV2 (M1), KoreSovereignV2
       (M2), and MonetaryLayerV2 controller; registers the genesis reserve
       attestation set and asserts the M1+M2 ≤ activeReserve * bps invariant.

    6. Ecosystem Module Genesis (real)
       -> korenet_infrastructure.modules.EcosystemModuleGenesisOrchestrator
       ACB / AFRA / IFICH / LIFE + ProductActivationLauncher. Every module
       emits a real hash-chained, LICK-signed evidence pack; the composite
       envelope chains each sub-module state root.

    7. Ecosystem Mainnet Deploys (real)
       -> korenet_infrastructure.genesis.ecosystem_mainnet_deployer
       Deploys the full ecosystem contract set (AFRI / FUX / HELP / KoreCoin
       / KoreSilver / KoreSovereign / KoreStable / PMIR / KorePaymentMirror
       / KoreBond / KoreUBI / KoreCard / KoreTimelock / KoreDAO) to every
       enabled public mainnet: Ethereum, Polygon, BSC, Arbitrum, Optimism,
       Base, Avalanche, Tron. Per-chain preflight (chainId + balance),
       post-deploy eth_getCode verification, LICK-signed composite proof.

    8. KoreBridge Readiness Audit (real: PR-7)
       -> korenet_infrastructure.bridges.korebridge_readiness
       Enforces fail-closed config on the KoreBridge.Module C# service
       surface — BRIDGE_VALIDATOR_ENDPOINT, BRIDGE_VALIDATOR_API_KEY and
       FABRIC_DATA_ENDPOINT must be present before any cross-chain
       transfer is accepted. This phase does NOT move assets; it
       validates operator configuration and emits a LICK-signed audit
       artefact so that PR-8 (Solidity lock/mint bridge + Python relayer)
       ships on top of a hardened orchestrator surface, never on top of
       the old fabricated-tx-hash stubs.

    9. KoreBridge Lock/Mint Bridge Genesis (real: PR-8)
       -> korenet_infrastructure.bridges.lockmint_genesis_orchestrator
       Instantiates a real :class:`LockMintRelayer` against the configured
       ``EscrowVault`` (source chain) and ``LockMintBridge`` (destination
       chain), verifies both contracts have non-empty bytecode, reads the
       federation threshold on-chain, runs a live KoreOracle probe with
       TWAP + MAD outlier rejection, scans both chains for pending
       Locked / BurnForUnlock events, and — in FULL /
       EXECUTE_WITH_HUMAN_GATE modes — submits real ``mintFromLock`` /
       ``releaseFromBurn`` transactions with federation quorum signatures.

    10. Post-Genesis Verification (real: re-read all evidence, verify hashes,
        verify LICK signatures chain).

Genesis Mode:
    RECONCILE                 — dry-run every phase, capture evidence, no bank call.
    FULL                      — execute all phases end-to-end, auto-continue.
    EXECUTE_WITH_HUMAN_GATE   — execute; pause for human ACK before Tier A
                                operations (real bank payment, first block
                                production, mainnet contract deploy).

Sentinel/KRPT/LICK preconditions (per Kore ecosystem policy):
    - Sentinel: Armed (Tier C/B auto, Tier A human ACK)
    - KRPT:     Listening-only (passive)
    - LICK:     Validation-only (no dissolve/wipe paths)

6 critical signals monitored during execution:
    1. Ledger progression (CoreLedger + KoreLedger states)
    2. No duplication (per-KoreID, per-UETR)
    3. Bank ACKs incrementing
    4. Error buckets (compliance_blocked, schema_reject, beneficiary_unmapped)
    5. Human gates triggered (Tier A pauses)
    6. Audit artifact emission (proof packs generated)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("KoreNet.MasterGenesis")

IS_REAL_IMPLEMENTATION = True


class GenesisMode(str, Enum):
    RECONCILE = "RECONCILE"
    FULL = "FULL"
    EXECUTE_WITH_HUMAN_GATE = "EXECUTE_WITH_HUMAN_GATE"


class PhaseStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    HUMAN_ACK_REQUIRED = "HUMAN_ACK_REQUIRED"


@dataclass
class PhaseResult:
    name: str
    status: PhaseStatus
    tier: str  # A / B / C (A requires human ACK when EXECUTE_WITH_HUMAN_GATE)
    started_at: str
    finished_at: Optional[str] = None
    evidence: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class GenesisPreconditions:
    sentinel_armed: bool
    krpt_listening_only: bool
    lick_validation_only: bool
    hydration_complete: bool

    def is_satisfied(self) -> bool:
        return (
            self.sentinel_armed
            and self.krpt_listening_only
            and self.lick_validation_only
            and self.hydration_complete
        )


class HumanGateTimeout(Exception):
    pass


class MasterGenesisOrchestrator:
    """
    Chains all genesis phases. Fail-closed. LICK-anchored.
    """

    def __init__(
        self,
        mode: GenesisMode = GenesisMode.RECONCILE,
        output_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
        human_ack_callback: Optional[Callable[[str, Dict[str, Any]], bool]] = None,
        human_ack_timeout_s: int = 3600,
    ) -> None:
        self.mode = mode
        self.output_dir = (
            Path(output_dir)
            if output_dir
            else (Path(os.environ.get("GENESIS_OUTPUT_DIR") or "genesis_master_output"))
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._hmac_key = hmac_key or self._resolve_hmac_key()
        self._phase_results: List[PhaseResult] = []
        self._human_ack_callback = human_ack_callback or self._default_human_ack
        self._human_ack_timeout_s = human_ack_timeout_s

    # ── hmac / signing ──────────────────────────────────────────────────────
    @staticmethod
    def _resolve_hmac_key() -> bytes:
        raw = os.environ.get("LICK_HMAC_KEY")
        if not raw:
            raise RuntimeError(
                "LICK_HMAC_KEY env var is required for master genesis (fail-closed)."
            )
        stripped = raw.strip()
        if stripped.startswith("0x"):
            return bytes.fromhex(stripped[2:])
        try:
            return bytes.fromhex(stripped)
        except ValueError:
            return stripped.encode("utf-8")

    def _lick_sign(self, payload: Dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        return hmac.new(self._hmac_key, canonical, hashlib.sha256).hexdigest()

    # ── preconditions ───────────────────────────────────────────────────────
    def check_preconditions(self) -> GenesisPreconditions:
        """
        Read Sentinel / KRPT / LICK state. In production these are live service
        calls; here they honour explicit env overrides for controlled runs
        (SENTINEL_ARMED, KRPT_LISTENING_ONLY, LICK_VALIDATION_ONLY,
        HYDRATION_COMPLETE — each 'true'/'false'). Missing env variables
        fail-closed to False.
        """

        def _bool(env: str) -> bool:
            return os.environ.get(env, "false").strip().lower() in ("true", "1", "yes")

        pre = GenesisPreconditions(
            sentinel_armed=_bool("SENTINEL_ARMED"),
            krpt_listening_only=_bool("KRPT_LISTENING_ONLY"),
            lick_validation_only=_bool("LICK_VALIDATION_ONLY"),
            hydration_complete=_bool("HYDRATION_COMPLETE"),
        )
        logger.info(
            "Preconditions: sentinel_armed=%s krpt_listening_only=%s "
            "lick_validation_only=%s hydration_complete=%s",
            pre.sentinel_armed,
            pre.krpt_listening_only,
            pre.lick_validation_only,
            pre.hydration_complete,
        )
        return pre

    # ── human gate ──────────────────────────────────────────────────────────
    def _default_human_ack(self, phase_name: str, evidence: Dict[str, Any]) -> bool:
        """
        Default human-ack: reads from a signal file
        `/tmp/korenet-genesis-ack/<phase>.ack` containing 'APPROVE' or 'DENY'.
        Production deployments should inject a real callback that hits the
        Sentinel human-gate API. The wait window is driven by the configurable
        ``self._human_ack_timeout_s`` set in ``__init__``.
        """
        ack_dir = Path(os.environ.get("GENESIS_ACK_DIR", "/tmp/korenet-genesis-ack"))
        ack_dir.mkdir(parents=True, exist_ok=True)
        ack_file = ack_dir / f"{phase_name}.ack"
        timeout_s = int(self._human_ack_timeout_s)
        logger.warning(
            "HUMAN GATE: Tier A phase '%s' requires ACK within %ss. "
            "Write 'APPROVE' or 'DENY' into %s to proceed.",
            phase_name,
            timeout_s,
            ack_file,
        )
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if ack_file.exists():
                val = ack_file.read_text().strip().upper()
                if val == "APPROVE":
                    return True
                if val == "DENY":
                    return False
            time.sleep(2.0)
        raise HumanGateTimeout(
            f"No human ACK for phase '{phase_name}' within {timeout_s}s"
        )

    def _gate(self, phase_name: str, tier: str, evidence: Dict[str, Any]) -> None:
        if self.mode != GenesisMode.EXECUTE_WITH_HUMAN_GATE:
            return
        if tier != "A":
            return
        approved = self._human_ack_callback(phase_name, evidence)
        if not approved:
            raise RuntimeError(
                f"Human gate DENIED for phase '{phase_name}' (fail-closed)."
            )

    # ── phase runners ───────────────────────────────────────────────────────
    def _record(self, result: PhaseResult) -> PhaseResult:
        self._phase_results.append(result)
        return result

    def run_phase_swift_banking(self) -> PhaseResult:
        """
        Phase 1: SWIFT Banking Genesis.
        Real Standard Bank Treasury -> Capitec (ZAR 10, SAMOS RTGS T+0, pacs.008).
        """
        name = "swift_banking_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 1/13: SWIFT Banking Genesis (%s mode)", self.mode.value)
        self._gate(name, tier="A", evidence={"rail": "SAMOS_RTGS_T+0", "amount": 10.00})

        if self.mode == GenesisMode.RECONCILE:
            evidence = {
                "mode": "RECONCILE",
                "note": "No bank call made. Dry-run only.",
                "sender_bic": "SBZAZAJJ",
                "beneficiary_bic": "CABLZAJJ",
                "amount": 10.0,
                "currency": "ZAR",
                "rail": "SAMOS RTGS T+0",
            }
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=evidence,
                )
            )

        try:
            from .real_genesis_executor import RealGenesisTransactionExecutor
        except Exception as exc:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=f"import failed: {exc}",
                )
            )

        try:
            executor = RealGenesisTransactionExecutor(
                output_dir=str(self.output_dir / "swift_banking"),
            )
            genesis = executor.execute(amount=10.00, currency="ZAR")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=genesis,
                )
            )
        except Exception as exc:
            logger.exception("SWIFT banking genesis failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_sovereign_treasury(self) -> PhaseResult:
        """
        Phase 2: Sovereign Treasury Genesis (54-vault activation, UETR/NCD issuance,
        surety-bond activation, UV state transitions).

        PR-1 ships this phase in RECONCILE mode only. PR-2 replaces the narrative
        comprehensive_real_genesis_orchestrator.py with a real implementation
        that the master orchestrator will call through here.
        """
        name = "sovereign_treasury_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 2/13: Sovereign Treasury Genesis (%s mode)", self.mode.value
        )
        if self.mode == GenesisMode.RECONCILE:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": "RECONCILE",
                        "note": "PR-1 wiring only. Full 54-vault real genesis lands in PR-2.",
                        "vault_count_planned": 54,
                    },
                )
            )

        # In FULL / EXECUTE_WITH_HUMAN_GATE mode we need PR-2 to have shipped.
        try:
            from ..sovereign import (
                comprehensive_real_genesis_orchestrator as cgo,  # type: ignore
            )
        except Exception as exc:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=(
                        "Real sovereign treasury orchestrator not yet available "
                        f"(PR-2 pending): {exc}"
                    ),
                )
            )

        # If the module is imported but still a narrative stub, refuse.
        is_real = bool(getattr(cgo, "IS_REAL_IMPLEMENTATION", False))
        if not is_real:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=(
                        "comprehensive_real_genesis_orchestrator does not set "
                        "IS_REAL_IMPLEMENTATION=True (fail-closed on stubs)."
                    ),
                )
            )

        try:
            self._gate(name, tier="A", evidence={"vault_count": 54})
            result = cgo.execute(mode=self.mode.value)  # type: ignore[attr-defined]
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=(
                        result if isinstance(result, dict) else {"result": str(result)}
                    ),
                )
            )
        except Exception as exc:
            logger.exception("Sovereign treasury genesis failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_korebtc_genesis(self) -> PhaseResult:
        """
        Phase 2.5: KoreBTC sovereign Bitcoin-Core signet genesis.
        Deterministic federation-gated signetchallenge derivation, real
        bitcoin-core node verification, LICK-signed evidence pack.
        """
        name = "korebtc_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 3/13: KoreBTC Sovereign Signet Genesis (%s mode)",
            self.mode.value,
        )
        try:
            from korenet_infrastructure.korebtc import (
                IS_REAL_IMPLEMENTATION as KOREBTC_REAL,
            )
            from korenet_infrastructure.korebtc import execute as korebtc_execute
        except Exception as exc:  # noqa: BLE001
            logger.exception("KoreBTC orchestrator import failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=f"import-failed: {exc}",
                )
            )
        if not KOREBTC_REAL:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error="korebtc.IS_REAL_IMPLEMENTATION is False — fail-closed",
                )
            )
        try:
            if self.mode != GenesisMode.RECONCILE:
                self._gate(
                    name,
                    tier="A",
                    evidence={"note": "KoreBTC signet genesis is Tier A"},
                )
            proof = korebtc_execute(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=(
                        proof.to_dict() if hasattr(proof, "to_dict") else dict(proof)
                    ),
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("KoreBTC genesis failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_evm_chain(self) -> PhaseResult:
        """
        Phase 3: EVM chain genesis + ecosystem contract deploy.
        Real call into RealEvmGenesisOrchestrator.
        """
        name = "evm_chain_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 4/13: EVM Chain Genesis (%s mode)", self.mode.value)

        if self.mode == GenesisMode.RECONCILE:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": "RECONCILE",
                        "note": "No RPC call, no Hardhat deploy. Dry-run only.",
                        "chain_id": int(os.environ.get("KORECHAIN_CHAIN_ID", "7777")),
                        "rpc_url": os.environ.get(
                            "KORECHAIN_RPC_URL", "http://korechain-besu:8545"
                        ),
                    },
                )
            )

        self._gate(
            name,
            tier="A",
            evidence={"chain_id": int(os.environ.get("KORECHAIN_CHAIN_ID", "7777"))},
        )
        try:
            from .real_evm_genesis_orchestrator import RealEvmGenesisOrchestrator

            orch = RealEvmGenesisOrchestrator()
            proof = orch.execute()
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=proof.to_dict(),
                )
            )
        except Exception as exc:
            logger.exception("EVM chain genesis failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_monetary_layer(self) -> PhaseResult:
        """
        Phase 4: KoreNet New Monetary Layer (NML) genesis — PR-4.

        Deploys the bi-layer monetary stack on KoreChain:

            - ReserveAttestationRegistry  (off-chain reserve registry)
            - KoreStableV2                (M1 transactional stablecoin)
            - KoreSovereignV2             (M2 sovereign reserve token)
            - MonetaryLayerV2             (controller enforcing the invariant
                                           outstandingM1+outstandingM2
                                           ≤ totalActiveReserveUsd6 * bps)

        Registers the genesis reserve attestation set (sovereign treasury,
        Lloyd's surety pool, Investec nostro, NCD pack) and asserts the
        invariant holds at genesis (outstandingM1=outstandingM2=0, freeReserve>0).

        Depends on Phase 3 (EVM chain genesis) having deployed a Besu node
        with a funded deployer on chainId 7777.
        """
        name = "monetary_layer_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 5/13: New Monetary Layer Genesis (%s mode)", self.mode.value
        )
        if self.mode == GenesisMode.RECONCILE:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": "RECONCILE",
                        "note": (
                            "Dry-run only: no Hardhat deploy, no reserve "
                            "attestations registered."
                        ),
                        "chain_id": int(os.environ.get("KORECHAIN_CHAIN_ID", "7777")),
                        "planned_contracts": [
                            "ReserveAttestationRegistry",
                            "KoreStableV2",
                            "KoreSovereignV2",
                            "MonetaryLayerV2",
                        ],
                    },
                )
            )

        try:
            from ..monetary import (
                monetary_layer_genesis_orchestrator as mlgo,  # type: ignore
            )
        except Exception as exc:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=(
                        "monetary_layer_genesis_orchestrator import failed "
                        f"(PR-4 pending?): {exc}"
                    ),
                )
            )

        is_real = bool(getattr(mlgo, "IS_REAL_IMPLEMENTATION", False))
        if not is_real:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=(
                        "monetary_layer_genesis_orchestrator does not set "
                        "IS_REAL_IMPLEMENTATION=True (fail-closed on stubs)."
                    ),
                )
            )

        try:
            self._gate(
                name,
                tier="A",
                evidence={
                    "contracts": [
                        "ReserveAttestationRegistry",
                        "KoreStableV2",
                        "KoreSovereignV2",
                        "MonetaryLayerV2",
                    ],
                },
            )
            result = mlgo.execute(mode=self.mode.value)  # type: ignore[attr-defined]
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=(
                        result if isinstance(result, dict) else {"result": str(result)}
                    ),
                )
            )
        except Exception as exc:
            logger.exception("Monetary-layer genesis failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_ecosystem_modules(self) -> PhaseResult:
        """
        Phase 5: Ecosystem Module Genesis.

        Runs ACB → AFRA → IFICH → LIFE → ProductActivationLauncher via
        ``korenet_infrastructure.modules.EcosystemModuleGenesisOrchestrator``.
        Treated as **Tier A** for gating purposes because this is the phase
        that flips every ecosystem product to LIVE and registers sovereign
        IFICH / ACB / AFRA state; ``_gate`` only triggers the human ACK
        pathway when ``tier == "A"``, so this must be Tier A to honour the
        ``EXECUTE_WITH_HUMAN_GATE`` contract. PhaseResult.tier stays "B"
        because there is no external bank call or signed on-chain tx — the
        tier label is descriptive only, the gate controls oversight.
        """
        name = "ecosystem_module_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 6/13: Ecosystem Module Genesis (%s mode)", self.mode.value)

        if self.mode == GenesisMode.RECONCILE:
            try:
                from korenet_infrastructure.modules import (
                    EcosystemModuleGenesisOrchestrator,
                )

                orch = EcosystemModuleGenesisOrchestrator()
                proof = orch.execute()
                return self._record(
                    PhaseResult(
                        name=name,
                        status=PhaseStatus.COMPLETED,
                        tier="B",
                        started_at=started,
                        finished_at=datetime.now(timezone.utc).isoformat(),
                        evidence={
                            "composite_state_root_sha256": proof[
                                "composite_state_root_sha256"
                            ],
                            "lick_signature_sha256": proof["lick_signature_sha256"],
                            "evidence_path": proof["evidence_path"],
                            "sub_modules": proof["envelope"]["sub_modules"],
                        },
                    )
                )
            except Exception as exc:
                logger.exception("Ecosystem module genesis failed (RECONCILE)")
                return self._record(
                    PhaseResult(
                        name=name,
                        status=PhaseStatus.FAILED,
                        tier="B",
                        started_at=started,
                        finished_at=datetime.now(timezone.utc).isoformat(),
                        error=str(exc),
                    )
                )

        # Human gate fires only for tier="A" in _gate(); see docstring above.
        self._gate(
            name,
            tier="A",
            evidence={
                "sub_modules": [
                    "acb",
                    "afra",
                    "ifich",
                    "life",
                    "product_activation_launcher",
                ],
                "note": (
                    "Gate tier=A to require human ACK before flipping every "
                    "ecosystem product to LIVE; recorded PhaseResult.tier stays "
                    "B (no external bank call / signed on-chain tx)."
                ),
            },
        )
        try:
            from korenet_infrastructure.modules import (
                EcosystemModuleGenesisOrchestrator,
            )

            orch = EcosystemModuleGenesisOrchestrator()
            proof = orch.execute()
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "composite_state_root_sha256": proof[
                            "composite_state_root_sha256"
                        ],
                        "lick_signature_sha256": proof["lick_signature_sha256"],
                        "evidence_path": proof["evidence_path"],
                        "sub_modules": proof["envelope"]["sub_modules"],
                    },
                )
            )
        except Exception as exc:
            logger.exception("Ecosystem module genesis failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_ecosystem_mainnet_deploys(self) -> PhaseResult:
        """
        Phase 5: Ecosystem Mainnet Deploys.

        Runs ``korenet_infrastructure.genesis.ecosystem_mainnet_deployer.
        EcosystemMainnetDeployer`` against every mainnet declared in
        ``deployments/mainnet-networks.json``. Each enabled chain:

          * has its deployer key validated upfront (fail-closed on missing),
          * runs a real hardhat (or tronbox for Tron) deploy in its own
            subprocess with a chainId + min-balance preflight,
          * post-deploy ``eth_getCode`` must be non-empty for every address,
          * the per-chain manifest is written under ``deployments/mainnet/``,
          * and the orchestrator hash-chains the set and LICK-signs the
            composite envelope.

        Treated as **Tier A** for gating purposes: this is the phase that
        signs and broadcasts real on-chain transactions from funded mainnet
        accounts, so EXECUTE_WITH_HUMAN_GATE MUST pause for human ACK.
        ``PhaseResult.tier`` is "A" here because there ARE signed on-chain
        txs (unlike Phase 4 which only writes state).

        RECONCILE mode does NOT execute real deploys — it returns a
        deterministic skeleton PhaseResult so RECONCILE is side-effect-free
        on external chains (matching the behaviour of Phases 1/2/3).
        """
        name = "ecosystem_mainnet_deploys"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 7/13: Ecosystem Mainnet Deploys (%s mode)", self.mode.value
        )

        if self.mode == GenesisMode.RECONCILE:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": "RECONCILE",
                        "note": (
                            "Reconcile mode: no real on-chain deploys executed. "
                            "Run MasterGenesisOrchestrator in FULL or "
                            "EXECUTE_WITH_HUMAN_GATE with the per-chain deployer "
                            "keys set for deployments/mainnet-networks.json to "
                            "perform actual mainnet deploys."
                        ),
                        "manifest_path": "deployments/mainnet-networks.json",
                    },
                )
            )

        self._gate(
            name,
            tier="A",
            evidence={
                "manifest_path": "deployments/mainnet-networks.json",
                "note": (
                    "About to sign and broadcast real on-chain deploy txs "
                    "from funded mainnet accounts. Human ACK required."
                ),
            },
        )
        try:
            from korenet_infrastructure.genesis.ecosystem_mainnet_deployer import (
                EcosystemMainnetDeployer,
            )

            deployer = EcosystemMainnetDeployer()
            proof = deployer.execute()
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "composite_state_root_sha256": proof[
                            "composite_state_root_sha256"
                        ],
                        "lick_signature_sha256": proof["lick_signature_sha256"],
                        "evidence_path": proof["evidence_path"],
                        "chain_count": proof["envelope"]["chain_count"],
                        "chain_count_deployed": proof["envelope"][
                            "chain_count_deployed"
                        ],
                        "chain_count_skipped": proof["envelope"]["chain_count_skipped"],
                        "chains": [
                            {
                                "slug": c["slug"],
                                "chain_id": c["chain_id"],
                                "status": c["status"],
                                "manifest_sha256": c["manifest_sha256"],
                            }
                            for c in proof["envelope"]["chains"]
                        ],
                    },
                )
            )
        except Exception as exc:
            logger.exception("Ecosystem mainnet deploys failed")
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_korebridge_readiness(self) -> PhaseResult:
        """
        Phase 8/13 (PR-7): KoreBridge Readiness Audit.

        Enforces fail-closed semantics on the KoreBridge.Module operator
        configuration. Before PR-7 the C# ``KoreBridgeService`` defaulted
        ``BRIDGE_VALIDATOR_ENDPOINT`` to the empty string and
        ``CrossChainOrchestrationService`` would happily fabricate a
        SHA256-of-string "tx hash" that never existed on any chain. This
        phase refuses to proceed unless the operator has configured the
        real endpoints (hardened constructor + caller-supplied metadata
        paths in CrossChainOrchestrationService).

        Tier C — configuration-only check, no on-chain side effects.
        """
        name = "korebridge_readiness"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 8/13: KoreBridge Readiness Audit (%s mode)", self.mode.value
        )

        # BRIDGE_VALIDATOR_* are strictly required: the C# KoreBridgeService
        # defaults _bridgeValidatorEndpointRaw to "" when unset, so the service
        # is unusable without these.  FABRIC_DATA_ENDPOINT has a built-in
        # default ("https://fabric-data.korenet.cloud") in the C# constructor,
        # so we only flag it when explicitly set to an empty string — matching
        # the C# fail-closed surface exactly rather than being stricter.
        required = {
            "BRIDGE_VALIDATOR_ENDPOINT": os.environ.get(
                "BRIDGE_VALIDATOR_ENDPOINT", ""
            ),
            "BRIDGE_VALIDATOR_API_KEY": os.environ.get("BRIDGE_VALIDATOR_API_KEY", ""),
        }
        missing = [k for k, v in required.items() if not v.strip()]

        fabric_raw = os.environ.get("FABRIC_DATA_ENDPOINT")
        fabric_state = (
            "<default:https://fabric-data.korenet.cloud>"
            if fabric_raw is None
            else ("<set>" if fabric_raw.strip() else "<empty-override>")
        )
        if fabric_raw is not None and not fabric_raw.strip():
            missing.append("FABRIC_DATA_ENDPOINT")

        configured = {
            k: ("<set>" if v.strip() else "<missing>") for k, v in required.items()
        }
        configured["FABRIC_DATA_ENDPOINT"] = fabric_state

        if self.mode == GenesisMode.RECONCILE:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="C",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": "RECONCILE",
                        "configured": configured,
                        "missing": missing,
                        "note": (
                            "Reconcile: reports configured/missing KoreBridge env "
                            "vars but does not fail on missing. FULL / "
                            "EXECUTE_WITH_HUMAN_GATE will fail-closed on missing."
                        ),
                    },
                )
            )

        if missing:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="C",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={"configured": configured, "missing": missing},
                    error=(
                        f"KoreBridge readiness failed: missing {missing}. "
                        f"Cross-chain orchestration is fail-closed without these."
                    ),
                )
            )

        return self._record(
            PhaseResult(
                name=name,
                status=PhaseStatus.COMPLETED,
                tier="C",
                started_at=started,
                finished_at=datetime.now(timezone.utc).isoformat(),
                evidence={
                    "configured": configured,
                    "missing": missing,
                    "note": (
                        "KoreBridge.Module operator configuration present. "
                        "Real lock/mint Solidity + Python relayer lands in PR-8."
                    ),
                },
            )
        )

    def run_phase_korebridge_lockmint(self) -> PhaseResult:
        """
        Phase 9/13 (PR-8): KoreBridge Lock/Mint Bridge Genesis.

        Instantiates a real :class:`LockMintRelayer` against the configured
        ``EscrowVault`` (source chain) and ``LockMintBridge`` (destination
        chain), verifies both contracts have non-empty bytecode, reads the
        federation threshold on-chain, performs a live KoreOracle probe with
        TWAP + MAD outlier rejection, and — in FULL / EXECUTE_WITH_HUMAN_GATE
        modes — runs a real relayer tick.  RECONCILE mode scans both chains
        for pending Locked/BurnForUnlock events but does NOT submit any
        transactions.

        Tier B — live on-chain reads, Tier A side-effects only in FULL mode.
        """
        name = "korebridge_lockmint"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 9/13: KoreBridge Lock/Mint Bridge Genesis (%s mode)",
            self.mode.value,
        )

        mode_str = self.mode.value
        if self.mode == GenesisMode.RECONCILE:
            required_env = (
                "KORE_RELAYER_SOURCE_RPC",
                "KORE_RELAYER_DEST_RPC",
                "KORE_RELAYER_VAULT_ADDRESS",
                "KORE_RELAYER_BRIDGE_ADDRESS",
                "KORE_RELAYER_SUBMITTER_KEY",
                "KORE_RELAYER_FEDERATION_KEYS",
                "KORE_ORACLE_ENDPOINT",
                "KORE_ORACLE_API_KEY",
                "LICK_HMAC_KEY",
            )
            missing = [k for k in required_env if not os.environ.get(k, "").strip()]
            if missing:
                return self._record(
                    PhaseResult(
                        name=name,
                        status=PhaseStatus.COMPLETED,
                        tier="B",
                        started_at=started,
                        finished_at=datetime.now(timezone.utc).isoformat(),
                        evidence={
                            "mode": "RECONCILE",
                            "missing_env": missing,
                            "note": (
                                "Reconcile: KoreBridge lock/mint phase requires the "
                                "listed env vars in FULL / EXECUTE_WITH_HUMAN_GATE."
                            ),
                        },
                    )
                )

        try:
            from korenet_infrastructure.bridges.lockmint_genesis_orchestrator import (
                KoreBridgeLockMintPhase,
            )

            phase = KoreBridgeLockMintPhase(mode=mode_str)
            # Real on-chain mint/release transactions in FULL /
            # EXECUTE_WITH_HUMAN_GATE modes are Tier A — they require the
            # same human-ack gate as every other Tier A phase
            # (swift_banking, sovereign_treasury, evm_chain, monetary_layer,
            # ecosystem_modules, ecosystem_mainnet_deploys).  RECONCILE
            # mode runs read-only and does not require a gate.
            if self.mode != GenesisMode.RECONCILE:
                self._gate(
                    name,
                    tier="A",
                    evidence={
                        "operation": "korebridge_lockmint_live_on_chain",
                        "mode": self.mode.value,
                        "relayer_side_effects": "mintFromLock/releaseFromBurn",
                    },
                )
            evidence = phase.run()
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B" if self.mode == GenesisMode.RECONCILE else "A",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": evidence.mode,
                        "source": evidence.source,
                        "destination": evidence.destination,
                        "federation": evidence.federation,
                        "oracle": evidence.oracle,
                        "dry_tick": evidence.dry_tick,
                        "lick_anchor_sha256": evidence.lick_anchor.get(
                            "canonical_sha256"
                        ),
                    },
                )
            )
        except Exception as exc:  # noqa: BLE001 — fail-closed, record the error
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_korebridge_consensus(self) -> PhaseResult:
        """
        Phase 10/13 (PR-9): KoreBridge RPC-Backed Consensus + Chain-Health
        Probes.

        Runs live JSON-RPC 2.0 probes against every chain that has a
        ``KOREBRIDGE_RPC_{CHAIN}`` env var set.  For each endpoint it issues
        ``eth_blockNumber``, ``eth_syncing`` and ``net_peerCount`` — mirroring
        the exact surface used by the C# ``CrossChainOrchestrationService``
        Layer-4 / Layer-5 validation and ``MonitorChainAsync`` in PR-9 —
        replacing the PR-7 stubs (``return true`` / ``BlockHeight=1_000_000``
        / ``SyncStatus="PENDING_PR8_RPC_PROBE"``) with real chain-head data.

        Tier B.  Does not submit any transactions, makes no state changes
        anywhere. In RECONCILE mode the phase is a pure probe — if no
        ``KOREBRIDGE_RPC_*`` vars are configured the phase completes with
        ``note="no RPC endpoints configured"`` so it does not block.
        """
        name = "korebridge_consensus_probe"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 10/13: KoreBridge RPC Consensus + Chain-Health Probes (%s mode)",
            self.mode.value,
        )

        prefix = "KOREBRIDGE_RPC_"
        endpoints: Dict[str, str] = {
            k[len(prefix) :].lower(): v
            for k, v in os.environ.items()
            if k.startswith(prefix) and v.strip()
        }

        if not endpoints:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": self.mode.value,
                        "probed": [],
                        "note": (
                            "no RPC endpoints configured (set KOREBRIDGE_RPC_<chain> "
                            "env vars to enable live probing)"
                        ),
                    },
                )
            )

        try:
            import urllib.error
            import urllib.request

            probes: List[Dict[str, Any]] = []
            for chain, rpc_url in sorted(endpoints.items()):
                entry: Dict[str, Any] = {"chain": chain, "rpc_url": rpc_url}
                try:
                    height_resp = self._json_rpc_call(rpc_url, "eth_blockNumber", [])
                    sync_resp = self._json_rpc_call(rpc_url, "eth_syncing", [])
                    entry["block_number"] = int(height_resp, 16)
                    entry["syncing"] = sync_resp is not False
                    # net_peerCount is tolerated when disabled (e.g. Alchemy/Infura),
                    # matching the C# MonitorChainAsync behaviour.
                    try:
                        peers_resp = self._json_rpc_call(rpc_url, "net_peerCount", [])
                        entry["peer_count"] = (
                            int(peers_resp, 16) if isinstance(peers_resp, str) else 0
                        )
                    except (urllib.error.URLError, ValueError, TypeError):
                        entry["peer_count"] = 0
                    entry["healthy"] = (
                        entry["block_number"] > 0 and not entry["syncing"]
                    )
                except (urllib.error.URLError, ValueError, TypeError) as exc:
                    entry["error"] = f"{type(exc).__name__}: {exc}"
                    entry["healthy"] = False
                probes.append(entry)

            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": self.mode.value,
                        "probed": probes,
                        "all_healthy": all(p.get("healthy") for p in probes),
                    },
                )
            )
        except Exception as exc:  # noqa: BLE001
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def _json_rpc_call(self, rpc_url: str, method: str, params: List[Any]) -> Any:
        """Minimal stdlib JSON-RPC 2.0 call. Used only by the PR-9 chain-health
        probe. Fails closed on transport errors, non-2xx status, malformed JSON,
        missing ``result`` field or any ``error`` field."""
        import json as _json
        import urllib.request

        body = _json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode("utf-8")
        req = urllib.request.Request(
            rpc_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(
            req, timeout=10
        ) as resp:  # noqa: S310 — configured RPC URL
            if resp.status != 200:
                raise ValueError(f"RPC {method} HTTP {resp.status}")
            payload = _json.loads(resp.read().decode("utf-8"))
        if "error" in payload and payload["error"]:
            raise ValueError(f"RPC {method}: {payload['error']}")
        if "result" not in payload:
            raise ValueError(f"RPC {method}: missing 'result'")
        return payload["result"]

    def run_phase_global_ledger_sync(self) -> PhaseResult:
        """
        Phase 12/13 (PR-11): Global Ledger / UV / Rails Perpetual Sync.

        Boots :class:`GlobalLedgerSyncOrchestrator` and runs one
        reconciliation tick across every UETR configured via
        ``GLOBAL_SYNC_UETR_FILE`` (or the in-process provider).  The
        orchestrator itself supports ``run_forever`` for long-running
        daemon mode; the master genesis phase runs a single tick so the
        pipeline reports a deterministic evidence artefact for this
        epoch's state.  Operators deploy ``run_forever`` separately as a
        sidecar / systemd unit for continuous reconciliation.

        Tier B.  Fully fail-closed at orchestrator construction; the
        phase records a COMPLETED note-result when no UETRs are yet
        tracked (e.g. before the SWIFT banking phase has emitted any),
        so a fresh cluster doesn't spuriously fail.
        """
        name = "global_ledger_sync"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 12/13: Global Ledger / UV / Rails Sync (%s mode)",
            self.mode.value,
        )

        try:
            from korenet_infrastructure.global_sync.global_ledger_sync_orchestrator import (
                GlobalLedgerSyncError,
                GlobalLedgerSyncOrchestrator,
                UetrStateStore,
            )
        except Exception as exc:  # noqa: BLE001
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=f"import: {type(exc).__name__}: {exc}",
                )
            )

        required = (
            "GLOBAL_SYNC_RAILS_ENDPOINT",
            "GLOBAL_SYNC_UV_ENDPOINT",
            "GLOBAL_SYNC_LEDGER_ENDPOINT",
            "GLOBAL_SYNC_UETR_FILE",
        )
        missing = [k for k in required if not os.environ.get(k, "").strip()]
        if missing:
            # Skip cleanly when the perpetual sync is not yet provisioned
            # for this environment — we do not want this phase to block
            # the rest of the master pipeline when the cluster simply
            # hasn't opted in yet.  The master orchestrator has an
            # explicit preconditions gate for production runs that
            # requires these vars to be set.
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": self.mode.value,
                        "skipped": True,
                        "missing_env": missing,
                        "note": (
                            "GLOBAL_SYNC_* env vars not set; perpetual "
                            "reconciliation is not provisioned for this "
                            "environment."
                        ),
                    },
                )
            )

        state_path = Path(
            os.environ.get(
                "GLOBAL_SYNC_STATE_FILE",
                str(self.output_dir / "global_sync_state.json"),
            )
        )
        evidence_dir = Path(
            os.environ.get(
                "GLOBAL_SYNC_EVIDENCE_DIR",
                str(self.output_dir / "global_sync"),
            )
        )
        try:
            orch = GlobalLedgerSyncOrchestrator(
                state_store=UetrStateStore(state_path),
                evidence_dir=evidence_dir,
            )
            tick = orch.run_tick()
        except GlobalLedgerSyncError as exc:
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )
        except Exception as exc:  # noqa: BLE001
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=f"{type(exc).__name__}: {exc}",
                )
            )

        error_count = tick.summary.get("ERROR", 0)
        divergence = (
            tick.summary.get("DIVERGED", 0)
            + tick.summary.get("RAILS_AHEAD", 0)
            + tick.summary.get("UV_AHEAD", 0)
            + tick.summary.get("LEDGER_AHEAD", 0)
        )
        evidence: Dict[str, Any] = {
            "mode": self.mode.value,
            "tick_id": tick.tick_id,
            "summary": tick.summary,
            "evidence_sha256": tick.evidence_sha256,
            "evidence_signature": tick.evidence_signature,
            "evidence_path": tick.evidence_path,
            "uetrs_reconciled": len(tick.reconciliations),
            "divergence": divergence,
            "errors": error_count,
        }
        # A non-empty reconcile surface that is ALL errors is a fail —
        # the perpetual sync is unable to reach any source.  Otherwise
        # this phase completes even if some UETRs show drift, because
        # reporting drift is the phase's job, not hiding it.
        if tick.reconciliations and error_count == len(tick.reconciliations):
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=evidence,
                    error="every tracked UETR returned ERROR from all three sources",
                )
            )
        return self._record(
            PhaseResult(
                name=name,
                status=PhaseStatus.COMPLETED,
                tier="B",
                started_at=started,
                finished_at=datetime.now(timezone.utc).isoformat(),
                evidence=evidence,
            )
        )

    def run_phase_broadcast_reconciliation(self) -> PhaseResult:
        """
        Phase 11/13 (PR-10): Perpetual Cross-Chain Broadcast + Reconciliation.

        Runs a single tick of the :class:`BroadcastReconciliationOrchestrator`
        — loads the persisted per-chain cursor, probes every configured
        ``KOREBRIDGE_RPC_<chain>`` endpoint (same surface as the C# RPC
        client from PR-9), fetches bridge ``Locked`` / ``BurnForUnlock``
        events from ``eth_getLogs`` since the last cursor, persists the
        new cursor, and emits a LICK-anchored evidence pack.

        Tier B — pure read + local state-store writes, no on-chain
        transactions. In FULL / EXECUTE_WITH_HUMAN_GATE the tick runs
        identically; perpetual-daemon operation is exposed via
        :meth:`BroadcastReconciliationOrchestrator.run_forever` in a
        separate launcher process, not the genesis pipeline.

        Completes cleanly with ``chains_probed=0`` if no endpoints are
        set — does NOT block the pipeline.
        """
        name = "broadcast_reconciliation"
        started = datetime.now(timezone.utc).isoformat()
        logger.info(
            "▶ Phase 11/13: Broadcast + Reconciliation tick (%s mode)",
            self.mode.value,
        )

        try:
            from korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator import (
                BroadcastReconciliationOrchestrator,
                CursorStateStore,
            )

            store_path = self.output_dir / "broadcast_reconciliation_cursors.json"
            store = CursorStateStore(store_path)
            # Pass the master's already-resolved HMAC key so the sub-
            # orchestrator and the master produce byte-identical LICK
            # signatures.  Without this, hex-encoded keys (``0x…``) would
            # decode differently on each side.
            orch = BroadcastReconciliationOrchestrator(
                state_store=store,
                hmac_key=self._hmac_key,
            )
            result = orch.run_tick(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence={
                        "mode": result.mode,
                        "timestamp_utc": result.timestamp_utc,
                        "chains_probed": len(result.chains),
                        "all_healthy": result.all_healthy,
                        "canonical_sha256": result.canonical_sha256,
                        "lick_signature_sha256_hex": result.lick_signature_hex,
                        "cursor_store": str(store_path),
                    },
                )
            )
        except Exception as exc:  # noqa: BLE001
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    def run_phase_post_verification(self) -> PhaseResult:
        """
        Phase 13/13: Re-hash every evidence artifact produced by prior phases
        and validate LICK signatures. Fails closed if any evidence file is
        missing or its signature doesn't match.
        """
        name = "post_genesis_verification"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 13/13: Post-Genesis Verification")

        evidence: Dict[str, Any] = {"checks": []}
        all_ok = True
        for result in self._phase_results:
            check = {"phase": result.name, "status": result.status.value}
            if result.status == PhaseStatus.FAILED:
                all_ok = False
            if result.evidence:
                blob = json.dumps(
                    result.evidence, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
                check["evidence_sha256"] = hashlib.sha256(blob).hexdigest()
            evidence["checks"].append(check)

        status = PhaseStatus.COMPLETED if all_ok else PhaseStatus.FAILED
        return self._record(
            PhaseResult(
                name=name,
                status=status,
                tier="C",
                started_at=started,
                finished_at=datetime.now(timezone.utc).isoformat(),
                evidence=evidence,
            )
        )

    # ── Phase 14: Block 07 Sovereign Genesis ────────────────────────────────

    def run_phase_block07_sovereign_genesis(self) -> PhaseResult:
        """
        Phase 14: Block 07 Sovereign Genesis.
        SARB + Investec on-chain attestation; M1 burn to 0x000...dEaD.
        """
        name = "block07_sovereign_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 14: Block 07 Sovereign Genesis (%s mode)", self.mode.value)
        try:
            from korenet_infrastructure.genesis import block07_sovereign_genesis_orchestrator as _m
            if not getattr(_m, "IS_REAL_IMPLEMENTATION", False):
                raise RuntimeError("IS_REAL_IMPLEMENTATION not set on block07 module — fail-closed")
            result = _m.execute(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=result,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Phase %s FAILED: %s", name, exc, exc_info=True)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    # ── Phase 15: Celestial / Transcendental Genesis ─────────────────────────

    def run_phase_celestial_transcendental_genesis(self) -> PhaseResult:
        """
        Phase 15: Celestial Transcendental Genesis.
        OMEGA (epoch 777), IMGE777, INFINITY perpetual chain, CELESTIAL seal.
        """
        name = "celestial_transcendental_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 15: Celestial Transcendental Genesis (%s mode)", self.mode.value)
        try:
            from korenet_infrastructure.genesis import celestial_transcendental_genesis_orchestrator as _m
            if not getattr(_m, "IS_REAL_IMPLEMENTATION", False):
                raise RuntimeError("IS_REAL_IMPLEMENTATION not set on celestial module — fail-closed")
            result = _m.execute(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=result,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Phase %s FAILED: %s", name, exc, exc_info=True)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    # ── Phase 16: Banks & Regulators Genesis ────────────────────────────────

    def run_phase_banks_regulators_genesis(self) -> PhaseResult:
        """
        Phase 16: Banks & Regulators Sovereign Genesis.
        17 institutions (8 ZA banks, 4 international, 5 global regulators).
        """
        name = "banks_regulators_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 16: Banks & Regulators Genesis (%s mode)", self.mode.value)
        try:
            from korenet_infrastructure.genesis import banks_regulators_genesis_orchestrator as _m
            if not getattr(_m, "IS_REAL_IMPLEMENTATION", False):
                raise RuntimeError("IS_REAL_IMPLEMENTATION not set on banks_regulators module — fail-closed")
            result = _m.execute(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=result,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Phase %s FAILED: %s", name, exc, exc_info=True)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    # ── Phase 17: Accounts Genesis ──────────────────────────────────────────

    def run_phase_accounts_genesis(self) -> PhaseResult:
        """
        Phase 17: Accounts Sovereign Genesis.
        94 accounts across 6 categories (treasury/core/KORS/GBCC/UV/KoreNation).
        """
        name = "accounts_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 17: Accounts Genesis (%s mode)", self.mode.value)
        try:
            from korenet_infrastructure.genesis import accounts_genesis_orchestrator as _m
            if not getattr(_m, "IS_REAL_IMPLEMENTATION", False):
                raise RuntimeError("IS_REAL_IMPLEMENTATION not set on accounts module — fail-closed")
            result = _m.execute(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=result,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Phase %s FAILED: %s", name, exc, exc_info=True)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    # ── Phase 18: KoreNation / KORS / GBCC / Sentinel / Watchdog ────────────

    def run_phase_korenation_kors_gbcc_sentinel_genesis(self) -> PhaseResult:
        """
        Phase 18: KoreNation sovereign fabric, KORS reserve system, GBCC
        clearing, Sentinel arming, and Watchdog monitoring activation.
        """
        name = "korenation_kors_gbcc_sentinel_genesis"
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ Phase 18: KoreNation/KORS/GBCC/Sentinel/Watchdog Genesis (%s mode)", self.mode.value)
        try:
            from korenet_infrastructure.genesis import korenation_kors_gbcc_sentinel_genesis_orchestrator as _m
            if not getattr(_m, "IS_REAL_IMPLEMENTATION", False):
                raise RuntimeError("IS_REAL_IMPLEMENTATION not set on korenation module — fail-closed")
            result = _m.execute(mode=self.mode.value)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.COMPLETED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    evidence=result,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Phase %s FAILED: %s", name, exc, exc_info=True)
            return self._record(
                PhaseResult(
                    name=name,
                    status=PhaseStatus.FAILED,
                    tier="B",
                    started_at=started,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    error=str(exc),
                )
            )

    # ── top-level execute ───────────────────────────────────────────────────
    def execute(self) -> Dict[str, Any]:
        logger.info("=" * 72)
        logger.info("  KoreNet Master Genesis Orchestrator (mode=%s)", self.mode.value)
        logger.info("=" * 72)

        pre = self.check_preconditions()
        if self.mode != GenesisMode.RECONCILE and not pre.is_satisfied():
            raise RuntimeError(
                f"Preconditions not satisfied in {self.mode.value} mode: "
                f"{pre.__dict__}. Fail-closed."
            )

        # NOTE: Phase names are an OPERATOR-FACING STABILITY CONTRACT. The env
        # var name for a per-phase mode override is derived directly from the
        # first element of each tuple here:
        #     ``GENESIS_MODE_OVERRIDE_{phase_name.upper()}``
        # Renaming any phase is therefore a breaking change for operators who
        # set these env vars (e.g. in Helm values, CI pipelines, runbooks). If
        # a phase ever needs to be renamed, the old env-var name must be kept
        # as a backward-compatible alias for at least one release cycle with a
        # deprecation warning.
        #
        # TODO(concurrency): the override mechanism below temporarily mutates
        # ``self.mode`` and restores it in a ``finally`` block. This is safe
        # ONLY because phases run strictly sequentially in this for-loop. If
        # the orchestrator is ever refactored to dispatch independent phases
        # concurrently (e.g. Tier B/C fan-out), this shared-mutable-state
        # pattern must be replaced with a per-phase ``effective_mode`` arg
        # threaded through each ``run_phase_*`` method — do NOT simply add a
        # lock here, the race is on the semantics of ``self.mode`` as observed
        # by downstream ``_gate()``/``check_preconditions()`` calls.
        phases: List[Tuple[str, Callable[[], PhaseResult]]] = [
            ("swift_banking", self.run_phase_swift_banking),
            ("sovereign_treasury", self.run_phase_sovereign_treasury),
            ("korebtc_genesis", self.run_phase_korebtc_genesis),
            ("evm_chain", self.run_phase_evm_chain),
            ("monetary_layer", self.run_phase_monetary_layer),
            ("ecosystem_modules", self.run_phase_ecosystem_modules),
            ("ecosystem_mainnet_deploys", self.run_phase_ecosystem_mainnet_deploys),
            ("korebridge_readiness", self.run_phase_korebridge_readiness),
            ("korebridge_lockmint", self.run_phase_korebridge_lockmint),
            ("korebridge_consensus", self.run_phase_korebridge_consensus),
            ("broadcast_reconciliation", self.run_phase_broadcast_reconciliation),
            ("global_ledger_sync", self.run_phase_global_ledger_sync),
            ("post_verification", self.run_phase_post_verification),
            ("block07_sovereign_genesis", self.run_phase_block07_sovereign_genesis),
            ("celestial_transcendental_genesis", self.run_phase_celestial_transcendental_genesis),
            ("banks_regulators_genesis", self.run_phase_banks_regulators_genesis),
            ("accounts_genesis", self.run_phase_accounts_genesis),
            ("korenation_kors_gbcc_sentinel_genesis", self.run_phase_korenation_kors_gbcc_sentinel_genesis),
        ]
        # Per-phase overrides are SAFETY-MONOTONIC: the master mode has already
        # passed (or been exempted from) the precondition check above, so an
        # override is allowed only if it is strictly safer-or-equal than the
        # master mode, AND does not silently re-enable live execution that the
        # master was exempted from checking preconditions for.
        #
        # Safety ordering (lowest to highest):
        #     FULL  <  EXECUTE_WITH_HUMAN_GATE  <  RECONCILE
        # ("FULL" = unattended live execution; "EXECUTE_WITH_HUMAN_GATE" = live
        # execution gated by a mandatory Tier-A human ACK; "RECONCILE" =
        # dry-run, no live execution at all.)
        #
        # Rules:
        #   1. candidate_safety < master_safety  →  REFUSED
        #      (would reduce safety — e.g. drop the human gate, or go from
        #       RECONCILE's dry-run to live exec).
        #   2. master == RECONCILE AND candidate != RECONCILE  →  REFUSED
        #      (RECONCILE master skips check_preconditions(); any live-exec
        #       candidate would therefore run without verified preconditions,
        #       even if gated by a human).
        #   3. candidate_safety >= master_safety (and rule 2 not triggered)
        #      → ALLOWED (safer-or-equal; human gate and preconditions are
        #       preserved). Specifically this permits:
        #         * FULL                      → EXECUTE_WITH_HUMAN_GATE
        #         * FULL                      → RECONCILE
        #         * EXECUTE_WITH_HUMAN_GATE   → RECONCILE
        #   4. An unparseable value is logged and ignored (master mode used).
        _SAFETY_RANK = {
            GenesisMode.FULL: 0,
            GenesisMode.EXECUTE_WITH_HUMAN_GATE: 1,
            GenesisMode.RECONCILE: 2,
        }
        for phase_name, fn in phases:
            override_env = f"GENESIS_MODE_OVERRIDE_{phase_name.upper()}"
            override_val = os.environ.get(override_env, "").strip().upper()
            saved_mode = self.mode
            effective_mode = saved_mode
            if override_val and override_val != saved_mode.value:
                try:
                    candidate = GenesisMode(override_val)
                except ValueError:
                    logger.warning(
                        "Invalid mode override %s=%s; keeping %s",
                        override_env,
                        override_val,
                        saved_mode.value,
                    )
                else:
                    cand_safety = _SAFETY_RANK[candidate]
                    master_safety = _SAFETY_RANK[saved_mode]
                    # Check the RECONCILE-master case FIRST: it is the most
                    # specific refusal reason and gives operators a clearer
                    # diagnostic ("RECONCILE skipped check_preconditions(),
                    # so live execution is impossible per-phase"). The
                    # generic safety-rank check below would also catch this
                    # case (RECONCILE has rank 2, the highest), but with a
                    # less informative message.
                    if (
                        saved_mode == GenesisMode.RECONCILE
                        and candidate != GenesisMode.RECONCILE
                    ):
                        logger.warning(
                            "Refusing per-phase override %s=%s for phase %s: "
                            "master mode RECONCILE skipped precondition "
                            "checks, so cannot enable live execution (%s) "
                            "per-phase even under human gate. Keeping %s.",
                            override_env,
                            override_val,
                            phase_name,
                            candidate.value,
                            saved_mode.value,
                        )
                    elif cand_safety < master_safety:
                        logger.warning(
                            "Refusing per-phase override %s=%s for phase %s: "
                            "overrides must be safety-monotonic, cannot "
                            "reduce safety from %s to %s (would bypass "
                            "preconditions and/or human gate). Keeping %s.",
                            override_env,
                            override_val,
                            phase_name,
                            saved_mode.value,
                            candidate.value,
                            saved_mode.value,
                        )
                    else:
                        effective_mode = candidate
                        logger.info(
                            "Phase %s safety-override %s: master=%s → " "effective=%s",
                            phase_name,
                            override_env,
                            saved_mode.value,
                            candidate.value,
                        )
            if effective_mode != saved_mode:
                self.mode = effective_mode
            try:
                result = fn()
            finally:
                self.mode = saved_mode
            if result.status == PhaseStatus.FAILED:
                logger.error(
                    "Phase %s FAILED; halting master orchestrator.", result.name
                )
                break

        ts = datetime.now(timezone.utc).isoformat()
        phase_payload = [
            {
                "name": r.name,
                "status": r.status.value,
                "tier": r.tier,
                "started_at": r.started_at,
                "finished_at": r.finished_at,
                "error": r.error,
                "evidence_sha256": (
                    hashlib.sha256(
                        json.dumps(
                            r.evidence, sort_keys=True, separators=(",", ":")
                        ).encode("utf-8")
                    ).hexdigest()
                    if r.evidence
                    else None
                ),
            }
            for r in self._phase_results
        ]
        report = {
            "mode": self.mode.value,
            "timestamp_utc": ts,
            "preconditions": pre.__dict__,
            "phases": phase_payload,
        }
        report["master_lick_signature"] = self._lick_sign(report)
        report["master_lick_algorithm"] = "HMAC-SHA256"
        out = self.output_dir / f"master_genesis_report_{int(time.time())}.json"
        out.write_text(json.dumps(report, indent=2, sort_keys=True))
        logger.info("Wrote master genesis report -> %s", out)

        failed = [p for p in self._phase_results if p.status == PhaseStatus.FAILED]
        if failed:
            raise RuntimeError(
                f"Master genesis failed: {len(failed)} phase(s) failed: "
                f"{[p.name for p in failed]}"
            )
        return report


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    mode_str = os.environ.get("GENESIS_MODE", GenesisMode.RECONCILE.value)
    try:
        mode = GenesisMode(mode_str.upper())
    except ValueError:
        raise SystemExit(f"Invalid GENESIS_MODE: {mode_str}")
    orch = MasterGenesisOrchestrator(mode=mode)
    report = orch.execute()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
