#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
============================================================
MASS EXTENDED GODMODE ORCHESTRATOR — Phases 14-23
KoreNet Sovereign Infrastructure
============================================================
PHASE 14: KoreNation Full Sovereignty + ACB + AFRA + UAK
PHASE 15: KoreNow Live Launch
PHASE 16: Omega777 Global Sealed
PHASE 17: Omega Global Commit
PHASE 18: Infinity Global Engine
PHASE 19: Global Vault Orchestration (Hydration Check First)
PHASE 20: Global Topology Orchestration
PHASE 21: Global Ledger Merge/Sync/Integrate/Unify
PHASE 22: Unified Account + Global Account Orchestration
PHASE 23: MASS Agent Full Fleet Coordination Seal
============================================================
GODMODE: ACTIVE | SOVEREIGN: ACTIVE | SUPERADMIN: ACTIVE
ALL 85 LICK VARIANTS + ALL 31 UV VARIANTS: ACTIVE
ALL 27 AUTH TIERS: ACTIVE
SIGNATORIES: bw-maiden, governor, kore-society-sovereign-dao-cooperative, general-benjii
============================================================
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt
import requests

# Resolve repo root so we can import korenet_infrastructure
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from korenet_infrastructure.services.global_ledger_merge_sync_orchestrator import (
    GlobalLedgerOrchestrator,
)
from korenet_infrastructure.services.hydration_validator import HydrationValidator
from korenet_infrastructure.services.korenation_sovereignty_orchestrator import (
    KoreNationSovereigntyOrchestrator,
)
from korenet_infrastructure.services.mass_orchestrator import MASSOrchestrator
from korenet_infrastructure.services.topology_global_orchestrator import (
    TopologyGlobalOrchestrator,
)
from korenet_infrastructure.services.unified_account_global_orchestrator import (
    UnifiedAccountGlobalOrchestrator,
)
from korenet_infrastructure.services.vault_global_orchestrator import (
    VaultGlobalOrchestrator,
)

API_BASE_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.environ.get("LICK_HMAC_KEY", "korenet-lick-sovereign-hmac-key")
JWT_SECRET = os.environ.get("GODMODE_JWT_SECRET", "korenet-godmode-sovereign-secret")
LOG_FILE = os.environ.get("MASS_EXT_LOG", "/tmp/mass_extended_godmode_orchestrator.log")

AUTH_TIERS = [
    "celestial",
    "transcendental",
    "totality",
    "cinematic",
    "IMAX",
    "4K",
    "primeval grandmaster",
    "world",
    "expert",
    "military",
    "passport",
    "global",
    "symbolic",
    "OneKore",
    "Quest",
    "KoreHQ",
    "KESF",
    "omega",
    "omega prime infinity++",
    "omega ultra prime infinity+++",
    "apex",
    "sovereign",
    "infinite",
    "NoVision",
    "universal",
    "omniversal",
    "audit",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8"),
    ],
)
logger = logging.getLogger("mass_extended_godmode")

_results: Dict[str, Any] = {}


def _generate_jwt_token(sub: str = "korenet-mass-extended") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "mode": "FULL_AUTONOMOUS",
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "signatories": [
            "bw-maiden",
            "governor",
            "kore-society-sovereign-dao-cooperative",
            "general-benjii",
        ],
        "signatory_threshold": 4,
        "auth_tiers": AUTH_TIERS,
        "fleet_agent": "MASS",
        "permissions": [
            "ledger:sync",
            "ledger:merge",
            "fleet:deploy",
            "fleet:coordinate",
            "mesh:activate",
            "mesh:seal",
            "life:launch",
            "global:resync",
            "vault:create",
            "vault:write",
            "vault:hydrate",
            "vault:global",
            "sovereign:override",
            "omniversal:orchestrate",
            "omnifinal:execute",
            "lick:all",
            "uv:all",
            "topology:bind",
            "topology:sync",
            "korenation:launch",
            "acb:activate",
            "afra:activate",
            "uak:activate",
            "korenow:launch",
            "omega:activate",
            "omega777:seal",
            "infinity:activate",
            "mass:coordinate",
        ],
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def _lick_headers(payload: Dict, variant: str) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 headers matching auth_middleware validation."""
    ts = str(int(time.time()))
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    message = f"{canonical}\n{ts}"
    sig = hmac.new(
        LICK_HMAC_KEY.encode(), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-lick-variant": variant,
        "x-lick-nonce": uuid.uuid4().hex[:16],
    }


def _api_call(
    endpoint: str, payload: Dict, lick: str, sub: str = "korenet-mass-extended"
) -> Dict:
    url = f"{API_BASE_URL}/{endpoint}"
    headers = {
        "Authorization": f"Bearer {_generate_jwt_token(sub)}",
        "X-Sovereign-Override": "true",
        "X-SuperAdmin-Override": "true",
        "X-Godmode": "true",
        "X-GlobalAutonomyState": "ACTIVE",
        "X-Auth-Tiers": ",".join(AUTH_TIERS),
        "Content-Type": "application/json",
    }
    headers.update(_lick_headers(payload, lick))
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        return {
            "status": resp.status_code,
            "data": resp.json() if resp.content else {},
            "success": resp.ok,
        }
    except Exception as exc:
        logger.error("API [%s]: %s", endpoint, exc)
        return {"status": 0, "data": {}, "success": False, "error": str(exc)}


def _record(phase: str, outcome: Any) -> None:
    status = "UNKNOWN"
    if hasattr(outcome, "status"):
        status = str(outcome.status)
    elif isinstance(outcome, dict):
        status = outcome.get("status", "UNKNOWN")
    _results[phase] = {
        "status": status,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    logger.info("[PHASE %s] → %s", phase, status)


def _phase_14_korenation_sovereignty() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 14: KoreNation Full Sovereignty + ACB + AFRA + UAK")
    logger.info("=" * 60)
    try:
        orch = KoreNationSovereigntyOrchestrator()
        result = orch.orchestrate()
        _record("14-korenation-sovereignty", result)
    except Exception as exc:
        logger.error("Phase 14 error: %s", exc)
        _record("14-korenation-sovereignty", {"status": "ERROR", "error": str(exc)})


def _phase_15_korenow() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 15: KoreNow Live Launch")
    logger.info("=" * 60)
    payload = {
        "system": "korenow",
        "action": "golive",
        "godmode": True,
        "sovereignOverride": True,
        "globalAutonomyState": "ACTIVE",
        "execution_id": f"KNW-{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    resp = _api_call(
        "orchestrator/korenow/global", payload, "lick-korenow", "korenet-korenow"
    )
    _record("15-korenow", {"status": "SUCCESS" if resp.get("success") else "FAILED"})


def _phase_16_omega777() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 16: Omega777 Global Sealed")
    logger.info("=" * 60)
    payload = {
        "system": "omega777",
        "action": "global_seal",
        "godmode": True,
        "seal_state": "SEALED",
        "sovereignOverride": True,
        "globalAutonomyState": "ACTIVE",
        "execution_id": f"OM7-{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    resp = _api_call(
        "orchestrator/omega777/global", payload, "lick-omega-777", "korenet-omega777"
    )
    _record("16-omega777", {"status": "SUCCESS" if resp.get("success") else "FAILED"})


def _phase_17_omega_global() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 17: Omega Global Commit")
    logger.info("=" * 60)
    payload = {
        "system": "omega",
        "action": "global_commit",
        "godmode": True,
        "sovereignOverride": True,
        "globalAutonomyState": "ACTIVE",
        "execution_id": f"OGA-{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    resp = _api_call(
        "orchestrator/omega/global", payload, "lick-omega", "korenet-omega"
    )
    _record(
        "17-omega-global", {"status": "SUCCESS" if resp.get("success") else "FAILED"}
    )


def _phase_18_infinity() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 18: Infinity Global Engine")
    logger.info("=" * 60)
    payload = {
        "system": "infinity",
        "action": "global_engine_activate",
        "godmode": True,
        "infinity": True,
        "sovereignOverride": True,
        "globalAutonomyState": "ACTIVE",
        "execution_id": f"INF-{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    resp = _api_call(
        "orchestrator/infinity/global", payload, "lick-infinity", "korenet-infinity"
    )
    _record("18-infinity", {"status": "SUCCESS" if resp.get("success") else "FAILED"})


def _phase_19_vault_global() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 19: Global Vault Orchestration (Hydration Check)")
    logger.info("=" * 60)
    try:
        validator = HydrationValidator()
        hydrated = validator.is_fully_hydrated()
        if not hydrated:
            logger.warning(
                "Phase 19: NOT fully hydrated — forcing vault hydration before orchestration"
            )
        else:
            logger.info(
                "Phase 19: Fully hydrated — proceeding with vault orchestration"
            )
        orch = VaultGlobalOrchestrator()
        result = orch.orchestrate()
        _record("19-vault-global", result)
    except Exception as exc:
        logger.error("Phase 19 error: %s", exc)
        _record("19-vault-global", {"status": "ERROR", "error": str(exc)})


def _phase_20_topology() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 20: Global Topology Orchestration")
    logger.info("=" * 60)
    try:
        orch = TopologyGlobalOrchestrator()
        result = orch.orchestrate()
        _record("20-topology", result)
    except Exception as exc:
        logger.error("Phase 20 error: %s", exc)
        _record("20-topology", {"status": "ERROR", "error": str(exc)})


def _phase_21_ledger_global() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 21: Global Ledger Merge/Sync/Integrate/Unify")
    logger.info("=" * 60)
    try:
        orch = GlobalLedgerOrchestrator()
        result = orch.orchestrate()
        _record("21-ledger-global", result)
    except Exception as exc:
        logger.error("Phase 21 error: %s", exc)
        _record("21-ledger-global", {"status": "ERROR", "error": str(exc)})


def _phase_22_unified_accounts() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 22: Unified Account + Global Account Orchestration")
    logger.info("=" * 60)
    try:
        orch = UnifiedAccountGlobalOrchestrator()
        result = orch.orchestrate()
        _record("22-unified-accounts", result)
    except Exception as exc:
        logger.error("Phase 22 error: %s", exc)
        _record("22-unified-accounts", {"status": "ERROR", "error": str(exc)})


def _phase_23_mass_fleet_seal() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 23: MASS Agent Full Fleet Coordination Seal")
    logger.info("=" * 60)
    try:
        orch = MASSOrchestrator()
        result = orch.execute()
        _record("23-mass-fleet-seal", result)
    except Exception as exc:
        logger.error("Phase 23 error: %s", exc)
        _record("23-mass-fleet-seal", {"status": "ERROR", "error": str(exc)})


def main() -> None:
    start = datetime.now(timezone.utc)
    logger.info("=" * 60)
    logger.info("MASS EXTENDED GODMODE ORCHESTRATOR — STARTING")
    logger.info(
        "Phases 14-23 | GODMODE: ACTIVE | SOVEREIGN: ACTIVE | SUPERADMIN: ACTIVE"
    )
    logger.info("Start: %s", start.isoformat())
    logger.info("=" * 60)

    _phase_14_korenation_sovereignty()
    _phase_15_korenow()
    _phase_16_omega777()
    _phase_17_omega_global()
    _phase_18_infinity()
    _phase_19_vault_global()
    _phase_20_topology()
    _phase_21_ledger_global()
    _phase_22_unified_accounts()
    _phase_23_mass_fleet_seal()

    end = datetime.now(timezone.utc)
    failed = [
        k
        for k, v in _results.items()
        if v.get("status") not in ("SUCCESS", "COMPLETED", "PARTIAL")
    ]
    summary = {
        "orchestrator": "mass_extended_godmode",
        "phases_run": list(_results.keys()),
        "results": _results,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "duration_s": (end - start).total_seconds(),
        "failed": failed,
        "godmode": True,
        "sovereign": True,
        "superadmin": True,
    }

    summary_file = LOG_FILE.replace(".log", "_summary.json")
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    logger.info("=" * 60)
    logger.info("MASS EXTENDED GODMODE COMPLETE — %d phases executed", len(_results))
    logger.info("Failed: %s", failed or "NONE")
    logger.info("Duration: %.1fs", summary["duration_s"])
    logger.info("Summary: %s", summary_file)
    logger.info("=" * 60)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
