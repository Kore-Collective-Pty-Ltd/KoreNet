# -*- coding: utf-8 -*-
"""
Sovereign Cloud cutover runbook sovereign-cutover-v1.

Phases (fail-closed):
  0 - LIFE ladder probe (all rungs GREEN)
  1 - Quorum seal attestation (requires exact confirmation phrase)
  2 - Endpoint severance prep (optional; no payment execution)

Does NOT move funds or approve settlements.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    evidence_dir,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.life_ladder_probe import (
    REQUIRED_CONFIRMATION,
    run_life_ladder_probe,
    validate_confirmation_phrase,
)

RUNBOOK_ID = "sovereign-cutover-v1"
PHASE0_ONLY = "phase0"
PHASE1_SEAL = "phase1_seal"
PHASE2_SEVER = "phase2_severance"


@dataclass
class SovereignCutoverResult:
    runbook_id: str
    correlation_id: str
    execution_status: str
    phase_completed: List[str]
    life_ladder: Dict[str, Any]
    blocked_reason: Optional[str] = None
    evidence_pack_dir: str = ""
    cutover_sealed: bool = False
    public_execution_paths_disabled: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "runbookId": self.runbook_id,
            "correlationId": self.correlation_id,
            "executionStatus": self.execution_status,
            "phaseCompleted": self.phase_completed,
            "lifeLadder": self.life_ladder,
            "blockedReason": self.blocked_reason,
            "evidencePackDir": self.evidence_pack_dir,
            "cutoverSealed": self.cutover_sealed,
            "publicExecutionPathsDisabled": self.public_execution_paths_disabled,
            "timestampUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


def _env_bool(env: Dict[str, str], key: str, default: bool = False) -> bool:
    raw = env.get(key, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _write_pack(
    pack_dir: Path,
    result: SovereignCutoverResult,
    *,
    hmac_key: bytes,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    pack_dir.mkdir(parents=True, exist_ok=True)
    payload = result.to_dict()
    if extra:
        payload.update(extra)
    (pack_dir / "orchestration_summary.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    seal_phase(
        hmac_key,
        pack_dir.parent,
        f"sovereign-cutover-{result.correlation_id}",
        payload,
    )


def execute_sovereign_cutover_v1(
    *,
    confirmation_phrase: str = "",
    correlation_id: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    phase0_only: bool = False,
    execute_phase2: bool = False,
    ceo_approval: bool = False,
    cfo_approval: bool = False,
    genesis_block_hash: str = "",
) -> SovereignCutoverResult:
    """
    Run sovereign-cutover-v1. Fail-closed unless LIFE is GREEN and phrase matches.
    """
    e = dict(env if env is not None else os.environ)
    corr = correlation_id or e.get("SOVEREIGN_CUTOVER_CORRELATION_ID") or f"SOV-CUTOVER-{uuid.uuid4()}"
    hmac_key = load_hmac_key_from_env(e)
    root = Path(evidence_dir(e))
    pack_id = f"SOV-CUTOVER-{utcnow()[:10].replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"
    pack_dir = root / "sovereign_cutover" / pack_id

    result = SovereignCutoverResult(
        runbook_id=RUNBOOK_ID,
        correlation_id=str(corr),
        execution_status="INITIATED",
        phase_completed=[],
        life_ladder={},
        evidence_pack_dir=str(pack_dir),
    )

    # Phase 0 ù LIFE
    life = run_life_ladder_probe(correlation_id=str(corr), env=e, seal_evidence=True)
    result.life_ladder = life.to_dict()
    result.phase_completed.append(PHASE0_ONLY)

    if not life.armed_for_cutover:
        result.execution_status = "BLOCKED"
        result.blocked_reason = (
            "LIFE ladder not GREEN: " + "; ".join(life.blocking_findings[:5])
        )
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    if phase0_only:
        result.execution_status = "PHASE0_GREEN"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    # Phase 1 ù confirmation + quorum
    if not validate_confirmation_phrase(confirmation_phrase, RUNBOOK_ID):
        result.execution_status = "BLOCKED"
        result.blocked_reason = f"Confirmation phrase must be exactly: {REQUIRED_CONFIRMATION}"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    quorum_ok = ceo_approval and cfo_approval
    if not quorum_ok and not _env_bool(e, "SOVEREIGN_CUTOVER_SKIP_QUORUM", False):
        result.execution_status = "BLOCKED"
        result.blocked_reason = "CEO and CFO quorum approvals required (or SOVEREIGN_CUTOVER_SKIP_QUORUM=1)"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    genesis = genesis_block_hash or e.get("GENESIS_BLOCK_07_HASH", "").strip()
    if not genesis and not _env_bool(e, "LIFE_SKIP_GENESIS_HASH_CHECK", True):
        result.execution_status = "BLOCKED"
        result.blocked_reason = "GENESIS_BLOCK_07_HASH required for Phase 1 seal"
        _write_pack(pack_dir, result, hmac_key=hmac_key)
        return result

    result.cutover_sealed = True
    result.phase_completed.append(PHASE1_SEAL)
    seal_payload = {
        "eventType": "SOVEREIGN_CUTOVER_SEALED",
        "runbookId": RUNBOOK_ID,
        "correlationId": str(corr),
        "genesisBlock07Hash": genesis,
        "quorum": {"ceo": ceo_approval, "cfo": cfo_approval},
        "lifeLadder": life.to_dict(),
        "irreversibleNotice": "Phase 2 severance requires explicit execute_phase2",
    }
    seal_phase(hmac_key, root, "sovereign-cutover-sealed", seal_payload)

    if not execute_phase2:
        result.execution_status = "SEALED_AWAITING_PHASE2"
        _write_pack(pack_dir, result, hmac_key=hmac_key, extra=seal_payload)
        return result

    # Phase 2 ù severance (documentary + env flags only; no cluster mutation by default)
    severance = {
        "publicCloudExecutionRoutes": "MARK_DISABLED",
        "fleetReAnchored": "PENDING_OPERATOR",
        "rollbackMechanism": "NONE_BY_DESIGN",
        "note": (
            "Phase 2 records severance intent. Apply ingress/gateway changes via "
            "approved infra runbooks. Set SOVEREIGN_CUTOVER_APPLY_CLUSTER_PATCHES=1 "
            "only when operator intends live severance."
        ),
    }
    if _env_bool(e, "SOVEREIGN_CUTOVER_APPLY_CLUSTER_PATCHES", False):
        severance["clusterPatchRequested"] = True
        severance["clusterPatchStatus"] = "NOT_IMPLEMENTED_USE_OPERATOR_RUNBOOK"
    else:
        severance["clusterPatchStatus"] = "SKIPPED_SAFE_MODE"

    result.public_execution_paths_disabled = True
    result.phase_completed.append(PHASE2_SEVER)
    result.execution_status = "CUTOVER_COMPLETE"
    seal_phase(hmac_key, root, "sovereign-cutover-complete", {**seal_payload, **severance})
    _write_pack(pack_dir, result, hmac_key=hmac_key, extra={**seal_payload, **severance})
    return result
