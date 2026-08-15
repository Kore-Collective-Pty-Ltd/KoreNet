"""
Smart Contract Orchestrator — read-only KoreChain contract observability.

This closes the ``smart_contracts`` gap in
``korenet_infrastructure.orchestration.globalpipelines_orchestrator``, which
probes for this module to confirm the sovereign smart-contract integration
point is present.

Scope is deliberately **read + propose only**. The KoreChain node exposes both
read and state-changing contract operations:

  * ``GET  /api/v1/contracts``             — list contracts (read)
  * ``GET  /api/v1/contracts/{id}/status`` — contract status (read)
  * ``POST /api/v1/contracts/deploy``      — deploy   (STATE-CHANGING)
  * ``POST /api/v1/contracts/execute``     — execute  (STATE-CHANGING)

This orchestrator calls **only the read paths**. Deployment and execution move
real on-chain state, so they are never invoked here: ``propose_deployment_runbook``
and ``propose_execution_runbook`` return a governed runbook proposal carrying the
exact operator confirmation phrase, and execution happens solely through the
runbook executor behind the fail-closed PNR preflight gate.

Configuration:
  * ``KORECHAIN_NODE_URL`` — base URL of the KoreChain node (matches the
    variable read by ``Escrow.Module`` ``SmartContractOrchestratorService``).
    Unset => the orchestrator reports itself disabled rather than guessing.
  * ``SMART_CONTRACT_TIMEOUT_SECONDS`` — HTTP timeout (default 5.0).

Fail-closed: a transport error is reported to ``korenet-infrastructure-errors``
and surfaced to the caller. The orchestrator never fabricates a contract state
or a transaction result. The transport is injectable so it is fully testable
without a live node.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.SmartContractOrchestrator")

SOURCE = "smart-contract-orchestrator"
INFRA_TOPIC = "korenet-infrastructure-errors"

_URL_ENV = "KORECHAIN_NODE_URL"
_TIMEOUT_ENV = "SMART_CONTRACT_TIMEOUT_SECONDS"
_DEFAULT_TIMEOUT = 5.0

# Runbook ids for the governed, state-changing contract operations.
RUNBOOK_DEPLOY = "RB-SMARTCONTRACT-DEPLOY-001"
RUNBOOK_EXECUTE = "RB-SMARTCONTRACT-EXECUTE-001"

# transport(url, timeout) -> parsed JSON. Injectable for tests.
Transport = Callable[[str, float], Any]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _urllib_get(url: str, timeout: float) -> Any:
    req = urllib.request.Request(
        url, headers={"Accept": "application/json"}, method="GET"
    )
    with urllib.request.urlopen(  # nosec B310 - internal cluster service URL
        req, timeout=timeout
    ) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body) if body else {}


class SmartContractOrchestrator:
    """Read-only view of KoreChain smart contracts, with gated proposals."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        *,
        transport: Optional[Transport] = None,
        timeout: Optional[float] = None,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._base_url = (
            base_url if base_url is not None else (os.getenv(_URL_ENV) or "").strip()
        ).rstrip("/") or None
        self._transport = transport or _urllib_get
        self._timeout = timeout if timeout is not None else self._env_timeout()
        self._event_sink = event_sink

    @staticmethod
    def _env_timeout() -> float:
        raw = (os.getenv(_TIMEOUT_ENV) or "").strip()
        if not raw:
            return _DEFAULT_TIMEOUT
        try:
            value = float(raw)
        except ValueError:
            logger.warning(
                "invalid %s=%r; using %s", _TIMEOUT_ENV, raw, _DEFAULT_TIMEOUT
            )
            return _DEFAULT_TIMEOUT
        return value if value > 0 else _DEFAULT_TIMEOUT

    @property
    def enabled(self) -> bool:
        """True only when a real node URL is configured (never assumed)."""
        return self._base_url is not None

    # -- events ----------------------------------------------------------- #
    def _emit_failure(self, error: str, context: Dict[str, Any]) -> None:
        event = {
            "eventType": "korenet.smartcontract.read.failed.v1",
            "correlationId": str(uuid.uuid4()),
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": "HIGH",
            "auditTopic": INFRA_TOPIC,
            "data": {"error": error, **context},
        }
        logger.warning(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("smart-contract event sink failed")

    def _get(self, path: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Perform a read. Never raises (fail-closed), never fabricates data."""
        if not self.enabled:
            return {"ok": False, "reason": "orchestrator-disabled", "data": None}
        url = f"{self._base_url}{path}"
        try:
            return {"ok": True, "data": self._transport(url, self._timeout)}
        except Exception as exc:
            self._emit_failure(str(exc), context)
            return {"ok": False, "error": str(exc), "data": None}

    # -- reads ------------------------------------------------------------ #
    def list_contracts(self, *, status: Optional[str] = None) -> Dict[str, Any]:
        """List contracts, optionally filtered by status (read-only)."""
        path = "/api/v1/contracts"
        if status:
            path = f"{path}?{urllib.parse.urlencode({'status': status})}"
        return self._get(path, {"operation": "list_contracts", "status": status})

    def get_contract_status(self, contract_id: str) -> Dict[str, Any]:
        """Fetch one contract's on-chain status (read-only)."""
        if not contract_id:
            raise ValueError("contract_id is required")
        quoted = urllib.parse.quote(contract_id, safe="")
        return self._get(
            f"/api/v1/contracts/{quoted}/status",
            {"operation": "get_contract_status", "contractId": contract_id},
        )

    def readiness(self) -> Dict[str, Any]:
        """Summarise integration readiness without changing any state."""
        if not self.enabled:
            return {
                "source": SOURCE,
                "status": "DISABLED",
                "reason": f"{_URL_ENV} not configured",
                "checkedAt": _now_iso(),
            }
        listing = self.list_contracts()
        if not listing.get("ok"):
            return {
                "source": SOURCE,
                "status": "UNREACHABLE",
                "reason": listing.get("error") or listing.get("reason"),
                "nodeUrl": self._base_url,
                "checkedAt": _now_iso(),
            }
        data = listing.get("data")
        contracts: List[Any]
        if isinstance(data, dict):
            raw = data.get("contracts", data.get("items", []))
            contracts = raw if isinstance(raw, list) else []
        elif isinstance(data, list):
            contracts = data
        else:
            contracts = []
        return {
            "source": SOURCE,
            "status": "OK",
            "nodeUrl": self._base_url,
            "contractCount": len(contracts),
            "checkedAt": _now_iso(),
        }

    # -- governed proposals (never executed here) -------------------------- #
    @staticmethod
    def _proposal(runbook_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "proposalId": str(uuid.uuid4()),
            "runbookId": runbook_id,
            "parameters": parameters,
            "executed": False,
            "requiresConfirmationPhrase": (f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"),
            "gate": "runbook-executor + PNR preflight (fail-closed)",
            "note": (
                "State-changing on-chain operation. This orchestrator proposes "
                "only; it never deploys or executes a contract."
            ),
            "proposedAt": _now_iso(),
            "source": SOURCE,
        }

    def propose_deployment_runbook(
        self, contract_name: str, **parameters: Any
    ) -> Dict[str, Any]:
        """Propose (never perform) a contract deployment."""
        if not contract_name:
            raise ValueError("contract_name is required")
        return self._proposal(
            RUNBOOK_DEPLOY, {"contractName": contract_name, **parameters}
        )

    def propose_execution_runbook(
        self, contract_id: str, function_name: str, **parameters: Any
    ) -> Dict[str, Any]:
        """Propose (never perform) a contract function execution."""
        if not contract_id or not function_name:
            raise ValueError("contract_id and function_name are required")
        return self._proposal(
            RUNBOOK_EXECUTE,
            {
                "contractId": contract_id,
                "functionName": function_name,
                **parameters,
            },
        )

    def status(self) -> Dict[str, Any]:
        """Read-only orchestrator status (safe to call at any time)."""
        return {
            "source": SOURCE,
            "enabled": self.enabled,
            "nodeUrl": self._base_url,
            "timeoutSeconds": self._timeout,
            "readOnly": True,
            "gatedRunbooks": [RUNBOOK_DEPLOY, RUNBOOK_EXECUTE],
            "checkedAt": _now_iso(),
        }
