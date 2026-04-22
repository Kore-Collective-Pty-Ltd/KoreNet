"""Sentinel + GBCC arming orchestrator — PR-15.

Final arming step of the sovereign genesis program.  After the sovereign
cloud has been deployed (PR-14) and the master genesis orchestrator has
committed the genesis chain (PR-2..5), this orchestrator:

1.  **Arms Sentinel** (PUT ``/sentinel/arm`` with the LIVE 6-tier
    escalation policy — OBSERVATION → TECHNICAL_NUDGE → OPERATIONS →
    COMPLIANCE → EXECUTIVE → REGULATORY) and verifies the state API
    reports ``ARMED``.
2.  **Arms GBCC** (PUT ``/gbcc/arm`` with the per-bank automation matrix
    — FNB/ABSA/CAPITEC/DEUTSCHE/ABN/JPM/CITI) and verifies the state API
    reports ``ARMED``.
3.  **Verifies GlobalAutonomyState** via the governance API — all of
    ``sentinel``, ``gbcc``, ``kors`` must be ``ACTIVE`` and
    ``global_autonomy_state`` must be ``ACTIVE``.

The module is stdlib-only.  All HTTP is dependency-injected so the
pipeline is fully unit-testable without internet or live KoreNet APIs.
Configuration is fail-closed — any missing env var or unexpected remote
state halts the pipeline before later phases run.  Evidence is
canonicalised (``sort_keys=True``, compact separators), hashed with
SHA-256 and HMAC-signed with ``LICK_HMAC_KEY`` byte-identical to every
other orchestrator in the program (PR-10..PR-14).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import ssl
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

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
    "resolve_lick_hmac_key",
]


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


ARMING_PHASE_SENTINEL = "SENTINEL_ARM"
ARMING_PHASE_GBCC = "GBCC_ARM"
ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY = "GLOBAL_AUTONOMY_VERIFY"

ARMING_STATUS_OK = "OK"
ARMING_STATUS_FAILED = "FAILED"
ARMING_STATUS_SKIPPED = "SKIPPED"

_PHASES_IN_ORDER: Tuple[str, ...] = (
    ARMING_PHASE_SENTINEL,
    ARMING_PHASE_GBCC,
    ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
)

# GlobalAutonomyState contract (per Bryan's knowledge note — all three
# governance systems must be ARMED/ACTIVE and the global state must be
# ACTIVE for the Go-Live pipeline to complete successfully).
_REQUIRED_GOVERNANCE_KEYS: Tuple[str, ...] = ("sentinel", "gbcc", "kors")
_REQUIRED_COMPONENT_STATE: str = "ACTIVE"
_REQUIRED_GLOBAL_AUTONOMY_STATE: str = "ACTIVE"

# Sentinel 6-tier escalation policy (per knowledge note 87346aaef4).
_SENTINEL_TIER_POLICY: Tuple[Dict[str, Any], ...] = (
    {"tier": 0, "name": "OBSERVATION", "sla_hours": 24, "auto": True},
    {"tier": 1, "name": "TECHNICAL_NUDGE", "sla_hours": 48, "auto": True},
    {"tier": 2, "name": "OPERATIONS_ESCALATION", "sla_hours": 72, "auto": True},
    {"tier": 3, "name": "COMPLIANCE_NOTICE", "sla_hours": 120, "auto": True},
    {"tier": 4, "name": "EXECUTIVE_NOTICE", "sla_hours": 168, "auto": True},
    {
        "tier": 5,
        "name": "REGULATORY_READINESS",
        "sla_hours": None,
        "auto": False,
        "human_gate_required": True,
    },
)

# GBCC per-bank automation matrix (per knowledge note c54e813f56).
_GBCC_BANK_POLICY: Tuple[Dict[str, Any], ...] = (
    {
        "bank": "FNB",
        "country": "ZA",
        "risk_class": "HIGH",
        "sla_posting_max_hours": 6,
        "early_escalation": True,
    },
    {
        "bank": "ABSA",
        "country": "ZA",
        "risk_class": "MEDIUM",
        "sla_posting_max_hours": 24,
        "early_escalation": False,
    },
    {
        "bank": "CAPITEC",
        "country": "ZA",
        "risk_class": "VERY_HIGH",
        "sla_posting_max_hours": 2,
        "early_escalation": True,
    },
    {
        "bank": "DEUTSCHE",
        "country": "DE",
        "risk_class": "MEDIUM_LOW",
        "sla_posting_max_hours": 24,
        "early_escalation": False,
    },
    {
        "bank": "ABN_AMRO",
        "country": "NL",
        "risk_class": "LOW",
        "sla_posting_max_hours": 36,
        "early_escalation": False,
    },
    {
        "bank": "JPMORGAN",
        "country": "US",
        "risk_class": "MEDIUM",
        "sla_posting_max_hours": 6,
        "early_escalation": True,
    },
    {
        "bank": "CITIBANK",
        "country": "US",
        "risk_class": "HIGH",
        "sla_posting_max_hours": 24,
        "early_escalation": False,
    },
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class SentinelGbccArmingError(RuntimeError):
    """Raised when a side-effecting arming call fails at runtime."""


class SentinelGbccArmingConfigError(SentinelGbccArmingError):
    """Raised from the constructor when fail-closed validation rejects
    the supplied configuration.  Inherits from
    :class:`SentinelGbccArmingError` so callers can catch one type."""


# ---------------------------------------------------------------------------
# LICK key resolver — byte-identical to PR-10..PR-14
# ---------------------------------------------------------------------------


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Resolve ``LICK_HMAC_KEY`` string into raw HMAC key bytes.

    Order: ``0x``-hex → raw hex → UTF-8 fallback.  Identical to the
    implementation re-exported by every other orchestrator in the
    program so that cross-module signature verification is valid.
    """

    if not isinstance(raw, str):
        raise SentinelGbccArmingConfigError("LICK_HMAC_KEY must be a string")
    stripped = raw.strip()
    if not stripped:
        raise SentinelGbccArmingConfigError("LICK_HMAC_KEY must not be empty")
    if stripped.lower().startswith("0x"):
        try:
            return bytes.fromhex(stripped[2:])
        except ValueError as exc:
            raise SentinelGbccArmingConfigError(
                f"LICK_HMAC_KEY has 0x prefix but is not valid hex: {exc}"
            ) from exc
    if len(stripped) % 2 == 0:
        try:
            return bytes.fromhex(stripped)
        except ValueError:
            return stripped.encode("utf-8")
    return stripped.encode("utf-8")


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------


@dataclass
class ArmingPhaseResult:
    phase: str
    status: str
    started_at: str
    finished_at: str
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class GlobalAutonomyVerdict:
    sentinel_state: str
    gbcc_state: str
    kors_state: str
    global_autonomy_state: str

    @property
    def is_fully_active(self) -> bool:
        return (
            self.sentinel_state == _REQUIRED_COMPONENT_STATE
            and self.gbcc_state == _REQUIRED_COMPONENT_STATE
            and self.kors_state == _REQUIRED_COMPONENT_STATE
            and self.global_autonomy_state == _REQUIRED_GLOBAL_AUTONOMY_STATE
        )


@dataclass
class ArmingResult:
    run_id: str
    started_at: str
    finished_at: str
    phase_results: List[ArmingPhaseResult]
    summary: Dict[str, Any]
    autonomy: Optional[GlobalAutonomyVerdict]
    evidence_sha256: str
    evidence_signature: str
    evidence_path: Optional[str] = None


# ---------------------------------------------------------------------------
# HTTP caller (injectable)
# ---------------------------------------------------------------------------


HttpCaller = Callable[
    [str, str, Optional[Mapping[str, str]], Optional[bytes], float], Dict[str, Any]
]


def _default_http_caller(
    url: str,
    method: str,
    headers: Optional[Mapping[str, str]],
    body: Optional[bytes],
    timeout_seconds: float,
) -> Dict[str, Any]:
    request = urllib.request.Request(url=url, data=body, method=method)
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(
            request, timeout=timeout_seconds, context=ctx
        ) as resp:
            return {
                "status_code": resp.status,
                "headers": dict(resp.headers.items()),
                "body": resp.read(),
            }
    except urllib.error.HTTPError as exc:
        return {
            "status_code": exc.code,
            "headers": dict(exc.headers.items()) if exc.headers else {},
            "body": exc.read() if hasattr(exc, "read") else b"",
        }


# ---------------------------------------------------------------------------
# Canonical helpers
# ---------------------------------------------------------------------------


def _canonical_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _utcnow_iso(clock: Callable[[], datetime]) -> str:
    now = clock()
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class SentinelGbccArmingOrchestrator:
    """Fail-closed Sentinel + GBCC arming + GlobalAutonomyState verifier."""

    def __init__(
        self,
        *,
        env: Optional[Mapping[str, str]] = None,
        http_caller: Optional[HttpCaller] = None,
        clock: Optional[Callable[[], datetime]] = None,
        evidence_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
        http_timeout_seconds: Optional[float] = None,
    ) -> None:
        self._env = dict(env) if env is not None else dict(os.environ)
        self._http = http_caller or _default_http_caller
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        self.sentinel_endpoint = self._require_env("SENTINEL_ARM_ENDPOINT", url=True)
        self.sentinel_state_endpoint = self._require_env(
            "SENTINEL_STATE_ENDPOINT", url=True
        )
        self.gbcc_endpoint = self._require_env("GBCC_ARM_ENDPOINT", url=True)
        self.gbcc_state_endpoint = self._require_env("GBCC_STATE_ENDPOINT", url=True)
        self.governance_endpoint = self._require_env(
            "GOVERNANCE_STATE_ENDPOINT", url=True
        )
        self.arming_token = self._require_env("ARMING_BEARER_TOKEN")

        if hmac_key is not None:
            if not isinstance(hmac_key, (bytes, bytearray)) or len(hmac_key) == 0:
                raise SentinelGbccArmingConfigError(
                    "hmac_key override must be non-empty bytes"
                )
            self._hmac_key = bytes(hmac_key)
        else:
            self._hmac_key = resolve_lick_hmac_key(self._require_env("LICK_HMAC_KEY"))

        if http_timeout_seconds is not None:
            self._http_timeout_seconds = float(http_timeout_seconds)
        else:
            raw = self._env.get("ARMING_HTTP_TIMEOUT_SECONDS", "15").strip()
            try:
                self._http_timeout_seconds = float(raw)
            except ValueError as exc:
                raise SentinelGbccArmingConfigError(
                    f"ARMING_HTTP_TIMEOUT_SECONDS must be numeric, got {raw!r}"
                ) from exc
        if not 0 < self._http_timeout_seconds <= 120:
            raise SentinelGbccArmingConfigError(
                "ARMING_HTTP_TIMEOUT_SECONDS out of range (0, 120]"
            )

        self._evidence_dir = Path(evidence_dir) if evidence_dir is not None else None
        if self._evidence_dir is not None:
            self._evidence_dir.mkdir(parents=True, exist_ok=True)

    # ---- env helpers --------------------------------------------------

    def _require_env(self, key: str, *, url: bool = False) -> str:
        value = self._env.get(key, "").strip()
        if not value:
            raise SentinelGbccArmingConfigError(f"{key} is required")
        if url and not (value.startswith("https://") or value.startswith("http://")):
            raise SentinelGbccArmingConfigError(
                f"{key} must be an http(s) URL, got {value!r}"
            )
        return value

    # ---- public API ---------------------------------------------------

    def run(self) -> ArmingResult:
        run_id = str(uuid.uuid4()).lower()
        started_at = _utcnow_iso(self._clock)
        phase_results: List[ArmingPhaseResult] = []
        autonomy: Optional[GlobalAutonomyVerdict] = None

        sentinel_ok = self._run_phase(
            ARMING_PHASE_SENTINEL, self._phase_sentinel, phase_results
        )
        if sentinel_ok:
            gbcc_ok = self._run_phase(
                ARMING_PHASE_GBCC, self._phase_gbcc, phase_results
            )
        else:
            gbcc_ok = False
            self._append_skipped(ARMING_PHASE_GBCC, phase_results)

        if sentinel_ok and gbcc_ok:
            verify_ok, autonomy = self._run_phase_with_payload(
                ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
                self._phase_verify,
                phase_results,
            )
        else:
            verify_ok = False
            self._append_skipped(ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY, phase_results)

        finished_at = _utcnow_iso(self._clock)
        overall_status = (
            ARMING_STATUS_OK
            if (sentinel_ok and gbcc_ok and verify_ok)
            else ARMING_STATUS_FAILED
        )
        summary = {
            "overall_status": overall_status,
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
            "sentinel_endpoint": self.sentinel_endpoint,
            "gbcc_endpoint": self.gbcc_endpoint,
            "governance_endpoint": self.governance_endpoint,
        }

        envelope = {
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
            payload = {
                "envelope": envelope,
                "evidence_sha256": evidence_sha256,
                "evidence_signature": evidence_signature,
            }
            tmp = target.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8"
            )
            os.replace(tmp, target)
            evidence_path = str(target)

        return ArmingResult(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            phase_results=phase_results,
            summary=summary,
            autonomy=autonomy,
            evidence_sha256=evidence_sha256,
            evidence_signature=evidence_signature,
            evidence_path=evidence_path,
        )

    # ---- phase runners ------------------------------------------------

    def _run_phase(
        self,
        phase: str,
        fn: Callable[[], Dict[str, Any]],
        phase_results: List[ArmingPhaseResult],
    ) -> bool:
        started = _utcnow_iso(self._clock)
        try:
            details = fn()
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_OK,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    details=details,
                )
            )
            return True
        except SentinelGbccArmingError as exc:
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=str(exc),
                )
            )
            return False
        except Exception as exc:  # noqa: BLE001 — isolate per-phase faults
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"unhandled {type(exc).__name__}: {exc}",
                )
            )
            return False

    def _run_phase_with_payload(
        self,
        phase: str,
        fn: Callable[[], Tuple[Dict[str, Any], GlobalAutonomyVerdict]],
        phase_results: List[ArmingPhaseResult],
    ) -> Tuple[bool, Optional[GlobalAutonomyVerdict]]:
        started = _utcnow_iso(self._clock)
        try:
            details, verdict = fn()
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_OK,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    details=details,
                )
            )
            return True, verdict
        except SentinelGbccArmingError as exc:
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=str(exc),
                )
            )
            return False, None
        except Exception as exc:  # noqa: BLE001
            phase_results.append(
                ArmingPhaseResult(
                    phase=phase,
                    status=ARMING_STATUS_FAILED,
                    started_at=started,
                    finished_at=_utcnow_iso(self._clock),
                    error=f"unhandled {type(exc).__name__}: {exc}",
                )
            )
            return False, None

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

    # ---- concrete phases ----------------------------------------------

    def _phase_sentinel(self) -> Dict[str, Any]:
        body = {
            "mode": "LIVE",
            "tier_policy": list(_SENTINEL_TIER_POLICY),
            "global_policies": {
                "no_silent_failures": True,
                "escalation_monotonic": True,
                "evidence_required": True,
                "accuse_never": True,
                "record_always": True,
            },
        }
        self._signed_put(self.sentinel_endpoint, body, "sentinel arm")
        state = self._signed_get(self.sentinel_state_endpoint, "sentinel state")
        arm_state = str(state.get("state", "")).upper()
        if arm_state != "ARMED":
            raise SentinelGbccArmingError(
                f"sentinel state != ARMED after arming: {state}"
            )
        return {
            "armed_tiers": len(_SENTINEL_TIER_POLICY),
            "observed_state": arm_state,
            "mode": state.get("mode"),
        }

    def _phase_gbcc(self) -> Dict[str, Any]:
        body = {
            "mode": "AGGRESSIVE",
            "bank_policies": list(_GBCC_BANK_POLICY),
            "global_rules": {
                "auto_downgrade_on_behavior_index_breach": True,
                "auto_regulator_send_on_2_breaches_30d": True,
                "skip_notice_phase_when_aggressive": True,
            },
        }
        self._signed_put(self.gbcc_endpoint, body, "gbcc arm")
        state = self._signed_get(self.gbcc_state_endpoint, "gbcc state")
        arm_state = str(state.get("state", "")).upper()
        if arm_state != "ARMED":
            raise SentinelGbccArmingError(f"gbcc state != ARMED after arming: {state}")
        return {
            "armed_banks": [p["bank"] for p in _GBCC_BANK_POLICY],
            "observed_state": arm_state,
            "mode": state.get("mode"),
        }

    def _phase_verify(self) -> Tuple[Dict[str, Any], GlobalAutonomyVerdict]:
        state = self._signed_get(self.governance_endpoint, "governance state")
        missing = [k for k in _REQUIRED_GOVERNANCE_KEYS if k not in state]
        if missing:
            raise SentinelGbccArmingError(f"governance state missing keys: {missing}")
        verdict = GlobalAutonomyVerdict(
            sentinel_state=str(state["sentinel"]).upper(),
            gbcc_state=str(state["gbcc"]).upper(),
            kors_state=str(state["kors"]).upper(),
            global_autonomy_state=str(state.get("global_autonomy_state", "")).upper(),
        )
        if not verdict.is_fully_active:
            raise SentinelGbccArmingError(
                "GlobalAutonomyState verification failed: "
                f"sentinel={verdict.sentinel_state} "
                f"gbcc={verdict.gbcc_state} "
                f"kors={verdict.kors_state} "
                f"global={verdict.global_autonomy_state}"
            )
        return {
            "sentinel_state": verdict.sentinel_state,
            "gbcc_state": verdict.gbcc_state,
            "kors_state": verdict.kors_state,
            "global_autonomy_state": verdict.global_autonomy_state,
        }, verdict

    # ---- HTTP helpers -------------------------------------------------

    def _signed_headers(self, body_bytes: bytes) -> Dict[str, str]:
        sig = hmac.new(self._hmac_key, body_bytes, hashlib.sha256).hexdigest()
        return {
            "Authorization": f"Bearer {self.arming_token}",
            "Content-Type": "application/json",
            "X-LICK-Signature": sig,
            "X-LICK-Signature-Algo": "HMAC-SHA256",
        }

    def _signed_put(
        self, url: str, payload: Mapping[str, Any], label: str
    ) -> Dict[str, Any]:
        body_bytes = _canonical_bytes(payload)
        headers = self._signed_headers(body_bytes)
        resp = self._http(url, "PUT", headers, body_bytes, self._http_timeout_seconds)
        status = int(resp.get("status_code", 0))
        if status < 200 or status >= 300:
            raise SentinelGbccArmingError(f"{label} non-2xx from {url}: {status}")
        return self._decode_json(resp.get("body", b""), label)

    def _signed_get(self, url: str, label: str) -> Dict[str, Any]:
        headers = self._signed_headers(b"")
        resp = self._http(url, "GET", headers, None, self._http_timeout_seconds)
        status = int(resp.get("status_code", 0))
        if status < 200 or status >= 300:
            raise SentinelGbccArmingError(f"{label} non-2xx from {url}: {status}")
        return self._decode_json(resp.get("body", b""), label)

    @staticmethod
    def _decode_json(body: Any, label: str) -> Dict[str, Any]:
        if body in (None, b"", ""):
            return {}
        if isinstance(body, bytes):
            body = body.decode("utf-8")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise SentinelGbccArmingError(
                f"{label} response is not valid JSON: {exc}"
            ) from exc
        if not isinstance(parsed, dict):
            raise SentinelGbccArmingError(f"{label} response is not a JSON object")
        return parsed
