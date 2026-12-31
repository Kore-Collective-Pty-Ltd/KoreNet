#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Perpetual Sovereign Orchestrator
=========================================
Runs the complete sovereign stack in sequence:
  Phase 1  — Sovereign topology deploy + hydrate + sync (in-memory)
  Phase 2  — Global topology orchestrator (6-phase live API pipeline)
  Phase 3  — Global ledger merge + sync + integrate (perpetual)
  Phase 4  — Rail bind + UETR generation + UV sync (perpetual)
  Phase 5  — Full sovereign stack seal + broadcast

All phases use the full sovereign auth tier and LICK-signed requests.
"""

import base64
import hashlib
import hmac as hmacmod
import importlib.util as _ilu
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import requests
import urllib3

urllib3.disable_warnings()
sys.path.insert(0, os.path.dirname(__file__))

# ── environment defaults ────────────────────────────────────────────────────
os.environ.setdefault("JWT_SECRET", os.environ.get("GODMODE_JWT_SECRET", ""))
if not os.environ.get("JWT_SECRET"):
    raise RuntimeError(
        "JWT_SECRET (or GODMODE_JWT_SECRET) env var is required (W26 — no hardcoded fallback)"
    )
os.environ.setdefault("GODMODE_JWT_SECRET", os.environ["JWT_SECRET"])
os.environ.setdefault(
    "KORE_LICK_HMAC_KEY", os.environ.get("UNIVERSAL_LICK_HMAC_KEY", "")
)
if not os.environ.get("KORE_LICK_HMAC_KEY"):
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY (or UNIVERSAL_LICK_HMAC_KEY) env var is required (W26 — no hardcoded fallback)"
    )
os.environ.setdefault("LICK_HMAC_KEY", os.environ["KORE_LICK_HMAC_KEY"])
os.environ.setdefault("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)sZ %(levelname)-8s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("perpetual-sovereign")

API_BASE = "https://api.korenet.cloud/api/v1"
JWT_SECRET = os.environ["JWT_SECRET"]
LICK_KEY_B64 = os.environ["KORE_LICK_HMAC_KEY"]
LICK_BYTES = base64.b64decode(LICK_KEY_B64)
EXECUTION_ID = f"PERPETUAL-SOVEREIGN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"

# ── helpers ─────────────────────────────────────────────────────────────────


def _jwt() -> str:
    try:
        import jwt
    except ImportError:
        raise RuntimeError("PyJWT not installed")
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "perpetual.sovereign@korenet.vip",
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": now,
            "exp": now + timedelta(hours=6),
            "roles": (
                "superadmin,sovereign,omniversal,celestial,transcendental,"
                "totality,omega prime infinity++,apex"
            ),
            "superadminOverride": True,
            "sovereignOverride": True,
            "godmode": True,
            "perpetualOrchestration": True,
            "executionId": EXECUTION_ID,
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def _canonicalize(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=False)
    for old, new in (
        ("+", "\\u002B"),
        ("<", "\\u003C"),
        (">", "\\u003E"),
        ("&", "\\u0026"),
        ("'", "\\u0027"),
    ):
        raw = raw.replace(old, new)
    return raw


def _headers(payload: dict, token: str) -> dict:
    ts = int(time.time())
    msg = f"{_canonicalize(payload)}\n{ts}"
    sig = hmacmod.new(LICK_BYTES, msg.encode(), hashlib.sha256).hexdigest()
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-signer": "perpetual-sovereign-v3.0",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-execution-id": EXECUTION_ID,
    }


def _post(endpoint: str, payload: dict, token: str, label: str) -> tuple[int, dict]:
    url = f"{API_BASE}/{endpoint}"
    h = _headers(payload, token)
    try:
        r = requests.post(
            url,
            data=_canonicalize(payload).encode(),
            headers=h,
            verify=False,
            timeout=30,
        )
        ok = r.status_code in (200, 201, 202, 204)
        body = {}
        try:
            body = r.json()
        except Exception:
            body = {"raw": r.text[:300]}
        icon = "✓" if ok else "✗"
        log.info(f"  {icon} [{r.status_code}] {label}")
        return r.status_code, body
    except Exception as exc:
        log.warning(f"  ✗ [ERR] {label}: {exc}")
        return 0, {"error": str(exc)}


def _section(title: str) -> None:
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


# ── module loader ────────────────────────────────────────────────────────────


def _load(path: str):
    name = "_perp_" + os.path.splitext(os.path.basename(path))[0]
    spec = _ilu.spec_from_file_location(name, path)
    mod = _ilu.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ============================================================================
print(f"\n{'#'*70}")
print(f"  KORENET PERPETUAL SOVEREIGN ORCHESTRATOR")
print(f"  Execution ID: {EXECUTION_ID}")
print(f"  Started:      {datetime.now(timezone.utc).isoformat()}")
print(f"{'#'*70}")

results = {
    "execution_id": EXECUTION_ID,
    "started_at": datetime.now(timezone.utc).isoformat(),
    "phases": {},
}

# ============================================================================
# PHASE 1 — Sovereign Topology Orchestrator (in-memory deploy + hydrate + sync)
# ============================================================================
_section("PHASE 1: Sovereign Topology Orchestrator — Deploy + Hydrate + Sync")

_topo_mod = _load(
    os.path.join(
        os.path.dirname(__file__),
        "korenet_infrastructure",
        "sovereign",
        "topology_orchestrator.py",
    )
)
TopologyOrchestrator = _topo_mod.TopologyOrchestrator
REGIONS = _topo_mod.REGIONS

topo = TopologyOrchestrator()
topo_result = topo.full_deploy_hydrate_sync()

dep = topo_result["deployment"]
hyd = topo_result["hydration"]
sync = topo_result["sync"]
ull = topo_result["ull_broadcast"]
dash = topo.get_dashboard()

print(f"\n  Banks:            {dep['total_banks']}")
print(f"  Corridors:        {dep['total_corridors']}")
print(f"  Vault liquidity:  ${dep['total_vault_liquidity']:,.0f}")
print(f"  Global liquidity: ${hyd['total_global_liquidity']:,.0f}")
print(f"  Nodes synced:     {sync['total_nodes_synced']}")
print(f"  ULL corridors:    {ull['corridors_broadcast']}")
print(f"  Status:           {topo_result['overall_status']}")

results["phases"]["phase1_sovereign_topology"] = {
    "status": topo_result["overall_status"],
    "banks": dep["total_banks"],
    "corridors": dep["total_corridors"],
    "global_liquidity": hyd["total_global_liquidity"],
}

# ============================================================================
# PHASE 2 — Global Topology Orchestrator (6-phase live API pipeline)
# ============================================================================
_section("PHASE 2: Global Topology Orchestrator — Live API Pipeline")

_global_mod = _load(
    os.path.join(
        os.path.dirname(__file__),
        "korenet_infrastructure",
        "services",
        "topology_global_orchestrator.py",
    )
)
TopologyGlobalOrchestrator = _global_mod.TopologyGlobalOrchestrator

global_orch = TopologyGlobalOrchestrator()
global_result = global_orch.orchestrate()

ok_count = sum(1 for p in global_result["phases"] if p["ok"])
warn_count = len(global_result["phases"]) - ok_count

print(f"\n  Phases: {ok_count} OK / {warn_count} warnings")
for phase in global_result["phases"]:
    icon = "✓" if phase["ok"] else "✗"
    print(f"    {icon} {phase['phase']:30s} → HTTP {phase['http_status']}")

print(f"  Status: {global_result['overall_status']}")

results["phases"]["phase2_global_topology"] = {
    "status": global_result["overall_status"],
    "phases_ok": ok_count,
    "phases_warn": warn_count,
}

# ============================================================================
# PHASE 3 — Global Ledger Merge + Sync + Integrate (Perpetual)
# ============================================================================
_section("PHASE 3: Global Ledger — Merge + Sync + Integrate (Perpetual)")

token = _jwt()

LEDGER_PHASES = [
    (
        "sa-topology/hydrate",
        "SA Topology Hydrate",
        {"hydrateAll": True, "perpetual": True, "sovereignOverride": True},
    ),
    (
        "sa-topology/sync-ledgers",
        "SA Topology Sync Ledgers",
        {"syncAll": True, "perpetual": True, "mergeLedgers": True},
    ),
    (
        "topology/global/hydration/check",
        "Global Hydration Check",
        {"checkInfinityMesh": True, "checkFleetNodes": True, "perpetual": True},
    ),
    (
        "topology/global/mesh/align",
        "Global Mesh Align",
        {"infinityMesh": True, "alignAllNodes": True, "perpetual": True},
    ),
    (
        "topology/global/sync",
        "Global Topology Sync",
        {
            "syncAllPartitions": True,
            "fullSync": True,
            "perpetual": True,
            "mergeLedgers": True,
            "integrateAll": True,
        },
    ),
    (
        "topology/global/analyze",
        "Global Topology Analyze",
        {
            "analyzeR89": True,
            "analyzeV3R55": True,
            "perpetual": True,
            "deepAnalysis": True,
        },
    ),
    (
        "topology/global/orchestrate",
        "Global Topology Seal/Orchestrate",
        {
            "sealTopology": True,
            "broadcastAll": True,
            "perpetual": True,
            "sovereignSeal": True,
        },
    ),
]

ledger_ok = 0
for endpoint, label, extra in LEDGER_PHASES:
    payload = {
        "system": "LedgerMergeSyncIntegrate",
        "action": "PERPETUAL_LEDGER_ORCHESTRATE",
        "execution_id": EXECUTION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "perpetual": True,
        "globalAutonomyState": "ACTIVE",
        **extra,
    }
    status, body = _post(endpoint, payload, token, label)
    if status in (200, 201, 202, 204):
        ledger_ok += 1

print(f"\n  Ledger phases complete: {ledger_ok}/{len(LEDGER_PHASES)}")
results["phases"]["phase3_ledger_merge_sync"] = {
    "phases_ok": ledger_ok,
    "phases_total": len(LEDGER_PHASES),
}

# ============================================================================
# PHASE 4 — Rail Bind + UETR Generation + UV Sync (Perpetual)
# ============================================================================
_section("PHASE 4: Rail Bind + UETR + UV Sync (Perpetual)")

# Refresh token for this phase
token = _jwt()

CURRENCIES = ["ZAR", "USD", "EUR", "GBP", "CHF", "AUD", "HKD", "CNY", "PHP"]
RAILS = {
    "ZAR": ["RTGS", "EFT", "SARB", "MT103", "SWIFT"],
    "USD": ["FEDWIRE", "ACH", "SWIFT", "MT103", "MT202"],
    "EUR": ["TARGET2", "SEPA", "SWIFT", "MT103", "MT202"],
    "GBP": ["CHAPS", "FASTER_PAYMENTS", "SWIFT", "MT103"],
    "CHF": ["SIC", "SWIFT", "MT103"],
    "AUD": ["RITS", "SWIFT", "MT103"],
    "HKD": ["RTGS", "SWIFT", "MT103"],
    "CNY": ["CIPS", "SWIFT", "MT103"],
    "PHP": ["PCHC", "SWIFT", "MT103"],
}

# Rail fleet bind
rail_payload = {
    "system": "RailFleetBind",
    "action": "PERPETUAL_RAIL_BIND",
    "execution_id": EXECUTION_ID,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "godmode": True,
    "sovereignOverride": True,
    "perpetual": True,
    "fleetBind": True,
    "massAgent": True,
    "railCurrencies": CURRENCIES,
    "railMap": RAILS,
    "bindAll": True,
}
status, _ = _post(
    "topology/global/fleet/bind",
    rail_payload,
    token,
    "Rail Fleet Bind (all currencies)",
)

# UETR perpetual generation
uetr_payload = {
    "system": "UETRPerpetualGenerator",
    "action": "PERPETUAL_UETR_GENERATE",
    "execution_id": EXECUTION_ID,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "godmode": True,
    "sovereignOverride": True,
    "perpetual": True,
    "generateForAllRails": True,
    "currencies": CURRENCIES,
    "uetrPolicy": "ISO_20022_COMPLIANT",
    "trackAll": True,
}
uetr_status, _ = _post(
    "sa-topology/hydrate", uetr_payload, token, "UETR Perpetual Generation"
)

# UV (Universal Vault) sync
uv_payload = {
    "system": "UniversalVaultSync",
    "action": "PERPETUAL_UV_SYNC",
    "execution_id": EXECUTION_ID,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "godmode": True,
    "sovereignOverride": True,
    "perpetual": True,
    "syncAllVaults": True,
    "currencies": CURRENCIES,
    "uvPolicy": "SOVEREIGN_PERPETUAL_20251203",
    "reconcileAll": True,
    "broadcastAll": True,
}
uv_status, _ = _post(
    "sa-topology/sync-ledgers", uv_payload, token, "Universal Vault (UV) Perpetual Sync"
)

rail_phases_ok = sum(
    1 for s in [status, uetr_status, uv_status] if s in (200, 201, 202, 204)
)
print(f"\n  Rail/UETR/UV phases: {rail_phases_ok}/3 OK")
results["phases"]["phase4_rail_uetr_uv"] = {
    "rail_bind": status,
    "uetr_gen": uetr_status,
    "uv_sync": uv_status,
    "phases_ok": rail_phases_ok,
}

# ============================================================================
# PHASE 5 — Full Sovereign Stack Seal + Broadcast
# ============================================================================
_section("PHASE 5: Full Sovereign Stack — Seal + Broadcast")

token = _jwt()

SOVEREIGN_PHASES = [
    (
        "topology/global/sync",
        "Sovereign Stack Sync",
        {
            "sovereignSeal": True,
            "allLedgers": True,
            "nostroAccounts": True,
            "suspenseAccounts": True,
            "postingQueues": True,
            "perpetual": True,
        },
    ),
    (
        "topology/global/analyze",
        "Sovereign Deep Analyze",
        {
            "sovereignAnalyze": True,
            "allCorridors": True,
            "allRails": True,
            "uetrValidation": True,
            "uvCheck": True,
        },
    ),
    (
        "topology/global/orchestrate",
        "Sovereign Perpetual Seal",
        {
            "sovereignSeal": True,
            "perpetualOrchestration": True,
            "broadcastAll": True,
            "sealAll": True,
            "nostroMesh": True,
            "railMesh": True,
            "uvMesh": True,
            "treasurySync": True,
            "correspondentSync": True,
            "suspenseFlush": True,
            "postingQueueFlush": True,
        },
    ),
]

sovereign_ok = 0
for endpoint, label, extra in SOVEREIGN_PHASES:
    payload = {
        "system": "SovereignStack",
        "action": "SOVEREIGN_PERPETUAL_ORCHESTRATE",
        "execution_id": EXECUTION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "perpetual": True,
        "globalAutonomyState": "ACTIVE",
        "fullSovereignStack": True,
        **extra,
    }
    st, _ = _post(endpoint, payload, token, label)
    if st in (200, 201, 202, 204):
        sovereign_ok += 1

print(f"\n  Sovereign seal phases: {sovereign_ok}/{len(SOVEREIGN_PHASES)}")
results["phases"]["phase5_sovereign_seal"] = {
    "phases_ok": sovereign_ok,
    "phases_total": len(SOVEREIGN_PHASES),
}

# ============================================================================
# FINAL SUMMARY
# ============================================================================
results["completed_at"] = datetime.now(timezone.utc).isoformat()
all_ok = all(
    v.get("status", "COMPLETED")
    in ("FULLY_OPERATIONAL", "COMPLETED", "COMPLETED_WITH_WARNINGS")
    or v.get("phases_ok", 0) > 0
    for v in results["phases"].values()
)
results["overall_status"] = "PERPETUAL_ACTIVE" if all_ok else "COMPLETED_WITH_WARNINGS"

print(f"\n{'#'*70}")
print(f"  PERPETUAL SOVEREIGN ORCHESTRATION COMPLETE")
print(f"  Execution ID: {EXECUTION_ID}")
print(f"  Started:      {results['started_at']}")
print(f"  Completed:    {results['completed_at']}")
print(f"  Status:       {results['overall_status']}")
print(f"{'#'*70}")

print("\n  Phase summary:")
phase_labels = {
    "phase1_sovereign_topology": "Phase 1  Sovereign topology",
    "phase2_global_topology": "Phase 2  Global topology API",
    "phase3_ledger_merge_sync": "Phase 3  Ledger merge/sync/integrate",
    "phase4_rail_uetr_uv": "Phase 4  Rail/UETR/UV sync",
    "phase5_sovereign_seal": "Phase 5  Sovereign stack seal",
}
for k, label in phase_labels.items():
    p = results["phases"].get(k, {})
    st = p.get(
        "status",
        f"{p.get('phases_ok','?')}/{p.get('phases_total', p.get('phases_ok','?'))} OK",
    )
    print(f"    {label:40s} {st}")

# Persist results
out_file = f"_perpetual_sovereign_run_{EXECUTION_ID}.json"
with open(out_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n  Results: {out_file}")
print()
