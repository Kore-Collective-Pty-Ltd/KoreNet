"""OmegaPrime policy evaluation — the external gate on autonomous action.

Per directive §23: policy evaluation is EXTERNAL to the agent proposing the
action. A worker handler asks the evaluator before acting; it never
self-certifies. Two modes:

  * static (default) — deterministic rules over risk classification.
    LOW/MEDIUM missions may run the autonomous work-type surface;
    HIGH/CRITICAL and FINANCIAL/GOVERNANCE always require a recorded
    approval before delegation or planning.
  * external — when OMEGAPRIME_POLICY_ENDPOINT is set the decision is
    delegated to that service. The endpoint is authoritative for allow,
    but can only TIGHTEN requirements, never loosen the static floor:
    FINANCIAL/GOVERNANCE still require approval regardless of its answer.

FAIL_CLOSED: an unreachable or malformed external evaluator returns
requiresApproval=True — the action pauses for a human instead of proceeding
unchecked.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any, Dict, Optional

import models

RISK_ALWAYS_GATED = ("HIGH", "CRITICAL", "FINANCIAL", "GOVERNANCE")


class PolicyDecision:
    def __init__(
        self,
        allowed: bool,
        requires_approval: bool,
        reason: str,
        source: str = "static",
    ):
        self.allowed = allowed
        self.requiresApproval = requires_approval
        self.reason = reason
        self.source = source

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "requiresApproval": self.requiresApproval,
            "reason": self.reason,
            "source": self.source,
        }


class PolicyEvaluator:
    def __init__(self, endpoint: Optional[str] = None, timeout_seconds: float = 3.0):
        self._endpoint = (
            endpoint
            if endpoint is not None
            else os.getenv("OMEGAPRIME_POLICY_ENDPOINT", "")
        ).strip()
        self._timeout = timeout_seconds

    def evaluate(
        self, action: str, mission: Dict[str, Any], actor: str
    ) -> PolicyDecision:
        static = self._static(action, mission)
        if not self._endpoint:
            return static
        try:
            body = json.dumps(
                {
                    "action": action,
                    "actor": actor,
                    "missionId": mission.get("missionId"),
                    "missionType": mission.get("missionType"),
                    "riskClassification": mission.get("riskClassification"),
                }
            ).encode()
            req = urllib.request.Request(
                self._endpoint, data=body, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                ext = json.loads(resp.read().decode() or "{}")
        except Exception as exc:
            return PolicyDecision(
                allowed=False,
                requires_approval=True,
                reason=f"policy endpoint unreachable ({exc}); fail-closed",
                source="external-failclosed",
            )
        # The external verdict can only tighten the static floor, never loosen it.
        return PolicyDecision(
            allowed=bool(ext.get("allowed", static.allowed)) and static.allowed,
            requires_approval=bool(ext.get("requiresApproval", True))
            or static.requiresApproval,
            reason=ext.get("reason") or static.reason,
            source="external",
        )

    @staticmethod
    def _static(action: str, mission: Dict[str, Any]) -> PolicyDecision:
        risk = (mission.get("riskClassification") or "LOW").upper()
        if risk in RISK_ALWAYS_GATED:
            return PolicyDecision(
                allowed=True,
                requires_approval=True,
                reason=f"{risk} missions require a recorded approval before "
                f"'{action}' proceeds",
            )
        return PolicyDecision(
            allowed=True,
            requires_approval=False,
            reason=f"{risk} mission may '{action}' autonomously",
        )


_evaluator: Optional[PolicyEvaluator] = None


def get_evaluator() -> PolicyEvaluator:
    global _evaluator
    if _evaluator is None:
        _evaluator = PolicyEvaluator()
    return _evaluator
