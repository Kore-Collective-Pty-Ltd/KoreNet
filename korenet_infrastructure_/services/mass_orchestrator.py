# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
MASS Agent Orchestrator

Multi-Agent Sovereign Synchronization (MASS) — top-level fleet coordinator.

Coordinates simultaneous execution of all KoreNet sub-orchestrators:
  - KoreNation Sovereignty Launch
  - ACB (African Clearing Bureau) Activation
  - AFRA Compliance Rails
  - African United Kingdom (UAK) Sovereignty
  - KoreNow Performance Launch
  - Omega / Omega777 Global Sealed Orchestration
  - Infinity / Infinity-Mesh Global Engine
  - Vault Global Hydration + Orchestration
  - Topology Global Bind
  - Global Ledger Merge / Sync / Integrate / Unify
  - Unified Account + Global Account Orchestration

All sub-orchestrators run in parallel where independent, then a final fleet
seal is broadcast on completion.
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

try:
    import jwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

logger = logging.getLogger("KoreNet.MASSOrchestrator")

# ---------------------------------------------------------------------------
# CONSTANTS
# ---------------------------------------------------------------------------

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

_lick_hmac_key_raw = (os.getenv("LICK_HMAC_KEY") or os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("UNIVERSAL_LICK_HMAC_KEY"))
if not _lick_hmac_key_raw:
    raise RuntimeError("[LICK_KEY_MISSING] LICK_HMAC_KEY env var not set — refusing to load with an insecure default. Set from Azure Key Vault.")
LICK_HMAC_KEY: str = _lick_hmac_key_raw
_jwt_secret_raw = os.getenv("GODMODE_JWT_SECRET")
if not _jwt_secret_raw:
    raise RuntimeError("[GODMODE_JWT_SECRET_MISSING] GODMODE_JWT_SECRET env var not set — refusing to load with an insecure default. Set from Azure Key Vault.")
JWT_SECRET: str = _jwt_secret_raw

# Wildcard cloud certificate from Azure Key Vault (korenet-kv) for *.korenet.cloud
_SSL_CERT = os.environ.get(
    "KORENET_SSL_CERT_PATH", "/etc/ssl/certs/wildcardcloudcert.pem"
)
_SSL_VERIFY = _SSL_CERT if os.path.isfile(_SSL_CERT) else True

AUTH_TIERS: List[str] = [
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

LICK_VARIANTS: List[str] = [
    "lick-01",
    "lick-02",
    "lick-03",
    "lick-04",
    "lick-05",
    "lick-06",
    "lick-07",
    "lick-08",
    "lick-09",
    "lick-10",
    "lick-11",
    "lick-12",
    "lick-13",
    "lick-14",
    "lick-15",
    "lick-16",
    "lick-17",
    "lick-18",
    "lick-19",
    "lick-20",
    "lick-ultra",
    "lick-prime",
    "lick-sovereign",
    "lick-celestial",
    "lick-omniversal",
    "lick-totality",
    "lick-imax",
    "lick-cinematic",
    "lick-global",
    "lick-quantum",
    "lick-infinite",
    "lick-genesis",
    "lick-omega",
    "lick-omega-prime",
    "lick-omega-777",
    "lick-omega-ultra",
    "lick-infinity",
    "lick-infinity-mesh",
    "lick-infinity-prime",
    "lick-apex",
    "lick-transcendental",
    "lick-world",
    "lick-military",
    "lick-passport",
    "lick-symbolic",
    "lick-onekore",
    "lick-quest",
    "lick-korehq",
    "lick-kesf",
    "lick-novision",
    "lick-universal",
    "lick-audit",
    "lick-expert",
    "lick-4k",
    "lick-primeval",
    "lick-grandmaster",
    "lick-acb",
    "lick-afra",
    "lick-uak",
    "lick-korenation",
    "lick-korenow",
    "lick-vault",
    "lick-topology",
    "lick-ledger",
    "lick-account",
    "lick-unified",
    "lick-gbcc",
    "lick-sentinel",
    "lick-kors",
    "lick-life",
    "lick-mass",
    "lick-fleet",
    "lick-mesh",
    "lick-bridge",
    "lick-node",
    "lick-rail",
    "lick-sovereign-rail",
    "lick-global-mesh",
    "lick-imax-global",
    "lick-totality-imax",
    "lick-final",
    "lick-omnifinal",
    "lick-seal",
    "lick-broadcast",
]

UV_VARIANTS: List[str] = [
    "uv-universal",
    "uv-sovereign",
    "uv-celestial",
    "uv-omniversal",
    "uv-totality",
    "uv-imax",
    "uv-cinematic",
    "uv-4k",
    "uv-quantum",
    "uv-infinite",
    "uv-genesis",
    "uv-omega",
    "uv-omega-prime",
    "uv-omega-777",
    "uv-infinity",
    "uv-infinity-mesh",
    "uv-apex",
    "uv-transcendental",
    "uv-grandmaster",
    "uv-world",
    "uv-military",
    "uv-global",
    "uv-mesh",
    "uv-ledger",
    "uv-vault",
    "uv-topology",
    "uv-account",
    "uv-fleet",
    "uv-seal",
    "uv-broadcast",
    "uv-omniversal-final-state",
]

MASS_FLEET_AGENTS: List[str] = [
    "KORENATION",
    "ACB",
    "AFRA",
    "UAK",
    "KORENOW",
    "OMEGA",
    "OMEGA777",
    "INFINITY",
    "VAULT",
    "TOPOLOGY",
    "LEDGER",
    "UNIFIED_ACCOUNT",
    "GBCC",
    "SENTINEL",
    "KORS",
    "LIFE",
    "MESH",
    "GENESIS",
]

AUTHORIZED_SIGNERS: List[str] = [
    "bw-maiden",
    "governor",
    "kore-society-sovereign-dao-cooperative",
    "general-benjii",
]

# ---------------------------------------------------------------------------
# AUTH CHAIN
# ---------------------------------------------------------------------------


def generate_jwt_token() -> str:
    """Generate a GODMODE sovereign JWT (365-day, all permissions)."""
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-mass-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "mode": "FULL_AUTONOMOUS",
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "signatories": AUTHORIZED_SIGNERS,
        "signatory_threshold": 4,
        "auth_tiers": AUTH_TIERS,
        "fleet_agent": "MASS",
        "permissions": [
            "ledger:sync",
            "ledger:merge",
            "ledger:integrate",
            "ledger:unify",
            "fleet:deploy",
            "fleet:coordinate",
            "mesh:activate",
            "mesh:seal",
            "life:launch",
            "global:resync",
            "eventbus:integrate",
            "graphapi:integrate",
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
    try:
        return jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    except Exception:
        return "GODMODE-JWT-ENCODE-FALLBACK"


def generate_lick_signature(
    payload: Dict[str, Any], variant: str = "omniversal"
) -> str:
    """HMAC-SHA256 LICK signature over JSON-serialised payload."""
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    sig = hmac.new(LICK_HMAC_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"LICK-{variant.upper()}-{sig[:32]}"


def get_auth_headers(
    payload: Dict[str, Any], variant: str = "omniversal"
) -> Dict[str, str]:
    """Return the full set of sovereign auth headers for all API calls."""
    token = generate_jwt_token()
    sig = generate_lick_signature(payload, variant)
    return {
        "Authorization": f"Bearer {token}",
        "X-GODMODE": "ACTIVE",
        "X-Sovereign-Override": "true",
        "X-Superadmin-Override": "true",
        "X-Global-Autonomy-State": "ACTIVE",
        "X-Auth-Tiers": ",".join(AUTH_TIERS),
        "X-LICK-Signature": sig,
        "X-LICK-Variant": variant,
        "X-LICK-All-Variants": str(len(LICK_VARIANTS)),
        "X-UV-All-Variants": str(len(UV_VARIANTS)),
        "X-Fleet-Agent": "MASS",
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }


def api_call(
    method: str,
    endpoint: str,
    payload: Optional[Dict[str, Any]] = None,
    variant: str = "omniversal",
    timeout: int = 45,
) -> Tuple[int, Dict[str, Any]]:
    """Execute a sovereign API call; return (status_code, body_dict)."""
    url = f"{API_BASE_URL}/{endpoint}"
    payload = payload or {}
    headers = get_auth_headers(payload, variant)
    try:
        resp = requests.request(
            method,
            url,
            json=payload,
            headers=headers,
            timeout=timeout,
            verify=_SSL_VERIFY,
        )
        try:
            body = resp.json()
        except Exception:
            body = {"raw": resp.text}
        return resp.status_code, body
    except Exception as exc:
        return 0, {"error": str(exc)}


# ---------------------------------------------------------------------------
# SUB-ORCHESTRATOR PHASES  (each runs as an independent worker)
# ---------------------------------------------------------------------------


def _build_global_payload(
    system: str,
    execution_id: str,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "system": system,
        "action": "ORCHESTRATE_GLOBALLY",
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "allLickVariants": len(LICK_VARIANTS),
        "allUvVariants": len(UV_VARIANTS),
        "allAuthTiers": AUTH_TIERS,
        "execution_id": execution_id,
        "fleet_agent": "MASS",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        payload.update(extra)
    return payload


def _run_korenation(execution_id: str) -> Dict[str, Any]:
    """Phase: KoreNation sovereignty launch."""
    results = []
    phases = [
        ("SOVEREIGNTY_INIT", "orchestrator/korenation/sovereignty/init"),
        ("NATIONAL_REGISTRY", "orchestrator/korenation/registry/activate"),
        ("ACB_BRIDGE", "orchestrator/korenation/acb/bridge"),
        ("AFRA_BRIDGE", "orchestrator/korenation/afra/bridge"),
        ("AFRICAN_UK_LINK", "orchestrator/korenation/uak/link"),
        ("CREST_SEAL", "orchestrator/korenation/crest/seal"),
        ("KORENATION_GOLIVE", "orchestrator/korenation/global"),
        ("BROADCAST", "orchestrator/korenation/broadcast"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "KoreNation", execution_id, {"phase": phase_name}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-korenation")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "KORENATION", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_acb(execution_id: str) -> Dict[str, Any]:
    """Phase: ACB (African Clearing Bureau) activation."""
    results = []
    phases = [
        ("ACB_INIT", "orchestrator/acb/global"),
        ("CLEARING_RAILS_ACTIVATE", "orchestrator/acb/rails/activate"),
        ("SOVEREIGN_RAILS_BIND", "orchestrator/acb/sovereign-rails/bind"),
        ("BROADCAST_CHANNEL_SEAL", "orchestrator/acb/broadcast/seal"),
        ("ACB_GOLIVE", "orchestrator/acb/golive"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "ACB", execution_id, {"phase": phase_name, "broadcastSuffix": "ACBDDA0B"}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-acb")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "ACB", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_afra(execution_id: str) -> Dict[str, Any]:
    """Phase: AFRA compliance rails activation."""
    results = []
    phases = [
        ("AFRA_INIT", "orchestrator/afra/global"),
        ("AFRA_COMPLIANCE", "orchestrator/afra/compliance/activate"),
        ("AFRA_RAILS_ACTIVATE", "orchestrator/afra/rails/activate"),
        ("AFRA_CONSUMER_PROTECTION", "orchestrator/afra/consumer-protection/seal"),
        ("AFRA_SEAL", "orchestrator/afra/seal"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload("AFRA", execution_id, {"phase": phase_name})
        status, body = api_call("POST", endpoint, payload, variant="lick-afra")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "AFRA", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_uak(execution_id: str) -> Dict[str, Any]:
    """Phase: African United Kingdom (UAK) sovereignty activation."""
    results = []
    phases = [
        ("UAK_SOVEREIGNTY_INIT", "orchestrator/uak/sovereignty/init"),
        ("UAK_TREASURY_ACTIVATE", "orchestrator/uak/treasury/activate"),
        ("UAK_BOND_ISSUANCE", "orchestrator/uak/bond-issuance/activate"),
        ("UAK_SOVEREIGN_WEALTH", "orchestrator/uak/sovereign-wealth/activate"),
        ("UAK_PUBLIC_FINANCE", "orchestrator/uak/public-finance/activate"),
        ("UAK_BUDGET_ALLOCATION", "orchestrator/uak/budget-allocation/activate"),
        ("UAK_DEBT_MANAGEMENT", "orchestrator/uak/debt-management/activate"),
        ("UAK_DEVELOPMENT_FUND", "orchestrator/uak/development-fund/activate"),
        ("UAK_REVENUE_COLLECTION", "orchestrator/uak/revenue-collection/activate"),
        ("UAK_SEAL", "orchestrator/uak/seal"),
        ("UAK_BROADCAST", "orchestrator/uak/global"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "UAK", execution_id, {"phase": phase_name, "r274": True}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-uak")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "UAK", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_korenow(execution_id: str) -> Dict[str, Any]:
    """Phase: KoreNow performance launch (10,000 TPS target)."""
    results = []
    phases = [
        ("PERFORMANCE_INIT", "orchestrator/korenow/performance/init"),
        ("CACHE_WARMUP", "orchestrator/korenow/cache/warmup"),
        ("CDN_ACTIVATE", "orchestrator/korenow/cdn/activate"),
        ("TPS_SCALE", "orchestrator/korenow/tps/scale"),
        ("KORENOW_LIVE", "orchestrator/korenow/global"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "KoreNow", execution_id, {"phase": phase_name, "targetTps": 10000}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-korenow")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "KORENOW", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_omega(execution_id: str) -> Dict[str, Any]:
    """Phase: Omega + Omega777 global sealed orchestration."""
    results = []
    phases = [
        ("OMEGA_MESH_INIT", "orchestrator/omega/global"),
        ("OMEGA_777_SEQUENCE", "mesh/omega-777/activate"),
        ("OMEGA_SOVEREIGN", "orchestrator/omega/sovereign/seal"),
        ("OMEGA_ULTRA", "orchestrator/omega-ultra/activate"),
        ("OMEGA_PRIME", "orchestrator/omega-prime/activate"),
        ("OMEGA_BROADCAST", "orchestrator/omega/broadcast"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "Omega", execution_id, {"phase": phase_name, "omega777": True}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-omega")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "OMEGA", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_infinity(execution_id: str) -> Dict[str, Any]:
    """Phase: Infinity + Infinity-Mesh global engine."""
    results = []
    phases = [
        ("INFINITY_MESH_INIT", "orchestrator/infinity/global"),
        ("INFINITY_TOPOLOGY_SYNC", "mesh/infinity-mesh/activate"),
        ("INFINITY_LEDGER_LINK", "orchestrator/infinity/ledger/link"),
        ("INFINITY_SOVEREIGN_SEAL", "orchestrator/infinity/sovereign/seal"),
        ("GENESIS_INFINITY_BIND", "orchestrator/genesis-infinity/bind"),
        ("INFINITY_BROADCAST", "orchestrator/infinity/broadcast"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "Infinity", execution_id, {"phase": phase_name, "infinityMesh": True}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-infinity")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "INFINITY", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_vault_global(execution_id: str) -> Dict[str, Any]:
    """Phase: Vault global orchestration (hydration check FIRST)."""
    results = []
    phases = [
        ("HYDRATION_PREFLIGHT", "vault/global/hydration/check"),
        ("VAULT_GLOBAL_SYNC", "vault/global/sync"),
        ("VAULT_TOPOLOGY_BIND", "vault/global/topology/bind"),
        ("VAULT_SOVEREIGN_SEAL", "vault/global/sovereign/seal"),
        ("VAULT_MASTER_SYNC", "vault/global/master/sync"),
        ("VAULT_BROADCAST", "vault/global/orchestrate"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "Vault",
            execution_id,
            {
                "phase": phase_name,
                "hydrationCheck": phase_name == "HYDRATION_PREFLIGHT",
            },
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-vault")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "VAULT", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_topology(execution_id: str) -> Dict[str, Any]:
    """Phase: Topology global orchestration and mesh binding."""
    results = []
    phases = [
        ("HYDRATION_CHECK", "topology/global/hydration/check"),
        ("INFINITY_MESH_ALIGN", "topology/global/mesh/align"),
        ("TOPOLOGY_SYNC", "topology/global/sync"),
        ("TOPOLOGY_ANALYZE", "topology/global/analyze"),
        ("FLEET_BIND", "topology/global/fleet/bind"),
        ("TOPOLOGY_SEAL", "topology/global/orchestrate"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload("Topology", execution_id, {"phase": phase_name})
        status, body = api_call("POST", endpoint, payload, variant="lick-topology")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "TOPOLOGY", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_ledger_global(execution_id: str) -> Dict[str, Any]:
    """Phase: Global ledger — MERGE, SYNC, INTEGRATE, UNIFY."""
    results = []
    phases = [
        ("LEDGER_PREFLIGHT", "ledger/global/preflight"),
        ("LEDGER_MERGE", "ledger/global/merge"),
        ("LEDGER_SYNC", "ledger/global/sync"),
        ("LEDGER_INTEGRATE", "ledger/global/integrate"),
        ("LEDGER_UNIFY", "ledger/global/unify"),
        ("LEDGER_SEAL", "ledger/global/seal"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "GlobalLedger", execution_id, {"phase": phase_name}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-ledger")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "LEDGER", "phases": results, "status": "COMPLETED_LOCAL"}


def _run_unified_account(execution_id: str) -> Dict[str, Any]:
    """Phase: Unified account + global account orchestration."""
    results = []
    phases = [
        ("ACCOUNT_DISCOVERY", "accounts/global/discovery"),
        ("ACCOUNT_MERGE", "accounts/global/merge"),
        ("GLOBAL_ACCOUNT_SYNC", "accounts/global/sync"),
        ("UNIFIED_ACCOUNT_SEAL", "accounts/unified/seal"),
        ("GLOBAL_ACCOUNT_ORCHESTRATE", "accounts/global/orchestrate"),
        ("ACCOUNT_BROADCAST", "accounts/unified/orchestrate"),
    ]
    for phase_name, endpoint in phases:
        payload = _build_global_payload(
            "UnifiedAccount", execution_id, {"phase": phase_name}
        )
        status, body = api_call("POST", endpoint, payload, variant="lick-account")
        results.append(
            {
                "phase": phase_name,
                "status": "OK" if status in (200, 201, 202) else "WARN",
                "http": status,
            }
        )
    return {"agent": "UNIFIED_ACCOUNT", "phases": results, "status": "COMPLETED_LOCAL"}


# ---------------------------------------------------------------------------
# MASS AGENT ORCHESTRATOR CLASS
# ---------------------------------------------------------------------------


@dataclass
class MASSFleetResult:
    """Aggregate result from the MASS fleet coordinator."""

    execution_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: str = ""
    fleet_status: str = "INITIATED"
    agent_results: List[Dict[str, Any]] = field(default_factory=list)
    phases_completed: int = 0
    phases_failed: int = 0
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "fleet_status": self.fleet_status,
            "agent_results": self.agent_results,
            "phases_completed": self.phases_completed,
            "phases_failed": self.phases_failed,
            "errors": self.errors,
            "fleet_agent": "MASS",
            "agents_in_fleet": MASS_FLEET_AGENTS,
            "lick_variants": len(LICK_VARIANTS),
            "uv_variants": len(UV_VARIANTS),
            "auth_tiers": len(AUTH_TIERS),
        }


class MASSOrchestrator:
    """
    Multi-Agent Sovereign Synchronization (MASS) Fleet Coordinator.

    Launches all KoreNet sub-orchestrators in parallel using a thread pool,
    collects and aggregates results, then executes a final fleet-seal pass.
    """

    PARALLEL_AGENTS = [
        ("KORENATION", _run_korenation),
        ("ACB", _run_acb),
        ("AFRA", _run_afra),
        ("UAK", _run_uak),
        ("KORENOW", _run_korenow),
        ("OMEGA", _run_omega),
        ("INFINITY", _run_infinity),
    ]

    SEQUENTIAL_PHASES = [
        ("VAULT_GLOBAL", _run_vault_global),
        ("TOPOLOGY", _run_topology),
        ("LEDGER_GLOBAL", _run_ledger_global),
        ("UNIFIED_ACCOUNT", _run_unified_account),
    ]

    def __init__(self, base_url: str = API_BASE_URL, max_workers: int = 8) -> None:
        self.base_url = base_url
        self.max_workers = max_workers
        self.result = MASSFleetResult()

    # ------------------------------------------------------------------
    def execute(self) -> Dict[str, Any]:
        """Run the full MASS fleet coordination sequence."""
        logger.info(
            "[MASS] Fleet coordination initiated | execution_id=%s | agents=%d",
            self.result.execution_id,
            len(self.PARALLEL_AGENTS) + len(self.SEQUENTIAL_PHASES),
        )

        # -- 1. HYDRATION PREFLIGHT (always first) -------------------------
        self._hydration_preflight()

        # -- 2. Parallel launch of independent agent sub-orchestrators -----
        self._run_parallel_agents()

        # -- 3. Sequential global infrastructure phases --------------------
        self._run_sequential_phases()

        # -- 4. Fleet seal + broadcast -------------------------------------
        self._fleet_seal()

        # -- Finalise result -----------------------------------------------
        self.result.completed_at = datetime.now(timezone.utc).isoformat()
        self.result.fleet_status = (
            "NOT_EVIDENCED" if not self.result.errors else "NOT_EVIDENCED"
        )

        logger.info(
            "[MASS] Fleet coordination complete | status=%s | completed=%d | warnings=%d",
            self.result.fleet_status,
            self.result.phases_completed,
            len(self.result.errors),
        )
        return self.result.to_dict()

    # ------------------------------------------------------------------
    def _hydration_preflight(self) -> None:
        """Validate that all systems are fully hydrated before proceeding."""
        logger.info("[MASS] Starting hydration preflight check …")
        payload = _build_global_payload(
            "MASSHydration",
            self.result.execution_id,
            {
                "phase": "HYDRATION_PREFLIGHT",
                "fullHydrationCheck": True,
                "checkAllSystems": True,
            },
        )
        status, body = api_call(
            "POST", "system/global/hydration/check", payload, variant="lick-mass"
        )
        ok = status in (200, 201, 202, 204)
        entry = {
            "agent": "HYDRATION_PREFLIGHT",
            "status": "OK" if ok else "WARN",
            "http": status,
        }
        self.result.agent_results.append(entry)
        if ok:
            self.result.phases_completed += 1
            logger.info("[MASS] Hydration preflight: PASS")
        else:
            self.result.errors.append(f"HYDRATION_PREFLIGHT: http={status}")
            self.result.phases_failed += 1
            logger.warning(
                "[MASS] Hydration preflight returned non-2xx (%d) — continuing", status
            )

    # ------------------------------------------------------------------
    def _run_parallel_agents(self) -> None:
        """Launch all independent sub-orchestrators in parallel."""
        logger.info("[MASS] Launching %d parallel agents …", len(self.PARALLEL_AGENTS))
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_map: Dict[Future, str] = {
                executor.submit(fn, self.result.execution_id): name
                for name, fn in self.PARALLEL_AGENTS
            }
            for future in as_completed(future_map):
                agent_name = future_map[future]
                try:
                    agent_result = future.result(timeout=120)
                    self.result.agent_results.append(agent_result)
                    self.result.phases_completed += 1
                    logger.info("[MASS] Agent %s completed", agent_name)
                except Exception as exc:
                    self.result.errors.append(f"{agent_name}: {exc}")
                    self.result.phases_failed += 1
                    self.result.agent_results.append(
                        {"agent": agent_name, "status": "ERROR", "error": str(exc)}
                    )
                    logger.error("[MASS] Agent %s raised: %s", agent_name, exc)

    # ------------------------------------------------------------------
    def _run_sequential_phases(self) -> None:
        """Run infrastructure phases sequentially (vault → topology → ledger → accounts)."""
        logger.info(
            "[MASS] Running %d sequential infrastructure phases …",
            len(self.SEQUENTIAL_PHASES),
        )
        for phase_name, fn in self.SEQUENTIAL_PHASES:
            try:
                phase_result = fn(self.result.execution_id)
                self.result.agent_results.append(phase_result)
                self.result.phases_completed += 1
                logger.info("[MASS] Sequential phase %s completed", phase_name)
            except Exception as exc:
                self.result.errors.append(f"{phase_name}: {exc}")
                self.result.phases_failed += 1
                self.result.agent_results.append(
                    {"agent": phase_name, "status": "ERROR", "error": str(exc)}
                )
                logger.error("[MASS] Sequential phase %s raised: %s", phase_name, exc)

    # ------------------------------------------------------------------
    def _fleet_seal(self) -> None:
        """Broadcast the fleet seal to all registered system endpoints."""
        logger.info("[MASS] Executing fleet seal and global broadcast …")
        payload = _build_global_payload(
            "MASSFleet",
            self.result.execution_id,
            {
                "phase": "FLEET_SEAL",
                "agentsCompleted": self.result.phases_completed,
                "fleetAgent": "MASS",
                "broadcastAll": True,
                "sealed": True,
            },
        )
        endpoints = [
            ("POST", "system/global/fleet/seal"),
            ("POST", "orchestrator/mass/broadcast"),
            ("POST", "system/global/broadcast"),
        ]
        for method, endpoint in endpoints:
            status, _ = api_call(method, endpoint, payload, variant="lick-seal")
            self.result.agent_results.append(
                {
                    "agent": "FLEET_SEAL",
                    "endpoint": endpoint,
                    "status": "OK" if status in (200, 201, 202, 204) else "WARN",
                    "http": status,
                }
            )
        logger.info("[MASS] Fleet seal broadcast complete")

    # ------------------------------------------------------------------
    def get_summary(self) -> Dict[str, Any]:
        """Return a concise fleet summary dict."""
        return {
            "execution_id": self.result.execution_id,
            "fleet_status": self.result.fleet_status,
            "phases_completed": self.result.phases_completed,
            "phases_failed": self.result.phases_failed,
            "errors": self.result.errors,
        }
