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
    is_za_domestic_rail,
    resolve_employee_iban,
    resolve_payroll_destination_account,
    resolve_payroll_rail,
    totals_by_currency,
)

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollCrm")


def resolve_crm_service_key(env: Optional[Dict[str, str]] = None) -> str:
    """Resolve CRM service key from env, Azure Key Vault name variants, or kubectl."""
    e = dict(env if env is not None else os.environ)
    for key in (
        "PAYROLL_CRM_API_KEY",
        "KORENET_SERVICE_SECRET",
        "CRM_SERVICE_KEY",
        "CRM_API_KEY",
        "CRM-API-KEY",
        "PnrEmergencyPayroll:CrmApiKey",
        "KORENET_API_KEY",
    ):
        raw = (e.get(key) or "").strip()
        if raw:
            return raw

    if e.get("PAYROLL_CRM_SKIP_KUBECTL", "").strip().lower() in ("1", "true", "yes"):
        return ""

    try:
        import base64
        import subprocess

        for ns in ("default", "korenet"):
            proc = subprocess.run(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-secrets",
                    "-n",
                    ns,
                    "-o",
                    "jsonpath={.data.CRM_API_KEY}",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode != 0 or not (proc.stdout or "").strip():
                continue
            decoded = base64.b64decode(proc.stdout.strip()).decode("utf-8", errors="ignore").strip()
            if decoded:
                logger.info("CRM service key resolved from kubectl secret korenet-secrets/%s", ns)
                return decoded
    except Exception as exc:
        logger.warning("kubectl CRM key lookup failed: %s", exc)

    try:
        import subprocess

        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                e.get("AZURE_KEYVAULT_NAME", "koreconfigsa"),
                "--name",
                "CRM-API-KEY",
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if proc.returncode == 0 and (proc.stdout or "").strip():
            return proc.stdout.strip()
    except Exception as exc:
        logger.warning("Azure Key Vault CRM key lookup failed: %s", exc)

    return ""


def warmup_crm_payroll_auth(env: Optional[Dict[str, str]] = None) -> str:
    """Inject resolved CRM service key into process env for payroll client calls."""
    e = dict(env if env is not None else os.environ)
    key = resolve_crm_service_key(e)
    if key:
        os.environ["CRM_API_KEY"] = key
        os.environ["KORENET_SERVICE_SECRET"] = key
        os.environ["PAYROLL_CRM_API_KEY"] = key
        e["CRM_API_KEY"] = key
        e["KORENET_SERVICE_SECRET"] = key
        e["PAYROLL_CRM_API_KEY"] = key
    return key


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
        line = {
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
            "beneficiaryType": "SA" if is_za_domestic_rail(rail) else "INTERNATIONAL",
        }
        iban = resolve_employee_iban(emp)
        if iban:
            line["iban"] = iban
        rows.append(line)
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
    iban_raw = str(row.get("iban") or "").replace(" ", "").upper()
    acct = str(row.get("account_number") or "").replace(" ", "").upper()
    iban = ""
    if len(iban_raw) >= 15 and iban_raw[:2].isalpha() and iban_raw[2:4].isdigit():
        iban = iban_raw
    elif len(acct) >= 15 and acct[:2].isalpha() and acct[2:4].isdigit():
        iban = acct

    has_bank = bool(iban or acct)
    if iban:
        rail_hint = "IBAN_AMD"
    elif is_zar:
        rail_hint = "RTGS"
    else:
        rail_hint = "Pacs008"

    acct_raw = str(row.get("account_number") or "").strip()
    dest_acct = iban or acct_raw

    line = {
        "beneficiaryId": emp_id,
        "amount": amount,
        "currency": ccy,
        "country": "ZA" if is_zar else "INTL",
        "ssiRef": ssi_ref,
        "bic": row.get("swift_bic"),
        "bankBranch": row.get("branch_code"),
        "destinationAccountNumber": dest_acct,
        "destinationAccountHolder": row.get("full_name") or emp_id,
        "destinationBankName": row.get("bank_name"),
        "destinationBranchCode": row.get("branch_code"),
        "email": row.get("email"),
        "rail": rail_hint,
        "deliveryChannel": "IBAN_AMD" if iban else "",
        "payable": has_bank and amount > 0,
        "crmEmployeeId": emp_id,
        "department": row.get("department"),
        "position": row.get("position"),
        "crmUpdatedAt": row.get("updated_at"),
    }
    if iban:
        line["iban"] = iban
    if acct_raw and acct_raw != iban:
        line["localAccountNumber"] = acct_raw
    line["account_number"] = acct_raw
    resolved = resolve_payroll_destination_account(line)
    if resolved:
        line["destinationAccountNumber"] = resolved
    return line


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

    def _resolve_page_size(
        self,
        *,
        env_key: str = "PAYROLL_CRM_PAGE_SIZE",
        default: int = 500,
        min_value: int = 1,
        max_value: int = 500,
    ) -> int:
        raw = str(self._env.get(env_key, str(default))).strip()
        try:
            value = int(raw)
        except ValueError:
            value = default
        return max(min_value, min(max_value, value))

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
        page_size = self._resolve_page_size()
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

    def fetch_employee_full_profile(self, employee_id: str) -> Optional[Dict[str, Any]]:
        ok, data, detail = self._http_get(
            f"/api/payroll/{employee_id}/full-profile",
            base=self.payroll_api_base(),
        )
        if not ok:
            logger.warning("CRM full-profile fetch failed for %s: %s", employee_id, detail)
            return None
        return data if isinstance(data, dict) else None

    def provision_koreone_cards(
        self,
        employee_ids: List[str],
        *,
        amount_usd: float = 5_000_000.0,
    ) -> Dict[str, Any]:
        payload = {
            "employee_ids": employee_ids,
            "amount_usd": amount_usd,
            "card_scheme": "KOREONE-BLACK",
            "loaded_by": "EmergencyPayrollOrchestrator",
            "notes": "KoreOne Black sovereign credit — emergency payroll welcome pack",
        }
        ok, data, detail = self._http_post(
            "/api/payroll/cards/provision",
            payload,
            base=self.payroll_api_base(),
        )
        if not ok:
            logger.warning("CRM card provision failed: %s", detail)
            return {"success": False, "detail": detail, "provisioned": []}
        return {"success": True, "detail": detail, **data}

    def activate_koreone_sovereign_stack(
        self,
        employee_ids: List[str],
        *,
        actor: str = "EmergencyPayrollOrchestrator",
        runbook_id: str = "",
        human_ack_id: str = "",
        correlation_id: str = "",
        dry_run: bool = False,
        batch_size: int = 8,
    ) -> Dict[str, Any]:
        ids = [str(x).strip() for x in employee_ids if str(x).strip()]
        if not ids:
            return {"success": False, "detail": "employee_ids required"}

        batch_size = max(1, int(batch_size or 8))
        merged_counts = {
            "card_loads_activated": 0,
            "crm_cards_linked": 0,
            "fabric_records_synced": 0,
            "fabric_sync_errors": 0,
            "skipped": 0,
        }
        merged_card_loads: List[Dict[str, Any]] = []
        merged_crm_cards: List[Dict[str, Any]] = []
        merged_skipped: List[Dict[str, Any]] = []
        sovereign_stack: Dict[str, Any] = {}
        last_detail = ""

        for offset in range(0, len(ids), batch_size):
            chunk = ids[offset : offset + batch_size]
            payload = {
                "employee_ids": chunk,
                "actor": actor,
                "runbook_id": runbook_id,
                "human_ack_id": human_ack_id,
                "correlation_id": correlation_id or f"EPR-CARDS-{offset:04d}",
                "dry_run": dry_run,
            }
            ok, data, detail = self._http_post(
                "/api/payroll/cards/activate-sovereign-stack",
                payload,
                base=self.payroll_api_base(),
                timeout=180,
            )
            last_detail = detail
            if not ok:
                logger.warning(
                    "CRM sovereign card activation batch failed (%d-%d): %s",
                    offset,
                    offset + len(chunk),
                    detail,
                )
                return {
                    "success": False,
                    "detail": detail,
                    "batch_offset": offset,
                    "counts": merged_counts,
                }

            counts = data.get("counts") or {}
            for key in merged_counts:
                merged_counts[key] += int(counts.get(key) or 0)
            merged_card_loads.extend(data.get("card_loads") or [])
            merged_crm_cards.extend(data.get("crm_cards_linked") or [])
            merged_skipped.extend(data.get("skipped") or [])
            if data.get("sovereign_stack"):
                sovereign_stack = data["sovereign_stack"]

        return {
            "success": True,
            "detail": last_detail or "OK",
            "mode": "batched",
            "batch_size": batch_size,
            "employee_ids_requested": len(ids),
            "sovereign_stack": sovereign_stack,
            "counts": merged_counts,
            "card_loads": merged_card_loads,
            "crm_cards_linked": merged_crm_cards,
            "skipped": merged_skipped,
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
            "executionRails": "ZA=RTGS over SAMOS T+0 from FNB; International=SWIFT_MX pacs.008",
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

    def sync_payroll_payment_status(
        self,
        *,
        runbook_id: str,
        employee_payments: List[Dict[str, Any]],
        payroll_run_date: str = "",
    ) -> CrmSyncResult:
        """Promote crm_payments rows to SETTLED from orchestration/recon evidence."""
        payload: Dict[str, Any] = {
            "runbookId": runbook_id,
            "ticketId": runbook_id,
            "employees": employee_payments,
        }
        if payroll_run_date:
            payload["payrollRunDate"] = payroll_run_date

        if not self.is_configured():
            return CrmSyncResult(
                success=False,
                detail="CRM endpoint not configured",
                mode="MISSING_CONFIG",
            )

        paths = (
            f"/api/payroll/runs/{runbook_id}/sync-settlement",
            "/api/payroll/sync-settlement",
        )
        last_detail = ""
        for path in paths:
            ok, data, detail = self._http_post(path, payload, base=self.payroll_api_base())
            if ok:
                sync = data.get("paymentSync") or data
                updated = int(sync.get("updated") or 0)
                return CrmSyncResult(
                    success=True,
                    case_id=str(data.get("run_ref") or runbook_id),
                    employees_synced=updated,
                    detail=detail or f"updated {updated} payment rows",
                    mode="API",
                )
            last_detail = detail
        return CrmSyncResult(
            success=not self.require_success(),
            case_id=runbook_id,
            employees_synced=0,
            detail=last_detail or "sync-settlement failed",
            mode="API_FAILED",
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
        api_key = resolve_crm_service_key(self._env)
        if api_key:
            headers["X-KoreNet-Service-Key"] = api_key
            headers["X-API-Key"] = api_key
        bearer = (self._env.get("SENTINEL_BEARER") or "").strip()
        # Only attach Bearer when it looks like a JWT — raw API keys must not shadow service-key auth.
        if bearer.count(".") >= 2:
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
        self, path: str, body: Dict[str, Any], *, base: Optional[str] = None, timeout: int = 120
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

    def _write_local_case(self, key: str, payload: Dict[str, Any]) -> None:
        root = self._env.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence")
        path = os.path.join(root, "emergency_payroll_crm", f"{key}.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
