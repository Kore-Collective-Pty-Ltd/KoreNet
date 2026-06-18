# -*- coding: utf-8 -*-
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


def settled_beneficiary_ids(
    *,
    last_run_path: Optional[Path] = None,
    prior_runbook: str = "",
    evidence_root: Optional[Path] = None,
) -> Set[str]:
    """Collect beneficiary IDs marked SETTLED from last-run and prior runbook evidence."""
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
    """Return employees not SETTLED in baseline runbook (CRM + known list)."""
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

    return {
        "ok": True,
        "priorRunbook": baseline,
        "settledCount": len(settled),
        "newEmployeeCount": len(pending),
        "newEmployees": pending,
        "lastRunPath": str(last_path),
    }
