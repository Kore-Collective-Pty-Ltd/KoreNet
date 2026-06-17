"""
Vault Global Orchestrator

Manages the full global vault lifecycle:
  1. Hydration preflight check (validates all vault systems are hydrated)
  2. Global vault sync across all fabric partitions
  3. Topology binding (vault topology alignment)
  4. Sovereign seal
  5. Master sync
  6. Operational broadcast

Extends the concepts in vault_manager.py to the global/cloud API layer.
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

import requests

try:
    import jwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

logger = logging.getLogger("KoreNet.VaultGlobalOrchestrator")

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


class VaultHydrationState(str, Enum):
    FULLY_HYDRATED = "FULLY_HYDRATED"
    PARTIAL = "PARTIAL"
    DEHYDRATED = "DEHYDRATED"
    UNKNOWN = "UNKNOWN"


class VaultGlobalPhase(str, Enum):
    HYDRATION_PREFLIGHT = "HYDRATION_PREFLIGHT"
    GLOBAL_SYNC = "VAULT_GLOBAL_SYNC"
    TOPOLOGY_BIND = "VAULT_TOPOLOGY_BIND"
    SOVEREIGN_SEAL = "VAULT_SOVEREIGN_SEAL"
    MASTER_SYNC = "VAULT_MASTER_SYNC"
    BROADCAST = "VAULT_BROADCAST"
    COMPLETED = "COMPLETED"


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------


def _generate_jwt_token() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-vault-global-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "vault:create",
            "vault:write",
            "vault:read",
            "vault:global",
            "vault:hydrate",
            "vault:sync",
            "vault:seal",
            "vault:master",
            "vault:topology",
            "vault:sovereign",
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
    payload: Dict[str, Any], variant: str = "lick-vault"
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
    variant: str = "lick-vault",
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
class VaultGlobalPhaseResult:
    phase: str
    endpoint: str
    http_status: int
    ok: bool
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    body: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "endpoint": self.endpoint,
            "http_status": self.http_status,
            "ok": self.ok,
            "timestamp": self.timestamp,
        }


@dataclass
class VaultGlobalResult:
    execution_id: str = field(default_factory=lambda: f"VGO-{uuid.uuid4().hex[:12]}")
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: str = ""
    hydration_state: str = VaultHydrationState.UNKNOWN.value
    overall_status: str = "INITIATED"
    phases: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "hydration_state": self.hydration_state,
            "overall_status": self.overall_status,
            "phases": self.phases,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# ORCHESTRATOR
# ---------------------------------------------------------------------------


class VaultGlobalOrchestrator:
    """
    Global vault orchestration — hydration check, sync, seal, and broadcast.
    """

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        self.base_url = base_url
        self.result = VaultGlobalResult()

    def orchestrate(self) -> Dict[str, Any]:
        """Run all vault global phases in order."""
        logger.info(
            "[VaultGlobal] Starting global vault orchestration | execution_id=%s",
            self.result.execution_id,
        )

        self._hydration_preflight()
        self._global_sync()
        self._topology_bind()
        self._sovereign_seal()
        self._master_sync()
        self._broadcast()

        self.result.completed_at = datetime.now(timezone.utc).isoformat()
        self.result.overall_status = (
            "COMPLETED" if not self.result.errors else "COMPLETED_WITH_WARNINGS"
        )
        logger.info(
            "[VaultGlobal] Orchestration complete | status=%s",
            self.result.overall_status,
        )
        return self.result.to_dict()

    # ------------------------------------------------------------------
    def _run_phase(
        self, phase: str, endpoint: str, extra: Optional[Dict[str, Any]] = None
    ) -> bool:
        payload: Dict[str, Any] = {
            "system": "Vault",
            "phase": phase,
            "action": "VAULT_GLOBAL_ORCHESTRATE",
            "godmode": True,
            "sovereignOverride": True,
            "superadminOverride": True,
            "globalAutonomyState": "ACTIVE",
            "execution_id": self.result.execution_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if extra:
            payload.update(extra)
        status, body = _api_call("POST", endpoint, payload)
        ok = status in (200, 201, 202, 204)
        entry = VaultGlobalPhaseResult(
            phase=phase, endpoint=endpoint, http_status=status, ok=ok, body=body
        )
        self.result.phases.append(entry.to_dict())
        if not ok:
            self.result.errors.append(f"{phase}: http={status}")
            logger.warning("[VaultGlobal] Phase %s returned %d", phase, status)
        else:
            logger.info("[VaultGlobal] Phase %s OK (%d)", phase, status)
        return ok

    def _hydration_preflight(self) -> None:
        ok = self._run_phase(
            VaultGlobalPhase.HYDRATION_PREFLIGHT.value,
            "vault/global/hydration/check",
            {"fullHydrationCheck": True, "checkAllPartitions": True},
        )
        self.result.hydration_state = (
            VaultHydrationState.FULLY_HYDRATED.value
            if ok
            else VaultHydrationState.PARTIAL.value
        )

    def _global_sync(self) -> None:
        self._run_phase(
            VaultGlobalPhase.GLOBAL_SYNC.value,
            "vault/global/sync",
            {"syncAllPartitions": True, "fabricSync": True},
        )

    def _topology_bind(self) -> None:
        self._run_phase(
            VaultGlobalPhase.TOPOLOGY_BIND.value,
            "vault/global/topology/bind",
            {"meshBind": True, "topologyAlign": True},
        )

    def _sovereign_seal(self) -> None:
        self._run_phase(
            VaultGlobalPhase.SOVEREIGN_SEAL.value,
            "vault/global/sovereign/seal",
            {"sovereignSeal": True, "blockchainAuditTrail": True},
        )

    def _master_sync(self) -> None:
        self._run_phase(
            VaultGlobalPhase.MASTER_SYNC.value,
            "vault/global/master/sync",
            {"masterSync": True},
        )

    def _broadcast(self) -> None:
        self._run_phase(
            VaultGlobalPhase.BROADCAST.value,
            "vault/global/orchestrate",
            {"broadcastAll": True, "fleetSeal": True},
        )
