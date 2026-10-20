"""
Unified Account / Global Account Orchestrator

Handles: ACCOUNT_DISCOVERY → ACCOUNT_MERGE → GLOBAL_ACCOUNT_SYNC →
          UNIFIED_ACCOUNT_SEAL → GLOBAL_ACCOUNT_ORCHESTRATE → ACCOUNT_BROADCAST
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

logger = logging.getLogger("KoreNet.UnifiedAccountGlobalOrchestrator")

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


class AccountPhase(str, Enum):
    DISCOVERY = "ACCOUNT_DISCOVERY"
    MERGE = "ACCOUNT_MERGE"
    SYNC = "GLOBAL_ACCOUNT_SYNC"
    SEAL = "UNIFIED_ACCOUNT_SEAL"
    ORCHESTRATE = "GLOBAL_ACCOUNT_ORCHESTRATE"
    BROADCAST = "ACCOUNT_BROADCAST"


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------


def _generate_jwt_token() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-unified-account-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "accounts:read",
            "accounts:write",
            "accounts:global",
            "accounts:unified",
            "accounts:merge",
            "accounts:sync",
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
    payload: Dict[str, Any], variant: str = "lick-account"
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
    variant: str = "lick-account",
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
class AccountPhaseResult:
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
class UnifiedAccountResult:
    execution_id: str = field(default_factory=lambda: f"UAO-{uuid.uuid4().hex[:12]}")
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: str = ""
    overall_status: str = "INITIATED"
    phases: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "overall_status": self.overall_status,
            "phases": self.phases,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# ORCHESTRATOR
# ---------------------------------------------------------------------------


class UnifiedAccountGlobalOrchestrator:
    """
    Runs the 6-phase unified-account pipeline.
    """

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        self.base_url = base_url
        self.result = UnifiedAccountResult()

    def orchestrate(self) -> Dict[str, Any]:
        logger.info(
            "[UnifiedAccount] Starting | execution_id=%s", self.result.execution_id
        )

        self._discovery()
        self._merge()
        self._sync()
        self._seal()
        self._orchestrate()
        self._broadcast()

        self.result.completed_at = datetime.now(timezone.utc).isoformat()
        self.result.overall_status = (
            "COMPLETED" if not self.result.errors else "COMPLETED_WITH_WARNINGS"
        )
        logger.info("[UnifiedAccount] Done | status=%s", self.result.overall_status)
        return self.result.to_dict()

    def _run_phase(
        self, phase: str, endpoint: str, extra: Optional[Dict[str, Any]] = None
    ) -> bool:
        payload: Dict[str, Any] = {
            "system": "UnifiedAccounts",
            "phase": phase,
            "action": "UNIFIED_ACCOUNT_GLOBAL_ORCHESTRATE",
            "godmode": True,
            "sovereignOverride": True,
            "superadminOverride": True,
            "globalAutonomyState": "ACTIVE",
            "execution_id": self.result.execution_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if extra:
            payload.update(extra)
        status, _ = _api_call("POST", endpoint, payload)
        ok = status in (200, 201, 202, 204)
        entry = AccountPhaseResult(
            phase=phase, endpoint=endpoint, http_status=status, ok=ok
        )
        self.result.phases.append(entry.to_dict())
        if not ok:
            self.result.errors.append(f"{phase}: http={status}")
            logger.warning("[UnifiedAccount] %s → %d", phase, status)
        else:
            logger.info("[UnifiedAccount] %s → OK (%d)", phase, status)
        return ok

    def _discovery(self) -> None:
        self._run_phase(
            AccountPhase.DISCOVERY.value,
            "accounts/global/discovery",
            {"discoverAll": True, "includeHierarchy": True, "includeVaultLinks": True},
        )

    def _merge(self) -> None:
        self._run_phase(
            AccountPhase.MERGE.value,
            "accounts/global/merge",
            {"mergeAll": True, "deduplicateAccounts": True, "resolveConflicts": True},
        )

    def _sync(self) -> None:
        self._run_phase(
            AccountPhase.SYNC.value,
            "accounts/global/sync",
            {"syncAll": True, "bidirectional": True, "realtime": True},
        )

    def _seal(self) -> None:
        self._run_phase(
            AccountPhase.SEAL.value,
            "accounts/unified/seal",
            {"sealUnifiedAccount": True, "immutableRecord": True},
        )

    def _orchestrate(self) -> None:
        self._run_phase(
            AccountPhase.ORCHESTRATE.value,
            "accounts/global/orchestrate",
            {"orchestrateAll": True, "globalCoordination": True},
        )

    def _broadcast(self) -> None:
        self._run_phase(
            AccountPhase.BROADCAST.value,
            "accounts/unified/orchestrate",
            {"broadcastAll": True, "notifyAll": True, "finalUnification": True},
        )
