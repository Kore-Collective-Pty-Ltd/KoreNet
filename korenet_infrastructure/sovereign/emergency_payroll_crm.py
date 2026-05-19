# -*- coding: utf-8 -*-
"""CRM integration for emergency payroll - all employees on case."""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.emergency_payroll_rails import (
    RAIL_PASA_199,
    resolve_payroll_rail,
    totals_by_currency,
)

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollCrm")


@dataclass
class CrmSyncResult:
    success: bool
    case_id: str = ""
    employees_synced: int = 0
    detail: str = ""
    mode: str = "API"


def roster_employees_for_crm(roster: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Full employee roster payload for CRM case (all beneficiaries)."""
    rows: List[Dict[str, Any]] = []
    source = roster.get("all_employees") or roster.get("employees", [])
    for emp in source:
        rail = resolve_payroll_rail(emp)
        rows.append(
            {
                "beneficiaryId": str(emp.get("beneficiaryId", "")),
                "amount": float(emp.get("amount", 0)),
                "currency": str(emp.get("currency", "ZAR")).upper(),
                "country": str(emp.get("country", "ZA")).upper(),
                "rail": rail,
                "ssiRef": emp.get("ssiRef"),
                "bic": emp.get("bic"),
                "bankBranch": emp.get("bankBranch") or emp.get("destinationBranchCode"),
                "destinationAccountNumber": emp.get("destinationAccountNumber"),
                "destinationAccountHolder": emp.get("destinationAccountHolder"),
                "destinationBankName": emp.get("destinationBankName"),
                "destinationBranchCode": emp.get("destinationBranchCode"),
                "email": emp.get("email"),
                "beneficiaryType": "SA" if rail == RAIL_PASA_199 else "INTERNATIONAL",
            }
        )
    return rows


def crm_payroll_row_to_roster_line(
    row: Dict[str, Any],
    *,
    default_ssi_zar: str = "KORE-STD-SETTLEMENT-ZAR-001",
) -> Dict[str, Any]:
    """Map crm_payroll_employees row to sovereign emergency payroll roster line."""
    ccy = str(row.get("currency") or "USD").strip().upper()
    is_zar = ccy == "ZAR"
    emp_id = str(row.get("employee_id") or "")
    ben_uuid = row.get("beneficiary_id")
    if ben_uuid:
        ssi_ref = f"KORE-BEN-{ben_uuid}"
    elif is_zar:
        ssi_ref = default_ssi_zar
    else:
        ssi_ref = f"KORE-EMP-{emp_id}"

    amount = float(row.get("salary_usd") or 0)
    has_bank = bool(str(row.get("account_number") or "").strip())
    rail_hint = "eft" if is_zar else "Pacs008"

    return {
        "beneficiaryId": emp_id,
        "amount": amount,
        "currency": ccy,
        "country": "ZA" if is_zar else "INTL",
        "ssiRef": ssi_ref,
        "bic": row.get("swift_bic"),
        "bankBranch": row.get("branch_code"),
        "destinationAccountNumber": row.get("account_number"),
        "destinationAccountHolder": row.get("full_name") or emp_id,
        "destinationBankName": row.get("bank_name"),
        "destinationBranchCode": row.get("branch_code"),
        "email": row.get("email"),
        "rail": rail_hint,
        "payable": has_bank and amount > 0,
        "crmEmployeeId": emp_id,
        "department": row.get("department"),
        "position": row.get("position"),
    }


class EmergencyPayrollCrmClient:
    """CRM payroll roster fetch + emergency payroll case sync."""

    def __init__(self, env: Optional[Dict[str, str]] = None):
        self._env = dict(env if env is not None else os.environ)

    def endpoint(self) -> str:
        return (
            self._env.get("PnrEmergencyPayroll:CrmApiEndpoint")
            or self._env.get("CRM_API_ENDPOINT")
            or self._env.get("Escalation:Crm:CrmApiEndpoint")
            or "https://crm.korenet.cloud/api/v1"
        ).strip().rstrip("/")

    def payroll_api_base(self) -> str:
        explicit = (
            self._env.get("CRM_PAYROLL_API_BASE")
            or self._env.get("PnrEmergencyPayroll:CrmPayrollApiBase")
            or ""
        ).strip().rstrip("/")
        if explicit:
            return explicit
        base = self.endpoint()
        if base.endswith("/api/v1"):
            return base[: -len("/api/v1")]
        return base or "https://crm.korenet.cloud"

    def is_configured(self) -> bool:
        return bool(self.endpoint() or self.payroll_api_base())

    def require_success(self) -> bool:
        if not self.is_configured():
            return False
        return self._env.get("PAYROLL_REQUIRE_CRM", "1").strip().lower() in ("1", "true", "yes")

    def fetch_payroll_roster_from_crm(
        self,
        *,
        status: str = "ACTIVE",
        payable_only: bool = False,
        default_ssi_zar: str = "KORE-STD-SETTLEMENT-ZAR-001",
    ) -> Dict[str, Any]:
        """
        Load all payroll employees from crm.korenet.cloud (crm_payroll_employees).

        Returns employees (execution set) and all_employees (full CRM set for case sync).
        """
        page_size = min(200, int(self._env.get("PAYROLL_CRM_PAGE_SIZE", "200")))
        status_filter = self._env.get("PAYROLL_CRM_STATUS", status)
        all_rows: List[Dict[str, Any]] = []
        page = 1
        total = None

        while True:
            query = f"status={status_filter}&limit={page_size}&page={page}"
            ok, data, detail = self._http_get(f"/api/payroll?{query}", base=self.payroll_api_base())
            if not ok:
                raise RuntimeError(f"CRM payroll fetch failed: {detail}")

            batch = data.get("employees") or data.get("data") or []
            if not isinstance(batch, list):
                batch = []
            all_rows.extend(batch)
            total = int(data.get("total") or len(all_rows))
            if len(all_rows) >= total or not batch:
                break
            page += 1

        mapped = [
            crm_payroll_row_to_roster_line(row, default_ssi_zar=default_ssi_zar) for row in all_rows
        ]
        payable = [e for e in mapped if e.get("payable")]
        exec_rows = payable if payable_only else mapped

        return {
            "employees": exec_rows,
            "all_employees": mapped,
            "meta": {
                "source": "crm.korenet.cloud",
                "status_filter": status_filter,
                "total_in_crm": len(mapped),
                "payable_count": len(payable),
                "execution_count": len(exec_rows),
            },
        }

    def sync_emergency_payroll_case(
        self,
        *,
        runbook_id: str,
        correlation_id: str,
        batch_name: str,
        roster: Dict[str, Any],
        roster_hash: str,
        payroll_run_date: str,
        source_label: str,
        source_ssi: str,
        source_vault_id: str,
        source_account: str,
        phase: str = "INITIATED",
        approvals: Optional[List[Dict[str, Any]]] = None,
    ) -> CrmSyncResult:
        employees = roster_employees_for_crm(roster)
        totals_source = roster.get("all_employees") or roster.get("employees", [])
        totals = totals_by_currency(totals_source)

        payload = {
            "caseType": "EMERGENCY-PAYROLL-RELEASE",
            "priority": "CRITICAL",
            "title": f"EMERGENCY PAYROLL - {batch_name}",
            "ticketId": runbook_id,
            "correlationId": correlation_id,
            "batchName": batch_name,
            "payrollRunDate": payroll_run_date,
            "payrollRosterHash": roster_hash,
            "employeeCount": len(employees),
            "employees": employees,
            "totalAmountByCurrency": totals,
            "sourceAccount": source_label,
            "sourceSsiRef": source_ssi,
            "sourceVaultId": source_vault_id,
            "sourceAccountNumber": source_account,
            "executionRails": "ZA=PASA_199 from FNB; International=SWIFT_MX pacs.008",
            "status": phase,
            "approvals": approvals or [],
        }

        if not self.is_configured():
            if self.require_success():
                return CrmSyncResult(
                    success=False,
                    detail="CRM endpoint not configured (PAYROLL_REQUIRE_CRM=1)",
                    mode="MISSING_CONFIG",
                )
            case_id = f"CRM-LOCAL-{runbook_id}"
            self._write_local_case(runbook_id, payload)
            return CrmSyncResult(
                success=True,
                case_id=case_id,
                employees_synced=len(employees),
                detail="CRM not configured - local evidence case only",
                mode="LOCAL_EVIDENCE",
            )

        ok, data, detail = self._post_emergency_case(payload)
        case_id = str(data.get("caseId") or data.get("case_id") or runbook_id)
        if ok:
            return CrmSyncResult(
                success=True,
                case_id=case_id,
                employees_synced=len(employees),
                detail=detail,
            )
        self._write_local_case(runbook_id, payload)
        if self.require_success():
            return CrmSyncResult(
                success=False,
                case_id=case_id,
                employees_synced=len(employees),
                detail=detail,
                mode="API_FAILED",
            )
        return CrmSyncResult(
            success=True,
            case_id=case_id,
            employees_synced=len(employees),
            detail=f"CRM API failed - local evidence: {detail}",
            mode="LOCAL_FALLBACK",
        )

    def update_case_status(
        self,
        case_id: str,
        *,
        runbook_id: str,
        phase: str,
        execution_status: str,
        employee_payments: List[Dict[str, Any]],
        korechain_anchor: str = "",
        pasa_batch: str = "",
        swift_mx_batch: str = "",
    ) -> CrmSyncResult:
        payload = {
            "ticketId": runbook_id,
            "status": phase,
            "executionStatus": execution_status,
            "employees": employee_payments,
            "korechainAnchor": korechain_anchor,
            "pasaBatchReference": pasa_batch,
            "swiftMxBatchReference": swift_mx_batch,
        }
        if not self.is_configured():
            self._write_local_case(f"{runbook_id}-final", payload)
            return CrmSyncResult(success=True, case_id=case_id, detail="local update", mode="LOCAL")

        ok, data, detail = self._post_emergency_case_update(case_id, payload)
        return CrmSyncResult(
            success=ok or not self.require_success(),
            case_id=case_id,
            employees_synced=len(employee_payments),
            detail=detail,
            mode="API" if ok else "LOCAL_FALLBACK",
        )

    def _post_emergency_case(self, payload: Dict[str, Any]) -> tuple[bool, Dict[str, Any], str]:
        paths = (
            "/api/payroll/emergency-case",
            "/api/v1/cases/emergency-payroll",
        )
        last_detail = ""
        for path in paths:
            ok, data, detail = self._http_post(path, payload, base=self.payroll_api_base())
            if ok:
                return True, data, detail
            last_detail = detail
        return False, {}, last_detail

    def _post_emergency_case_update(
        self, case_id: str, payload: Dict[str, Any]
    ) -> tuple[bool, Dict[str, Any], str]:
        paths = (
            f"/api/payroll/emergency-case/{case_id}/update",
            f"/api/v1/cases/{case_id}/emergency-payroll/update",
        )
        last_detail = ""
        for path in paths:
            ok, data, detail = self._http_post(path, payload, base=self.payroll_api_base())
            if ok:
                return True, data, detail
            last_detail = detail
        return False, {}, last_detail

    def _auth_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        api_key = (
            self._env.get("PAYROLL_CRM_API_KEY")
            or self._env.get("KORENET_SERVICE_SECRET")
            or self._env.get("CRM_SERVICE_KEY")
            or self._env.get("CRM_API_KEY")
            or self._env.get("PnrEmergencyPayroll:CrmApiKey")
            or self._env.get("KORENET_API_KEY")
            or ""
        )
        if api_key:
            headers["X-KoreNet-Service-Key"] = api_key
            headers["X-API-Key"] = api_key
        bearer = self._env.get("SENTINEL_BEARER", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    def _http_get(
        self, path: str, *, base: Optional[str] = None, timeout: int = 60
    ) -> tuple[bool, Dict[str, Any], str]:
        root = (base or self.endpoint()).rstrip("/")
        url = path if path.startswith("http") else f"{root}/{path.lstrip('/')}"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode()
                data = json.loads(raw) if raw else {}
                if resp.status < 200 or resp.status >= 300:
                    return False, data, raw
                return True, data, "OK"
        except urllib.error.HTTPError as exc:
            return False, {}, exc.read().decode() if exc.fp else str(exc)
        except Exception as exc:
            return False, {}, str(exc)

    def _http_post(
        self, path: str, body: Dict[str, Any], *, base: Optional[str] = None
    ) -> tuple[bool, Dict[str, Any], str]:
        root = (base or self.endpoint()).rstrip("/")
        url = path if path.startswith("http") else f"{root}/{path.lstrip('/')}"
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers=self._auth_headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read().decode()
                data = json.loads(raw) if raw else {}
                if resp.status < 200 or resp.status >= 300:
                    return False, data, raw
                return True, data, "OK"
        except urllib.error.HTTPError as exc:
            return False, {}, exc.read().decode() if exc.fp else str(exc)
        except Exception as exc:
            return False, {}, str(exc)

    def _write_local_case(self, key: str, payload: Dict[str, Any]) -> None:
        root = self._env.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence")
        path = os.path.join(root, "emergency_payroll_crm", f"{key}.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
