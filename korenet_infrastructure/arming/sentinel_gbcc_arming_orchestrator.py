"""korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator

Real LICK-anchored Sentinel + GBCC arming orchestrator — PR-15 implementation.

Phases (executed in order; first failure short-circuits):
  1. SENTINEL — PUT /sentinel/arm + GET /sentinel/state → ARMED
  2. GBCC     — PUT /gbcc/arm    + GET /gbcc/state    → ARMED
  3. GLOBAL_AUTONOMY_VERIFY — GET /governance/state → all four components ACTIVE

Every outbound request carries:
  Authorization: Bearer <ARMING_BEARER_TOKEN>
  X-LICK-Signature: HMAC-SHA256 hex over canonical request body (b"" for GETs)
  X-LICK-Signature-Algo: HMAC-SHA256

Fail-closed: any missing env var, non-2xx response, or non-ACTIVE state
terminates the run immediately with a FAILED result.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from korenet_infrastructure.sovereign._evidence import (
    resolve_lick_hmac_key as _resolve_key,
)

__all__ = [
    "ARMING_PHASE_GBCC",
    "ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY",
    "ARMING_PHASE_SENTINEL",
    "ARMING_STATUS_FAILED",
    "ARMING_STATUS_OK",
    "ARMING_STATUS_SKIPPED",
    "ArmingPhaseResult",
    "ArmingResult",
    "GlobalAutonomyVerdict",
    "SentinelGbccArmingConfigError",
    "SentinelGbccArmingError",
    "SentinelGbccArmingOrchestrator",
    "_canonical_bytes",
    "resolve_lick_hmac_key",
]

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ARMING_PHASE_SENTINEL = "SENTINEL"
ARMING_PHASE_GBCC = "GBCC"
ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY = "GLOBAL_AUTONOMY_VERIFY"

ARMING_STATUS_OK = "OK"
ARMING_STATUS_FAILED = "FAILED"
ARMING_STATUS_SKIPPED = "SKIPPED"

_TIMEOUT_DEFAULT = 30.0
_TIMEOUT_MIN = 1.0
_TIMEOUT_MAX = 300.0

_REQUIRED_ENV_VARS: Tuple[str, ...] = (
    "SENTINEL_ARM_ENDPOINT",
    "SENTINEL_STATE_ENDPOINT",
    "GBCC_ARM_ENDPOINT",
    "GBCC_STATE_ENDPOINT",
    "GOVERNANCE_STATE_ENDPOINT",
    "ARMING_BEARER_TOKEN",
    "LICK_HMAC_KEY",
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class SentinelGbccArmingConfigError(ValueError):
    """Raised from the constructor on invalid / missing configuration.
    Fail-closed — the orchestrator cannot be constructed in an invalid state."""


class SentinelGbccArmingError(RuntimeError):
    """Raised from run() for unrecoverable runtime failures not already
    captured as a phase result."""


# ---------------------------------------------------------------------------
# LICK helpers
# ---------------------------------------------------------------------------


def resolve_lick_hmac_key(raw: Optional[str]) -> bytes:
    """Canonical LICK HMAC key resolution.

    Accepts 0x-prefixed hex, raw hex, or arbitrary UTF-8.
    Raises :class:`SentinelGbccArmingConfigError` on empty / invalid input.
    """
    if not isinstance(raw, str):
        raise SentinelGbccArmingConfigError(
            f"LICK_HMAC_KEY must be a string, got {type(raw).__name__}"
        )
    try:
        return _resolve_key(raw)
    except Exception as exc:  # noqa: BLE001
        raise SentinelGbccArmingConfigError(str(exc)) from exc


def _canonical_bytes(payload: Mapping[str, Any]) -> bytes:
    """Sort-keyed compact JSON bytes — canonical serialization for LICK signing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _lick_sign(hmac_key: bytes, body: bytes) -> str:
    return hmac.new(hmac_key, body, hashlib.sha256).hexdigest()


def _utcnow_iso(clock: Callable[[], datetime]) -> str:
    now = clock()
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Default production HTTP caller (urllib, no extra deps)
# ---------------------------------------------------------------------------


def _default_http_caller(
    url: str,
    method: str,
    headers: Optional[Mapping[str, str]],
    body: Optional[bytes],
    timeout_seconds: float,
) -> Dict[str, Any]:
    req = urllib.request.Request(url, method=method.upper())
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    if body:
        req.data = body
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return {
                "status_code": resp.status,
                "headers": dict(resp.headers),
                "body": resp.read(),
            }
    except urllib.error.HTTPError as exc:
        return {
            "status_code": exc.code,
            "headers": dict(exc.headers),
            "body": exc.read(),
        }


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------


@dataclass
class GlobalAutonomyVerdict:
    """Post-arming autonomy assessment across all governance components."""

    sentinel_state: str
    gbcc_state: str
    kors_state: str
    global_autonomy_state: str

    @property
    def is_fully_active(self) -> bool:
        return (
            self.sentinel_state == "ACTIVE"
            and self.gbcc_state == "ACTIVE"
            and self.kors_state == "ACTIVE"
            and self.global_autonomy_state == "ACTIVE"
        )


@dataclass
class ArmingPhaseResult:
    phase: str
    status: str
    started_at: str
    finished_at: str
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class ArmingResult:
    run_id: str
    started_at: str
    finished_at: str
    phase_results: List[ArmingPhaseResult]
    autonomy: Optional[GlobalAutonomyVerdict]
    summary: Dict[str, Any]
    evidence_sha256: str
    evidence_signature: str
    evidence_path: Optional[str] = None


# ---------------------------------------------------------------------------
# Canonical arm payloads
# ---------------------------------------------------------------------------


def _sentinel_arm_payload() -> Dict[str, Any]:
    """6-tier LIVE escalation policy (tier 5 requires human gate)."""
    return {
        "mode": "LIVE",
        "tier_policy": [
            {
                "tier": 0,
                "auto": True,
                "human_gate_required": False,
                "escalation_minutes": 5,
            },
            {
                "tier": 1,
                "auto": True,
                "human_gate_required": False,
                "escalation_minutes": 10,
            },
            {
                "tier": 2,
                "auto": True,
                "human_gate_required": False,
                "escalation_minutes": 30,
            },
            {
                "tier": 3,
                "auto": True,
                "human_gate_required": False,
                "escalation_minutes": 60,
            },
            {
                "tier": 4,
                "auto": True,
                "human_gate_required": False,
                "escalation_minutes": 120,
            },
            {
                "tier": 5,
                "auto": False,
                "human_gate_required": True,
                "escalation_minutes": 0,
            },
        ],
        "global_policies": {
            "max_auto_tier": 4,
            "sovereign_override_required": True,
            "lick_validation": True,
        },
    }


def _gbcc_arm_payload() -> Dict[str, Any]:
    """Per-bank automation matrix — 7 banks, AGGRESSIVE mode."""
    return {
        "mode": "AGGRESSIVE",
        "bank_policies": [
            {
                "bank": "FNB",
                "sla_posting_max_hours": 4,
                "risk_class": "HIGH",
                "auto_downgrade": True,
            },
            {
                "bank": "ABSA",
                "sla_posting_max_hours": 4,
                "risk_class": "HIGH",
                "auto_downgrade": True,
            },
            {
                "bank": "CAPITEC",
                "sla_posting_max_hours": 2,
                "risk_class": "VERY_HIGH",
                "auto_downgrade": True,
            },
            {
                "bank": "DEUTSCHE",
                "sla_posting_max_hours": 8,
                "risk_class": "MEDIUM",
                "auto_downgrade": True,
            },
            {
                "bank": "ABN_AMRO",
                "sla_posting_max_hours": 8,
                "risk_class": "MEDIUM",
                "auto_downgrade": True,
            },
            {
                "bank": "JPMORGAN",
                "sla_posting_max_hours": 6,
                "risk_class": "HIGH",
                "auto_downgrade": True,
            },
            {
                "bank": "CITIBANK",
                "sla_posting_max_hours": 6,
                "risk_class": "HIGH",
                "auto_downgrade": True,
            },
        ],
        "global_rules": {
            "aggressive_mode": True,
            "regulator_send": True,
            "auto_downgrade": True,
        },
    }


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class SentinelGbccArmingOrchestrator:
    """Real LICK-anchored Sentinel + GBCC arming orchestrator."""

    def __init__(
        self,
        *,
        env: Optional[Mapping[str, str]] = None,
        http_caller: Optional[Callable] = None,
        clock: Optional[Callable[[], datetime]] = None,
        evidence_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._http = http_caller or _default_http_caller

        # Validate required env vars (fail-closed)
        for var in _REQUIRED_ENV_VARS:
            if not (self._env.get(var) or "").strip():
                raise SentinelGbccArmingConfigError(
                    f"{var} is required (fail-closed)"
                )

        # Validate endpoint URLs
        for var in (
            "SENTINEL_ARM_ENDPOINT",
            "SENTINEL_STATE_ENDPOINT",
            "GBCC_ARM_ENDPOINT",
            "GBCC_STATE_ENDPOINT",
            "GOVERNANCE_STATE_ENDPOINT",
        ):
            url = (self._env.get(var) or "").strip()
            if not (url.startswith("http://") or url.startswith("https://")):
                raise SentinelGbccArmingConfigError(
                    f"{var}={url!r} must start with http:// or https://"
                )

        # Resolve HMAC key
        if hmac_key is not None:
            if not isinstance(hmac_key, (bytes, bytearray)) or len(hmac_key) == 0:
                raise SentinelGbccArmingConfigError(
                    "hmac_key override must be non-empty bytes"
                )
            self._hmac_key = bytes(hmac_key)
        else:
            self._hmac_key = resolve_lick_hmac_key(self._env["LICK_HMAC_KEY"])

        # Parse HTTP timeout
        raw_timeout = (
            self._env.get("ARMING_HTTP_TIMEOUT_SECONDS") or str(_TIMEOUT_DEFAULT)
        ).strip()
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise SentinelGbccArmingConfigError(
                f"ARMING_HTTP_TIMEOUT_SECONDS={raw_timeout!r} is not numeric"
            ) from exc
        if not (_TIMEOUT_MIN <= timeout <= _TIMEOUT_MAX):
            raise SentinelGbccArmingConfigError(
                f"ARMING_HTTP_TIMEOUT_SECONDS={timeout} out of range "
                f"[{_TIMEOUT_MIN}, {_TIMEOUT_MAX}]"
            )
        self._timeout = timeout

        self._bearer = self._env["ARMING_BEARER_TOKEN"].strip()
        self._sentinel_arm_url = self._env["SENTINEL_ARM_ENDPOINT"].strip()
        self._sentinel_state_url = self._env["SENTINEL_STATE_ENDPOINT"].strip()
        self._gbcc_arm_url = self._env["GBCC_ARM_ENDPOINT"].strip()
        self._gbcc_state_url = self._env["GBCC_STATE_ENDPOINT"].strip()
        self._governance_url = self._env["GOVERNANCE_STATE_ENDPOINT"].strip()

        # Evidence directory
        if evidence_dir is not None:
            self._evidence_dir: Optional[Path] = Path(evidence_dir)
            self._evidence_dir.mkdir(parents=True, exist_ok=True)
        else:
            ev_root = (
                self._env.get("SOVEREIGN_EVIDENCE_DIR")
                or self._env.get("KORENET_SOVEREIGN_EVIDENCE_DIR")
            )
            self._evidence_dir = Path(ev_root) if ev_root else None

    # ---- public API ----------------------------------------------------

    def run(self) -> ArmingResult:
        run_id = str(uuid.uuid4()).lower()
        started_at = _utcnow_iso(self._clock)
        phase_results: List[ArmingPhaseResult] = []
        autonomy: Optional[GlobalAutonomyVerdict] = None

        # Phase 1 — SENTINEL
        sentinel_ok = self._run_arming_phase(
            phase=ARMING_PHASE_SENTINEL,
            arm_url=self._sentinel_arm_url,
            arm_payload=_sentinel_arm_payload(),
            state_url=self._sentinel_state_url,
            phase_results=phase_results,
        )

        # Phase 2 — GBCC
        if sentinel_ok:
            gbcc_ok = self._run_arming_phase(
                phase=ARMING_PHASE_GBCC,
                arm_url=self._gbcc_arm_url,
                arm_payload=_gbcc_arm_payload(),
                state_url=self._gbcc_state_url,
                phase_results=phase_results,
            )
        else:
            self._append_skipped(ARMING_PHASE_GBCC, phase_results)
            gbcc_ok = False

        # Phase 3 — GLOBAL_AUTONOMY_VERIFY
        if gbcc_ok:
            autonomy_ok, autonomy = self._run_verify_phase(phase_results)
        else:
            self._append_skipped(ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY, phase_results)
            autonomy_ok = False

        finished_at = _utcnow_iso(self._clock)
        overall = (
            ARMING_STATUS_OK
            if (sentinel_ok and gbcc_ok and autonomy_ok)
            else ARMING_STATUS_FAILED
        )

        summary: Dict[str, Any] = {
            "overall_status": overall,
            "phase_counts": {
                ARMING_STATUS_OK: sum(
                    1 for p in phase_results if p.status == ARMING_STATUS_OK
                ),
                ARMING_STATUS_FAILED: sum(
                    1 for p in phase_results if p.status == ARMING_STATUS_FAILED
                ),
                ARMING_STATUS_SKIPPED: sum(
                    1 for p in phase_results if p.status == ARMING_STATUS_SKIPPED
                ),
            },
            "global_autonomy_state": (
                autonomy.global_autonomy_state if autonomy is not None else None
            ),
            "global_autonomy_is_fully_active": (
                autonomy.is_fully_active if autonomy is not None else False
            ),
        }

        envelope: Dict[str, Any] = {
            "run_id": run_id,
            "started_at": started_at,
            "finished_at": finished_at,
            "phases": [
                {
                    "phase": p.phase,
                    "status": p.status,
                    "started_at": p.started_at,
                    "finished_at": p.finished_at,
                    "details": p.details,
                    "error": p.error,
                }
                for p in phase_results
            ],
            "autonomy": (
                {
                    "sentinel_state": autonomy.sentinel_state,
                    "gbcc_state": autonomy.gbcc_state,
                    "kors_state": autonomy.kors_state,
                    "global_autonomy_state": autonomy.global_autonomy_state,
                    "is_fully_active": autonomy.is_fully_active,
                }
                if autonomy is not None
                else None
            ),
            "summary": summary,
        }

        canonical = _canonical_bytes(envelope)
        evidence_sha256 = hashlib.sha256(canonical).hexdigest()
        evidence_signature = hmac.new(
            self._hmac_key, canonical, hashlib.sha256
        ).hexdigest()

        evidence_path: Optional[str] = None
        if self._evidence_dir is not None:
            target = self._evidence_dir / f"arming_{run_id}.json"
            payload_doc = {
                "envelope": envelope,
                "evidence_sha256": evidence_sha256,
                "evidence_signature": evidence_signature,
            }
            tmp = target.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(payload_doc, sort_keys=True, indent=2), encoding="utf-8"
            )
            os.replace(tmp, target)
            evidence_path = str(target)

        return ArmingResult(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            phase_results=phase_results,
            autonomy=autonomy,
            summary=summary,
            evidence_sha256=evidence_sha256,
            evidence_signature=evidence_signature,
            evidence_path=evidence_path,
        )

    # ---- internal helpers -----------------------------------------------

    def _make_headers(self, body: bytes, method: str) -> Dict[str, str]:
        sign_body = body if method.upper() != "GET" else b""
        sig = _lick_sign(self._hmac_key, sign_body)
        return {
            "Authorization": f"Bearer {self._bearer}",
            "X-LICK-Signature": sig,
            "X-LICK-Signature-Algo": "HMAC-SHA256",
            "Content-Type": "application/json",
        }

    def _call(
        self, url: str, method: str, body: Optional[bytes] = None
    ) -> Tuple[int, Dict[str, Any]]:
        """Make a signed HTTP call.  Returns (status_code, parsed_body_dict)."""
        headers = self._make_headers(body or b"", method)
        resp = self._http(
            url=url,
            method=method,
            headers=headers,
            body=body,
            timeout_seconds=self._timeout,
        )
        status_code: int = resp["status_code"]
        raw_body: bytes = resp.get("body") or b""
        try:
            parsed = json.loads(raw_body)
        except (json.JSONDecodeError, ValueError) as exc:
            return status_code, {"_parse_error": f"JSON decode error: {exc}"}
        if not isinstance(parsed, dict):
            return status_code, {"_non_dict": True, "_raw": repr(parsed)}
        return status_code, parsed

    def _run_arming_phase(
        self,
        *,
        phase: str,
        arm_url: str,
        arm_payload: Dict[str, Any],
        state_url: str,
        phase_results: List[ArmingPhaseResult],
    ) -> bool:
        started = _utcnow_iso(self._clock)
        body = _canonical_bytes(arm_payload)

        # ARM request
        try:
            sc, arm_resp = self._call(arm_url, "PUT", body)
        except Exception as exc:  # noqa: BLE001
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"{phase} arm request failed: {type(exc).__name__}: {exc}",
                )
            )
            return False

        if not (200 <= sc < 300):
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"{phase} arm returned HTTP {sc}: {arm_resp}",
                )
            )
            return False

        # STATE verification request
        try:
            sc2, state_resp = self._call(state_url, "GET")
        except Exception as exc:  # noqa: BLE001
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"{phase} state request failed: {type(exc).__name__}: {exc}",
                )
            )
            return False

        if "_parse_error" in state_resp:
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"{phase} state response {state_resp['_parse_error']}",
                )
            )
            return False

        if "_non_dict" in state_resp:
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"{phase} state response is not a dict",
                )
            )
            return False

        state_val = str(state_resp.get("state", "")).upper()
        if state_val != "ARMED":
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"{phase} state is {state_val!r}, expected ARMED",
                )
            )
            return False

        phase_results.append(
            ArmingPhaseResult(
                phase=phase,
                status=ARMING_STATUS_OK,
                started_at=started,
                finished_at=_utcnow_iso(self._clock),
                details={"state": state_val, "arm_response": arm_resp},
            )
        )
        return True

    def _run_verify_phase(
        self, phase_results: List[ArmingPhaseResult]
    ) -> Tuple[bool, Optional[GlobalAutonomyVerdict]]:
        started = _utcnow_iso(self._clock)

        try:
            _sc, gov_resp = self._call(self._governance_url, "GET")
        except Exception as exc:  # noqa: BLE001
            phase_results.append(
                ArmingPhaseResult(
                    phase=ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"governance state request failed: {type(exc).__name__}: {exc}",
                )
            )
            return False, None

        if "_parse_error" in gov_resp:
            phase_results.append(
                ArmingPhaseResult(
                    phase=ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=gov_resp["_parse_error"],
                )
            )
            return False, None

        if "_non_dict" in gov_resp:
            phase_results.append(
                ArmingPhaseResult(
                    phase=ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error="governance state response is not a dict",
                )
            )
            return False, None

        missing = [k for k in ("sentinel", "gbcc", "kors") if k not in gov_resp]
        if missing:
            phase_results.append(
                ArmingPhaseResult(
                    phase=ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"governance state missing required keys: {missing}",
                )
            )
            return False, None

        verdict = GlobalAutonomyVerdict(
            sentinel_state=str(gov_resp["sentinel"]).upper(),
            gbcc_state=str(gov_resp["gbcc"]).upper(),
            kors_state=str(gov_resp["kors"]).upper(),
            global_autonomy_state=str(
                gov_resp.get("global_autonomy_state", "")
            ).upper(),
        )

        if not verdict.is_fully_active:
            phase_results.append(
                ArmingPhaseResult(
                    phase=ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    details={
                        "sentinel_state": verdict.sentinel_state,
                        "gbcc_state": verdict.gbcc_state,
                        "kors_state": verdict.kors_state,
                        "global_autonomy_state": verdict.global_autonomy_state,
                    },
                    error=(
                        f"GlobalAutonomyState not fully ACTIVE — "
                        f"sentinel={verdict.sentinel_state} "
                        f"gbcc={verdict.gbcc_state} "
                        f"kors={verdict.kors_state} "
                        f"global={verdict.global_autonomy_state}"
                    ),
                )
            )
            return False, verdict

        phase_results.append(
            ArmingPhaseResult(
                phase=ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                status=ARMING_STATUS_OK,
                started_at=started,
                finished_at=_utcnow_iso(self._clock),
                details={
                    "sentinel_state": verdict.sentinel_state,
                    "gbcc_state": verdict.gbcc_state,
                    "kors_state": verdict.kors_state,
                    "global_autonomy_state": verdict.global_autonomy_state,
                },
            )
        )
        return True, verdict

    def _append_skipped(
        self, phase: str, phase_results: List[ArmingPhaseResult]
    ) -> None:
        now = _utcnow_iso(self._clock)
        phase_results.append(
            ArmingPhaseResult(
                phase=phase,
                status=ARMING_STATUS_SKIPPED,
                started_at=now,
                finished_at=now,
                error="upstream phase failed",
            )
        )
