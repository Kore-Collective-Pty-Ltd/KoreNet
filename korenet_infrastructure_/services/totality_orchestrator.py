#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
================================================================
TOTALITY ORCHESTRATOR — KoreNet Sovereign Infrastructure
================================================================
GODMODE: ACTIVE | SOVEREIGN: ACTIVE | SUPERADMIN: ACTIVE
LICK VARIANT: lick-totality | EXECUTION PREFIX: TOT-
AUTH TIERS: ALL 27
================================================================
Phases:
  TOTALITY_INIT       — Initialize totality sovereign state
  TOTALITY_ASSERT     — Assert total authority across all systems
  TOTALITY_BIND       — Bind totality to infrastructure
  TOTALITY_SEAL       — Seal totality state
  TOTALITY_OMNIFINAL  — Omnifinal totality execution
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

# Secrets are resolved lazily so this module stays import-safe (e.g. when pulled
# in via korenet_infrastructure.services). The env-gates fire on first actual
# use — entrypoint or orchestrate() — never at import time.
LICK_HMAC_KEY: Optional[str] = None
JWT_SECRET: Optional[str] = None


def _ensure_runtime_secrets() -> None:
    """Populate LICK_HMAC_KEY / JWT_SECRET from env (Key Vault sourced).

    Raises RuntimeError on first use if the required env vars are absent —
    refusing to run with insecure defaults. Deliberately NOT executed at
    module top-level so `import` remains side-effect free.
    """
    global LICK_HMAC_KEY, JWT_SECRET
    if LICK_HMAC_KEY is None:
        raw = (
            os.environ.get("LICK_HMAC_KEY")
            or os.environ.get("KORE_LICK_HMAC_KEY")
            or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        )
        if not raw:
            raise RuntimeError(
                "[LICK_KEY_MISSING] LICK_HMAC_KEY env var not set — refusing "
                "to run with an insecure default. Set from Azure Key Vault."
            )
        LICK_HMAC_KEY = raw
    if JWT_SECRET is None:
        raw = os.environ.get("GODMODE_JWT_SECRET")
        if not raw:
            raise RuntimeError(
                "[GODMODE_JWT_SECRET_MISSING] GODMODE_JWT_SECRET env var not "
                "set — refusing to run with an insecure default. Set from "
                "Azure Key Vault."
            )
        JWT_SECRET = raw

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


class TotalityPhase(Enum):
    TOTALITY_INIT = "TOTALITY_INIT"
    TOTALITY_ASSERT = "TOTALITY_ASSERT"
    TOTALITY_BIND = "TOTALITY_BIND"
    TOTALITY_SEAL = "TOTALITY_SEAL"
    TOTALITY_OMNIFINAL = "TOTALITY_OMNIFINAL"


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
class TotalityResult:
    execution_id: str
    start_time: str
    end_time: Optional[str] = None
    phases: List[PhaseResult] = field(default_factory=list)
    status: str = "PENDING"
    lick_variant: str = "lick-totality"


def _generate_jwt_token() -> str:
    _ensure_runtime_secrets()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-totality",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "mode": "FULL_AUTONOMOUS",
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "totality": True,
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
            "global:resync",
            "vault:global",
            "sovereign:override",
            "omniversal:orchestrate",
            "omnifinal:execute",
            "lick:all",
            "uv:all",
            "mass:coordinate",
            "totality:all",
            "totality:assert",
        ],
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def _lick_headers(payload: Dict, variant: str) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 headers matching auth_middleware validation."""
    _ensure_runtime_secrets()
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


class TotalityOrchestrator:
    LICK_VARIANT = "lick-totality"
    EXECUTION_ID_PREFIX = "TOT-"

    def __init__(self):
        self.execution_id = f"{self.EXECUTION_ID_PREFIX}{uuid.uuid4().hex[:12]}"
        self.result = TotalityResult(
            execution_id=self.execution_id,
            start_time=datetime.now(timezone.utc).isoformat(),
        )
        logger.info(
            "[%s] Totality Orchestrator initialized — GODMODE ACTIVE", self.execution_id
        )

    def _run_phase(
        self, phase: TotalityPhase, endpoint: str, extra: Optional[Dict] = None
    ) -> PhaseResult:
        payload = {
            "system": "totality",
            "phase": phase.value,
            "action": "execute",
            "godmode": True,
            "sovereignOverride": True,
            "superadminOverride": True,
            "globalAutonomyState": "ACTIVE",
            "totality": True,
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

    def _phase_totality_init(self):
        return self._run_phase(
            TotalityPhase.TOTALITY_INIT,
            "orchestrator/totality/init",
            {"totality_mode": "SOVEREIGN_ABSOLUTE", "initialize_all": True},
        )

    def _phase_totality_assert(self):
        return self._run_phase(
            TotalityPhase.TOTALITY_ASSERT,
            "orchestrator/totality/assert",
            {"assert_type": "TOTAL_AUTHORITY", "scope": "ALL_SYSTEMS_GLOBAL"},
        )

    def _phase_totality_bind(self):
        return self._run_phase(
            TotalityPhase.TOTALITY_BIND,
            "orchestrator/totality/bind",
            {
                "bind_type": "ABSOLUTE_SOVEREIGN",
                "infrastructure": "ALL",
                "override": True,
            },
        )

    def _phase_totality_seal(self):
        return self._run_phase(
            TotalityPhase.TOTALITY_SEAL,
            "orchestrator/totality/seal",
            {
                "seal_type": "TOTALITY_FINAL",
                "immutable": True,
                "auth_tiers": AUTH_TIERS,
            },
        )

    def _phase_totality_omnifinal(self):
        return self._run_phase(
            TotalityPhase.TOTALITY_OMNIFINAL,
            "orchestrator/totality/omnifinal",
            {
                "final_state": "TOTALITY_OMNIVERSAL_COMPLETE",
                "broadcast": True,
                "include_fleet": True,
                "include_international": True,
            },
        )

    def orchestrate(self) -> TotalityResult:
        logger.info("[%s] Totality Orchestrator starting", self.execution_id)
        self._phase_totality_init()
        self._phase_totality_assert()
        self._phase_totality_bind()
        self._phase_totality_seal()
        self._phase_totality_omnifinal()
        self.result.end_time = datetime.now(timezone.utc).isoformat()
        failed = [p for p in self.result.phases if p.status != "SUCCESS"]
        self.result.status = (
            "NOT_EVIDENCED" if not failed else f"PARTIAL ({len(failed)} failed)"
        )
        logger.info(
            "[%s] Totality complete → %s", self.execution_id, self.result.status
        )
        return self.result


def main() -> int:
    """CLI entrypoint — invoked by runbook RB-TOTALITY-ORCHESTRATE-001.

    Prerequisites (env, sourced from Azure Key Vault / CSI — never inline):
      - LICK_HMAC_KEY (or KORE_LICK_HMAC_KEY / UNIVERSAL_LICK_HMAC_KEY)
      - GODMODE_JWT_SECRET
      - KORENET_API_URL (optional; defaults to https://api.korenet.cloud/api/v1)
      - KORENET_SSL_CERT_PATH (optional; wildcard *.korenet.cloud cert path)
    Returns 0 on COMPLETED, 1 otherwise.
    """
    _ensure_runtime_secrets()
    orch = TotalityOrchestrator()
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
    return 0 if result.status == "COMPLETED" else 1


if __name__ == "__main__":
    sys.exit(main())
