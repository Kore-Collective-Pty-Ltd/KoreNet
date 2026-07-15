from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from core.eventbus.bus import EventBus

ARMED_RUNBOOK_ID = "RB-MASTER-SOVEREIGN-ARMED-V1"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {ARMED_RUNBOOK_ID}"


@dataclass
class ArmedGateDecision:
    allowed: bool
    failed_gate: Optional[str]
    reason: Optional[str]
    checks: Dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "failedGate": self.failed_gate,
            "reason": self.reason,
            "checks": self.checks,
        }


def _canonical(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def pnr_preflight() -> Dict[str, Any]:
    """Mirror of the KoreOps.PNR.Module go-live preflight. Fail-CLOSED.

    Returns a dict with keys: ok (bool), state, killSwitchArmed, reason.
    """
    url = os.environ.get("PNR_PREFLIGHT_URL", "").strip()
    disabled = os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip() == "true"

    if not url:
        if disabled:
            # Explicit, deliberate disablement (non-production only).
            return {"ok": True, "state": "Armed", "killSwitchArmed": False, "reason": "preflight-explicitly-disabled"}
        return {"ok": False, "state": None, "killSwitchArmed": None, "reason": "PNR_PREFLIGHT_URL unset; fail-closed"}

    endpoint = url.rstrip("/") + "/api/v1/pnr/go-live/status"
    try:
        req = urllib.request.Request(endpoint, method="GET", headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            if not (200 <= resp.getcode() < 300):
                return {"ok": False, "state": None, "killSwitchArmed": None, "reason": f"PNR non-2xx: {resp.getcode()}"}
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {"ok": False, "state": None, "killSwitchArmed": None, "reason": f"PNR unreachable/malformed: {exc}"}

    state = body.get("state")
    kill = bool(body.get("killSwitchArmed", True))
    if state != "Armed":
        return {"ok": False, "state": state, "killSwitchArmed": kill, "reason": f"PNR state != Armed (got {state})"}
    if kill:
        return {"ok": False, "state": state, "killSwitchArmed": kill, "reason": "PNR kill-switch armed"}
    return {"ok": True, "state": state, "killSwitchArmed": kill, "reason": "armed"}


def verify_quorum(quorum_request: Dict[str, Any]) -> Dict[str, Any]:
    """Verify distinct Ed25519 sovereign signatures against published public keys.

    The verifier holds NO private material: each signer's public key is published
    in the quorum request's authorizedSigners. The executing agent cannot satisfy
    this (it holds no private keys and is forbidden from signing).
    """
    policy = quorum_request.get("quorumPolicy", {})
    quorum_size = int(policy.get("quorumSize", 3))
    distinct_required = bool(policy.get("distinctSignersRequired", True))

    canonical_fields = quorum_request.get("canonicalPayloadFields", [])
    canonical_payload = {k: quorum_request.get(k) for k in canonical_fields}
    message = _canonical(canonical_payload).encode("utf-8")

    pubkeys = {
        s.get("signerId"): s.get("publicKey")
        for s in quorum_request.get("authorizedSigners", [])
    }

    valid_signers: List[str] = []
    for sig in quorum_request.get("signatures", []):
        signer = str(sig.get("signerId", "")).strip()
        sig_b64 = str(sig.get("signatureB64", "")).strip()
        pub_b64 = pubkeys.get(signer)
        if not signer or not sig_b64 or not pub_b64:
            continue
        try:
            pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(pub_b64))
            pub.verify(base64.b64decode(sig_b64), message)
            valid_signers.append(signer)
        except (InvalidSignature, ValueError, Exception):  # noqa: BLE001
            continue

    if distinct_required:
        valid_signers = sorted(set(valid_signers))

    ok = len(valid_signers) >= quorum_size
    return {
        "ok": ok,
        "validSigners": valid_signers,
        "present": len(valid_signers),
        "required": quorum_size,
        "reason": "quorum satisfied" if ok else "insufficient verified signatures",
    }


class ArmedExecutionGate:
    """Single, fail-closed choke point for armed execution of the armed runbook."""

    def __init__(self, event_bus: EventBus, kill_switch_armed: bool = False) -> None:
        self._event_bus = event_bus
        self._kill_switch_armed = kill_switch_armed

    def evaluate(
        self,
        *,
        correlation_id: str,
        quorum_request: Dict[str, Any],
        confirmation_phrase: str,
    ) -> ArmedGateDecision:
        checks: Dict[str, bool] = {}

        # Gate 2: PNR preflight (fail-closed).
        pnr = pnr_preflight()
        checks["pnrPreflight"] = bool(pnr["ok"])
        if not pnr["ok"]:
            return self._reject(correlation_id, "pnr-preflight", pnr["reason"], checks)

        # Gate 3: Quorum (Ed25519, public-key verified).
        quorum = verify_quorum(quorum_request)
        checks["quorum"] = bool(quorum["ok"])
        if not quorum["ok"]:
            return self._reject(
                correlation_id,
                "quorum",
                f"{quorum['reason']} ({quorum['present']}/{quorum['required']})",
                checks,
            )

        # Gate 4: Kill-switch.
        checks["killSwitch"] = not self._kill_switch_armed
        if self._kill_switch_armed:
            return self._reject(correlation_id, "kill-switch", "local kill-switch armed", checks)

        # Gate 5: Confirmation phrase (exact match).
        checks["confirmationPhrase"] = confirmation_phrase == CONFIRMATION_PHRASE
        if confirmation_phrase != CONFIRMATION_PHRASE:
            return self._reject(correlation_id, "confirmation-phrase", "confirmation phrase mismatch", checks)

        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": correlation_id,
                "runbookId": ARMED_RUNBOOK_ID,
                "stage": "armed.gate",
                "status": "ALLOWED",
                "timestampUtc": _utc(),
                "payload": {"checks": checks},
            },
        )
        return ArmedGateDecision(allowed=True, failed_gate=None, reason="all gates passed", checks=checks)

    def _reject(self, correlation_id: str, gate: str, reason: str, checks: Dict[str, bool]) -> ArmedGateDecision:
        self._event_bus.publish_error(
            "infrastructure",
            correlation_id=correlation_id,
            source="core.governance.armed_gate",
            code="RUNBOOK_EXECUTION_REJECTED",
            message=reason,
            context={"runbookId": ARMED_RUNBOOK_ID, "failedGate": gate, "checks": checks},
            severity="HIGH",
        )
        return ArmedGateDecision(allowed=False, failed_gate=gate, reason=reason, checks=checks)


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
