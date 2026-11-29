"""Unified settlement option — opt-in integration point for payment services.

Any payment service can evaluate a payment through the
ISO20022-DLT-UNIFIED-SETTLEMENT-001 engine by calling ``evaluate_pacs008`` or
``orchestrate`` behind ``UNIFIED_SETTLEMENT_ENABLED=1``. When the flag is off
(or the package is unavailable) every helper returns ``None`` and callers
keep their legacy path — wiring is strictly optional per call site.

Live-fire (money movement through the engine's submit path) is reserved for
the owner-activated actors in ``scope.liveFireActivation``:
BENJII_PRIME, KORENET_PRIME, HARDKORE_TEAM. Actor identity comes from the
``X-Kore-Actor`` header / ``UNIFIED_SETTLEMENT_ACTOR`` env / explicit arg.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

_ENV_FLAG = "UNIFIED_SETTLEMENT_ENABLED"
_ENV_ACTOR = "UNIFIED_SETTLEMENT_ACTOR"
_ENGINE = None


def enabled() -> bool:
    return os.environ.get(_ENV_FLAG, "").strip().lower() in ("1", "true", "yes")


def actor_from_env() -> Optional[str]:
    return os.environ.get(_ENV_ACTOR) or None


def live_fire_actors() -> list:
    try:
        from unified_settlement.spec import load_spec
        return list(load_spec().live_fire_activation.get("actors", []))
    except Exception:
        return ["BENJII_PRIME", "KORENET_PRIME", "HARDKORE_TEAM"]


def get_engine(**overrides: Any):
    """Lazily construct the singleton engine. Registries/providers are
    injected via env-configured adapters in deployments; absent providers
    fail closed inside the engine."""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE
    try:
        from unified_settlement.engine import UnifiedSettlementEngine
        from unified_settlement.spec import load_spec
    except Exception:
        return None
    _ENGINE = UnifiedSettlementEngine(spec=load_spec(), **overrides)
    return _ENGINE


def evaluate_pacs008(payload: Any, *, actor: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Evaluate a pacs.008 payment through the unified pipeline up to route
    selection (never submits). Returns the orchestration report dict, or
    None when the option is disabled/unavailable."""
    if not enabled():
        return None
    engine = get_engine()
    if engine is None:
        return None
    from unified_settlement.engine import SettlementInstruction
    from unified_settlement.orchestrator import UnifiedSettlementOrchestrator
    ins = SettlementInstruction(origin="ISO20022", payload=payload)
    report = UnifiedSettlementOrchestrator(engine).orchestrate(
        ins, actor=actor or actor_from_env(), submit=False)
    return report.to_dict()


def orchestrate(payload: Any, *, actor: Optional[str] = None,
                maker: Optional[str] = None, checker: Optional[str] = None,
                submit: bool = False, bridge_id: Optional[str] = None,
                origin: str = "ISO20022", **instruction_kwargs: Any) -> Optional[Dict[str, Any]]:
    """Full governed pipeline. ``submit=True`` only works for live-fire
    activated actors; everyone else gets PAYMENT_SUBMISSION_DISABLED."""
    if not enabled():
        return None
    engine = get_engine()
    if engine is None:
        return None
    from unified_settlement.engine import SettlementInstruction
    from unified_settlement.orchestrator import UnifiedSettlementOrchestrator
    ins = SettlementInstruction(origin=origin, payload=payload, **instruction_kwargs)
    report = UnifiedSettlementOrchestrator(engine).orchestrate(
        ins, maker=maker, checker=checker,
        actor=actor or actor_from_env(), submit=submit, bridge_id=bridge_id)
    return report.to_dict()


def may_submit(actor: Optional[str]) -> bool:
    """True when the actor is live-fire activated for money movement."""
    try:
        from unified_settlement.spec import load_spec
        return load_spec().actor_has_live_fire(actor)
    except Exception:
        return False
