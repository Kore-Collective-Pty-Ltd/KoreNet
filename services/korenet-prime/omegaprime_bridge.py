"""OmegaPrime durable-execution bridge (OmegaPrime Wave 002).

KoreNet Prime stays propose-only for governed work: `/api/v1/orchestrate`
produces shadow plans and Tier-2 steps are always routed to the gated runbook
path. This bridge gives non-Tier-2 *engineering* plans a durable landing zone —
they become OmegaPrime registry missions with kernel work items that survive
process restarts, rather than shadow output that evaporates when the session
ends.

Doctrine:

- Fail-closed: unconfigured (no OMEGAPRIME_BASE_URL) -> OmegaPrimeNotConfigured.
- No credentials held here: the omegaprime API is ClusterIP-internal and the
  omegaprime side authenticates to MSSQL via Workload Identity.
- Register + propose only. This module never approves, never transitions a
  gated step, and never dispatches Tier-2 work. Approval remains a recorded
  human/authorised act on the omegaprime side.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional


class OmegaPrimeBridgeError(RuntimeError):
    """Bridge call failed (transport error or non-2xx from omegaprime)."""


class OmegaPrimeNotConfigured(OmegaPrimeBridgeError):
    """No OMEGAPRIME_BASE_URL — bridge is intentionally disabled."""


class OmegaPrimeConflict(OmegaPrimeBridgeError):
    """409 from omegaprime (e.g. duplicate missionId)."""


def _default_base() -> str:
    return os.environ.get("OMEGAPRIME_BASE_URL", "").strip().rstrip("/")


class OmegaPrimeClient:
    """Thin stdlib client over the omegaprime HTTP API."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: float = 8.0,
    ) -> None:
        self._base = (base_url if base_url is not None else _default_base())
        self._base = (self._base or "").rstrip("/")
        self._timeout = timeout

    # ------------------------------------------------------------- plumbing

    def configured(self) -> bool:
        return bool(self._base)

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self._base:
            raise OmegaPrimeNotConfigured(
                "OMEGAPRIME_BASE_URL unset — durable dispatch disabled "
                "(shadow plans remain propose-only)"
            )
        req = urllib.request.Request(
            f"{self._base}{path}",
            method=method,
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            if exc.code == 409:
                raise OmegaPrimeConflict(
                    f"omegaprime 409 on {method} {path}: {detail}"
                ) from exc
            raise OmegaPrimeBridgeError(
                f"omegaprime {exc.code} on {method} {path}: {detail}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise OmegaPrimeBridgeError(
                f"omegaprime unreachable on {method} {path}: {exc}"
            ) from exc

    # --------------------------------------------------------------- surface

    def health(self) -> Dict[str, Any]:
        return self._request("GET", "/health")

    def register_mission(
        self,
        *,
        mission_id: str,
        mission_name: str,
        requested_by: str,
        accountable_owner: str,
        mission_type: str = "engineering",
        program_id: str = "OMEGAPRIME",
        parent_mission_id: Optional[str] = None,
        description: Optional[str] = None,
        assigned_agent: Optional[str] = None,
        assigned_fleet: Optional[str] = None,
        priority: int = 50,
        risk_classification: str = "LOW",
        execution_plan: Optional[Dict[str, Any]] = None,
        acceptance_criteria: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "missionId": mission_id,
            "programId": program_id,
            "missionType": mission_type,
            "missionName": mission_name,
            "description": description,
            "requestedBy": requested_by,
            "accountableOwner": accountable_owner,
            "assignedAgent": assigned_agent,
            "assignedFleet": assigned_fleet,
            "priority": priority,
            "riskClassification": risk_classification,
            "executionPlan": execution_plan,
            "acceptanceCriteria": acceptance_criteria,
            "parentMissionId": parent_mission_id,
            "correlationId": correlation_id or str(uuid.uuid4()),
        }
        return self._request("POST", "/api/v1/missions", body)

    def transition(
        self,
        mission_id: str,
        to_status: str,
        *,
        actor: str,
        reason: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Non-gated transitions only — approval-requiring transitions are
        never attempted by this bridge (approval stays a recorded human act)."""
        return self._request(
            "POST",
            f"/api/v1/missions/{mission_id}/transition",
            {
                "toStatus": to_status,
                "actor": actor,
                "reason": reason,
                "correlationId": correlation_id or str(uuid.uuid4()),
            },
        )

    def dispatch(
        self,
        mission_id: str,
        *,
        work_type: str,
        payload: Dict[str, Any],
        actor: str,
        idempotency_key: Optional[str] = None,
        priority: int = 50,
        max_attempts: int = 5,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/missions/{mission_id}/dispatch",
            {
                "workType": work_type,
                "payload": payload,
                "actor": actor,
                "idempotencyKey": idempotency_key,
                "priority": priority,
                "maxAttempts": max_attempts,
            },
        )

    def get_mission(self, mission_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/missions/{mission_id}")

    def list_agents(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        path = "/api/v1/agents" + (f"?status={status}" if status else "")
        return self._request("GET", path).get("agents", [])
