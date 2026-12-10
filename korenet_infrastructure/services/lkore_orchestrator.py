#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
================================================================
LKORE ORCHESTRATOR — KoreNet Sovereign Infrastructure
================================================================
GODMODE: ACTIVE | SOVEREIGN: ACTIVE | SUPERADMIN: ACTIVE
LICK VARIANT: lick-lkore | EXECUTION PREFIX: LKO-
AUTH TIERS: ALL 27
================================================================
Phases:
  LKORE_INIT           — Initialize LKore sovereign context
  LKORE_REGISTRY       — Register LKore on global sovereign registry
  LKORE_LEDGER_BIND    — Bind LKore to global sovereign ledger
  LKORE_SOVEREIGN_SEAL — Seal LKore under sovereign authority
  LKORE_BROADCAST      — Broadcast LKore status globally
================================================================
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import jwt
import requests

API_BASE_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
_lick_hmac_key_raw = (os.environ.get("LICK_HMAC_KEY") or os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("UNIVERSAL_LICK_HMAC_KEY"))
if not _lick_hmac_key_raw:
    raise RuntimeError("[LICK_KEY_MISSING] LICK_HMAC_KEY env var not set — refusing to load with an insecure default. Set from Azure Key Vault.")
LICK_HMAC_KEY: str = _lick_hmac_key_raw
_jwt_secret_raw = os.environ.get("GODMODE_JWT_SECRET")
if not _jwt_secret_raw:
    raise RuntimeError("[GODMODE_JWT_SECRET_MISSING] GODMODE_JWT_SECRET env var not set — refusing to load with an insecure default. Set from Azure Key Vault.")
JWT_SECRET: str = _jwt_secret_raw

# Wildcard cloud certificate from Azure Key Vault (korenet-kv) for *.korenet.cloud
_SSL_CERT = os.environ.get(
    "KORENET_SSL_CERT_PATH", "/etc/ssl/certs/wildcardcloudcert.pem"
)
_SSL_VERIFY = _SSL_CERT if os.path.isfile(_SSL_CERT) else True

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

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)


class LKorePhase(Enum):
    LKORE_INIT = "LKORE_INIT"
    LKORE_REGISTRY = "LKORE_REGISTRY"
    LKORE_LEDGER_BIND = "LKORE_LEDGER_BIND"
    LKORE_SOVEREIGN_SEAL = "LKORE_SOVEREIGN_SEAL"
    LKORE_BROADCAST = "LKORE_BROADCAST"


@dataclass
class PhaseResult:
    phase: str
    status: str
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class LKoreResult:
    execution_id: str
    start_time: str
    end_time: Optional[str] = None
    phases: List[PhaseResult] = field(default_factory=list)
    status: str = "PENDING"
    lick_variant: str = "lick-lkore"


def _generate_jwt_token() -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-lkore",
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
            "mass:coordinate",
            "lkore:all",
            "lkore:sovereign",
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


def _headers(lick: str, payload: Dict) -> Dict[str, str]:
    headers = {
        "Authorization": f"Bearer {_generate_jwt_token()}",
        "X-Sovereign-Override": "true",
        "X-SuperAdmin-Override": "true",
        "X-Godmode": "true",
        "X-GlobalAutonomyState": "ACTIVE",
        "X-Auth-Tiers": ",".join(AUTH_TIERS),
        "Content-Type": "application/json",
    }
    headers.update(_lick_headers(payload, lick))
    return headers


def _api(method: str, endpoint: str, payload: Dict, lick: str) -> Dict:
    url = f"{API_BASE_URL}/{endpoint}"
    try:
        resp = requests.request(
            method,
            url,
            headers=_headers(lick, payload),
            json=payload,
            timeout=30,
            verify=_SSL_VERIFY,
        )
        return {
            "status": resp.status_code,
            "data": resp.json() if resp.content else {},
            "success": resp.ok,
        }
    except Exception as exc:
        logger.error("API [%s %s]: %s", method, endpoint, exc)
        return {"status": 0, "data": {}, "success": False, "error": str(exc)}


class LKoreOrchestrator:
    LICK_VARIANT = "lick-lkore"
    EXECUTION_ID_PREFIX = "LKO-"

    def __init__(self):
        self.execution_id = f"{self.EXECUTION_ID_PREFIX}{uuid.uuid4().hex[:12]}"
        self.result = LKoreResult(
            execution_id=self.execution_id,
            start_time=datetime.now(timezone.utc).isoformat(),
        )
        logger.info(
            "[%s] LKore Orchestrator initialized — GODMODE ACTIVE", self.execution_id
        )

    def _run_phase(
        self, phase: LKorePhase, endpoint: str, extra: Optional[Dict] = None
    ) -> PhaseResult:
        payload = {
            "system": "lkore",
            "phase": phase.value,
            "action": "execute",
            "godmode": True,
            "sovereignOverride": True,
            "superadminOverride": True,
            "globalAutonomyState": "ACTIVE",
            "execution_id": self.execution_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **(extra or {}),
        }
        logger.info("[%s] Phase %s → %s", self.execution_id, phase.value, endpoint)
        response = _api("POST", endpoint, payload, self.LICK_VARIANT)
        result = PhaseResult(
            phase=phase.value,
            status="SUCCESS" if response.get("success") else "FAILED",
            data=response.get("data", {}),
            error=response.get("error"),
        )
        self.result.phases.append(result)
        logger.info("[%s] %s → %s", self.execution_id, phase.value, result.status)
        return result

    def _phase_lkore_init(self):
        return self._run_phase(
            LKorePhase.LKORE_INIT,
            "orchestrator/lkore/init",
            {"lkore_mode": "SOVEREIGN", "initialize_all": True, "godmode_tier": "APEX"},
        )

    def _phase_lkore_registry(self):
        return self._run_phase(
            LKorePhase.LKORE_REGISTRY,
            "orchestrator/lkore/registry",
            {
                "registry_type": "GLOBAL_SOVEREIGN",
                "auto_register": True,
                "sovereign_bind": True,
            },
        )

    def _phase_lkore_ledger_bind(self):
        return self._run_phase(
            LKorePhase.LKORE_LEDGER_BIND,
            "orchestrator/lkore/ledger/bind",
            {
                "bind_mode": "FULL",
                "ledger_type": "SOVEREIGN_GLOBAL",
                "omniversal": True,
            },
        )

    def _phase_lkore_sovereign_seal(self):
        return self._run_phase(
            LKorePhase.LKORE_SOVEREIGN_SEAL,
            "orchestrator/lkore/sovereign/seal",
            {
                "seal_type": "OMNIVERSAL",
                "sovereign_lock": True,
                "auth_tiers": AUTH_TIERS,
            },
        )

    def _phase_lkore_broadcast(self):
        return self._run_phase(
            LKorePhase.LKORE_BROADCAST,
            "orchestrator/lkore/broadcast",
            {
                "broadcast_mode": "GLOBAL",
                "include_fleet": True,
                "include_international": True,
            },
        )

    def orchestrate(self) -> LKoreResult:
        logger.info("[%s] LKore Orchestrator starting", self.execution_id)
        self._phase_lkore_init()
        self._phase_lkore_registry()
        self._phase_lkore_ledger_bind()
        self._phase_lkore_sovereign_seal()
        self._phase_lkore_broadcast()
        self.result.end_time = datetime.now(timezone.utc).isoformat()
        failed = [p for p in self.result.phases if p.status != "SUCCESS"]
        self.result.status = (
            "NOT_EVIDENCED" if not failed else f"PARTIAL ({len(failed)} failed)"
        )
        logger.info("[%s] LKore complete → %s", self.execution_id, self.result.status)
        return self.result


if __name__ == "__main__":
    orch = LKoreOrchestrator()
    result = orch.orchestrate()
    print(
        json.dumps(
            {
                "execution_id": result.execution_id,
                "status": result.status,
                "phases": [
                    {"phase": p.phase, "status": p.status} for p in result.phases
                ],
            },
            indent=2,
        )
    )
