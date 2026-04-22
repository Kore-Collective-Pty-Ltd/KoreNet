"""Sentinel + GBCC Arming + Full-chain master orchestration — PR-15.

This is the final PR of the 15-PR sovereign genesis program.  It wires the
sovereign cloud deploy orchestrator (PR-14) + master genesis orchestrator
(PR-2..5) + perpetual daemons (PR-10/11/13) + Sentinel + GBCC arming into
a single deterministic, fail-closed pipeline whose success criterion is a
verifiable ``GlobalAutonomyState == ACTIVE`` declaration signed by the
shared LICK HMAC key.

The public surface is intentionally small — downstream launchers /
supervisors only consume the stable types re-exported here.
"""

from .full_chain_master_orchestrator import (
    CHAIN_PHASE_ARMING,
    CHAIN_PHASE_AUTONOMY_VERIFY,
    CHAIN_PHASE_GENESIS,
    CHAIN_PHASE_SOVEREIGN_DEPLOY,
    CHAIN_STATUS_FAILED,
    CHAIN_STATUS_OK,
    CHAIN_STATUS_SKIPPED,
    ChainPhaseResult,
    ChainRunResult,
    FullChainMasterOrchestrator,
    FullChainMasterOrchestratorError,
)
from .sentinel_gbcc_arming_orchestrator import (
    ARMING_PHASE_GBCC,
    ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
    ARMING_PHASE_SENTINEL,
    ARMING_STATUS_FAILED,
    ARMING_STATUS_OK,
    ARMING_STATUS_SKIPPED,
    ArmingPhaseResult,
    ArmingResult,
    GlobalAutonomyVerdict,
    SentinelGbccArmingError,
    SentinelGbccArmingOrchestrator,
    resolve_lick_hmac_key,
)

__all__ = [
    "ARMING_PHASE_GBCC",
    "ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY",
    "ARMING_PHASE_SENTINEL",
    "ARMING_STATUS_FAILED",
    "ARMING_STATUS_OK",
    "ARMING_STATUS_SKIPPED",
    "ArmingPhaseResult",
    "ArmingResult",
    "CHAIN_PHASE_ARMING",
    "CHAIN_PHASE_AUTONOMY_VERIFY",
    "CHAIN_PHASE_GENESIS",
    "CHAIN_PHASE_SOVEREIGN_DEPLOY",
    "CHAIN_STATUS_FAILED",
    "CHAIN_STATUS_OK",
    "CHAIN_STATUS_SKIPPED",
    "ChainPhaseResult",
    "ChainRunResult",
    "FullChainMasterOrchestrator",
    "FullChainMasterOrchestratorError",
    "GlobalAutonomyVerdict",
    "SentinelGbccArmingError",
    "SentinelGbccArmingOrchestrator",
    "resolve_lick_hmac_key",
]
