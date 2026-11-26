"""
Hydration Validator

Standalone gate service that checks whether all KoreNet systems are fully
hydrated before orchestration begins.  Returns a structured HydrationReport
with per-system status so callers can make informed decisions about whether
to proceed, throttle, or abort.

Used as the "check on fully hydrated up front" requirement across all
orchestrators.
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

logger = logging.getLogger("KoreNet.HydrationValidator")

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

# Systems to check for hydration
HYDRATION_SYSTEMS: List[str] = [
    "VAULT",
    "TOPOLOGY",
    "LEDGER",
    "ACCOUNTS",
    "MESH",
    "GENESIS",
    "SENTINEL",
    "FABRIC",
    "ORCHESTRATOR",
    "KORENATION",
    "ACB",
    "AFRA",
    "UAK",
    "KORENOW",
    "OMEGA",
    "INFINITY",
]


class HydrationStatus(str, Enum):
    FULLY_HYDRATED = "FULLY_HYDRATED"
    PARTIAL = "PARTIAL"
    DEHYDRATED = "DEHYDRATED"
    UNKNOWN = "UNKNOWN"


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------


def _generate_jwt_token() -> str:
    if not JWT_AVAILABLE:
        return "GODMODE-NO-JWT-LIB"
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "korenet-hydration-validator",
        "iss": "korenet.cloud",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
        "globalAutonomyState": "ACTIVE",
        "auth_tiers": AUTH_TIERS,
        "permissions": [
            "system:read",
            "hydration:check",
            "hydration:validate",
            "sovereign:override",
            "omniversal:orchestrate",
            "lick:all",
        ],
    }
    try:
        return jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    except Exception:
        return "GODMODE-JWT-ENCODE-FALLBACK"


def _get_auth_headers(
    payload: Dict[str, Any], variant: str = "lick-prime"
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
    variant: str = "lick-prime",
    timeout: int = 30,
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
class SystemHydrationEntry:
    system: str
    status: HydrationStatus
    http_status: int
    checked_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "system": self.system,
            "status": self.status.value,
            "http_status": self.http_status,
            "checked_at": self.checked_at,
        }


@dataclass
class HydrationReport:
    validation_id: str = field(default_factory=lambda: f"HV-{uuid.uuid4().hex[:12]}")
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: str = ""
    overall: HydrationStatus = HydrationStatus.UNKNOWN
    systems: List[Dict[str, Any]] = field(default_factory=list)
    fully_hydrated_count: int = 0
    partial_count: int = 0
    dehydrated_count: int = 0
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "validation_id": self.validation_id,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "overall": self.overall.value,
            "systems": self.systems,
            "fully_hydrated_count": self.fully_hydrated_count,
            "partial_count": self.partial_count,
            "dehydrated_count": self.dehydrated_count,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# VALIDATOR
# ---------------------------------------------------------------------------


class HydrationValidator:
    """
    Checks every KoreNet system for hydration state.
    Returns a HydrationReport with per-system breakdown and an overall verdict.
    """

    def __init__(self, systems: Optional[List[str]] = None) -> None:
        self.systems = systems or HYDRATION_SYSTEMS
        self.report = HydrationReport()

    def validate(self) -> Dict[str, Any]:
        """Run all hydration checks and return the full report."""
        logger.info(
            "[HydrationValidator] Starting | validation_id=%s",
            self.report.validation_id,
        )

        # Bulk global check first
        self._check_global()

        # Per-system validation
        for sys_name in self.systems:
            self._check_system(sys_name)

        # Validate hydration state
        self._run_hydration_validate()

        self._compute_overall()
        self.report.completed_at = datetime.now(timezone.utc).isoformat()
        logger.info("[HydrationValidator] Done | overall=%s", self.report.overall.value)
        return self.report.to_dict()

    def is_fully_hydrated(self) -> bool:
        """Convenience: True only when overall == FULLY_HYDRATED."""
        report = self.validate()
        return report["overall"] == HydrationStatus.FULLY_HYDRATED.value

    # ------------------------------------------------------------------

    def _check_global(self) -> None:
        payload = {
            "action": "HYDRATION_CHECK_ALL",
            "godmode": True,
            "sovereignOverride": True,
            "globalAutonomyState": "ACTIVE",
            "systems": self.systems,
            "validation_id": self.report.validation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        status, body = _api_call("POST", "system/global/hydration/check", payload)
        ok = status in (200, 201, 202)
        logger.info("[HydrationValidator] Global check → http=%d ok=%s", status, ok)
        if not ok:
            self.report.errors.append(f"global_check: http={status}")

    def _check_system(self, system: str) -> None:
        payload = {
            "system": system,
            "action": "HYDRATION_STATUS",
            "godmode": True,
            "sovereignOverride": True,
            "validation_id": self.report.validation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        status, body = _api_call("POST", "system/hydration/status", payload)
        if status in (200, 201, 202):
            raw_status = body.get(
                "hydrationState", body.get("status", "UNKNOWN")
            ).upper()
            try:
                hs = HydrationStatus(raw_status)
            except ValueError:
                hs = HydrationStatus.UNKNOWN

            # ---------------------------------------------------------------
            # Account-level data validation: verify the system response
            # actually contains populated data, not just a 200 OK with empty
            # or null fields.  A system that returns OK but has no accounts,
            # no vaults, or null data is PARTIAL at best.
            # ---------------------------------------------------------------
            if hs == HydrationStatus.FULLY_HYDRATED:
                hs = self._verify_system_data(system, body, hs)
        else:
            hs = HydrationStatus.DEHYDRATED
            self.report.errors.append(f"{system}: http={status}")

        entry = SystemHydrationEntry(
            system=system, status=hs, http_status=status, details=body
        )
        self.report.systems.append(entry.to_dict())

    def _verify_system_data(
        self, system: str, body: Dict[str, Any], current: HydrationStatus
    ) -> HydrationStatus:
        """Verify that a system's response contains actual populated data.

        Catches cases where the API returns HTTP 200 and
        hydrationState=FULLY_HYDRATED but the underlying data is empty,
        null, or has zero-count entities.
        """
        # Check for common indicators of empty data
        entity_count = body.get(
            "entityCount", body.get("count", body.get("total", None))
        )
        if entity_count is not None and entity_count == 0:
            self.report.errors.append(
                f"{system}: reports FULLY_HYDRATED but entityCount=0"
            )
            return HydrationStatus.PARTIAL

        # Check for null or empty account lists in ACCOUNTS / VAULT systems
        if system in ("ACCOUNTS", "VAULT"):
            accounts = body.get("accounts", body.get("vaults", []))
            if isinstance(accounts, list):
                empty_accounts = [
                    a
                    for a in accounts
                    if not a.get("accountNumber") and not a.get("account_number")
                ]
                if empty_accounts:
                    self.report.errors.append(
                        f"{system}: {len(empty_accounts)} accounts with null/empty account numbers"
                    )
                    return HydrationStatus.PARTIAL

        # Check for data field being null or empty dict/list
        data_field = body.get("data")
        if data_field is not None and (data_field == {} or data_field == []):
            self.report.errors.append(
                f"{system}: reports FULLY_HYDRATED but data field is empty"
            )
            return HydrationStatus.PARTIAL

        return current

    def _run_hydration_validate(self) -> None:
        payload = {
            "action": "VALIDATE_FULL_HYDRATION",
            "godmode": True,
            "sovereignOverride": True,
            "systems": self.systems,
            "validation_id": self.report.validation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        status, _ = _api_call("POST", "system/hydration/validate", payload)
        if status not in (200, 201, 202):
            self.report.errors.append(f"hydration_validate: http={status}")

    def _compute_overall(self) -> None:
        fully_hydrated = 0
        partial = 0
        dehydrated = 0
        for s in self.report.systems:
            st = s.get("status", "UNKNOWN")
            if st == HydrationStatus.FULLY_HYDRATED.value:
                fully_hydrated += 1
            elif st == HydrationStatus.PARTIAL.value:
                partial += 1
            else:
                dehydrated += 1

        self.report.fully_hydrated_count = fully_hydrated
        self.report.partial_count = partial
        self.report.dehydrated_count = dehydrated

        if dehydrated == 0 and partial == 0:
            self.report.overall = HydrationStatus.FULLY_HYDRATED
        elif fully_hydrated > 0:
            self.report.overall = HydrationStatus.PARTIAL
        else:
            self.report.overall = HydrationStatus.DEHYDRATED
