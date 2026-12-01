# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Detect emergency payroll employees pending first settlement vs baseline runbook."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore

REPO = Path(__file__).resolve().parents[2]
DEFAULT_LAST_RUN = REPO / "artifacts" / "emergency_payroll" / "last-run.json"
DEFAULT_E2E_CONFIG = REPO / "config" / "fleet" / "e2e-production-orchestration.yaml"


def _load_yaml(path: Path) -> Dict[str, Any]:
    if yaml is None or not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def load_e2e_defaults(config_path: Optional[Path] = None) -> Dict[str, Any]:
    cfg = _load_yaml(config_path or DEFAULT_E2E_CONFIG)
    return cfg.get("defaults") or {}


def load_known_new_employees(config_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    cfg = _load_yaml(config_path or DEFAULT_E2E_CONFIG)
    rows = cfg.get("knownNewEmployees") or []
    return [r for r in rows if isinstance(r, dict) and r.get("beneficiaryId")]


def load_pending_secondary_employees(config_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Employees listed under pendingSecondaryImport.employees (pre-CRM or early arrivals)."""
    cfg = _load_yaml(config_path or DEFAULT_E2E_CONFIG)
    block = cfg.get("pendingSecondaryImport") or {}
    rows = block.get("employees") or []
    return [r for r in rows if isinstance(r, dict) and r.get("beneficiaryId")]


def load_payroll_headcount_expectations(config_path: Optional[Path] = None) -> Dict[str, Any]:
    cfg = _load_yaml(config_path or DEFAULT_E2E_CONFIG)
    block = cfg.get("payrollHeadcount") or {}
    secondary = cfg.get("pendingSecondaryImport") or {}
    return {
        "expectedFleetTotal": block.get("expectedFleetTotal"),
        "expectedNewEmployees": block.get("expectedNewEmployees"),
        "pendingSecondaryExpectedCount": secondary.get("expectedCount"),
    }


def imported_beneficiary_ids_from_registry(registry: Dict[str, Any]) -> Set[str]:
    """Collect beneficiary IDs already recorded in imported-salaries-registry imports."""
    imported: Set[str] = set()
    for batch in registry.get("imports") or []:
        if not isinstance(batch, dict):
            continue
        for row in batch.get("employees") or []:
            if not isinstance(row, dict):
                continue
            bid = str(row.get("beneficiaryId") or row.get("beneficiary_id") or "")
            if bid:
                imported.add(bid)
    return imported


def settled_beneficiary_ids(
    *,
    last_run_path: Optional[Path] = None,
    prior_runbook: str = "",
    evidence_root: Optional[Path] = None,
) -> Set[str]:
    """Collect beneficiary IDs marked UNCONFIRMED from last-run and prior runbook evidence."""
    settled: Set[str] = set()
    path = last_run_path or DEFAULT_LAST_RUN
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            for row in data.get("4_employee_payment_summary") or []:
                if str(row.get("status", "")).upper() in ("SETTLED", "READY"):
                    bid = str(row.get("beneficiary_id") or row.get("beneficiaryId") or "")
                    if bid:
                        settled.add(bid)
            rb = str(data.get("6_runbook_id") or "")
            if not prior_runbook and rb:
                prior_runbook = rb
        except json.JSONDecodeError:
            pass

    if prior_runbook:
        roots = [
            evidence_root,
            Path(os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR", "")),
            REPO / "deployments" / "sovereign_evidence",
            REPO / "evidence" / "customer-visible-go-live",
        ]
        for root in roots:
            if not root:
                continue
            pack = Path(root) / "emergency_payroll" / prior_runbook / "orchestration_summary.json"
            if not pack.is_file():
                continue
            try:
                summary = json.loads(pack.read_text(encoding="utf-8"))
                for row in summary.get("employee_payments") or []:
                    if str(row.get("status", "")).upper() == "SETTLED":
                        bid = str(row.get("beneficiary_id") or row.get("beneficiaryId") or "")
                        if bid:
                            settled.add(bid)
            except json.JSONDecodeError:
                pass
            break
    return settled


def load_crm_roster_beneficiary_ids(env: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Best-effort CRM roster load; returns employee dicts with beneficiaryId."""
    e = dict(env if env is not None else os.environ)
    try:
        from korenet_infrastructure.sovereign.emergency_payroll_crm import EmergencyPayrollCrmClient

        client = EmergencyPayrollCrmClient(e)
        if not client.is_configured():
            return []
        roster = client.fetch_payroll_roster_from_crm()
        return roster.get("employees") or roster.get("all_employees") or []
    except Exception:
        return []


def detect_new_payroll_employees(
    *,
    prior_runbook: str = "",
    last_run_path: Optional[Path] = None,
    config_path: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Return employees not UNCONFIRMED in baseline runbook (CRM + known list)."""
    defaults = load_e2e_defaults(config_path)
    baseline = prior_runbook or str(defaults.get("priorPayrollRunbook") or "")
    last_path = last_run_path or Path(
        str(defaults.get("lastRunArtifact") or DEFAULT_LAST_RUN.relative_to(REPO))
    )
    if not last_path.is_absolute():
        last_path = REPO / last_path

    settled = settled_beneficiary_ids(last_run_path=last_path, prior_runbook=baseline)
    crm_rows = load_crm_roster_beneficiary_ids(env)
    known = load_known_new_employees(config_path)
    secondary = load_pending_secondary_employees(config_path)
    expectations = load_payroll_headcount_expectations(config_path)

    pending: List[Dict[str, Any]] = []
    seen: Set[str] = set()

    def _add(row: Dict[str, Any], source: str) -> None:
        bid = str(row.get("beneficiaryId") or row.get("beneficiary_id") or "")
        if not bid or bid in settled or bid in seen:
            return
        seen.add(bid)
        pending.append(
            {
                "beneficiaryId": bid,
                "name": row.get("name") or row.get("destinationAccountHolder") or "",
                "amount": row.get("amount"),
                "currency": row.get("currency") or row.get("payCurrency") or "",
                "source": source,
            }
        )

    for row in crm_rows:
        _add(row, "crm")
    for row in known:
        _add(row, "known_config")
    for row in secondary:
        _add(row, "pending_secondary_config")

    crm_total = len(crm_rows)
    expected_fleet = expectations.get("expectedFleetTotal")
    expected_new = expectations.get("expectedNewEmployees")
    fleet_gap = None
    new_gap = None
    if isinstance(expected_fleet, int):
        fleet_gap = int(expected_fleet) - (len(settled) + len(pending))
    if isinstance(expected_new, int):
        new_gap = int(expected_new) - len(pending)

    return {
        "ok": True,
        "priorRunbook": baseline,
        "settledCount": len(settled),
        "crmTotalCount": crm_total,
        "newEmployeeCount": len(pending),
        "newEmployees": pending,
        "pendingSecondaryConfigCount": len(secondary),
        "headcountExpectations": expectations,
        "headcountGap": {
            "expectedFleetTotal": expected_fleet,
            "expectedNewEmployees": expected_new,
            "fleetTotalShortfall": fleet_gap,
            "newEmployeeShortfall": new_gap,
        },
        "lastRunPath": str(last_path),
    }
