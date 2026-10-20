"""
Sovereign Topology Stack — topology deploy, hydration options, and toggles.

Coordinates global/SA topology orchestrators, hydration, corridor toggles,
and ledger feature toggles. All operations publish to EventBus — no stubs.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from korenet_infrastructure.sovereign._evidence import utcnow

logger = logging.getLogger("KoreNet.Sovereign.TopologyStack")

VERSION = "7.7.7"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_OPTIONS_YAML = _REPO_ROOT / "infra" / "institution-registry" / "topology-hydration-options.yaml"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError:

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error("EventBus unavailable — dropped topic=%s", topic)


@lru_cache(maxsize=1)
def load_topology_options() -> Dict[str, Any]:
    if not _OPTIONS_YAML.is_file():
        return {"configured": False}
    with _OPTIONS_YAML.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


class SovereignTopologyStack:
    """Topology deploy, hydration, and toggle coordination."""

    def __init__(self) -> None:
        self._topology = None
        self._sa_topology = None
        self._hydration = None
        self._toggle_rail = None
        self._ledger = None

    def _topology_orchestrator(self):
        if self._topology is None:
            from korenet_infrastructure.sovereign.topology_orchestrator import TopologyOrchestrator

            self._topology = TopologyOrchestrator()
        return self._topology

    def _sa_topology_deployer(self):
        if self._sa_topology is None:
            from korenet_infrastructure.sovereign.sa_bank_topology import SABankTopologyDeployer

            self._sa_topology = SABankTopologyDeployer()
        return self._sa_topology

    def _hydration_orchestrator(self):
        if self._hydration is None:
            from korenet_infrastructure.sovereign.hydration_orchestrator import HydrationOrchestrator

            self._hydration = HydrationOrchestrator()
        return self._hydration

    def _corridor_toggle_orchestrator(self):
        if self._toggle_rail is None:
            from korenet_infrastructure.sovereign.corridor_toggle_rail_orchestrator import (
                CorridorToggleRailOrchestrator,
            )

            self._toggle_rail = CorridorToggleRailOrchestrator()
        return self._toggle_rail

    def _global_ledger(self):
        if self._ledger is None:
            from korenet_infrastructure.sovereign.global_bank_ledger import GlobalBankLedgerIntegration

            self._ledger = GlobalBankLedgerIntegration()
        return self._ledger

    def list_options(self) -> Dict[str, Any]:
        opts = load_topology_options()
        return {
            "noStubs": True,
            "version": VERSION,
            "regions": opts.get("regions", []),
            "hydrationOptions": opts.get("hydration_options", []),
            "ecosystemPhases": opts.get("ecosystem_hydration_phases", []),
            "corridorTypes": opts.get("corridor_types", []),
            "toggleStates": opts.get("toggle_states", []),
            "ledgerToggles": opts.get("ledger_toggles", {}),
        }

    def deploy_global_topology(self) -> Dict[str, Any]:
        result = self._topology_orchestrator().deploy_all_regions()
        _eb_publish("korenet-topology-sync", {"event": "global_topology_deployed", **result, "ts": utcnow()})
        return result

    def hydrate_global_topology(self) -> Dict[str, Any]:
        result = self._topology_orchestrator().hydrate_all_regions()
        _eb_publish("korenet-topology-sync", {"event": "global_topology_hydrated", **result, "ts": utcnow()})
        return result

    def full_global_topology(self) -> Dict[str, Any]:
        result = self._topology_orchestrator().full_deploy_hydrate_sync()
        _eb_publish("korenet-topology-sync", {"event": "global_topology_full", **result, "ts": utcnow()})
        return result

    def deploy_sa_topology(self) -> Dict[str, Any]:
        result = self._sa_topology_deployer().deploy_topology()
        _eb_publish("korenet-topology-sync", {"event": "sa_topology_deployed", **result, "ts": utcnow()})
        return result

    def hydrate_sa_topology(self) -> Dict[str, Any]:
        result = self._sa_topology_deployer().hydrate_all()
        _eb_publish("vault-events", {"event": "sa_topology_hydrated", **result, "ts": utcnow()})
        return result

    def sa_full_pipeline(self) -> Dict[str, Any]:
        result = self._sa_topology_deployer().execute_full_pipeline()
        _eb_publish("korenet-topology-sync", {"event": "sa_topology_full_pipeline", **result, "ts": utcnow()})
        return result

    def run_hydration_option(self, option_id: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        ctx = dict(context or {})
        opts = {o["id"]: o for o in load_topology_options().get("hydration_options", []) if o.get("id")}
        spec = opts.get(option_id)
        if not spec:
            return {"success": False, "error": f"Unknown hydration option: {option_id}"}

        orchestrator = spec.get("orchestrator")
        method = spec.get("method")
        topic = spec.get("eventbus_topic", "korenet-infrastructure-events")

        if orchestrator == "HydrationOrchestrator":
            hydr = self._hydration_orchestrator()
            if method == "hydrate_vault":
                result = asdict(
                    hydr.hydrate_vault(
                        ctx.get("vaultId", "MASTER"),
                        int(ctx.get("amountUsd6", 1_000_000)),
                        ctx.get("currency", "USD"),
                    )
                )
            elif method == "hydrate_pool":
                result = asdict(
                    hydr.hydrate_pool(
                        ctx.get("poolId", "GLOBAL-POOL"),
                        ctx.get("region", "GLOBAL-SOVEREIGN-PRIME"),
                        int(ctx.get("amountUsd6", 5_000_000)),
                        ctx.get("currency", "USD"),
                    )
                )
            elif method == "attest_composite":
                result = hydr.attest_composite()
            else:
                result = hydr.run_full_hydration()
        elif orchestrator == "TopologyOrchestrator":
            topo = self._topology_orchestrator()
            fn = getattr(topo, method or "full_deploy_hydrate_sync")
            result = fn(**{k: v for k, v in ctx.items() if k in ("region_key", "amount_override")})
        elif orchestrator == "SABankTopologyDeployer":
            sa = self._sa_topology_deployer()
            fn = getattr(sa, method or "execute_full_pipeline")
            result = fn()
        elif orchestrator == "SovereignLedgerStack":
            from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

            result = get_sovereign_ledger_stack().activate_full_stack()
        elif spec.get("api_path"):
            result = self._call_api(spec["api_path"], ctx)
        else:
            return {"success": False, "error": f"Option {option_id} not executable"}

        _eb_publish(topic, {"event": "hydration_option_executed", "optionId": option_id, "result": result, "ts": utcnow()})
        return {"success": True, "optionId": option_id, "result": result}

    def run_ecosystem_hydration(self, correlation_id: Optional[str] = None) -> Dict[str, Any]:
        cid = correlation_id or f"ECO-HYD-{utcnow()}"
        phases = load_topology_options().get("ecosystem_hydration_phases", [])
        results: List[Dict[str, Any]] = []
        failed: List[str] = []
        for phase in sorted(phases, key=lambda p: p.get("order", 0)):
            path = phase.get("path", "")
            body = {"correlationId": cid, "sovereignOverride": True}
            ok, data = self._call_api_raw(path, body, method=phase.get("method", "POST"))
            results.append({"path": path, "ok": ok, "data": data})
            if not ok:
                failed.append(path)
        success = len(failed) == 0
        payload = {
            "event": "ecosystem_hydration_complete",
            "correlationId": cid,
            "success": success,
            "failed": failed,
            "phases": len(results),
            "ts": utcnow(),
        }
        _eb_publish("korenet-infrastructure-events", payload)
        return {"success": success, "correlationId": cid, "failed": failed, "results": results}

    def get_toggles(self) -> Dict[str, Any]:
        ledger = self._global_ledger().get_toggles()
        toggle_rail = self._corridor_toggle_orchestrator().get_dashboard()
        opts = load_topology_options()
        return {
            "noStubs": True,
            "ledgerToggles": ledger,
            "corridorDashboard": toggle_rail,
            "toggleStates": opts.get("toggle_states", []),
            "corridorTypes": opts.get("corridor_types", []),
            "definitions": opts.get("ledger_toggles", {}),
        }

    def set_ledger_toggle(self, name: str, value: bool) -> Dict[str, Any]:
        ledger = self._global_ledger()
        before = ledger.get_toggles().get(name)
        ledger.set_toggle(name, value)
        after = ledger.get_toggles()
        _eb_publish("toggle-events", {
            "event": "ledger_toggle_changed",
            "toggle": name,
            "previous": before,
            "value": value,
            "ts": utcnow(),
        })
        return {"success": True, "toggle": name, "value": value, "toggles": after}

    def toggle_corridor(
        self,
        corridor_id: str,
        new_state: str,
        reason: str = "",
    ) -> Dict[str, Any]:
        result = self._corridor_toggle_orchestrator().toggle_corridor(corridor_id, new_state, reason)
        _eb_publish("toggle-events", {"event": "corridor_toggled", **result, "ts": utcnow()})
        return result

    def activate_all_corridors(self) -> Dict[str, Any]:
        result = self._corridor_toggle_orchestrator().activate_all_corridors()
        _eb_publish("toggle-events", {"event": "all_corridors_activated", **result, "ts": utcnow()})
        return result

    def activate_full_stack(self) -> Dict[str, Any]:
        """Deploy topology, run hydration options, sync toggles."""
        results: Dict[str, Any] = {"noStubs": True, "version": VERSION}
        for name, fn in (
            ("global_topology", self.deploy_global_topology),
            ("global_hydration", self.hydrate_global_topology),
            ("sa_full_pipeline", self.sa_full_pipeline),
            ("hydration_full", lambda: self._hydration_orchestrator().run_full_hydration()),
            ("corridor_activate_all", self.activate_all_corridors),
        ):
            try:
                results[name] = fn()
            except Exception as exc:  # noqa: BLE001
                logger.error("Topology stack %s failed: %s", name, exc)
                results[name] = {"error": str(exc)[:200]}
        _eb_publish("control-plane-events", {
            "event": "SOVEREIGN_TOPOLOGY_STACK_ACTIVATED",
            "results": {k: v for k, v in results.items() if k not in ("noStubs", "version")},
            "ts": utcnow(),
        })
        results["success"] = all(
            "error" not in v
            for k, v in results.items()
            if k not in ("noStubs", "version", "success") and isinstance(v, dict)
        )
        return results

    def stack_status(self) -> Dict[str, Any]:
        return {
            "noStubs": True,
            "version": VERSION,
            "options": self.list_options(),
            "toggles": self.get_toggles(),
            "globalTopology": self._topology_orchestrator().get_dashboard() if self._topology else {},
            "saTopology": self._sa_topology_deployer().get_dashboard() if self._sa_topology else {},
        }

    def _api_base(self) -> str:
        return os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")

    def _call_api(self, path: str, body: Dict[str, Any]) -> Dict[str, Any]:
        ok, data = self._call_api_raw(path, body)
        if not ok:
            raise RuntimeError(data.get("error") or f"API call failed: {path}")
        return data

    def _call_api_raw(
        self,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        method: str = "POST",
        timeout: float = 120.0,
    ) -> tuple[bool, Dict[str, Any]]:
        url = self._api_base() + path
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Correlation-Id": str((body or {}).get("correlationId", "")),
            "X-KoreNet-Sovereign-Override": "1",
        }
        try:
            if method.upper() == "GET":
                req = urllib.request.Request(url, method="GET", headers=headers)
            else:
                data = json.dumps(body or {}).encode("utf-8")
                req = urllib.request.Request(url, data=data, method="POST", headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode()
                parsed = json.loads(raw) if raw else {"status": resp.status}
                return 200 <= resp.status < 300, parsed
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode()[:500] if exc.fp else ""
            try:
                parsed = json.loads(raw) if raw else {"status": exc.code}
            except json.JSONDecodeError:
                parsed = {"status": exc.code, "raw": raw}
            return False, parsed
        except Exception as exc:  # noqa: BLE001
            return False, {"error": str(exc)[:200], "url": url}


_stack: Optional[SovereignTopologyStack] = None


def get_sovereign_topology_stack() -> SovereignTopologyStack:
    global _stack
    if _stack is None:
        _stack = SovereignTopologyStack()
    return _stack
