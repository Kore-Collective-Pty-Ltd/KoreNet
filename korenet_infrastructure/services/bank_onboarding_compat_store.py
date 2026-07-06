"""In-memory store for bank onboarding compatibility routes (FastAPI / .NET parity)."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

CROSS_INTEGRATION_TARGETS: List[str] = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "ULL",
    "MasterVault",
]

WORKFLOW_STEPS: List[tuple[str, int]] = [
    ("uv_verification", 1),
    ("lick_signing", 2),
    ("cross_integration", 3),
    ("risk_assessment", 4),
    ("compliance_review", 5),
    ("admin_approval", 6),
    ("credential_provisioning", 7),
    ("tenant_provisioning", 8),
    ("rails_sync", 9),
    ("module_deployment", 10),
    ("monitoring_setup", 11),
    ("validation_gate", 12),
    ("activation", 13),
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class OnboardingApplication:
    application_id: str
    institution_name: str = ""
    swift_bic: str = ""
    account_number: str = ""
    routing_number: str = ""
    treasury_account_id: str = ""
    vault_id: str = ""
    status: str = "SUBMITTED"
    payload: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)


@dataclass
class WorkflowStep:
    step_name: str
    step_order: int
    status: str = "pending"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


@dataclass
class OrchestrationWorkflow:
    application_id: str
    workflow_id: str
    triggered_by: str
    steps: List[WorkflowStep] = field(default_factory=list)
    created_at: str = field(default_factory=_utc_now)


@dataclass
class SyncedAccount:
    account_id: str
    account_number: str
    bank_swift: str
    account_holder: str = ""
    currency: str = "USD"
    vault_id: str = ""
    treasury_account_id: str = ""
    status: str = "ACTIVE"
    synced_at: str = field(default_factory=_utc_now)


class BankOnboardingCompatStore:
    """Thread-safe in-memory registry for onboarding + open-banking compat layer."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._applications: Dict[str, OnboardingApplication] = {}
        self._workflows: Dict[str, OrchestrationWorkflow] = {}
        self._intake_cases: Dict[str, Dict[str, Any]] = {}
        self._treasury_links: Dict[str, Dict[str, Any]] = {}
        self._vault_pairings: Dict[str, Dict[str, Any]] = {}
        self._synced_accounts: Dict[str, SyncedAccount] = {}
        self._events: Dict[str, List[Dict[str, Any]]] = {}
        self._validation_gates: Dict[str, Dict[str, Any]] = {}

    def upsert_application(
        self, application_id: str, **fields: Any
    ) -> OnboardingApplication:
        with self._lock:
            app = self._applications.get(application_id)
            if app is None:
                app = OnboardingApplication(application_id=application_id)
                self._applications[application_id] = app
            for key, value in fields.items():
                if hasattr(app, key) and value is not None:
                    setattr(app, key, value)
                elif value is not None:
                    app.payload[key] = value
            app.updated_at = _utc_now()
            return app

    def get_application(self, application_id: str) -> Optional[OnboardingApplication]:
        with self._lock:
            return self._applications.get(application_id)

    def save_intake_case(self, case_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            record = {
                "caseId": case_id,
                "status": "INTAKE_RECEIVED",
                **payload,
                "receivedAt": _utc_now(),
            }
            self._intake_cases[case_id] = record
            return record

    def initiate_workflow(
        self, application_id: str, triggered_by: str
    ) -> OrchestrationWorkflow:
        with self._lock:
            existing = self._workflows.get(application_id)
            if existing and any(s.status not in ("completed",) for s in existing.steps):
                return existing

            workflow_id = f"WF-{uuid.uuid4().hex[:20].upper()}"
            steps = [
                WorkflowStep(
                    step_name=name,
                    step_order=order,
                    status="ready" if order == 1 else "pending",
                )
                for name, order in WORKFLOW_STEPS
            ]
            wf = OrchestrationWorkflow(
                application_id=application_id,
                workflow_id=workflow_id,
                triggered_by=triggered_by,
                steps=steps,
            )
            self._workflows[application_id] = wf
            return wf

    def get_workflow(self, application_id: str) -> Optional[OrchestrationWorkflow]:
        with self._lock:
            return self._workflows.get(application_id)

    def execute_step(
        self, application_id: str, workflow_id: str, step_name: str
    ) -> Optional[WorkflowStep]:
        with self._lock:
            wf = self._workflows.get(application_id)
            if wf is None or wf.workflow_id != workflow_id:
                return None
            target: Optional[WorkflowStep] = None
            for step in wf.steps:
                if step.step_name == step_name:
                    target = step
                    break
            if target is None:
                return None
            target.status = "completed"
            target.started_at = target.started_at or _utc_now()
            target.completed_at = _utc_now()
            next_order = target.step_order + 1
            for step in wf.steps:
                if step.step_order == next_order and step.status == "pending":
                    step.status = "ready"
            return target

    def advance_workflow(self, application_id: str, workflow_id: str) -> Dict[str, Any]:
        with self._lock:
            wf = self._workflows.get(application_id)
            if wf is None or wf.workflow_id != workflow_id:
                return {"isComplete": False, "status": "not_found"}
            ready = next((s for s in wf.steps if s.status == "ready"), None)
            if ready:
                self.execute_step(application_id, workflow_id, ready.step_name)
            completed = all(s.status == "completed" for s in wf.steps)
            return {
                "isComplete": completed,
                "status": "COMPLETED" if completed else "IN_PROGRESS",
                "workflowId": workflow_id,
                "applicationId": application_id,
            }

    def workflow_status(self, application_id: str) -> Dict[str, Any]:
        with self._lock:
            wf = self._workflows.get(application_id)
            if wf is None:
                return {
                    "applicationId": application_id,
                    "workflowId": None,
                    "steps": [],
                    "isComplete": False,
                }
            return {
                "applicationId": application_id,
                "workflowId": wf.workflow_id,
                "workflow_id": wf.workflow_id,
                "totalSteps": len(wf.steps),
                "steps": [
                    {
                        "stepName": s.step_name,
                        "stepOrder": s.step_order,
                        "status": s.status,
                        "startedAt": s.started_at,
                        "completedAt": s.completed_at,
                    }
                    for s in wf.steps
                ],
                "isComplete": all(s.status == "completed" for s in wf.steps),
                "status": (
                    "COMPLETED"
                    if all(s.status == "completed" for s in wf.steps)
                    else "IN_PROGRESS"
                ),
            }

    def sync_account(
        self,
        *,
        bank_swift: str,
        account_number: str,
        account_holder: str = "",
        vault_id: str = "",
        treasury_account_id: str = "",
        currency: str = "USD",
    ) -> SyncedAccount:
        swift = bank_swift.strip().upper()
        acct_id = treasury_account_id or f"SOV-{swift}-{account_number}"
        with self._lock:
            rec = SyncedAccount(
                account_id=acct_id,
                account_number=account_number,
                bank_swift=swift,
                account_holder=account_holder,
                currency=currency,
                vault_id=vault_id or f"{swift}_CORRIDOR",
                treasury_account_id=acct_id,
            )
            self._synced_accounts[f"{swift}:{account_number}"] = rec
            return rec

    def list_accounts_for_institution(self, institution: str) -> List[Dict[str, Any]]:
        key = institution.strip().upper()
        with self._lock:
            rows = [
                {
                    "accountId": a.account_id,
                    "accountNumber": a.account_number,
                    "bankSwift": a.bank_swift,
                    "accountHolder": a.account_holder,
                    "currency": a.currency,
                    "vaultId": a.vault_id,
                    "treasuryAccountId": a.treasury_account_id,
                    "status": a.status,
                    "syncedAt": a.synced_at,
                }
                for a in self._synced_accounts.values()
                if a.bank_swift.startswith(key) or key.startswith(a.bank_swift[:8])
            ]
        return rows

    def save_treasury_link(
        self, link_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        with self._lock:
            record = {
                "linkId": link_id,
                "treasuryLinked": True,
                "status": "ACTIVE",
                **payload,
            }
            self._treasury_links[link_id] = record
            return record

    def save_vault_pairing(
        self, pairing_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        with self._lock:
            record = {"pairingId": pairing_id, "success": True, **payload}
            self._vault_pairings[pairing_id] = record
            return record

    def record_event(
        self,
        application_id: str,
        event_type: str,
        severity: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            event = {
                "id": f"EVT-{uuid.uuid4().hex[:12].upper()}",
                "applicationId": application_id,
                "eventType": event_type,
                "severity": severity,
                "message": message,
                "metadata": metadata or {},
                "recordedAt": _utc_now(),
            }
            self._events.setdefault(application_id, []).append(event)
            return event

    def get_events(self, application_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events.get(application_id, []))

    def run_cross_integration(self, application_id: str) -> Dict[str, Any]:
        with self._lock:
            # Fail-closed: there is no real cross-integration backend wired here,
            # so we must not fabricate a succeeded/COMPLETED sync for each target.
            # Each target is recorded as UNVERIFIED (dispatched, not confirmed)
            # until a real integration confirms it.
            events: List[Dict[str, Any]] = []
            for target in CROSS_INTEGRATION_TARGETS:
                event = {
                    "id": f"CI-{uuid.uuid4().hex[:10].upper()}",
                    "applicationId": application_id,
                    "targetService": target,
                    "operation": "sync",
                    "status": "unverified",
                    "initiatedAt": _utc_now(),
                    "completedAt": None,
                }
                events.append(event)
                self._events.setdefault(application_id, []).append(
                    {
                        "id": event["id"],
                        "applicationId": application_id,
                        "eventType": "cross_integration",
                        "severity": "warning",
                        "message": f"Cross-integration sync to {target} unverified (no backend wired)",
                        "metadata": {"targetService": target, "status": "unverified"},
                        "recordedAt": _utc_now(),
                    }
                )
            return {
                "applicationId": application_id,
                "totalIntegrations": len(CROSS_INTEGRATION_TARGETS),
                "succeededCount": 0,
                "failedCount": 0,
                "unverifiedCount": len(CROSS_INTEGRATION_TARGETS),
                "events": events,
                "status": "UNVERIFIED",
            }

    def run_validation_gate(self, application_id: str) -> Dict[str, Any]:
        with self._lock:
            # Fail-closed: no real validation/compliance backend is wired here, so
            # we must NOT fabricate a passed gate (esp. sanctions_screening). Every
            # check is UNVERIFIED (not passed) until a real engine confirms it, so
            # the gate reports fail/unverified rather than a fabricated pass.
            checks = [
                {
                    "name": "identity_verification",
                    "passed": False,
                    "status": "unverified",
                },
                {
                    "name": "sanctions_screening",
                    "passed": False,
                    "status": "unverified",
                },
                {"name": "treasury_link", "passed": False, "status": "unverified"},
                {"name": "vault_pairing", "passed": False, "status": "unverified"},
                {"name": "rails_sync", "passed": False, "status": "unverified"},
                {"name": "lick_signatures", "passed": False, "status": "unverified"},
            ]
            passed_checks = sum(1 for c in checks if c["passed"])
            result = {
                "applicationId": application_id,
                "overallResult": "unverified",
                "passed": False,
                "totalChecks": len(checks),
                "passedChecks": passed_checks,
                "failedChecks": len(checks) - passed_checks,
                "checks": checks,
                "executedAt": _utc_now(),
            }
            self._validation_gates[application_id] = result
            self.record_event(
                application_id,
                "validation_gate_executed",
                "warning",
                f"Validation gate: unverified ({passed_checks}/{len(checks)} - no backend wired)",
                {"totalChecks": len(checks), "passedChecks": passed_checks},
            )
            return result

    def monitoring_dashboard(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "activeApplications": len(self._applications),
                "activeWorkflows": sum(
                    1
                    for wf in self._workflows.values()
                    if not all(s.status == "completed" for s in wf.steps)
                ),
                "completedWorkflows": sum(
                    1
                    for wf in self._workflows.values()
                    if all(s.status == "completed" for s in wf.steps)
                ),
                "syncedAccounts": len(self._synced_accounts),
                "treasuryLinks": len(self._treasury_links),
                "vaultPairings": len(self._vault_pairings),
                "alerts": [],
                "pipelineHealth": "HEALTHY",
                "timestamp": _utc_now(),
            }

    def monitoring_application(self, application_id: str) -> Dict[str, Any]:
        with self._lock:
            app = self._applications.get(application_id)
            wf = self.workflow_status(application_id)
            return {
                "applicationId": application_id,
                "status": app.status if app else "UNKNOWN",
                "institutionName": app.institution_name if app else "",
                "orchestration": wf,
                "events": self._events.get(application_id, []),
                "validationGate": self._validation_gates.get(application_id),
                "timestamp": _utc_now(),
            }


_STORE = BankOnboardingCompatStore()


def get_bank_onboarding_compat_store() -> BankOnboardingCompatStore:
    return _STORE
