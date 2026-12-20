# -*- coding: utf-8 -*-
"""CRM integration for emergency payroll - all employees on case."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.emergency_payroll_rails import (
    is_za_domestic_rail,
    resolve_employee_iban,
    resolve_payroll_destination_account,
    resolve_payroll_rail,
    totals_by_currency,
)

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayrollCrm")

# ---------------------------------------------------------------------------
# W14-ARTIFACT-DEFAB — durable idempotency for money-adjacent CRM writes.
# provision_koreone_cards issues card value (amount_usd), activate_koreone_
# sovereign_stack activates card loads, and sync_payroll_payment_status
# promotes crm_payments rows to SETTLED — all state-changing writes with
# money effect, so they claim a durable (payment_id, instruction) record via
# the shared in-package guard BEFORE transport and record the outcome after.
# Case/ticket bookkeeping syncs (sync_emergency_payroll_case,
# update_case_status) are CRM records only and stay unguarded.
# ---------------------------------------------------------------------------
_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10 pattern)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


def _stable_leg_id(prefix: str, *parts: Any) -> str:
    """Stable economic leg identity — hashed canonical content only."""
    canon = json.dumps(list(parts), sort_keys=True, default=str)
    return f"{prefix}:{hashlib.sha256(canon.encode('utf-8')).hexdigest()[:24]}"


def _exact_amount(value: Any, *, field_name: str = "amount") -> Decimal:
    """Exact Decimal for a roster / CRM money value — no float arithmetic.

    Booleans, non-numeric and non-finite values raise ValueError (fail
    closed; ``float()`` used to pass ``nan``/``inf`` straight through)."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} {value!r} is a boolean, not a monetary value")
    try:
        d = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} {value!r} is not a decimal number") from exc
    if not d.is_finite():
        raise ValueError(f"{field_name} {value!r} is not finite")
    return d


def _wire_amount(value: Decimal, *, field_name: str = "amount") -> float:
    """JSON-number wire form of an exact amount (CRM API / roster contract).

    The CRM payroll API, the dispersal pack and the rails consumers read
    ``amount`` as a JSON number, so the wire type is unchanged. It is emitted
    only when lossless — the float's shortest repr must equal the exact
    decimal — otherwise ValueError: an amount is never silently altered on
    the way out."""
    f = float(value)
    if Decimal(repr(f)) != value:
        raise ValueError(
            f"{field_name} {value} cannot be carried as a JSON number without "
            "loss of precision (fail closed)"
        )
    return f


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
            decoded = (
                base64.b64decode(proc.stdout.strip())
                .decode("utf-8", errors="ignore")
                .strip()
            )
            if decoded:
                logger.info(
                    "CRM service key resolved from kubectl secret korenet-secrets/%s",
                    ns,
                )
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
            "amount": _wire_amount(_exact_amount(emp.get("amount", 0))),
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

    amount_exact = _exact_amount(row.get("salary_usd") or 0, field_name="salary_usd")
    amount = _wire_amount(amount_exact, field_name="salary_usd")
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
        "payable": has_bank and amount_exact > 0,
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
            (
                self._env.get("PnrEmergencyPayroll:CrmApiEndpoint")
                or self._env.get("CRM_API_ENDPOINT")
                or self._env.get("Escalation:Crm:CrmApiEndpoint")
                or "https://crm.korenet.cloud/api/v1"
            )
            .strip()
            .rstrip("/")
        )

    def payroll_api_base(self) -> str:
        explicit = (
            (
                self._env.get("CRM_PAYROLL_API_BASE")
                or self._env.get("PnrEmergencyPayroll:CrmPayrollApiBase")
                or ""
            )
            .strip()
            .rstrip("/")
        )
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
        return self._env.get("PAYROLL_REQUIRE_CRM", "1").strip().lower() in (
            "1",
            "true",
            "yes",
        )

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
            ok, data, detail = self._http_get(
                f"/api/payroll?{query}", base=self.payroll_api_base()
            )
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
            crm_payroll_row_to_roster_line(row, default_ssi_zar=default_ssi_zar)
            for row in all_rows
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
            logger.warning(
                "CRM full-profile fetch failed for %s: %s", employee_id, detail
            )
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
        # W14: card provisioning issues value (amount_usd) — durable claim first.
        sorted_ids = sorted(str(x) for x in employee_ids)
        leg_id = _stable_leg_id("EPR-CARDPROV", sorted_ids, amount_usd, "KOREONE-BLACK")
        instruction = {
            "op": "crm_payroll_card_provision",
            "employee_ids": sorted_ids,
            "amount_usd": amount_usd,
            "card_scheme": "KOREONE-BLACK",
        }
        ok, data, detail, _mode = self._guarded_money_post(
            "/api/payroll/cards/provision",
            payload,
            payment_id=leg_id,
            instruction=instruction,
            channel="emergency-payroll-crm-card-provision",
            base=self.payroll_api_base(),
        )
        if _mode in ("GUARD_UNAVAILABLE", "IDEMPOTENT_BLOCKED"):
            logger.warning("CRM card provision refused: %s", detail)
            return {
                "success": False,
                "detail": detail,
                "provisioned": [],
                "mode": _mode,
            }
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
            # W14: sovereign-stack activation loads card value + Fabric sync —
            # each chunk is a separate claimed leg (stable per employee set).
            chunk_sorted = sorted(chunk)
            leg_id = _stable_leg_id("EPR-CARDSTACK", chunk_sorted, actor, bool(dry_run))
            instruction = {
                "op": "crm_payroll_card_activate_sovereign_stack",
                "employee_ids": chunk_sorted,
                "actor": actor,
                "dry_run": bool(dry_run),
            }
            ok, data, detail, _mode = self._guarded_money_post(
                "/api/payroll/cards/activate-sovereign-stack",
                payload,
                payment_id=leg_id,
                instruction=instruction,
                channel="emergency-payroll-crm-card-stack",
                base=self.payroll_api_base(),
                timeout=180,
            )
            if _mode in ("GUARD_UNAVAILABLE", "IDEMPOTENT_BLOCKED"):
                logger.warning(
                    "CRM sovereign card activation batch refused (%d-%d): %s",
                    offset,
                    offset + len(chunk),
                    detail,
                )
                return {
                    "success": False,
                    "detail": detail,
                    "mode": _mode,
                    "batch_offset": offset,
                    "counts": merged_counts,
                }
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
            return CrmSyncResult(
                success=True, case_id=case_id, detail="local update", mode="LOCAL"
            )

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
        # W14: sync-settlement promotes crm_payments rows to SETTLED — a
        # settlement-state write, so it claims a durable leg first. One claim
        # covers the endpoint-fallback loop (same economic instruction).
        idem = _payment_idempotency()
        if idem is None:
            return CrmSyncResult(
                success=False,
                detail="payment idempotency guard unavailable; refusing sync-settlement",
                mode="GUARD_UNAVAILABLE",
                case_id=runbook_id,
            )
        emp_ids = sorted(
            str(
                e.get("employeeId")
                or e.get("employee_id")
                or e.get("beneficiaryId")
                or ""
            )
            for e in employee_payments
        )
        leg_id = _stable_leg_id("EPR-SYNCSETTLE", runbook_id, emp_ids, payroll_run_date)
        instruction = {
            "op": "crm_payroll_sync_settlement",
            "runbookId": runbook_id,
            "ticketId": runbook_id,
            "payrollRunDate": payroll_run_date,
            "employee_ids": emp_ids,
        }
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, leg_id, instruction, channel="emergency-payroll-crm-sync-settle"
        )
        if claim is None or getattr(claim, "status", None) != "proceed":
            cdetail = getattr(claim, "detail", "") or claim_err or "claim not proceed"
            return CrmSyncResult(
                success=False,
                case_id=runbook_id,
                detail=f"sync-settlement not dispatched ({getattr(claim, 'status', 'error')}): {cdetail}",
                mode="IDEMPOTENT_BLOCKED",
            )
        last_detail = ""
        statuses: List[int] = []
        for path in paths:
            ok, data, detail, status = self._http_post_status(
                path, payload, base=self.payroll_api_base()
            )
            if ok:
                sync = data.get("paymentSync") or data
                updated = int(sync.get("updated") or 0)
                idem.finish_leg(
                    guard,
                    leg_id,
                    instruction,
                    idem.STATUS_ACKNOWLEDGED,
                    detail=(detail or f"updated {updated} payment rows")[:200],
                )
                return CrmSyncResult(
                    success=True,
                    case_id=str(data.get("run_ref") or runbook_id),
                    employees_synced=updated,
                    detail=detail or f"updated {updated} payment rows",
                    mode="API",
                )
            last_detail = detail
            statuses.append(status)
        # rejected only when every attempt was a definitive 4xx; any 5xx or
        # transport failure makes the leg indeterminate (never auto-resubmit).
        if statuses and all(400 <= s < 500 for s in statuses):
            outcome = idem.STATUS_REJECTED
        elif statuses and all(s for s in statuses):
            outcome = idem.http_status_outcome(statuses[-1])
        else:
            outcome = idem.leg_failure_outcome(last_detail)
        idem.finish_leg(guard, leg_id, instruction, outcome, detail=last_detail[:200])
        return CrmSyncResult(
            success=not self.require_success(),
            case_id=runbook_id,
            employees_synced=0,
            detail=last_detail or "sync-settlement failed",
            mode="API_FAILED",
        )

    def _post_emergency_case(
        self, payload: Dict[str, Any]
    ) -> tuple[bool, Dict[str, Any], str]:
        paths = (
            "/api/payroll/emergency-case",
            "/api/v1/cases/emergency-payroll",
        )
        last_detail = ""
        for path in paths:
            ok, data, detail = self._http_post(
                path, payload, base=self.payroll_api_base()
            )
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
            ok, data, detail = self._http_post(
                path, payload, base=self.payroll_api_base()
            )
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
        self,
        path: str,
        body: Dict[str, Any],
        *,
        base: Optional[str] = None,
        timeout: int = 120,
    ) -> tuple[bool, Dict[str, Any], str]:
        ok, data, detail, _status = self._http_post_status(
            path, body, base=base, timeout=timeout
        )
        return ok, data, detail

    def _http_post_status(
        self,
        path: str,
        body: Dict[str, Any],
        *,
        base: Optional[str] = None,
        timeout: int = 120,
    ) -> tuple[bool, Dict[str, Any], str, int]:
        """POST returning (ok, data, detail, http_status). status=0 on transport error."""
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
                status = int(getattr(resp, "status", 0) or 0)
                if status < 200 or status >= 300:
                    return False, data, raw, status
                return True, data, "OK", status
        except urllib.error.HTTPError as exc:
            code = int(getattr(exc, "code", 0) or 0)
            return False, {}, exc.read().decode() if exc.fp else str(exc), code
        except Exception as exc:
            return False, {}, str(exc), 0

    def _guarded_money_post(
        self,
        path: str,
        body: Dict[str, Any],
        *,
        payment_id: str,
        instruction: Dict[str, Any],
        channel: str,
        base: Optional[str] = None,
        timeout: int = 120,
    ) -> tuple[bool, Dict[str, Any], str, str]:
        """Idempotency-claimed POST for money-adjacent CRM writes.

        Returns (ok, data, detail, guard_mode). Fails closed when the
        durable guard is unavailable, already acknowledged, or indeterminate.
        """
        idem = _payment_idempotency()
        if idem is None:
            return (
                False,
                {},
                "payment idempotency guard unavailable; refusing money-adjacent write",
                "GUARD_UNAVAILABLE",
            )
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, payment_id, instruction, channel=channel
        )
        if claim is None or getattr(claim, "status", None) != "proceed":
            cdetail = getattr(claim, "detail", "") or claim_err or "claim not proceed"
            return (
                False,
                {},
                f"idempotency claim blocked ({getattr(claim, 'status', 'error')}): {cdetail}",
                "IDEMPOTENT_BLOCKED",
            )
        ok, data, detail, status = self._http_post_status(
            path, body, base=base, timeout=timeout
        )
        outcome = idem.http_status_outcome(status)
        idem.finish_leg(guard, payment_id, instruction, outcome, detail=detail[:200])
        return ok, data, detail, "API"

    def _write_local_case(self, key: str, payload: Dict[str, Any]) -> None:
        root = self._env.get(
            "KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence"
        )
        path = os.path.join(root, "emergency_payroll_crm", f"{key}.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
