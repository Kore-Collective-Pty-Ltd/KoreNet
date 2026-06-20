"""
QUEST & Sovereign Infrastructure Endpoints - v7.7.7

Live fail-gated handlers backed by QuestEngine, payment monitor, rail dispatcher,
vault manager, and PNR preflight. No stubs or simulations.
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter
from pydantic import BaseModel

from korenet_infrastructure.api import quest_sovereign_live as live

router = APIRouter(tags=["QUEST & Sovereign"])


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


def _body(payload: SovereignPayload) -> Dict[str, Any]:
    return payload.model_dump()


# QUEST ENGINE
@router.post("/quest/quantum/init")
async def quest_quantum_init(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_quantum_init(_body(payload))


@router.post("/quest/sovereign/sync/{iso2}")
async def quest_sovereign_sync(iso2: str, payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_sovereign_sync(iso2, _body(payload))


@router.post("/quest/broadcast/universal")
async def quest_broadcast_universal(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_broadcast_universal(_body(payload))


@router.post("/quest/enforcement/sweep/{iso2}")
async def quest_enforcement_sweep(iso2: str, payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_enforcement_sweep(iso2, _body(payload))


@router.post("/quest/settlement/push")
async def quest_settlement_push(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_settlement_push(_body(payload))


@router.post("/quest/finality/lock")
async def quest_finality_lock(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_finality_lock(_body(payload))


@router.post("/quest/technology/verify")
async def quest_technology_verify(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_technology_verify(_body(payload))


@router.post("/quest/live")
async def quest_live(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_quest_live(_body(payload))


# BENJII / SOVEREIGN
@router.post("/gba/arm")
async def gba_arm(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("gba/arm", _body(payload))


@router.post("/sovereign/genesis/run")
async def sovereign_genesis_run(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("genesis/run", _body(payload))


@router.post("/sovereign/ledger/finality")
async def sovereign_ledger_finality(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("finality", _body(payload))


@router.post("/sovereign/ull/orchestrate")
async def sovereign_ull_orchestrate(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("ull/orchestrate", _body(payload))


@router.post("/sovereign/nostro/orchestrate")
async def sovereign_nostro_orchestrate(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("nostro/orchestrate", _body(payload))


@router.post("/sovereign/uetr/uv/sync")
async def sovereign_uetr_uv_sync(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("uetr/uv/sync", _body(payload))


@router.post("/sovereign/corridor/mesh/orchestrate")
async def sovereign_corridor_mesh_orchestrate(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("corridor/mesh/orchestrate", _body(payload))


@router.post("/sovereign/hydration/run")
async def sovereign_hydration_run(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("hydrate", _body(payload))


@router.post("/sovereign/corridor/toggle-rail")
async def sovereign_corridor_toggle_rail(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("corridor/toggle-rail", _body(payload))


@router.post("/sovereign/pasa/rails/crossing")
async def sovereign_pasa_rails_crossing(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("pasa/rails/crossing", _body(payload))


@router.post("/sovereign/payshap/engine/run")
async def sovereign_payshap_engine_run(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("payshap/engine/run", _body(payload))


@router.post("/sovereign/investec/node/vault/activate")
async def sovereign_investec_node_vault_activate(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("investec/node/vault/activate", _body(payload))


@router.post("/sovereign/account/unity/view")
async def sovereign_account_unity_view(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("account/unity/view", _body(payload))


@router.post("/sovereign/ledger/repair/global")
async def sovereign_ledger_repair_global(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("ledger/repair/global", _body(payload))


@router.post("/sovereign/settlement/orchestrate")
async def sovereign_settlement_orchestrate(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("settlement/orchestrate", _body(payload))


@router.post("/sovereign/broadcast/declaration")
async def sovereign_broadcast_declaration(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("broadcast/declaration", _body(payload))


@router.post("/ull/broadcast/{node}")
async def ull_broadcast_node(node: str, payload: SovereignPayload) -> Dict[str, Any]:
    body = _body(payload)
    body["ull_node"] = node
    return live.handle_sovereign_post(f"ull/broadcast/{node}", body)


@router.post("/teams/service-bus/push")
async def teams_service_bus_push(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("teams/service-bus/push", _body(payload))


@router.post("/sovereignty/assert/full")
async def sovereignty_assert_full(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("sovereignty/assert/full", _body(payload))


@router.post("/benjii/task/{task}")
async def benjii_generic_task(task: str, payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post(f"benjii/task/{task}", _body(payload))


# LEDGER
@router.post("/ledger/repair")
async def ledger_repair(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("repair", _body(payload))


@router.post("/ledger/hydrate")
async def ledger_hydrate(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("hydrate", _body(payload))


@router.post("/ledger/sync-rails")
async def ledger_sync_rails(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("sync-rails", _body(payload))


@router.post("/ledger/merge")
async def ledger_merge(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("merge", _body(payload))


@router.post("/ledger/nostro-recon")
async def ledger_nostro_recon(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("nostro-recon", _body(payload))


@router.post("/ledger/finality")
async def ledger_finality(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("finality", _body(payload))


@router.post("/ledger/bridge-sync")
async def ledger_bridge_sync(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_ledger_operation("bridge-sync", _body(payload))


@router.post("/broadcast/ledger-epoch")
async def broadcast_ledger_epoch(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("broadcast/ledger-epoch", _body(payload))


@router.post("/correspondent/{name}/ping")
async def correspondent_ping(name: str, payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_correspondent_ping(name, _body(payload))


# MASS / GBA / PLATFORM
@router.post("/v1/mass/activation")
async def mass_activation(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_mass_activation(_body(payload))


@router.post("/v1/gba/probe")
async def gba_probe(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_gba_probe(_body(payload))


@router.post("/v1/gba/bank/wire")
async def gba_bank_wire(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("gba/bank/wire", _body(payload))


@router.post("/platform/activate-all")
async def platform_activate_all(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("platform/activate-all", _body(payload))


# V1 SOVEREIGN
@router.post("/v1/sovereign/assert")
async def v1_sovereign_assert(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_v1_post("sovereign/assert", _body(payload))


@router.post("/v1/sovereign/declaration")
async def v1_sovereign_declaration(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_v1_post("sovereign/declaration", _body(payload))


@router.post("/v1/sovereign/finality/assert")
async def v1_sovereign_finality_assert(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_v1_post("sovereign/finality/assert", _body(payload))


@router.post("/v1/broadcast/sovereignty")
async def v1_broadcast_sovereignty(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_v1_post("broadcast/sovereignty", _body(payload))


@router.post("/v1/ull/assert")
async def v1_ull_assert(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_v1_post("ull/assert", _body(payload))


@router.post("/v1/ledger/sovereignty-stamp")
async def v1_ledger_sovereignty_stamp(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_v1_post("ledger/sovereignty-stamp", _body(payload))


# PERSONA FLEET
@router.post("/persona/admiral-togo/maneuver")
async def persona_admiral_togo_maneuver(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_persona_action("AdmiralTogo", "maneuver", _body(payload))


@router.post("/persona/captain-benton/operation")
async def persona_captain_benton_operation(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_persona_action("CaptainBenton", "operation", _body(payload))


@router.post("/persona/lord-vader/directive")
async def persona_lord_vader_directive(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_persona_action("LordVader", "directive", _body(payload))


@router.post("/persona/hachiko/watch")
async def persona_hachiko_watch(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_persona_action("Hachiko", "watch", _body(payload))


@router.post("/persona/bryan-fury/strike")
async def persona_bryan_fury_strike(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_persona_action("BryanFury", "strike", _body(payload))


@router.post("/persona/{persona}/{action}")
async def persona_generic(persona: str, action: str, payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_persona_action(persona, action, _body(payload))


@router.post("/sovereign/broadcast/reconciliation")
async def sovereign_broadcast_reconciliation(payload: SovereignPayload) -> Dict[str, Any]:
    return live.handle_sovereign_post("broadcast/reconciliation", _body(payload))
