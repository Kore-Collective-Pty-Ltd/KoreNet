"""Institution comms handlers for infinity/global/vortex/quantum satellite meshes."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Callable, Dict

logger = logging.getLogger("korenet.sovereign_mesh_handlers")

Handler = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]


def _handle_infinity_mesh(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.global_infinity_mesh import GlobalInfinityMesh

    mesh = GlobalInfinityMesh()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("ACTIVATE_MESH", "MESH_WIREUP", "MESH_ACTIVATE"):
        state = mesh.activate_mesh()
        return {"success": True, "mesh": "INFINITY_MESH", "state": asdict(state)}
    if action == "PROPAGATE_SIGNAL":
        signal_type = payload.get("signalType") or "ACTIVATION"
        record = mesh.propagate_infinity_signal(str(signal_type))
        return {"success": True, "mesh": "INFINITY_MESH", "signal": asdict(record)}
    if action == "REGISTER_NODE":
        region = payload.get("region") or "GLOBAL-SOVEREIGN-PRIME"
        node = mesh.register_infinity_node(str(region), payload.get("nodeType") or "STANDARD")
        return {"success": True, "mesh": "INFINITY_MESH", "node": asdict(node)}
    return {"success": True, "mesh": "INFINITY_MESH", "state": mesh.get_mesh_state()}


def _handle_infinity_vortex(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.infinity_vortex import InfinityVortex

    vortex = InfinityVortex()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("ACTIVATE_VORTEX", "MESH_WIREUP", "MESH_ACTIVATE"):
        core = vortex.activate_vortex()
        return {"success": True, "mesh": "INFINITY_VORTEX", "core": asdict(core)}
    if action == "CHANNEL_PAYMENT":
        payment_id = payload.get("paymentId") or payload.get("payment_id")
        if not payment_id:
            return {"success": False, "error": "paymentId required"}
        record = vortex.channel_infinity(str(payment_id))
        return {"success": True, "mesh": "INFINITY_VORTEX", "channel": asdict(record)}
    if action == "SEAL_VORTEX":
        vortex_id = payload.get("vortexId") or payload.get("vortex_id") or vortex.get_vortex_status().get("active_vortex_id")
        if not vortex_id:
            return {"success": False, "error": "vortexId required"}
        sealed = vortex.seal_vortex(str(vortex_id))
        return {"success": True, "mesh": "INFINITY_VORTEX", "sealed": asdict(sealed)}
    return {"success": True, "mesh": "INFINITY_VORTEX", "status": vortex.get_vortex_status()}


def _handle_global_mesh(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    import os
    import urllib.error
    import urllib.request

    base = os.environ.get("GLOBAL_MESH_API_URL", "https://api.korenet.cloud/api/GlobalMesh").rstrip("/")
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    correlation_id = payload.get("correlationId", "")

    def _post(path: str, body: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{base}{path}"
        data = __import__("json").dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Correlation-Id": str(correlation_id),
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode()
            return __import__("json").loads(raw) if raw else {"status": resp.status}

    def _get(path: str) -> Dict[str, Any]:
        url = f"{base}{path}"
        req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode()
            return __import__("json").loads(raw) if raw else {"status": resp.status}

    try:
        if action in ("SYNC_MESH", "MESH_WIREUP", "MESH_ACTIVATE"):
            result = _post("/sync", {"correlationId": correlation_id, "source": "institution-mesh"})
        elif action == "GLOBAL_BROADCAST":
            result = _post("/broadcast", {**payload, "correlationId": correlation_id})
        elif action == "REGISTER_REGION":
            result = _post("/region/register", {
                "regionName": payload.get("regionName") or payload.get("region") or "GLOBAL-SOVEREIGN-PRIME",
                "endpoint": payload.get("endpoint") or institution.get("base_url", base),
            })
        else:
            result = _get("/health")
        return {"success": True, "mesh": "GLOBAL_MESH", "upstream": result}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()[:500] if exc.fp else ""
        return {"success": False, "mesh": "GLOBAL_MESH", "error": f"HTTP {exc.code}", "detail": body}
    except Exception as exc:  # noqa: BLE001
        logger.error("Global mesh handler failed: %s", exc)
        return {"success": False, "mesh": "GLOBAL_MESH", "error": str(exc)[:200]}


def _handle_quantum_satellite(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.quantum_satellite_mesh import get_quantum_satellite_mesh

    mesh = get_quantum_satellite_mesh()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("ACTIVATE_MESH", "MESH_WIREUP", "MESH_ACTIVATE"):
        state = mesh.activate_mesh(payload.get("regions"))
        return {"success": True, "mesh": "QUANTUM_SATELLITE_MESH", "state": asdict(state)}
    if action == "LINK_SATELLITE":
        region = payload.get("region") or "GLOBAL-SOVEREIGN-PRIME"
        link = mesh.link_satellite(str(region), payload.get("feedId"))
        return {"success": True, "mesh": "QUANTUM_SATELLITE_MESH", "link": asdict(link)}
    return {"success": True, "mesh": "QUANTUM_SATELLITE_MESH", "state": mesh.get_mesh_state()}


MESH_HANDLERS: Dict[str, Handler] = {
    "INFINITY_MESH": _handle_infinity_mesh,
    "INFINITY_VORTEX": _handle_infinity_vortex,
    "GLOBAL_MESH": _handle_global_mesh,
    "QUANTUM_SATELLITE_MESH": _handle_quantum_satellite,
}


def _handle_ull(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

    stack = get_sovereign_ledger_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "ACTIVATE_ULL", "ULL_BROADCAST"):
        return {"success": True, "plane": "ULL", "result": stack.activate_ull()}
    if action == "FULL_STACK":
        return {"success": True, "plane": "ULL", "result": stack.activate_full_stack()}
    return {"success": True, "plane": "ULL", "status": stack._ull_orchestrator().run_full_orchestration() if hasattr(stack, "_ull_orchestrator") else {}}


def _handle_vaults(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

    stack = get_sovereign_ledger_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    vault_ids = payload.get("vaultIds") or payload.get("vault_ids")
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "SYNC_VAULTS", "VAULT_SYNC"):
        return {"success": True, "plane": "VAULTS", "result": stack.sync_vaults(vault_ids)}
    return {"success": True, "plane": "VAULTS", "result": stack.sync_vaults(vault_ids)}


def _handle_korechain(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    import os
    import urllib.error
    import urllib.request

    base = os.environ.get("KORECHAIN_API_URL", "https://api.korenet.cloud/api/v1/korechain").rstrip("/")
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    correlation_id = payload.get("correlationId", "")

    def _post(path: str, body: Dict[str, Any]) -> Dict[str, Any]:
        data = __import__("json").dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"{base}{path}",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "X-Correlation-Id": str(correlation_id)},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode()
            return __import__("json").loads(raw) if raw else {"status": resp.status}

    try:
        if action in ("ANCHOR", "MESH_ACTIVATE", "MESH_WIREUP"):
            result = _post("/anchor", {
                "payloadHash": payload.get("payloadHash") or payload.get("hash") or correlation_id,
                "correlationId": correlation_id,
            })
        elif action == "CROSS_INTEGRATION_SYNC":
            result = _post("/cross-integration/sync", {"correlationId": correlation_id, **payload})
        else:
            from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

            result = get_sovereign_ledger_stack().probe_korechain()
        return {"success": True, "plane": "KORECHAIN", "upstream": result}
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "plane": "KORECHAIN", "error": str(exc)[:200]}


def _handle_infinity_accounts(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

    stack = get_sovereign_ledger_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "PROBE", "HEALTH_CHECK"):
        return {"success": True, "plane": "INFINITY_ACCOUNTS", "probe": stack.probe_infinity_accounts()}
    return {"success": True, "plane": "INFINITY_ACCOUNTS", "probe": stack.probe_infinity_accounts()}


def _handle_infinity_foundation(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

    stack = get_sovereign_ledger_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "SYNC_FOUNDATION", "SYNC"):
        return {"success": True, "plane": "INFINITY_FOUNDATION_ACCOUNTS", "result": stack.sync_foundation_accounts()}
    return {"success": True, "plane": "INFINITY_FOUNDATION_ACCOUNTS", "catalogue": stack.sync_foundation_accounts()}


def _handle_omega_accounts(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

    stack = get_sovereign_ledger_stack()
    return {"success": True, "plane": "OMEGA_ACCOUNTS", "probe": stack.probe_omega_accounts()}


def _handle_omega777_accounts(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

    stack = get_sovereign_ledger_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "ACTIVATE_OMEGA777"):
        return {"success": True, "plane": "OMEGA777_ACCOUNTS", "result": stack.activate_omega777_accounts()}
    return {"success": True, "plane": "OMEGA777_ACCOUNTS", "result": stack.activate_omega777_accounts()}


def _handle_royal_vaults(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    stack = get_sovereign_vault_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    vault_ids = payload.get("vaultIds") or payload.get("vault_ids")
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "SYNC_VAULTS", "VAULT_SYNC", "SYNC_ROYAL"):
        return {"success": True, "plane": "ROYAL_VAULTS", "result": stack.sync_royal_vaults(vault_ids)}
    return {"success": True, "plane": "ROYAL_VAULTS", "inventory": stack.stack_status()}


def _handle_corporate_vaults(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    stack = get_sovereign_vault_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    vault_ids = payload.get("vaultIds") or payload.get("vault_ids")
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "SYNC_VAULTS", "VAULT_SYNC", "SYNC_CORPORATE"):
        return {"success": True, "plane": "CORPORATE_VAULTS", "result": stack.sync_corporate_vaults(vault_ids)}
    return {"success": True, "plane": "CORPORATE_VAULTS", "inventory": stack.stack_status()}


def _handle_sovereign_vaults(payload: Dict[str, Any], institution: Dict[str, Any]) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    stack = get_sovereign_vault_stack()
    action = (payload.get("action") or payload.get("eventType") or "").upper()
    countries = payload.get("countryIso2") or payload.get("countries") or payload.get("country_iso2")
    country_list = [countries] if isinstance(countries, str) else countries
    if action in ("MESH_WIREUP", "MESH_ACTIVATE", "SYNC_VAULTS", "VAULT_SYNC", "SYNC_SOVEREIGN"):
        return {"success": True, "plane": "SOVEREIGN_VAULTS", "result": stack.sync_sovereign_vaults(country_list)}
    return {"success": True, "plane": "SOVEREIGN_VAULTS", "inventory": stack.stack_status()}


LEDGER_HANDLERS: Dict[str, Handler] = {
    "ULL": _handle_ull,
    "VAULTS": _handle_vaults,
    "ROYAL_VAULTS": _handle_royal_vaults,
    "CORPORATE_VAULTS": _handle_corporate_vaults,
    "SOVEREIGN_VAULTS": _handle_sovereign_vaults,
    "KORECHAIN": _handle_korechain,
    "INFINITY_ACCOUNTS": _handle_infinity_accounts,
    "INFINITY_FOUNDATION_ACCOUNTS": _handle_infinity_foundation,
    "OMEGA_ACCOUNTS": _handle_omega_accounts,
    "OMEGA777_ACCOUNTS": _handle_omega777_accounts,
}


def register_mesh_handlers(bridge: Any) -> None:
    """Attach live mesh + ledger handlers to an InstitutionCommsBridge instance."""
    for inst_id, handler in {**MESH_HANDLERS, **LEDGER_HANDLERS}.items():
        bridge._handlers[inst_id] = handler  # noqa: SLF001 — intentional wiring hook
        logger.info("Registered sovereign handler for %s", inst_id)
