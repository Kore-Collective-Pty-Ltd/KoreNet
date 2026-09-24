"""
Topology Global Orchestrator

Manages the full global topology lifecycle:
  1. Hydration check (validates topology systems are hydrated)
  2. Infinity mesh alignment
  3. Topology sync across all fabric partitions
  4. Topology analysis
  5. Fleet bind
  6. Topology seal

References conceptual topology state from system_topology_analyzer_r89 and
system_topology_manager_v3_r55 (CRUD datastores), but makes live API calls.
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import hashlib
import hmac
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import time

import requests

try:
    import jwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

logger = logging.getLogger("KoreNet.TopologyGlobalOrchestrator")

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


class TopologyGlobalPhase(str, Enum):
    HYDRATION_CHECK = "HYDRATION_CHECK"
    INFINITY_MESH_ALIGN = "INFINITY_MESH_ALIGN"
    TOPOLOGY_SYNC = "TOPOLOGY_SYNC"
    TOPOLOGY_ANALYZE = "TOPOLOGY_ANALYZE"
    FLEET_BIND = "FLEET_BIND"
    TOPOLOGY_SEAL = "TOPOLOGY_SEAL"


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------


def _generate_jwt_token() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-topology-global-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "topology:read",
            "topology:write",
            "topology:global",
            "topology:sync",
            "topology:analyze",
            "topology:seal",
            "mesh:align",
            "fleet:bind",
            "sovereign:override",
            "omniversal:orchestrate",
            "lick:all",
            "uv:all",
        ],
    }
    try:
        return jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    except Exception:
        return "GODMODE-JWT-ENCODE-FALLBACK"


def _get_auth_headers(
    payload: Dict[str, Any], variant: str = "lick-topology"
) -> Dict[str, str]:
    token = _generate_jwt_token()
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    sig_hex = hmac.new(
        LICK_HMAC_KEY.encode(), body.encode(), hashlib.sha256
    ).hexdigest()
    sig = f"LICK-{variant.upper()}-{sig_hex[:32]}"
    return {
        "Authorization": f"Bearer {token}",
        "X-GODMODE": "ACTIVE",
        "X-Sovereign-Override": "true",
        "X-Superadmin-Override": "true",
        "X-Global-Autonomy-State": "ACTIVE",
        "X-Auth-Tiers": ",".join(AUTH_TIERS),
        "X-LICK-Signature": sig,
        "X-LICK-Variant": variant,
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "Content-Type": "application/json",
    }


def _api_call(
    method: str,
    endpoint: str,
    payload: Optional[Dict[str, Any]] = None,
    variant: str = "lick-topology",
    timeout: int = 45,
) -> Tuple[int, Dict[str, Any]]:
    url = f"{API_BASE_URL}/{endpoint}"
    payload = payload or {}
    headers = _get_auth_headers(payload, variant)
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
# DATACLASSES
# ---------------------------------------------------------------------------


@dataclass
class TopologyPhaseResult:
    phase: str
    endpoint: str
    http_status: int
    ok: bool
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "endpoint": self.endpoint,
            "http_status": self.http_status,
            "ok": self.ok,
            "timestamp": self.timestamp,
        }


@dataclass
class TopologyGlobalResult:
    execution_id: str = field(default_factory=lambda: f"TGO-{uuid.uuid4().hex[:12]}")
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: str = ""
    hydration_ok: bool = False
    overall_status: str = "INITIATED"
    phases: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "hydration_ok": self.hydration_ok,
            "overall_status": self.overall_status,
            "phases": self.phases,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# ORCHESTRATOR
# ---------------------------------------------------------------------------


class TopologyGlobalOrchestrator:
    """
    Global topology orchestration — hydration, mesh alignment, sync, analysis, and seal.
    """

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        self.base_url = base_url
        self.result = TopologyGlobalResult()

    def orchestrate(self) -> Dict[str, Any]:
        logger.info(
            "[TopologyGlobal] Starting | execution_id=%s", self.result.execution_id
        )

        self._hydration_check()
        self._infinity_mesh_align()
        self._topology_sync()
        self._topology_analyze()
        self._fleet_bind()
        self._topology_seal()

        self.result.completed_at = datetime.now(timezone.utc).isoformat()
        self.result.overall_status = (
            "COMPLETED" if not self.result.errors else "COMPLETED_WITH_WARNINGS"
        )
        logger.info("[TopologyGlobal] Done | status=%s", self.result.overall_status)
        return self.result.to_dict()

    def _run_phase(
        self,
        phase: str,
        endpoint: str,
        extra: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        timeout: int = 45,
    ) -> bool:
        payload: Dict[str, Any] = {
            "system": "Topology",
            "phase": phase,
            "action": "TOPOLOGY_GLOBAL_ORCHESTRATE",
            "godmode": True,
            "sovereignOverride": True,
            "superadminOverride": True,
            "globalAutonomyState": "ACTIVE",
            "execution_id": self.result.execution_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if extra:
            payload.update(extra)

        status, body = 0, {}
        for attempt in range(1, max_retries + 1):
            status, body = _api_call("POST", endpoint, payload, timeout=timeout)
            if status != 0:
                break
            if attempt < max_retries:
                logger.warning(
                    "[TopologyGlobal] Phase %s → HTTP 0 (attempt %d/%d), retrying in %.1fs",
                    phase, attempt, max_retries, retry_delay,
                )
                time.sleep(retry_delay)
                retry_delay *= 2.0  # exponential backoff

        ok = status in (200, 201, 202, 204)
        entry = TopologyPhaseResult(
            phase=phase, endpoint=endpoint, http_status=status, ok=ok
        )
        self.result.phases.append(entry.to_dict())
        if not ok:
            self.result.errors.append(f"{phase}: http={status}")
            logger.warning("[TopologyGlobal] Phase %s → %d", phase, status)
        else:
            logger.info("[TopologyGlobal] Phase %s → OK (%d)", phase, status)
        return ok

    def _hydration_check(self) -> None:
        ok = self._run_phase(
            TopologyGlobalPhase.HYDRATION_CHECK.value,
            "topology/global/hydration/check",
            {"checkInfinityMesh": True, "checkFleetNodes": True},
            max_retries=3,
            retry_delay=2.0,
            timeout=60,
        )
        self.result.hydration_ok = ok

    def _infinity_mesh_align(self) -> None:
        self._run_phase(
            TopologyGlobalPhase.INFINITY_MESH_ALIGN.value,
            "topology/global/mesh/align",
            {"infinityMesh": True, "alignAllNodes": True},
        )

    def _topology_sync(self) -> None:
        self._run_phase(
            TopologyGlobalPhase.TOPOLOGY_SYNC.value,
            "topology/global/sync",
            {"syncAllPartitions": True, "fullSync": True},
        )

    def _topology_analyze(self) -> None:
        self._run_phase(
            TopologyGlobalPhase.TOPOLOGY_ANALYZE.value,
            "topology/global/analyze",
            {"analyzeR89": True, "analyzeV3R55": True},
        )

    def _fleet_bind(self) -> None:
        self._run_phase(
            TopologyGlobalPhase.FLEET_BIND.value,
            "topology/global/fleet/bind",
            {"fleetBind": True, "massAgent": True},
        )

    def _topology_seal(self) -> None:
        self._run_phase(
            TopologyGlobalPhase.TOPOLOGY_SEAL.value,
            "topology/global/orchestrate",
            {"sealTopology": True, "broadcastAll": True},
        )
