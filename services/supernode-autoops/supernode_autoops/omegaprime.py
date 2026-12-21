"""Work-order sink: registers proposals as PROPOSED missions in OmegaPrime.

OmegaPrime (services/omegaprime) is the Azure SQL-backed mission registry and
durable engineering work queue. Registering a mission grants nothing: it
enters PROPOSED and needs a recorded human approval before any work is
queued. Mission IDs are deterministic, so a re-run is idempotent (409 = the
work order is already open).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, Optional, Tuple

CREATED, EXISTS = "CREATED", "EXISTS"
RECURRENCE_LIMIT = "RECURRENCE_LIMIT"
TERMINAL_STATUSES = ("COMPLETED", "CANCELLED", "ROLLED_BACK")
MAX_RECURRENCES = 20


class SinkError(RuntimeError):
    """OmegaPrime refused or could not be reached."""


class OmegaPrimeSink:
    def __init__(
        self,
        base_url: str,
        *,
        program_id: str = "OMEGAPRIME",
        requested_by: str = "supernode-autoops",
        accountable_owner: str = "Kore Collective Pty Ltd engineering",
        timeout: float = 10.0,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._program = program_id
        self._requested_by = requested_by
        self._owner = accountable_owner
        self._timeout = timeout
        self._open = opener or urllib.request.urlopen

    def configured(self) -> bool:
        return bool(self._base)

    def mission_body(self, wo: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
        return {
            "missionId": wo["workOrderId"],
            "programId": self._program,
            "missionType": wo["missionType"],
            "missionName": wo["title"][:256],
            "description": wo["description"],
            "requestedBy": self._requested_by,
            "accountableOwner": self._owner,
            "priority": wo["priority"],
            "riskClassification": wo["risk"],
            "currentState": wo["observed"],
            "desiredState": wo["desired"],
            "acceptanceCriteria": {"evidence": wo["acceptance"]},
            "approvalRequirements": {
                "humanApprovalRequired": True,
                "path": "OmegaPrime VALIDATED -> APPROVED with approvedBy + approvalReference",
            },
            "correlationId": correlation_id,
        }

    def register(self, wo: Dict[str, Any], correlation_id: str) -> Tuple[str, str]:
        """Register the work order; returns (state, missionId).

        A 409 on an open mission is EXISTS. A 409 on a terminal mission means
        the finding recurred after closure, so the next recurrence id
        (``<id>-R<n>``) is registered instead. Past MAX_RECURRENCES the work
        order is reported as RECURRENCE_LIMIT for a human, without failing the
        cycle.
        """
        base = wo["workOrderId"]
        for n in range(MAX_RECURRENCES + 1):
            mission_id = base if n == 0 else f"{base}-R{n}"
            if self._post(dict(wo, workOrderId=mission_id), correlation_id):
                return CREATED, mission_id
            if self._status(mission_id, correlation_id) not in TERMINAL_STATUSES:
                return EXISTS, mission_id
        return RECURRENCE_LIMIT, mission_id

    def _post(self, wo: Dict[str, Any], correlation_id: str) -> bool:
        body = json.dumps(self.mission_body(wo, correlation_id)).encode("utf-8")
        req = urllib.request.Request(
            f"{self._base}/api/v1/missions",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            },
        )
        try:
            with self._open(req, timeout=self._timeout) as resp:
                status = getattr(resp, "status", None) or resp.getcode()
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                return False
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise SinkError(f"OmegaPrime HTTP {exc.code}: {detail}") from exc
        except Exception as exc:  # noqa: BLE001
            raise SinkError(
                f"OmegaPrime unreachable: {type(exc).__name__}: {exc}"
            ) from exc
        if status in (200, 201):
            return True
        raise SinkError(f"OmegaPrime unexpected HTTP {status}")

    def _status(self, mission_id: str, correlation_id: str) -> Optional[str]:
        req = urllib.request.Request(
            f"{self._base}/api/v1/missions/{mission_id}",
            method="GET",
            headers={"X-Correlation-Id": correlation_id},
        )
        try:
            with self._open(req, timeout=self._timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise SinkError(
                f"OmegaPrime status read failed for {mission_id}: "
                f"{type(exc).__name__}: {exc}"
            ) from exc
        return body.get("executionStatus") if isinstance(body, dict) else None
