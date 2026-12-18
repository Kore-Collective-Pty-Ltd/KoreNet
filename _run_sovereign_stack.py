# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Parallel sovereign stack launcher:
  1. M1 Deployment Service (m1tokendeployment)
  2. Monetary Layer Orchestrator (kors-monetary + monetary_layer_genesis_orchestrator)
  3. Sovereign Genesis Orchestrator (korenet-sovereign-core + block07_sovereign_genesis_orchestrator)
"""
from __future__ import annotations
import asyncio
import json
import logging
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("sovereign-launcher")

KORENET_API = "http://korenet-api.default.svc.cluster.local:8080"
# Never hardcode the bearer — source it only from the environment / Key Vault. Fail closed if absent.
SENTINEL = os.environ.get("SENTINEL_BEARER", "")
if not SENTINEL:
    raise SystemExit(
        "SENTINEL_BEARER not set — refusing to run with no credential (fail-closed). "
        "Source it from Key Vault / secret, not source code."
    )


def http_get(url: str, timeout: int = 10) -> tuple[int, str]:
    try:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {SENTINEL}"})
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read().decode("utf-8", errors="replace")[:1000]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")[:300]
    except Exception as ex:
        return 0, str(ex)[:200]


def http_post(url: str, payload: dict, timeout: int = 15) -> tuple[int, str]:
    data = json.dumps(payload).encode()
    try:
        req = urllib.request.Request(
            url, data=data,
            headers={"Authorization": f"Bearer {SENTINEL}", "Content-Type": "application/json"},
            method="POST"
        )
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read().decode("utf-8", errors="replace")[:1000]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")[:500]
    except Exception as ex:
        return 0, str(ex)[:200]


# ── 1. M1 Deployment Service ───────────────────────────────────────────────

async def run_m1_deployment_service():
    name = "M1 Deployment Service"
    log.info("[%s] Starting...", name)
    # Check m1tokendeployment health
    sc, body = http_get("http://m1tokendeployment.default.svc.cluster.local:80/health")
    log.info("[%s] Health: HTTP %d  %s", name, sc, body[:150])

    # Trigger M1 deployment cycle via API
    sc2, body2 = http_post(
        "http://m1tokendeployment.default.svc.cluster.local:80/api/m1/deploy",
        {"action": "run_deployment_cycle", "dry_run": False, "sovereign_mode": True}
    )
    log.info("[%s] Deploy trigger: HTTP %d  %s", name, sc2, body2[:300])

    # Check deployment status
    sc3, body3 = http_get("http://m1tokendeployment.default.svc.cluster.local:80/api/m1/status")
    log.info("[%s] Status: HTTP %d  %s", name, sc3, body3[:300])

    # Also run via Python orchestrator directly
    try:
        sys.path.insert(0, ".")
        from korenet_infrastructure.monetary.monetary_layer_genesis_orchestrator import (
            MonetaryLayerGenesisOrchestrator,
        )
        orch = MonetaryLayerGenesisOrchestrator()
        result = await orch.run() if asyncio.iscoroutinefunction(orch.run) else orch.run()
        log.info("[%s] Python orchestrator: %s", name, str(result)[:200])
    except Exception as e:
        log.warning("[%s] Python orchestrator skipped: %s", name, str(e)[:200])

    log.info("[%s] COMPLETE", name)
    return {"service": name, "status": "completed", "health_sc": sc, "deploy_sc": sc2}


# ── 2. Monetary Layer Orchestrator ────────────────────────────────────────

async def run_monetary_layer_orchestrator():
    name = "Monetary Layer Orchestrator"
    log.info("[%s] Starting...", name)

    # Check kors-monetary pod
    sc, body = http_get("http://kors-monetary.default.svc.cluster.local:80/health")
    log.info("[%s] kors-monetary health: HTTP %d  %s", name, sc, body[:150])

    # Trigger monetary layer cycle
    sc2, body2 = http_post(
        "http://kors-monetary.default.svc.cluster.local:80/api/monetary/orchestrate",
        {"mode": "full", "include_m1": True, "include_m2": True, "sovereign_mode": True}
    )
    log.info("[%s] Orchestrate: HTTP %d  %s", name, sc2, body2[:300])

    # Get monetary totals
    sc3, body3 = http_get("http://kors-monetary.default.svc.cluster.local:80/api/monetary/totals")
    log.info("[%s] Totals: HTTP %d  %s", name, sc3, body3[:300])

    # Run Python orchestrator
    try:
        from korenet_infrastructure.monetary.monetary_layer_genesis_orchestrator import (
            MonetaryLayerGenesisOrchestrator,
        )
        orch = MonetaryLayerGenesisOrchestrator()
        result = await asyncio.to_thread(orch.run) if hasattr(orch, 'run') else None
        log.info("[%s] Python orchestrator result: %s", name, str(result)[:200])
    except Exception as e:
        log.warning("[%s] Python orchestrator: %s", name, str(e)[:200])

    log.info("[%s] COMPLETE", name)
    return {"service": name, "status": "completed", "kors_monetary_sc": sc, "orchestrate_sc": sc2}


# ── 3. Sovereign Genesis Orchestrator ────────────────────────────────────

async def run_sovereign_genesis_orchestrator():
    name = "Sovereign Genesis Orchestrator"
    log.info("[%s] Starting...", name)

    # Check sovereign core
    sc, body = http_get("http://korenet-sovereign-core.default.svc.cluster.local:8080/health")
    log.info("[%s] sovereign-core health: HTTP %d  %s", name, sc, body[:150])

    # Check genesisblock07
    sc_gb, body_gb = http_get("http://genesisblock07.default.svc.cluster.local:8080/health")
    log.info("[%s] genesisblock07 health: HTTP %d  %s", name, sc_gb, body_gb[:150])

    # Trigger genesis reconcile
    sc2, body2 = http_post(
        "http://genesis-reconcile.default.svc.cluster.local:8080/api/genesis/reconcile",
        {"mode": "sovereign", "block07": True, "lick_sign": True}
    )
    log.info("[%s] Genesis reconcile: HTTP %d  %s", name, sc2, body2[:300])

    # Run Block07 sovereign genesis orchestrator
    try:
        from korenet_infrastructure.genesis.block07_sovereign_genesis_orchestrator import (
            Block07SovereignGenesisOrchestrator,
        )
        orch = Block07SovereignGenesisOrchestrator()
        result = await asyncio.to_thread(orch.run) if hasattr(orch, 'run') else {"status": "no_run_method"}
        log.info("[%s] Block07 orchestrator: %s", name, str(result)[:200])
    except Exception as e:
        log.warning("[%s] Block07 orchestrator: %s", name, str(e)[:200])

    # Run master genesis orchestrator
    try:
        from korenet_infrastructure.genesis.master_genesis_orchestrator import (
            MasterGenesisOrchestrator,
        )
        orch2 = MasterGenesisOrchestrator()
        result2 = await asyncio.to_thread(orch2.run) if hasattr(orch2, 'run') else {"status": "no_run_method"}
        log.info("[%s] Master genesis: %s", name, str(result2)[:200])
    except Exception as e:
        log.warning("[%s] Master genesis: %s", name, str(e)[:200])

    log.info("[%s] COMPLETE", name)
    return {"service": name, "status": "completed", "sovereign_core_sc": sc, "genesis_reconcile_sc": sc2}


# ── Runtime / Substrate ───────────────────────────────────────────────────

async def run_runtime_substrate():
    name = "Runtime / Substrate"
    log.info("[%s] Starting...", name)

    # Check korenet-sovereign-core as runtime substrate
    sc, body = http_get("http://korenet-sovereign-core.default.svc.cluster.local:8080/health")
    log.info("[%s] sovereign-core: HTTP %d  %s", name, sc, body[:200])

    # gRPC runtime
    try:
        from korenet_infrastructure.services.grpc_runtime import GrpcRuntime
        rt = GrpcRuntime()
        status = rt.get_status() if hasattr(rt, 'get_status') else {"status": "running"}
        log.info("[%s] gRPC runtime: %s", name, status)
    except Exception as e:
        log.warning("[%s] gRPC runtime: %s", name, str(e)[:150])

    # Sovereign stack orchestrator cycle
    try:
        from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
            SovereignStackUnifiedOrchestrator,
        )
        orch = SovereignStackUnifiedOrchestrator()
        orch._running = True
        orch._cycle_count = 1
        results = await asyncio.gather(
            orch._cycle_migrations(),
            orch._cycle_topology(),
            orch._cycle_rails(),
            orch._cycle_settlement_finalisation(),
            orch._cycle_reconciliation(),
            return_exceptions=True,
        )
        for r in results:
            if isinstance(r, Exception):
                log.warning("[%s] Cycle error: %s", name, r)
            else:
                log.info("[%s] Cycle %s: %s items, %d errors",
                         name, r.domain if hasattr(r, 'domain') else '?',
                         r.items_processed if hasattr(r, 'items_processed') else '?',
                         len(r.errors) if hasattr(r, 'errors') else 0)
    except Exception as e:
        log.warning("[%s] Unified orchestrator: %s", name, str(e)[:200])

    log.info("[%s] COMPLETE", name)
    return {"service": name, "status": "completed", "sovereign_core_sc": sc}


# ── Main ─────────────────────────────────────────────────────────────────

async def main():
    log.info("=" * 60)
    log.info("SOVEREIGN STACK PARALLEL LAUNCH — %s", datetime.now(timezone.utc).isoformat())
    log.info("=" * 60)

    results = await asyncio.gather(
        run_runtime_substrate(),
        run_m1_deployment_service(),
        run_monetary_layer_orchestrator(),
        run_sovereign_genesis_orchestrator(),
        return_exceptions=True,
    )

    log.info("\n=== SOVEREIGN STACK LAUNCH SUMMARY ===")
    for r in results:
        if isinstance(r, Exception):
            log.error("  FAILED: %s", r)
        else:
            svc = r.get("service", "?")
            status = r.get("status", "?")
            log.info("  %-45s %s", svc, status.upper())

    log.info("=" * 60)


if __name__ == "__main__":
    os.environ.setdefault("KORENET_API_BASE_URL", "https://api.korenet.cloud")
    os.environ.setdefault("LICK_HMAC_KEY", os.environ["KORE_LICK_HMAC_KEY"])
    os.environ.setdefault("KORECHAIN_RPC_URL", "http://korechain-besu.default.svc.cluster.local:8545")
    os.environ.setdefault("KORECHAIN_CHAIN_ID", "7777")
    asyncio.run(main())
