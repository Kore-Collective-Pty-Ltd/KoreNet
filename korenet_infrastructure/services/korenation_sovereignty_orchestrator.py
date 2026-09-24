"""
KoreNation Sovereignty Orchestrator

Launches KoreNation with full sovereignty, ACB (African Central Bank),
AFRA (African Financial Regulatory Authority), and African United Kingdom (UAK).
Also handles KoreNow, Omega777, Omega, and Infinity launch phases.

Phases:
  SOVEREIGNTY_INIT → NATIONAL_REGISTRY → ACB_BRIDGE → AFRA_BRIDGE →
  AFRICAN_UK_LINK → CREST_SEAL → KORENATION_GOLIVE → BROADCAST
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

logger = logging.getLogger("KoreNet.KoreNationSovereigntyOrchestrator")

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


class KoreNationPhase(str, Enum):
    SOVEREIGNTY_INIT = "SOVEREIGNTY_INIT"
    NATIONAL_REGISTRY = "NATIONAL_REGISTRY"
    ACB_BRIDGE = "ACB_BRIDGE"
    AFRA_BRIDGE = "AFRA_BRIDGE"
    AFRICAN_UK_LINK = "AFRICAN_UK_LINK"
    CREST_SEAL = "CREST_SEAL"
    GOLIVE = "KORENATION_GOLIVE"
    BROADCAST = "KORENATION_BROADCAST"


class SubSystemPhase(str, Enum):
    """Phases for ACB / AFRA / UAK sub-orchestrators."""

    INIT = "INIT"
    ACTIVATE = "ACTIVATE"
    LINK = "LINK"
    SEAL = "SEAL"
    BROADCAST = "BROADCAST"


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------


def _generate_jwt_token() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-korenation-sovereignty-orchestrator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "korenation:sovereignty",
            "korenation:registry",
            "korenation:golive",
            "acb:bridge",
            "acb:activate",
            "acb:all",
            "afra:bridge",
            "afra:activate",
            "afra:all",
            "uak:link",
            "uak:activate",
            "uak:all",
            "korenow:launch",
            "omega777:launch",
            "omega:global",
            "infinity:global",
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
    payload: Dict[str, Any], variant: str = "lick-korenation"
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
    variant: str = "lick-korenation",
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
class KoreNationPhaseResult:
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
class KoreNationSovereigntyResult:
    execution_id: str = field(default_factory=lambda: f"KSO-{uuid.uuid4().hex[:12]}")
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
# ACB ORCHESTRATOR
# ---------------------------------------------------------------------------


class ACBOrchestrator:
    """African Central Bank bridge orchestrator."""

    def __init__(self, execution_id: str) -> None:
        self.execution_id = execution_id

    def orchestrate(self, result: KoreNationSovereigntyResult) -> None:
        for phase, endpoint, extra in [
            (SubSystemPhase.INIT.value, "orchestrator/acb/init", {"acbInit": True}),
            (
                SubSystemPhase.ACTIVATE.value,
                "orchestrator/acb/activate",
                {"acbActivate": True, "centralBankMode": True},
            ),
            (
                SubSystemPhase.LINK.value,
                "orchestrator/acb/link",
                {"linkKoreNation": True},
            ),
            (SubSystemPhase.SEAL.value, "orchestrator/acb/seal", {"sealACB": True}),
            (
                SubSystemPhase.BROADCAST.value,
                "orchestrator/acb/broadcast",
                {"broadcastACB": True},
            ),
        ]:
            payload: Dict[str, Any] = {
                "system": "ACB",
                "phase": f"ACB_{phase}",
                "action": "ACB_GLOBAL_ORCHESTRATE",
                "godmode": True,
                "sovereignOverride": True,
                "superadminOverride": True,
                "globalAutonomyState": "ACTIVE",
                "execution_id": self.execution_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            payload.update(extra)
            status, _ = _api_call("POST", endpoint, payload, variant="lick-acb")
            ok = status in (200, 201, 202, 204)
            entry = KoreNationPhaseResult(
                phase=f"ACB_{phase}", endpoint=endpoint, http_status=status, ok=ok
            )
            result.phases.append(entry.to_dict())
            if not ok:
                result.errors.append(f"ACB_{phase}: http={status}")
                logger.warning("[ACB] %s → %d", phase, status)
            else:
                logger.info("[ACB] %s → OK (%d)", phase, status)


# ---------------------------------------------------------------------------
# AFRA ORCHESTRATOR
# ---------------------------------------------------------------------------


class AFRAOrchestrator:
    """African Financial Regulatory Authority bridge orchestrator."""

    def __init__(self, execution_id: str) -> None:
        self.execution_id = execution_id

    def orchestrate(self, result: KoreNationSovereigntyResult) -> None:
        for phase, endpoint, extra in [
            (SubSystemPhase.INIT.value, "orchestrator/afra/init", {"afraInit": True}),
            (
                SubSystemPhase.ACTIVATE.value,
                "orchestrator/afra/activate",
                {"afraActivate": True, "regulatoryMode": True},
            ),
            (
                SubSystemPhase.LINK.value,
                "orchestrator/afra/link",
                {"linkKoreNation": True},
            ),
            (SubSystemPhase.SEAL.value, "orchestrator/afra/seal", {"sealAFRA": True}),
            (
                SubSystemPhase.BROADCAST.value,
                "orchestrator/afra/broadcast",
                {"broadcastAFRA": True},
            ),
        ]:
            payload: Dict[str, Any] = {
                "system": "AFRA",
                "phase": f"AFRA_{phase}",
                "action": "AFRA_GLOBAL_ORCHESTRATE",
                "godmode": True,
                "sovereignOverride": True,
                "superadminOverride": True,
                "globalAutonomyState": "ACTIVE",
                "execution_id": self.execution_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            payload.update(extra)
            status, _ = _api_call("POST", endpoint, payload, variant="lick-afra")
            ok = status in (200, 201, 202, 204)
            entry = KoreNationPhaseResult(
                phase=f"AFRA_{phase}", endpoint=endpoint, http_status=status, ok=ok
            )
            result.phases.append(entry.to_dict())
            if not ok:
                result.errors.append(f"AFRA_{phase}: http={status}")
                logger.warning("[AFRA] %s → %d", phase, status)
            else:
                logger.info("[AFRA] %s → OK (%d)", phase, status)


# ---------------------------------------------------------------------------
# AFRICAN UNITED KINGDOM (UAK) ORCHESTRATOR
# ---------------------------------------------------------------------------


class AfricanUnitedKingdomOrchestrator:
    """African United Kingdom link orchestrator (payment_uak_*_r274 services)."""

    def __init__(self, execution_id: str) -> None:
        self.execution_id = execution_id

    def orchestrate(self, result: KoreNationSovereigntyResult) -> None:
        for phase, endpoint, extra in [
            (
                SubSystemPhase.INIT.value,
                "orchestrator/uak/init",
                {"uakInit": True, "africanUnitedKingdom": True},
            ),
            (
                SubSystemPhase.ACTIVATE.value,
                "orchestrator/uak/activate",
                {"uakActivate": True, "r274Mode": True},
            ),
            (
                SubSystemPhase.LINK.value,
                "orchestrator/uak/link",
                {"linkKoreNation": True, "paymentUAKLink": True},
            ),
            (SubSystemPhase.SEAL.value, "orchestrator/uak/seal", {"sealUAK": True}),
            (
                SubSystemPhase.BROADCAST.value,
                "orchestrator/uak/broadcast",
                {"broadcastUAK": True},
            ),
        ]:
            payload: Dict[str, Any] = {
                "system": "UAK",
                "phase": f"UAK_{phase}",
                "action": "UAK_GLOBAL_ORCHESTRATE",
                "godmode": True,
                "sovereignOverride": True,
                "superadminOverride": True,
                "globalAutonomyState": "ACTIVE",
                "execution_id": self.execution_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            payload.update(extra)
            status, _ = _api_call("POST", endpoint, payload, variant="lick-uak")
            ok = status in (200, 201, 202, 204)
            entry = KoreNationPhaseResult(
                phase=f"UAK_{phase}", endpoint=endpoint, http_status=status, ok=ok
            )
            result.phases.append(entry.to_dict())
            if not ok:
                result.errors.append(f"UAK_{phase}: http={status}")
                logger.warning("[UAK] %s → %d", phase, status)
            else:
                logger.info("[UAK] %s → OK (%d)", phase, status)


# ---------------------------------------------------------------------------
# MAIN ORCHESTRATOR
# ---------------------------------------------------------------------------


class KoreNationSovereigntyOrchestrator:
    """
    Full KoreNation sovereignty pipeline including ACB, AFRA, African United
    Kingdom, KoreNow, Omega777, Omega, and Infinity launches.
    """

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        self.base_url = base_url
        self.result = KoreNationSovereigntyResult()

    def orchestrate(self) -> Dict[str, Any]:
        logger.info("[KoreNation] Starting | execution_id=%s", self.result.execution_id)

        # ---- Core KoreNation phases ----------------------------------------
        self._sovereignty_init()
        self._national_registry()

        # ---- Sub-systems ----------------------------------------------------
        ACBOrchestrator(self.result.execution_id).orchestrate(self.result)
        AFRAOrchestrator(self.result.execution_id).orchestrate(self.result)
        AfricanUnitedKingdomOrchestrator(self.result.execution_id).orchestrate(
            self.result
        )

        # ---- Continue main phases -------------------------------------------
        self._african_uk_link()
        self._crest_seal()
        self._golive()

        # ---- Additional product launches ------------------------------------
        self._run_korenow()
        self._run_omega777()
        self._run_omega()
        self._run_infinity()

        # ---- Final broadcast ------------------------------------------------
        self._broadcast()

        self.result.completed_at = datetime.now(timezone.utc).isoformat()
        self.result.overall_status = (
            "COMPLETED" if not self.result.errors else "COMPLETED_WITH_WARNINGS"
        )
        logger.info("[KoreNation] Done | status=%s", self.result.overall_status)
        return self.result.to_dict()

    def _run_phase(
        self, phase: str, endpoint: str, extra: Optional[Dict[str, Any]] = None
    ) -> bool:
        payload: Dict[str, Any] = {
            "system": "KoreNation",
            "phase": phase,
            "action": "KORENATION_GLOBAL_ORCHESTRATE",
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
        entry = KoreNationPhaseResult(
            phase=phase, endpoint=endpoint, http_status=status, ok=ok
        )
        self.result.phases.append(entry.to_dict())
        if not ok:
            self.result.errors.append(f"{phase}: http={status}")
            logger.warning("[KoreNation] %s → %d", phase, status)
        else:
            logger.info("[KoreNation] %s → OK (%d)", phase, status)
        return ok

    # Core phases
    def _sovereignty_init(self) -> None:
        self._run_phase(
            KoreNationPhase.SOVEREIGNTY_INIT.value,
            "orchestrator/korenation/sovereignty/init",
            {
                "sovereigntyInit": True,
                "fullSovereignty": True,
                "nationalStatus": "ACTIVE",
            },
        )

    def _national_registry(self) -> None:
        self._run_phase(
            KoreNationPhase.NATIONAL_REGISTRY.value,
            "orchestrator/korenation/registry/activate",
            {"registryActivate": True, "nationalRegistryFull": True},
        )

    # Bridge phases (called after sub-orchestrators)
    def _african_uk_link(self) -> None:
        self._run_phase(
            KoreNationPhase.AFRICAN_UK_LINK.value,
            "orchestrator/korenation/uak/link",
            {"africanUKLink": True, "uakFullLink": True},
        )

    def _crest_seal(self) -> None:
        self._run_phase(
            KoreNationPhase.CREST_SEAL.value,
            "orchestrator/korenation/crest/seal",
            {"crestSeal": True, "sovereignCrestActive": True},
        )

    def _golive(self) -> None:
        self._run_phase(
            KoreNationPhase.GOLIVE.value,
            "orchestrator/korenation/global",
            {"goLive": True, "koreNationFullLaunch": True, "globalDeployment": True},
        )

    # Product launches
    def _run_korenow(self) -> None:
        self._run_phase(
            "KORENOW_LAUNCH",
            "orchestrator/korenow/launch",
            {"koreNowLaunch": True, "realtime": True, "sovereignMode": True},
        )

    def _run_omega777(self) -> None:
        self._run_phase(
            "OMEGA777_LAUNCH",
            "orchestrator/omega777/launch",
            {"omega777Launch": True, "omega777Sealed": True, "variant": "777"},
        )

    def _run_omega(self) -> None:
        self._run_phase(
            "OMEGA_GLOBAL",
            "orchestrator/omega/global",
            {"omegaGlobal": True, "omegaCommit": True},
        )

    def _run_infinity(self) -> None:
        self._run_phase(
            "INFINITY_GLOBAL",
            "orchestrator/infinity/global",
            {"infinityGlobal": True, "infinityEngine": True, "unlimitedMode": True},
        )

    def _broadcast(self) -> None:
        self._run_phase(
            KoreNationPhase.BROADCAST.value,
            "orchestrator/korenation/broadcast",
            {"broadcastAll": True, "globalAnnouncement": True},
        )
