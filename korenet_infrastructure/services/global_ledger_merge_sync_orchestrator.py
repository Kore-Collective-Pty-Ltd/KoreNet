"""
Global Ledger Merge / Sync / Integrate / Unify Orchestrator

Executes the 4-operation ledger pipeline:
  MERGE → SYNC → INTEGRATE → UNIFY

Each operation has a dedicated API endpoint and uses a ledger-specific
LICK variant.  A preflight check and a final seal bookend the pipeline.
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

logger = logging.getLogger("KoreNet.GlobalLedgerOrchestrator")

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


class LedgerPhase(str, Enum):
    PREFLIGHT = "LEDGER_PREFLIGHT"
    MERGE = "LEDGER_MERGE"
    SYNC = "LEDGER_SYNC"
    INTEGRATE = "LEDGER_INTEGRATE"
    UNIFY = "LEDGER_UNIFY"
    SEAL = "LEDGER_SEAL"


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------


def _generate_jwt_token() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-global-ledger-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "ledger:read",
            "ledger:write",
            "ledger:sync",
            "ledger:merge",
            "ledger:integrate",
            "ledger:unify",
            "ledger:global",
            "ledger:seal",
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
    payload: Dict[str, Any], variant: str = "lick-ledger"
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
    variant: str = "lick-ledger",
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
class LedgerPhaseResult:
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
class GlobalLedgerResult:
    execution_id: str = field(default_factory=lambda: f"GLO-{uuid.uuid4().hex[:12]}")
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


class GlobalLedgerOrchestrator:
    """
    Executes: PREFLIGHT → MERGE → SYNC → INTEGRATE → UNIFY → SEAL
    """

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        self.base_url = base_url
        self.result = GlobalLedgerResult()

    def orchestrate(self) -> Dict[str, Any]:
        logger.info(
            "[GlobalLedger] Starting | execution_id=%s", self.result.execution_id
        )

        self._preflight()
        self._merge()
        self._sync()
        self._integrate()
        self._unify()
        self._seal()

        self.result.completed_at = datetime.now(timezone.utc).isoformat()
        self.result.overall_status = (
            "COMPLETED" if not self.result.errors else "COMPLETED_WITH_WARNINGS"
        )
        logger.info("[GlobalLedger] Done | status=%s", self.result.overall_status)
        return self.result.to_dict()

    def _run_phase(
        self, phase: str, endpoint: str, extra: Optional[Dict[str, Any]] = None
    ) -> bool:
        payload: Dict[str, Any] = {
            "system": "Ledger",
            "phase": phase,
            "action": "LEDGER_GLOBAL_ORCHESTRATE",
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
        entry = LedgerPhaseResult(
            phase=phase, endpoint=endpoint, http_status=status, ok=ok
        )
        self.result.phases.append(entry.to_dict())
        if not ok:
            self.result.errors.append(f"{phase}: http={status}")
            logger.warning("[GlobalLedger] %s → %d", phase, status)
        else:
            logger.info("[GlobalLedger] %s → OK (%d)", phase, status)
        return ok

    def _preflight(self) -> None:
        self._run_phase(
            LedgerPhase.PREFLIGHT.value,
            "ledger/global/preflight",
            {"checkHydration": True, "validatePartitions": True},
        )

    def _merge(self) -> None:
        self._run_phase(
            LedgerPhase.MERGE.value,
            "ledger/global/merge",
            {"mergeAllPartitions": True, "fabricLedgerMerge": True},
        )

    def _sync(self) -> None:
        self._run_phase(
            LedgerPhase.SYNC.value,
            "ledger/global/sync",
            {"syncAll": True, "bidirectional": True},
        )

    def _integrate(self) -> None:
        self._run_phase(
            LedgerPhase.INTEGRATE.value,
            "ledger/global/integrate",
            {"integrateAll": True, "crossSystemIntegration": True},
        )

    def _unify(self) -> None:
        self._run_phase(
            LedgerPhase.UNIFY.value,
            "ledger/global/unify",
            {"unifyLedger": True, "singleTruthOfRecord": True},
        )

    def _seal(self) -> None:
        self._run_phase(
            LedgerPhase.SEAL.value,
            "ledger/global/seal",
            {"sealLedger": True, "broadcastAll": True, "blockchainAuditTrail": True},
        )
