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
from typing import Any, Callable, Dict, Optional

CREATED, EXISTS = "CREATED", "EXISTS"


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

    def register(self, wo: Dict[str, Any], correlation_id: str) -> str:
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
                return EXISTS
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise SinkError(f"OmegaPrime HTTP {exc.code}: {detail}") from exc
        except Exception as exc:  # noqa: BLE001
            raise SinkError(
                f"OmegaPrime unreachable: {type(exc).__name__}: {exc}"
            ) from exc
        if status in (200, 201):
            return CREATED
        raise SinkError(f"OmegaPrime unexpected HTTP {status}")
