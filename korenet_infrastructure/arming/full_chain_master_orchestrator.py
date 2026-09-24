"""Full-chain master orchestrator — PR-15.

Top-level orchestrator for the KoreNet sovereign genesis program.  This is
the very last step of the 15-PR plan: a deterministic, fail-closed
pipeline that composes every prior orchestrator into a single end-to-end
execution whose success criterion is a verifiable, LICK-signed
``GlobalAutonomyState == ACTIVE`` declaration.

Phases (executed in order; first failure short-circuits):

1.  **SOVEREIGN_DEPLOY** — wraps
    :class:`~korenet_infrastructure.sovereign_deploy.SovereignCloudDeployOrchestrator`
    (PR-14) to bring up the KoreNet umbrella on AKS, reconcile Azure
    DNS and reattach retained PVCs.
2.  **GENESIS** — runs an injected callable that executes the master
    genesis orchestrator (PR-2..5) so that every sovereign treasury /
    ecosystem / bridge / monetary / RPC / daemon phase has committed
    *before* arming.
3.  **ARMING** — wraps :class:`SentinelGbccArmingOrchestrator` to arm
    Sentinel (6-tier LIVE escalation policy) + GBCC (per-bank
    automation matrix) and verify ``GlobalAutonomyState == ACTIVE``.
4.  **AUTONOMY_VERIFY** — re-reads governance state through the injected
    callable after arming settles and asserts the ACTIVE contract a
    second time (post-arming soak).  Prevents a transient ACTIVE during
    arming from being accepted as a permanent go-live signal.

Every phase produces canonical JSON evidence, HMAC-SHA256 signed with
``LICK_HMAC_KEY`` — byte-identical to every other orchestrator in the
program — and persisted atomically to ``evidence_dir`` when configured.
All side-effecting dependencies are injected so the whole pipeline is
unit-testable without Docker, AKS, Azure, or the internet.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from .sentinel_gbcc_arming_orchestrator import (
    ARMING_STATUS_FAILED,
    ARMING_STATUS_OK,
    ArmingResult,
    GlobalAutonomyVerdict,
    SentinelGbccArmingError,
    SentinelGbccArmingOrchestrator,
    _canonical_bytes,
    resolve_lick_hmac_key,
)

__all__ = [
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
]


CHAIN_PHASE_SOVEREIGN_DEPLOY = "SOVEREIGN_DEPLOY"
CHAIN_PHASE_GENESIS = "GENESIS"
CHAIN_PHASE_ARMING = "ARMING"
CHAIN_PHASE_AUTONOMY_VERIFY = "AUTONOMY_VERIFY"

CHAIN_STATUS_OK = "OK"
CHAIN_STATUS_FAILED = "FAILED"
CHAIN_STATUS_SKIPPED = "SKIPPED"

_PHASES_IN_ORDER: Tuple[str, ...] = (
    CHAIN_PHASE_SOVEREIGN_DEPLOY,
    CHAIN_PHASE_GENESIS,
    CHAIN_PHASE_ARMING,
    CHAIN_PHASE_AUTONOMY_VERIFY,
)

_REQUIRED_COMPONENT_STATE = "ACTIVE"
_REQUIRED_GLOBAL_AUTONOMY_STATE = "ACTIVE"


class FullChainMasterOrchestratorError(RuntimeError):
    """Raised from the constructor on fail-closed validation, or from
    run() on unrecoverable runtime failures that are not already
    captured as a phase result."""


# ---- Phase callables ------------------------------------------------------


# (A) sovereign_deploy: no args, returns a mapping summarising the deploy
# result (status + any error message).  In production this wraps
# ``SovereignCloudDeployOrchestrator.run()``.
SovereignDeployRunner = Callable[[], Mapping[str, Any]]

# (B) genesis: no args, returns a mapping summarising master-genesis
# orchestrator output.  Must include ``overall_status`` ∈ {OK, FAILED}.
GenesisRunner = Callable[[], Mapping[str, Any]]

# (C) post-arming autonomy re-verifier.  Returns the raw governance
# state dict as read back after arming has settled.
AutonomyRereader = Callable[[], Mapping[str, Any]]


@dataclass
class ChainPhaseResult:
    phase: str
    status: str
    started_at: str
    finished_at: str
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class ChainRunResult:
    run_id: str
    started_at: str
    finished_at: str
    phase_results: List[ChainPhaseResult]
    arming_result: Optional[ArmingResult]
    autonomy: Optional[GlobalAutonomyVerdict]
    summary: Dict[str, Any]
    evidence_sha256: str
    evidence_signature: str
    evidence_path: Optional[str] = None


def _utcnow_iso(clock: Callable[[], datetime]) -> str:
    now = clock()
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).isoformat()


class FullChainMasterOrchestrator:
    """Executes the final 4-phase go-live chain with fail-closed gating."""

    def __init__(
        self,
        *,
        sovereign_deploy_runner: SovereignDeployRunner,
        genesis_runner: GenesisRunner,
        arming_orchestrator: SentinelGbccArmingOrchestrator,
        autonomy_rereader: AutonomyRereader,
        env: Optional[Mapping[str, str]] = None,
        clock: Optional[Callable[[], datetime]] = None,
        evidence_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
    ) -> None:
        if not callable(sovereign_deploy_runner):
            raise FullChainMasterOrchestratorError(
                "sovereign_deploy_runner must be callable"
            )
        if not callable(genesis_runner):
            raise FullChainMasterOrchestratorError("genesis_runner must be callable")
        if not isinstance(arming_orchestrator, SentinelGbccArmingOrchestrator):
            raise FullChainMasterOrchestratorError(
                "arming_orchestrator must be a SentinelGbccArmingOrchestrator"
            )
        if not callable(autonomy_rereader):
            raise FullChainMasterOrchestratorError("autonomy_rereader must be callable")

        self._sovereign = sovereign_deploy_runner
        self._genesis = genesis_runner
        self._arming = arming_orchestrator
        self._reread = autonomy_rereader
        self._env = dict(env) if env is not None else dict(os.environ)
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        if hmac_key is not None:
            if not isinstance(hmac_key, (bytes, bytearray)) or len(hmac_key) == 0:
                raise FullChainMasterOrchestratorError(
                    "hmac_key override must be non-empty bytes"
                )
            self._hmac_key = bytes(hmac_key)
        else:
            raw = self._env.get("LICK_HMAC_KEY", "").strip()
            if not raw:
                raise FullChainMasterOrchestratorError("LICK_HMAC_KEY is required")
            self._hmac_key = resolve_lick_hmac_key(raw)

        self._evidence_dir = Path(evidence_dir) if evidence_dir is not None else None
        if self._evidence_dir is not None:
            self._evidence_dir.mkdir(parents=True, exist_ok=True)

    # ---- public API --------------------------------------------------

    def run(self) -> ChainRunResult:
        run_id = str(uuid.uuid4()).lower()
        started_at = _utcnow_iso(self._clock)
        phase_results: List[ChainPhaseResult] = []
        arming_result: Optional[ArmingResult] = None
        autonomy: Optional[GlobalAutonomyVerdict] = None

        deploy_ok = self._execute_phase(
            CHAIN_PHASE_SOVEREIGN_DEPLOY, self._phase_sovereign_deploy, phase_results
        )

        if deploy_ok:
            genesis_ok = self._execute_phase(
                CHAIN_PHASE_GENESIS, self._phase_genesis, phase_results
            )
        else:
            self._append_skipped(CHAIN_PHASE_GENESIS, phase_results)
            genesis_ok = False

        if genesis_ok:
            arming_ok, arming_result = self._execute_arming_phase(phase_results)
            if arming_ok and arming_result is not None:
                autonomy = arming_result.autonomy
        else:
            self._append_skipped(CHAIN_PHASE_ARMING, phase_results)
            arming_ok = False

        if arming_ok and arming_result is not None:
            verify_ok, autonomy_final = self._execute_verify_phase(phase_results)
            if verify_ok:
                autonomy = autonomy_final or autonomy
        else:
            self._append_skipped(CHAIN_PHASE_AUTONOMY_VERIFY, phase_results)
            verify_ok = False

        finished_at = _utcnow_iso(self._clock)
        overall_status = (
            CHAIN_STATUS_OK
            if (deploy_ok and genesis_ok and arming_ok and verify_ok)
            else CHAIN_STATUS_FAILED
        )
        summary = {
            "overall_status": overall_status,
            "phase_counts": {
                CHAIN_STATUS_OK: sum(
                    1 for p in phase_results if p.status == CHAIN_STATUS_OK
                ),
                CHAIN_STATUS_FAILED: sum(
                    1 for p in phase_results if p.status == CHAIN_STATUS_FAILED
                ),
                CHAIN_STATUS_SKIPPED: sum(
                    1 for p in phase_results if p.status == CHAIN_STATUS_SKIPPED
                ),
            },
            "global_autonomy_state": (
                autonomy.global_autonomy_state if autonomy is not None else None
            ),
            "global_autonomy_is_fully_active": (
                autonomy.is_fully_active if autonomy is not None else False
            ),
        }

        envelope = {
            "run_id": run_id,
            "started_at": started_at,
            "finished_at": finished_at,
            "phases": [
                {
                    "phase": p.phase,
                    "status": p.status,
                    "started_at": p.started_at,
                    "finished_at": p.finished_at,
                    "details": p.details,
                    "error": p.error,
                }
                for p in phase_results
            ],
            "autonomy": (
                {
                    "sentinel_state": autonomy.sentinel_state,
                    "gbcc_state": autonomy.gbcc_state,
                    "kors_state": autonomy.kors_state,
                    "global_autonomy_state": autonomy.global_autonomy_state,
                    "is_fully_active": autonomy.is_fully_active,
                }
                if autonomy is not None
                else None
            ),
            "arming_evidence": (
                {
                    "sha256": arming_result.evidence_sha256,
                    "signature": arming_result.evidence_signature,
                    "run_id": arming_result.run_id,
                }
                if arming_result is not None
                else None
            ),
            "summary": summary,
        }
        canonical = _canonical_bytes(envelope)
        evidence_sha256 = hashlib.sha256(canonical).hexdigest()
        evidence_signature = hmac.new(
            self._hmac_key, canonical, hashlib.sha256
        ).hexdigest()

        evidence_path: Optional[str] = None
        if self._evidence_dir is not None:
            target = self._evidence_dir / f"full_chain_{run_id}.json"
            payload = {
                "envelope": envelope,
                "evidence_sha256": evidence_sha256,
                "evidence_signature": evidence_signature,
            }
            tmp = target.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8"
            )
            os.replace(tmp, target)
            evidence_path = str(target)

        return ChainRunResult(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            phase_results=phase_results,
            arming_result=arming_result,
            autonomy=autonomy,
            summary=summary,
            evidence_sha256=evidence_sha256,
            evidence_signature=evidence_signature,
            evidence_path=evidence_path,
        )

    # ---- phase executors ---------------------------------------------

    def _execute_phase(
        self,
        phase: str,
        fn: Callable[[], Dict[str, Any]],
        phase_results: List[ChainPhaseResult],
    ) -> bool:
        started = _utcnow_iso(self._clock)
        try:
            details = fn()
            phase_results.append(
                ChainPhaseResult(
                    phase=phase,
                    status=CHAIN_STATUS_OK,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    details=details,
                )
            )
            return True
        except FullChainMasterOrchestratorError as exc:
            phase_results.append(
                ChainPhaseResult(
                    phase=phase,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=str(exc),
                )
            )
            return False
        except Exception as exc:  # noqa: BLE001 — isolate per-phase faults
            phase_results.append(
                ChainPhaseResult(
                    phase=phase,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"unhandled {type(exc).__name__}: {exc}",
                )
            )
            return False

    def _execute_arming_phase(
        self, phase_results: List[ChainPhaseResult]
    ) -> Tuple[bool, Optional[ArmingResult]]:
        started = _utcnow_iso(self._clock)
        try:
            arming_result = self._arming.run()
        except SentinelGbccArmingError as exc:
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_ARMING,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=str(exc),
                )
            )
            return False, None
        except Exception as exc:  # noqa: BLE001
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_ARMING,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"unhandled {type(exc).__name__}: {exc}",
                )
            )
            return False, None

        overall = arming_result.summary.get("overall_status")
        details = {
            "run_id": arming_result.run_id,
            "overall_status": overall,
            "evidence_sha256": arming_result.evidence_sha256,
            "phase_counts": arming_result.summary.get("phase_counts", {}),
        }
        if overall == ARMING_STATUS_OK:
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_ARMING,
                    status=CHAIN_STATUS_OK,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    details=details,
                )
            )
            return True, arming_result
        phase_results.append(
            ChainPhaseResult(
                phase=CHAIN_PHASE_ARMING,
                status=CHAIN_STATUS_FAILED,
                started_at=started,
                finished_at=_utcnow_iso(self._clock),
                details=details,
                error=f"arming overall_status={overall}",
            )
        )
        return False, arming_result

    def _execute_verify_phase(
        self, phase_results: List[ChainPhaseResult]
    ) -> Tuple[bool, Optional[GlobalAutonomyVerdict]]:
        started = _utcnow_iso(self._clock)
        try:
            state = self._reread()
        except Exception as exc:  # noqa: BLE001
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_AUTONOMY_VERIFY,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"autonomy re-read failed: {exc}",
                )
            )
            return False, None

        if not isinstance(state, Mapping):
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_AUTONOMY_VERIFY,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error="autonomy re-read did not return a mapping",
                )
            )
            return False, None

        missing = [k for k in ("sentinel", "gbcc", "kors") if k not in state]
        if missing:
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_AUTONOMY_VERIFY,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"autonomy re-read missing keys: {missing}",
                )
            )
            return False, None

        verdict = GlobalAutonomyVerdict(
            sentinel_state=str(state["sentinel"]).upper(),
            gbcc_state=str(state["gbcc"]).upper(),
            kors_state=str(state["kors"]).upper(),
            global_autonomy_state=str(state.get("global_autonomy_state", "")).upper(),
        )
        if not verdict.is_fully_active:
            phase_results.append(
                ChainPhaseResult(
                    phase=CHAIN_PHASE_AUTONOMY_VERIFY,
                    status=CHAIN_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    details={
                        "sentinel_state": verdict.sentinel_state,
                        "gbcc_state": verdict.gbcc_state,
                        "kors_state": verdict.kors_state,
                        "global_autonomy_state": verdict.global_autonomy_state,
                    },
                    error="post-arming autonomy not fully ACTIVE",
                )
            )
            return False, verdict

        phase_results.append(
            ChainPhaseResult(
                phase=CHAIN_PHASE_AUTONOMY_VERIFY,
                status=CHAIN_STATUS_OK,
                started_at=started,
                finished_at=_utcnow_iso(self._clock),
                details={
                    "sentinel_state": verdict.sentinel_state,
                    "gbcc_state": verdict.gbcc_state,
                    "kors_state": verdict.kors_state,
                    "global_autonomy_state": verdict.global_autonomy_state,
                },
            )
        )
        return True, verdict

    def _append_skipped(
        self, phase: str, phase_results: List[ChainPhaseResult]
    ) -> None:
        now = _utcnow_iso(self._clock)
        phase_results.append(
            ChainPhaseResult(
                phase=phase,
                status=CHAIN_STATUS_SKIPPED,
                started_at=now,
                finished_at=now,
                error="upstream phase failed",
            )
        )

    # ---- individual phase bodies -------------------------------------

    def _phase_sovereign_deploy(self) -> Dict[str, Any]:
        payload = self._sovereign() or {}
        if not isinstance(payload, Mapping):
            raise FullChainMasterOrchestratorError(
                "sovereign_deploy_runner must return a mapping"
            )
        overall = str(payload.get("overall_status", "")).upper()
        if overall != "OK":
            raise FullChainMasterOrchestratorError(
                f"sovereign deploy overall_status={overall!r} "
                f"details={payload.get('summary') or payload}"
            )
        return dict(payload)

    def _phase_genesis(self) -> Dict[str, Any]:
        payload = self._genesis() or {}
        if not isinstance(payload, Mapping):
            raise FullChainMasterOrchestratorError(
                "genesis_runner must return a mapping"
            )
        overall = str(payload.get("overall_status", "")).upper()
        if overall != "OK":
            raise FullChainMasterOrchestratorError(
                f"master genesis overall_status={overall!r} "
                f"details={payload.get('summary') or payload}"
            )
        return dict(payload)
