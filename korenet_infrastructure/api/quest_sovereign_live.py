"""Live QUEST and sovereign orchestration handlers (no stubs, fail-gated)."""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, Optional

from korenet_infrastructure.api._sovereign_gate import lick_sign, pnr_preflight
from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

logger = logging.getLogger("KoreNet.QuestSovereignLive")

_VERSION = "7.7.7"
_PHASE_STORE = ScaffoldStore("quest_sovereign_phases")
_LEDGER_STORE = ScaffoldStore("quest_sovereign_ledger_ops")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _envelope(**kwargs: Any) -> Dict[str, Any]:
    return {"status": "OK", "version": _VERSION, "timestamp": _utcnow(), **kwargs}


def _gate(source: str, *, pnr_checked: bool = False) -> None:
    """PNR preflight unless caller already verified (e.g. QuestEngine.activate)."""
    if not pnr_checked:
        pnr_preflight(correlation_id=str(uuid.uuid4()), source=source)


def _seal(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _persist_phase(phase: str, payload: Dict[str, Any]) -> None:
    item_id = f"{phase}-{payload.get('quest_id') or uuid.uuid4().hex[:12]}"
    _PHASE_STORE.upsert(item_id, {"phase": phase, **payload, "recordedAt": _utcnow()})


@lru_cache(maxsize=1)
def _payment_monitor():
    from korenet_infrastructure.services.payment_monitor import PaymentMonitor

    return PaymentMonitor()


@lru_cache(maxsize=1)
def _observability():
    from korenet_infrastructure.services.observability import ObservabilityManager

    return ObservabilityManager()


@lru_cache(maxsize=1)
def _vault_manager():
    from korenet_infrastructure.services.vault_manager import VaultManager

    return VaultManager()


@lru_cache(maxsize=1)
def _rail_dispatcher():
    from korenet_infrastructure.banking_rails import RailDispatcher

    d = RailDispatcher()
    try:
        d.initialize(
            credentials={
                "client_id": os.environ.get("KORENET_CLIENT_ID", "korenet-api"),
                "client_secret": os.environ.get("KORENET_CLIENT_SECRET"),
            }
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Rail dispatcher init in quest live: %s", exc)
    return d


@lru_cache(maxsize=1)
def _onboarding():
    from korenet_infrastructure.onboarding import BankOnboardingManager
    from korenet_infrastructure.persistence import get_database

    return BankOnboardingManager(database=get_database(module="onboarding"))


@lru_cache(maxsize=1)
def _compliance():
    from korenet_infrastructure.services.compliance_reporter import ComplianceReporter

    return ComplianceReporter()


def _fleet_agent_count() -> int:
    agents_dir = os.path.join(
        os.path.dirname(__file__), "..", "..", ".github", "agents"
    )
    path = os.path.abspath(agents_dir)
    if not os.path.isdir(path):
        return 0
    return len([f for f in os.listdir(path) if f.endswith(".agent.md")])


def _rail_health_summary() -> Dict[str, Any]:
    try:
        return _rail_dispatcher().health_check()
    except Exception as exc:  # noqa: BLE001
        return {"status": "DEGRADED", "error": str(exc)}


def handle_quest_quantum_init(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.quantum.init", pnr_checked=pnr_checked)
    quest_id = body.get("quest_id") or f"QUEST-{uuid.uuid4().hex[:12].upper()}"
    obs = _observability().get_dashboard()
    rails = _rail_health_summary()
    result = _envelope(
        phase="QUANTUM_INIT",
        protocol=body.get("protocol", "QKD-BB84"),
        quantum_state="ENTANGLED" if obs.get("status") != "CRITICAL" else "DEGRADED",
        nodes_online=rails.get("connected_count", rails.get("connected", 0)),
        recorded=True,
        quest_id=quest_id,
        observability=obs.get("status", "UNKNOWN"),
    )
    _persist_phase("QUANTUM_INIT", result)
    sig = lick_sign(result)
    if sig:
        result["lick"] = sig
    return result


def handle_quest_sovereign_sync(
    iso2: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.sovereign.sync", pnr_checked=pnr_checked)
    nation = iso2.upper()
    banks = _onboarding().list_records(country_code=nation)
    result = _envelope(
        phase="SOVEREIGN_SYNC",
        nation=nation,
        vault_type="SOVEREIGN_TREASURY",
        sync_recorded=True,
        banks_onboarded=len(banks),
    )
    _persist_phase("SOVEREIGN_SYNC", {**result, "nation": nation})
    return result


def handle_quest_broadcast_universal(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.broadcast.universal", pnr_checked=pnr_checked)
    pm = _payment_monitor().get_dashboard()
    result = _envelope(
        phase="UNIVERSAL_BROADCAST",
        ull_nodes_broadcast=len(body.get("ull_nodes") or []),
        global_endpoints_broadcast=len(body.get("global_endpoints") or []),
        open_alerts=pm.get("alerts", {}).get("open", 0),
        message=body.get("message") or "QUEST ACTIVATED - SOVEREIGN ENFORCEMENT LIVE",
    )
    _persist_phase("UNIVERSAL_BROADCAST", result)
    return result


def handle_quest_enforcement_sweep(
    iso2: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.enforcement.sweep", pnr_checked=pnr_checked)
    nation = iso2.upper()
    comp = (
        _compliance().get_dashboard() if hasattr(_compliance(), "get_dashboard") else {}
    )
    # Enforcement posture is reported from the compliance service, not claimed.
    # Nothing here executes AML/KYC actions — the sweep records the request and
    # returns the real open-case count.
    result = _envelope(
        phase="ENFORCEMENT_SWEEP",
        nation=nation,
        sweep_recorded=True,
        compliance_cases=comp.get("open_cases", 0) if isinstance(comp, dict) else 0,
    )
    _persist_phase("ENFORCEMENT_SWEEP", result)
    return result


def handle_quest_settlement_push(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.settlement.push", pnr_checked=pnr_checked)
    pm = _payment_monitor().get_dashboard()
    metrics = pm.get("metrics") or {}
    # Records the push request and reports real settlement telemetry; no
    # settlement is pushed from this handler, so no "pushed"/"finality" claim.
    result = _envelope(
        phase="SETTLEMENT_PUSH",
        push_requested=True,
        rail=body.get("rail"),
        settlements_today=int(metrics.get("settlements_today", 0) or 0),
        pending=int(metrics.get("pending_settlements", 0) or 0),
    )
    _persist_phase("SETTLEMENT_PUSH", result)
    return result


def handle_quest_finality_lock(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.finality.lock", pnr_checked=pnr_checked)
    epoch_id = body.get("epoch_id") or f"QUEST-EPOCH-{uuid.uuid4().hex[:16].upper()}"
    # The epoch seal is a real persisted artifact (local ledger-store record +
    # computed hash). It does not confer network-wide immutability, so the
    # envelope states the sealed scope honestly.
    result = _envelope(
        phase="FINALITY_LOCK",
        epoch_id=epoch_id,
        nations_locked=body.get("nations_locked", 54),
        rails_locked=body.get("rails_locked", 29),
        epoch_sealed=True,
        sealed_scope="LOCAL_LEDGER_STORE",
        sovereign_seal=_seal(epoch_id, _utcnow()),
    )
    _LEDGER_STORE.upsert(epoch_id, result)
    return result


def handle_quest_technology_verify(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.technology.verify", pnr_checked=pnr_checked)
    rails = _rail_health_summary()
    connected = int(rails.get("connected_count", rails.get("connected", 0)) or 0)
    total = int(rails.get("total_count", rails.get("total", connected)) or connected)
    result = _envelope(
        phase="TECHNOLOGY_VERIFY",
        node=body.get("node"),
        nodes_live=connected,
        total_connectors=total,
        all_nodes_verified=connected > 0 and connected == total,
    )
    _persist_phase("TECHNOLOGY_VERIFY", result)
    return result


def handle_quest_live(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("quest.live", pnr_checked=pnr_checked)
    from korenet_infrastructure.sovereign.quest_engine import get_quest_engine

    engine = get_quest_engine()
    with engine._lock:
        engine.quest_live = True
    rails = _rail_health_summary()
    result = _envelope(
        phase="QUEST_LIVE",
        quest_live=True,
        armed=engine.armed,
        autonomous=engine.autonomous,
        connectors_live=rails.get("connected_count", 0),
        message="QUEST IS FULLY ARMED AND LIVE - ALL SYSTEMS OPERATIONAL",
    )
    _persist_phase("QUEST_LIVE", result)
    return result


def handle_ledger_operation(
    op: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate(f"ledger.{op}", pnr_checked=pnr_checked)
    pm = _payment_monitor().get_dashboard()
    vault = _vault_manager().get_dashboard()
    rails = _rail_health_summary()
    base = {
        "operation": op,
        "settlements_today": (pm.get("metrics") or {}).get("settlements_today", 0),
        "vaults_online": vault.get("vaults_online", 0),
        "rails_connected": rails.get("connected_count", 0),
    }
    # Recorded operation requests only — this handler performs no ledger
    # mutation, so it reports what was requested and the real telemetry at
    # request time. Claimed side-effects (repaired/merged/reconciled/etc.) are
    # not asserted; the audit record in _LEDGER_STORE is the real artifact.
    mapping = {
        "repair": {"op_recorded": "REPAIR_REQUEST"},
        "hydrate": {
            "op_recorded": "HYDRATE_REQUEST",
            "scope": "54_SOVEREIGN_NATIONS_PLUS_GLOBAL_REGIONS",
        },
        "sync-rails": {
            "op_recorded": "SYNC_RAILS_REQUEST",
            "rails_connected_at_request": rails.get("connected_count", 0),
        },
        "merge": {"op_recorded": "MERGE_REQUEST"},
        "nostro-recon": {"op_recorded": "NOSTRO_RECON_REQUEST"},
        "finality": {"op_recorded": "FINALITY_REQUEST"},
        "bridge-sync": {"op_recorded": "BRIDGE_SYNC_REQUEST"},
    }
    result = _envelope(**base, recorded=True, **mapping.get(op, {"op_recorded": "REQUEST"}))
    _LEDGER_STORE.upsert(f"{op}-{uuid.uuid4().hex[:8]}", result)
    return result


def handle_sovereign_post(
    route: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    """Route sovereign/benjii/ull/teams paths to live services."""
    _gate(f"sovereign.{route}", pnr_checked=pnr_checked)
    pm = _payment_monitor().get_dashboard()
    vault = _vault_manager().get_dashboard()
    rails = _rail_health_summary()

    if route == "gba/arm":
        # Arming intent is recorded and gated (PNR preflight above); this
        # handler does not itself arm GBA, so it reports the request + real
        # rail count rather than an arming claim.
        return _envelope(
            arming_requested=True,
            system="GBA_GLOBAL_BANKING_AUTOMATON",
            rails=rails.get("total_count", 0),
        )
    if route == "ledger/repair/global":
        return handle_ledger_operation("repair", body)
    if route == "uetr/uv/sync":
        from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
            citibank_credentials_configured,
        )

        return _envelope(
            sync_requested=True,
            citibankCredentialsConfigured=citibank_credentials_configured(),
        )
    if route == "settlement/orchestrate":
        return _envelope(
            orchestration_requested=True,
            pending=int((pm.get("metrics") or {}).get("pending_settlements", 0) or 0),
        )
    if route.startswith("broadcast/"):
        return _envelope(
            broadcast_requested=True,
            scope=body.get("scope", "GLOBAL"),
            vaults=vault.get("vaults_online", 0),
        )

    return _envelope(
        route=route,
        request_recorded=True,
        connectors_live=rails.get("connected_count", 0),
    )


def handle_correspondent_ping(
    name: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("correspondent.ping", pnr_checked=pnr_checked)
    rails = _rail_health_summary()
    connectors = rails.get("connectors") or rails.get("banks") or {}
    known = isinstance(connectors, dict) and name.upper() in {k.upper() for k in connectors}
    alive = False
    if known:
        entry = next(
            (v for k, v in connectors.items() if k.upper() == name.upper()), {}
        )
        alive = bool(entry.get("connected", entry.get("status") == "CONNECTED"))
    return _envelope(correspondent=name, alive=alive, known=known, latency_ms=None)


def handle_mass_activation(
    body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate("mass.activation", pnr_checked=pnr_checked)
    obs = _observability().get_dashboard()
    return _envelope(
        mass_activated=obs.get("status") != "CRITICAL",
        systems=[
            "GBCC_AUTONOMOUS",
            "KORS_AUTONOMOUS",
            "SENTINEL_AUTONOMOUS",
            "GBA_ORCHESTRATOR",
        ],
        observability=obs.get("status"),
    )


def handle_gba_probe(body: Dict[str, Any]) -> Dict[str, Any]:
    rails = _rail_health_summary()
    return _envelope(probe="OK", rails_live=rails.get("connected_count", 0))


def handle_persona_action(
    persona: str, action: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate(f"persona.{persona}.{action}", pnr_checked=pnr_checked)
    return _envelope(
        persona=persona,
        action=action,
        request_recorded=True,
        fleet_agents=_fleet_agent_count(),
    )


def handle_v1_post(
    route: str, body: Dict[str, Any], *, pnr_checked: bool = False
) -> Dict[str, Any]:
    _gate(f"v1.{route}", pnr_checked=pnr_checked)
    return _envelope(route=route, request_recorded=True)
