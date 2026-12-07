"""L.I.F.E. specialist fleet + beneficiary workflows (OmegaPrime Wave 010).

Two read/orchestrate-only surfaces over the LIFE OS domain:

- **Specialist fleet** — the named LIFE specialists (identity, ledger,
  treasury, credit, compliance, credentials, lineage, governance) and the
  API surfaces each operates. Status is derived from subsystem health;
  specialists hold no independent authority — they are routing labels over
  the same deny-by-default policy engine.
- **Beneficiary workflows** — an in-memory state machine that onboards a
  beneficiary through real domain calls, one gated step at a time:
  ``DRAFT → KOREID_ISSUED → WALLET_CREATED → VC_ISSUED → ACTIVE`` (or
  ``REJECTED``). Each transition executes exactly one domain callable and
  records evidence; monetary actions (credit, transfers) are never part of
  onboarding — those stay on their own gated endpoints.

Nothing here moves money, asserts external settlement, or bypasses the
constitution kernel: wallet/VC/KoreID steps are identity and account
provisioning inside the internal ledger, exactly as the public endpoints do.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

SCHEMA = "korenet.life-fleet/v1"

# name -> (role, api surfaces operated)
SPECIALISTS: List[Dict[str, Any]] = [
    {"id": "life-identity", "role": "KoreID issuance + verification",
     "surfaces": ["/api/v1/koreid/mint"]},
    {"id": "life-ledger", "role": "monetary ledger + wallets",
     "surfaces": ["/api/v1/ledger/*", "/api/v1/wallet*"]},
    {"id": "life-market", "role": "escrow-backed marketplace",
     "surfaces": ["/api/v1/market/*", "/api/v1/listings*"]},
    {"id": "life-credit", "role": "credit origination + repayment",
     "surfaces": ["/api/v1/credit/*"]},
    {"id": "life-compliance", "role": "sanctions screening + audit",
     "surfaces": ["/api/v1/compliance/*", "/api/v1/audit/*"]},
    {"id": "life-credentials", "role": "verifiable credentials",
     "surfaces": ["/api/v1/vc/*"]},
    {"id": "life-lineage", "role": "event lineage + timestamping",
     "surfaces": ["/api/v1/lineage/*", "/api/v1/timestamp*"]},
    {"id": "life-governance", "role": "constitution + policy + trust",
     "surfaces": ["/api/v1/constitution", "/api/v1/trust/*"]},
]

# Ordered onboarding steps; each maps to one domain callable.
WORKFLOW_STEPS = ["KOREID_ISSUED", "WALLET_CREATED", "VC_ISSUED"]
TERMINAL = {"ACTIVE", "REJECTED"}


class WorkflowError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def fleet_overview(subsystem_health: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
    health = subsystem_health or {}
    specialists = []
    for s in SPECIALISTS:
        prefix = s["surfaces"][0].split("/")[3] if len(s["surfaces"][0].split("/")) > 3 else ""
        ok = health.get(prefix, True)  # unknown subsystems don't drag status down
        specialists.append({**s, "status": "ACTIVE" if ok else "DEGRADED"})
    return {
        "schema": SCHEMA,
        "fleet": specialists,
        "count": len(specialists),
        "active": sum(1 for s in specialists if s["status"] == "ACTIVE"),
        "note": "specialists are routing labels over the deny-by-default "
                "policy engine; no independent authority",
    }


class BeneficiaryWorkflows:
    """In-memory workflow store. Single-process scope, like the domain
    state it orchestrates — durable workflow state is a later wave."""

    def __init__(self, *, koreid_mint: Callable[[str], str],
                 wallet_create: Callable[[str, Dict[str, Any]], Any],
                 vc_issue: Callable[[str, Dict[str, Any]], Any]) -> None:
        self._mint = koreid_mint
        self._wallet = wallet_create
        self._vc = vc_issue
        self._wf: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create(self, *, beneficiary_ref: str, created_by: str,
               correlation_id: Optional[str] = None) -> Dict[str, Any]:
        wid = f"BW-{uuid.uuid4().hex[:10]}"
        wf = {
            "workflowId": wid,
            "beneficiaryRef": beneficiary_ref,
            "status": "DRAFT",
            "stepIndex": 0,
            "createdBy": created_by,
            "correlationId": correlation_id or f"life-{uuid.uuid4().hex[:12]}",
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "evidence": [{"at": datetime.now(timezone.utc).isoformat(),
                          "by": created_by, "event": "CREATED"}],
            "artifacts": {},
        }
        with self._lock:
            self._wf[wid] = wf
        return dict(wf)

    def get(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        wf = self._wf.get(workflow_id)
        return dict(wf) if wf else None

    def list(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(w) for w in list(self._wf.values())[-limit:]]

    def _step_call(self, step: str, wf: Dict[str, Any]) -> Dict[str, Any]:
        ref = wf["beneficiaryRef"]
        if step == "KOREID_ISSUED":
            return {"koreId": self._mint(ref)}
        if step == "WALLET_CREATED":
            return {"wallet": self._wallet(ref, wf.get("artifacts", {}))}
        if step == "VC_ISSUED":
            return {"credential": self._vc(ref, wf.get("artifacts", {}))}
        raise WorkflowError("unknown_step", step)

    def advance(self, workflow_id: str, *, actor: str) -> Dict[str, Any]:
        with self._lock:
            wf = self._wf.get(workflow_id)
            if wf is None:
                raise WorkflowError("not_found", workflow_id)
            if wf["status"] in TERMINAL:
                raise WorkflowError("terminal", f"workflow is {wf['status']}")
            idx = wf["stepIndex"]
            if idx >= len(WORKFLOW_STEPS):
                wf["status"] = "ACTIVE"
                wf["evidence"].append({
                    "at": datetime.now(timezone.utc).isoformat(),
                    "by": actor, "event": "ACTIVATED"})
                return dict(wf)
            step = WORKFLOW_STEPS[idx]
            try:
                artifact = self._step_call(step, wf)
            except Exception as exc:
                raise WorkflowError("step_failed", f"{step}: {exc}") from exc
            wf["artifacts"][step] = artifact
            wf["stepIndex"] = idx + 1
            wf["status"] = step
            wf["evidence"].append({
                "at": datetime.now(timezone.utc).isoformat(),
                "by": actor, "event": step,
                "detail": {k: (str(v)[:80]) for k, v in artifact.items()}})
            return dict(wf)

    def reject(self, workflow_id: str, *, actor: str,
               reason: str = "") -> Dict[str, Any]:
        with self._lock:
            wf = self._wf.get(workflow_id)
            if wf is None:
                raise WorkflowError("not_found", workflow_id)
            if wf["status"] in TERMINAL:
                raise WorkflowError("terminal", f"workflow is {wf['status']}")
            wf["status"] = "REJECTED"
            wf["evidence"].append({
                "at": datetime.now(timezone.utc).isoformat(),
                "by": actor, "event": "REJECTED", "note": reason})
            return dict(wf)
