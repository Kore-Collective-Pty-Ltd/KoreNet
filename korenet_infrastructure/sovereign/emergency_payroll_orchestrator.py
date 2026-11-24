# -*- coding: utf-8 -*-
"""
Emergency Payroll Sovereign Orchestration - fail-closed, automated by default.

Agents mapped to waypoints in config/vaults/emergency-payroll-sovereign-vault-pairing.yaml
Pairing: FNB_ZAR_NOMFC_PRIMARY (4one7 Movement FNB) -> STANDBANK_ZAR_CORRIDOR -> EMPLOYEE_ACCOUNT
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sys
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.emergency_payroll_config import (
    EmergencyPayrollConfig,
    VaultConfigEntry,
    load_emergency_payroll_config,
)
from korenet_infrastructure.sovereign.emergency_payroll_crm import EmergencyPayrollCrmClient
from korenet_infrastructure.sovereign.emergency_payroll_rails import (
    RAIL_IBAN_AMD,
    RAIL_PASA,
    RAIL_SAMOS_RTGS,
    RAIL_SWIFT_MX,
    batch_manifest,
    build_hub_to_corridor_pasa_payload,
    build_iban_amd_payload,
    build_pasa_payload,
    build_samos_rtgs_payload,
    build_swift_mx_payload,
    is_za_domestic_rail,
    resolve_employee_iban,
    resolve_payroll_destination_account,
    resolve_payroll_rail,
    split_roster_by_channel,
    split_roster_by_rail,
)
from korenet_infrastructure.sovereign.emergency_payroll_paypack import (
    generate_per_payment_paypacks,
    production_forbids_payroll_simulation,
)
from korenet_infrastructure.sovereign.emergency_payroll_waypoints import (
    EmergencyPayrollWaypointRunner,
)
from korenet_infrastructure.sovereign.sovereign_stack_override import evaluate_sovereign_stack_override
from korenet_infrastructure.sovereign.bank_channel_ack import (
    CorridorBankChannelAck,
    allow_payroll_synthetic_completion,
    assert_corridor_bank_channel_ack,
    is_payment_bank_ack_satisfied,
    is_synthetic_ack_reference,
    record_corridor_bank_channel_ack,
)
from korenet_infrastructure.sovereign.standard_bank_corridor_provision import (
    validate_hub_to_corridor,
)
from korenet_infrastructure.sovereign.standard_bank_kip_onboarding import (
    STANDBANK_VAULT_ID,
    StandardBankKipOnboarding,
)
from korenet_infrastructure.sovereign.treasury_orchestrator import TreasuryOrchestrator
from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayroll")

CEO_AUTHORITY = "Bryan Maiden CEO"
CFO_AUTHORITY = "Zaheer Sheikh CFO"
CFO_ALT_AUTHORITY = "Buddy Ford CFO"
REQUIRED_APPROVAL_STATEMENT = "APPROVED FOR EMERGENCY PAYROLL RELEASE"
EXECUTION_STATUS_READY = "READY"
EXECUTION_STATUS_BLOCKED = "BLOCKED"

# W9-PAYROLL-ORCH: durable per-leg idempotency. The PaymentGuard lives in
# Scripts/payment_idempotency.py (gitignored Scripts tree); it is imported
# lazily so this module still loads where Scripts/ is absent — dispatch then
# fails closed rather than moving money unguarded.
_IDEM_MODULE = None
_IDEM_MODULE_LOADED = False


def _load_payment_idempotency_module():
    """Import Scripts/payment_idempotency.py regardless of caller cwd."""
    global _IDEM_MODULE, _IDEM_MODULE_LOADED
    if _IDEM_MODULE_LOADED:
        return _IDEM_MODULE
    _IDEM_MODULE_LOADED = True
    repo = Path(__file__).resolve().parents[2]
    scripts_dir = repo / "Scripts"
    if scripts_dir.is_dir() and str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    try:
        import payment_idempotency as pi  # type: ignore

        _IDEM_MODULE = pi
    except Exception as exc:  # noqa: BLE001 - fail closed at dispatch time
        logger.warning("payment_idempotency unavailable: %s", exc)
        _IDEM_MODULE = None
    return _IDEM_MODULE


@dataclass
class HumanApproval:
    authority_ref: str
    approval_statement: str
    approved_at_utc: str
    justification: str = ""


@dataclass
class EmployeePaymentSummary:
    beneficiary_id: str
    amount: float
    currency: str
    status: str
    rail: str
    masked_account: str = ""
    eft_reference: str = ""
    bank_ack: str = ""


@dataclass
class EmergencyPayrollOrchestrationResult:
    runbook_id: str
    audit_reference: str
    execution_status: str
    blocked_reason: Optional[str]
    vault_pairing_chain: List[str]
    standard_bank_vault_status: str
    kip_session_id: str
    employee_payments: List[EmployeePaymentSummary]
    evidence_pack_dir: str
    korechain_anchor: str
    phases_completed: List[str] = field(default_factory=list)
    waypoints_completed: List[str] = field(default_factory=list)
    human_bank_submission_required: bool = False
    dispatch_halted: bool = False
    eft_batch_reference: str = ""
    mt199_reference: str = ""
    parallel_tier: str = "PARALLEL_250"
    parallel_batch_id: str = ""
    crm_case_id: str = ""
    crm_employees_synced: int = 0
    crm_payroll_total: int = 0
    crm_roster_source: str = "file"
    pasa_batch_reference: str = ""
    swift_mx_batch_reference: str = ""
    iban_amd_batch_reference: str = ""
    corridor_bank_channel_ack: str = ""
    corridor_bank_channel_ack_by: str = ""
    run_id: str = ""
    payroll_period: str = ""


class EmergencyPayrollOrchestrator:
    """Fail-closed emergency payroll with Standard Bank corridor."""

    def __init__(
        self,
        hmac_key=None,
        env=None,
        evidence_root=None,
        roster_path: Optional[str] = None,
        pairing_config_path: Optional[str] = None,
    ):
        self._env = dict(env if env is not None else os.environ)
        self._hmac_key = hmac_key if hmac_key is not None else load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        repo = Path(__file__).resolve().parents[2]
        self._roster_path = roster_path or self._env.get("PAYROLL_ROSTER_PATH", "").strip() or str(
            repo / "artifacts" / "emergency_payroll" / "roster-proceed.json"
        )
        pairing_path = Path(
            pairing_config_path
            or repo / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
        )
        self._config: EmergencyPayrollConfig = load_emergency_payroll_config(pairing_path)
        self._primary: VaultConfigEntry = self._config.primary_vault()
        self._corridor: VaultConfigEntry = self._config.corridor_vault()
        self._vault = VaultOrchestrator(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)
        self._treasury = TreasuryOrchestrator(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)
        self._kip = StandardBankKipOnboarding(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)
        self._waypoints = EmergencyPayrollWaypointRunner(
            self._config,
            self._hmac_key,
            Path(self._evidence_root),
            self._env,
            self._api_base(),
        )
        self._crm = EmergencyPayrollCrmClient(self._env)
        # W9-PAYROLL-ORCH idempotency state (lazy).
        self._idem_guard = None
        self._idem_guard_loaded = False
        self._run_claim = None  # (guard, payment_id, instruction) once claimed
        self._payroll_period = ""
        self._run_id = ""

    def execute(
        self,
        *,
        approvals: Optional[List[HumanApproval]] = None,
        emergency_override: bool = False,
        override_justification: str = "",
        payroll_funds_zar: Optional[float] = None,
        require_operator_handover: Optional[bool] = None,
        allow_dispatch_without_human: Optional[bool] = None,
        run_id: Optional[str] = None,
        payroll_period: Optional[str] = None,
    ) -> EmergencyPayrollOrchestrationResult:
        if require_operator_handover is None:
            require_operator_handover = self._config.operator_handover_required or self._env_bool(
                "PAYROLL_OPERATOR_HANDOVER_REQUIRED", False
            )
        if allow_dispatch_without_human is not None:
            require_operator_handover = not allow_dispatch_without_human

        # W9-PAYROLL-ORCH: optional stable run identity. When ``run_id`` (or
        # env EPR_RUN_ID / PAYROLL_RUN_ID) is supplied the runbook_id becomes
        # deterministic so reruns of the same payroll batch dedupe at run
        # level via the PaymentGuard run claim. Without it the historical
        # timestamp+uuid runbook is minted and every call is a distinct run.
        self._run_id = (
            (run_id or "").strip()
            or (self._env.get("EPR_RUN_ID") or "").strip()
            or (self._env.get("PAYROLL_RUN_ID") or "").strip()
        )
        self._payroll_period = (
            (payroll_period or "").strip()
            or (self._env.get("PAYROLL_PERIOD") or "").strip()
            or (self._env.get("EPR_PAYROLL_PERIOD") or "").strip()
        )
        self._run_claim = None
        if self._run_id:
            safe_run = re.sub(r"[^A-Za-z0-9._-]+", "-", self._run_id).strip("- ")[:80]
            runbook_id = f"EPR-RB-{safe_run or 'STABLE-RUN'}"
        else:
            runbook_id = f"EPR-RB-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        audit_ref = hashlib.sha256(runbook_id.encode()).hexdigest()[:24]
        pack_dir = Path(self._evidence_root) / "emergency_payroll" / runbook_id
        pack_dir.mkdir(parents=True, exist_ok=True)

        pairing_chain = list(self._config.pairing_chain)
        if not pairing_chain:
            pairing_chain = [self._primary.vault_id, self._corridor.vault_id, "EMPLOYEE_ACCOUNT"]

        result = EmergencyPayrollOrchestrationResult(
            runbook_id=runbook_id,
            audit_reference=audit_ref,
            execution_status=EXECUTION_STATUS_BLOCKED,
            blocked_reason=None,
            vault_pairing_chain=pairing_chain,
            standard_bank_vault_status=self._corridor.state,
            kip_session_id="",
            employee_payments=[],
            evidence_pack_dir=str(pack_dir),
            korechain_anchor="",
            run_id=self._run_id,
            payroll_period=self._payroll_period,
        )

        phases: List[str] = []
        wp_ids: List[str] = []

        seal_phase(
            self._hmac_key,
            pack_dir,
            "vault-register",
            {
                "pairing_id": self._config.pairing_id,
                "vaults": [
                    {
                        "vault_id": v.vault_id,
                        "currency": v.currency,
                        "role": v.role,
                        "state": v.state,
                        "ssi_ref": v.ssi_ref,
                        "account_ref": v.account_ref,
                    }
                    for v in self._config.vaults
                ],
                "topology": "hub_and_corridor",
            },
        )
        phases.append("REGISTER")

        kip = self._kip.run(
            ledger_balance_zar=payroll_funds_zar or self._env_float("PAYROLL_VAULT_BALANCE_ZAR"),
            koreledger_balance_zar=payroll_funds_zar or self._env_float("KORELEDGER_BALANCE_ZAR"),
        )
        result.kip_session_id = kip.kip_session_id
        wp = self._waypoints.run(
            "KIP_ONBOARDING",
            pack_dir,
            {
                "runbook_id": runbook_id,
                "success": kip.success,
                "kip_session_id": kip.kip_session_id,
            },
        )
        phases.append("KIP_ONBOARDING")
        wp_ids.append(wp.waypoint_id)

        if not kip.success:
            override = evaluate_sovereign_stack_override(self._env)
            if override.active:
                result.standard_bank_vault_status = "KIP_SOVEREIGN_OVERRIDE"
                seal_phase(
                    self._hmac_key,
                    pack_dir,
                    "kip-sovereign-override",
                    {
                        "reason": override.reason,
                        "authority_chain": list(override.authority_chain),
                        "armed_by": override.armed_by,
                    },
                )
            else:
                result.blocked_reason = kip.halted_reason or "Standard Bank KIP onboarding failed"
                result.standard_bank_vault_status = "KIP_FAILED"
                return self._halt(result, phases, wp_ids, roster=None, approvals=approvals or [], pack_dir=pack_dir)

        result.standard_bank_vault_status = "KIP_SYNCED"
        result.korechain_anchor = kip.korechain_anchor

        corridor_ok, corridor_checks, corridor_failures = validate_hub_to_corridor(self._config)
        seal_phase(
            self._hmac_key,
            pack_dir,
            "corridor-gate",
            {
                "ok": corridor_ok,
                "checks": corridor_checks,
                "failures": corridor_failures,
                "hub_vault_id": self._primary.vault_id,
                "corridor_vault_id": self._corridor.vault_id,
            },
        )
        if not corridor_ok:
            result.blocked_reason = (
                corridor_failures[0] if corridor_failures else "corridor_not_provisioned"
            )
            result.standard_bank_vault_status = self._corridor.state
            return self._halt(result, phases, wp_ids, roster=None, approvals=approvals or [], pack_dir=pack_dir)

        roster = self._load_roster()
        result.crm_roster_source = str(roster.get("meta", {}).get("source", "file"))
        result.crm_payroll_total = int(
            roster.get("meta", {}).get("total_in_crm", len(roster.get("all_employees", roster.get("employees", []))))
        )
        roster_for_crm = {
            "employees": roster.get("employees", []),
            "all_employees": roster.get("all_employees") or roster.get("employees", []),
        }
        # Resolve the payroll period used for per-leg idempotency identity:
        # explicit param/env first, then roster meta, then current UTC month.
        self._payroll_period = self._resolve_payroll_period(roster)
        result.payroll_period = self._payroll_period
        result.run_id = self._run_id

        total_zar = sum(
            float(e.get("amount", 0))
            for e in roster.get("employees", [])
            if str(e.get("currency", "")).upper() == "ZAR"
        )
        wp = self._waypoints.run(
            "INITIATE",
            pack_dir,
            {
                "runbook_id": runbook_id,
                "batch_tag": "EMERGENCY",
                "employee_count": len(roster.get("employees", [])),
                "crm_payroll_total": result.crm_payroll_total,
                "total_zar": total_zar,
                "roster_hash": self._roster_hash(roster),
                "payroll_source_vault": self._primary.vault_id,
                "payroll_source_label": self._primary.entity or "The 4one7 Movement NPO (FNB)",
                "payroll_source_account": self._primary.account_ref,
                "payroll_source_ssi": self._primary.ssi_ref,
            },
        )
        phases.append("INITIATE")
        wp_ids.append(wp.waypoint_id)

        crm_sync = self._crm.sync_emergency_payroll_case(
            runbook_id=runbook_id,
            correlation_id=str(uuid.uuid4()),
            batch_name=self._env.get("PAYROLL_BATCH_NAME", "EMERGENCY-PAYROLL"),
            roster=roster_for_crm,
            roster_hash=self._roster_hash(roster_for_crm),
            payroll_run_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            source_label=self._primary.entity or "The 4one7 Movement NPO (FNB)",
            source_ssi=self._primary.ssi_ref,
            source_vault_id=self._primary.vault_id,
            source_account=self._primary.account_ref,
            phase="INITIATED",
            approvals=[asdict(a) for a in (approvals or [])],
        )
        result.crm_case_id = crm_sync.case_id
        result.crm_employees_synced = crm_sync.employees_synced
        seal_phase(
            self._hmac_key,
            pack_dir,
            "crm-roster-sync",
            {
                "crm_case_id": crm_sync.case_id,
                "employees_synced": crm_sync.employees_synced,
                "mode": crm_sync.mode,
                "detail": crm_sync.detail,
            },
        )
        phases.append("CRM_ROSTER_SYNC")
        if not crm_sync.success:
            result.blocked_reason = f"CRM roster sync failed: {crm_sync.detail}"
            return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        compliance = self._validate_compliance(roster)
        wp = self._waypoints.run("VALIDATE", pack_dir, {"runbook_id": runbook_id, **compliance})
        phases.append("VALIDATE")
        wp_ids.append(wp.waypoint_id)
        if compliance.get("status") != "CLEAR":
            result.blocked_reason = f"Compliance halt: {compliance.get('reason', 'UNKNOWN')}"
            return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        funds = payroll_funds_zar if payroll_funds_zar is not None else self._env_float("PAYROLL_VAULT_BALANCE_ZAR")
        if funds is None or funds < total_zar:
            result.blocked_reason = (
                f"Insufficient payroll funds: need ZAR {total_zar:.2f}, "
                f"available {funds if funds is not None else 'unknown'}"
            )
            return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        lock_ids: List[str] = []
        for emp in roster.get("employees", []):
            amt = float(emp.get("amount", 0))
            if amt <= 0:
                continue
            lock = self._vault.lock_funds(
                self._primary.vault_id,
                f"PAY-{emp.get('beneficiaryId')}",
                amt,
                emp.get("currency", "ZAR"),
            )
            lock_ids.append(lock.lock_id)

        wp = self._waypoints.run(
            "LOCK",
            pack_dir,
            {
                "vault": self._primary.vault_id,
                "lock_ids": lock_ids,
                "total_locked_zar": total_zar,
            },
        )
        phases.append("LOCK")
        wp_ids.append(wp.waypoint_id)

        auth_ok, auth_reason = self._check_authorisation(approvals or [], emergency_override, override_justification)
        wp = self._waypoints.run(
            "AUTHORISE",
            pack_dir,
            {"approved": auth_ok, "reason": auth_reason, "approvals": [asdict(a) for a in (approvals or [])]},
        )
        phases.append("AUTHORISE")
        wp_ids.append(wp.waypoint_id)
        if not auth_ok:
            result.blocked_reason = auth_reason
            return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        self._treasury.record_position("ZAR", funds, funds, "SAMOS_RTGS", "NOSTRO")
        snap = self._treasury.take_snapshot()
        wp = self._waypoints.run(
            "ORCHESTRATE",
            pack_dir,
            {
                "snapshot_id": snap.snapshot_id,
                "total_zar_equivalent": snap.total_zar_equivalent,
                "drift_detected": kip.ledger_drift_detected,
            },
        )
        phases.append("ORCHESTRATE")
        wp_ids.append(wp.waypoint_id)
        if kip.ledger_drift_detected:
            override = evaluate_sovereign_stack_override(self._env)
            if not override.active:
                result.blocked_reason = "Treasury halt: Standard Bank not reconciled (ledger drift)"
                return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        for emp in roster.get("employees", []):
            acct = str(emp.get("destinationAccountNumber", ""))
            masked = ("*" * max(0, len(acct) - 4) + acct[-4:]) if len(acct) >= 4 else "****"
            result.employee_payments.append(
                EmployeePaymentSummary(
                    beneficiary_id=str(emp.get("beneficiaryId", "")),
                    amount=float(emp.get("amount", 0)),
                    currency=str(emp.get("currency", "ZAR")).upper(),
                    status="PENDING_DISPATCH",
                    rail=resolve_payroll_rail(emp),
                    masked_account=masked,
                )
            )

        if require_operator_handover:
            result.blocked_reason = (
                "Operator handover required. Set PAYROLL_OPERATOR_HANDOVER_REQUIRED=0 for automated run."
            )
            result.human_bank_submission_required = True
            result.dispatch_halted = True
            phases.append("DISPATCH_HALTED_OPERATOR_HANDOVER")
            return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        # W9-PAYROLL-ORCH run-level claim: taken only after every pre-dispatch
        # gate (KIP, corridor, CRM sync, compliance, funds, locks, quorum,
        # treasury) has passed, so earlier halts never poison the run record.
        # With a stable run_id a rerun of the same batch hits "duplicate" /
        # "indeterminate" here and halts before any state-changing leg.
        run_guard = self._payment_guard()
        is_dry_run = self._env_bool("PAYROLL_DRY_RUN", False)
        run_payment_id = f"EPR-RUN:{runbook_id}"
        run_instruction = {
            "runbook_id": runbook_id,
            "run_id": self._run_id,
            "payroll_period": self._payroll_period,
            "roster_hash": self._roster_hash(roster),
            "employee_count": len(roster.get("employees", [])),
            "total_zar": round(total_zar, 2),
            "source_vault_id": self._primary.vault_id,
            "source_account_ref": str(self._primary.account_ref or ""),
        }
        if is_dry_run:
            # Simulation-only run: never claim (a dry-run record must not
            # poison a later real dispatch of the same stable run_id).
            self._run_claim = None
        elif run_guard is not None:
            try:
                run_claim = run_guard.claim(
                    run_payment_id, run_instruction, channel="emergency-payroll-run"
                )
            except Exception as exc:  # noqa: BLE001 - PaymentConflict etc: fail closed
                result.blocked_reason = f"Run idempotency claim failed (fail-closed): {exc}"
                return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)
            if run_claim.status != "proceed":
                result.blocked_reason = (
                    f"Run idempotency {run_claim.status}: "
                    f"{run_claim.detail or 'prior attempt recorded — reconcile before rerun'}"
                )
                return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)
            self._run_claim = (run_guard, run_payment_id, run_instruction)
        elif run_guard is None:
            # No durable guard available: fail closed for automated dispatch.
            result.blocked_reason = (
                "Payment idempotency guard unavailable (Scripts/payment_idempotency.py "
                "or payment_truth store not importable) — refusing automated dispatch"
            )
            result.dispatch_halted = True
            phases.append("DISPATCH_HALTED_IDEMPOTENCY_UNAVAILABLE")
            return self._halt(result, phases, wp_ids, roster, approvals or [], pack_dir)

        try:
            return self._complete_automated_execution(
                result, roster, pack_dir, phases, wp_ids, approvals or [], kip, funds, total_zar
            )
        except Exception:
            # Crash/exception mid-run: mark the run claim indeterminate so any
            # rerun fails closed instead of silently re-dispatching legs.
            self._finish_run_claim("indeterminate", "unhandled exception during automated execution")
            raise

    def _complete_automated_execution(
        self,
        result: EmergencyPayrollOrchestrationResult,
        roster: Dict[str, Any],
        pack_dir: Path,
        phases: List[str],
        wp_ids: List[str],
        approvals: List[HumanApproval],
        kip: Any,
        funds: float,
        total_zar: float,
    ) -> EmergencyPayrollOrchestrationResult:
        za_employees, intl_employees, iban_amd_employees = split_roster_by_channel(roster)
        result.pasa_batch_reference = f"PASA-BATCH-{result.runbook_id}"
        result.swift_mx_batch_reference = f"SWIFT-MX-BATCH-{result.runbook_id}"
        result.iban_amd_batch_reference = f"IBAN-AMD-BATCH-{result.runbook_id}"
        result.eft_batch_reference = result.pasa_batch_reference

        wp = self._waypoints.run(
            "VAULT_PAIRING",
            pack_dir,
            {
                "runbook_id": result.runbook_id,
                "primary_vault_id": self._primary.vault_id,
                "corridor_vault_id": self._corridor.vault_id,
            },
        )
        phases.append("VAULT_PAIRING")
        wp_ids.append(wp.waypoint_id)
        if not wp.success and self._env_bool("PAYROLL_REQUIRE_LIVE_API", False):
            result.blocked_reason = f"Vault pairing verify failed: {wp.detail}"
            self._finish_run_claim("rejected", "halted before dispatch: vault pairing verify failed")
            return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)

        hub_def = self._config.hub_to_corridor
        prefund_zar = 0.0
        prefund_reason = ""
        if hub_def and hub_def.prefund_mode == "PAYROLL_TOTAL" and total_zar > 0:
            prefund_zar = total_zar
            prefund_reason = "PAYROLL_TOTAL_PREFUND"
        elif intl_employees:
            intl_zar = sum(
                float(e.get("amount", 0))
                for e in intl_employees
                if str(e.get("currency", "ZAR")).upper() == "ZAR"
            )
            if intl_zar > 0:
                prefund_zar = intl_zar
                prefund_reason = "INTL_SWIFT_MX_PREFUND"
        if prefund_zar > 0:
            # W9-PAYROLL-ORCH: the hub->corridor vault settle is a
            # state-changing leg — claim it durably so a rerun cannot
            # double-record the prefund. Identity = period + vault pair +
            # amount (rerun-pending filters change the amount legitimately).
            vault_guard = self._payment_guard()
            vault_claim = None
            vault_payment_id = ""
            vault_instruction: Dict[str, Any] = {}
            if vault_guard is not None and not self._env_bool("PAYROLL_DRY_RUN", False):
                vault_payment_id = (
                    f"EPR-VAULT-SETTLE:{self._payroll_period or 'UNSPECIFIED'}:"
                    f"{self._primary.vault_id}>{self._corridor.vault_id}:{prefund_zar:.2f}"
                )
                vault_instruction = {
                    "leg": "hub_to_corridor_settle",
                    "payroll_period": self._payroll_period,
                    "source_vault_id": self._primary.vault_id,
                    "destination_vault_id": self._corridor.vault_id,
                    "amount_zar": round(prefund_zar, 2),
                    "currency": "ZAR",
                    "prefund_reason": prefund_reason,
                }
                try:
                    vault_claim = vault_guard.claim(
                        vault_payment_id, vault_instruction,
                        channel="emergency-payroll-vault",
                    )
                except Exception as exc:  # noqa: BLE001 - fail closed
                    result.blocked_reason = f"Vault settle idempotency claim failed: {exc}"
                    self._finish_run_claim("indeterminate", "vault settle claim error")
                    return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)
                if vault_claim.status == "duplicate":
                    result.blocked_reason = (
                        "Hub->corridor prefund already recorded for this "
                        f"period/amount ({vault_claim.detail or 'duplicate'}) — "
                        "reconcile before rerun"
                    )
                    self._finish_run_claim("rejected", "prefund duplicate — halted pre-dispatch")
                    return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)
                if vault_claim.status == "indeterminate":
                    result.blocked_reason = (
                        f"Hub->corridor prefund prior attempt indeterminate: "
                        f"{vault_claim.detail or 'outcome unknown'}"
                    )
                    self._finish_run_claim("indeterminate", "prefund prior attempt indeterminate")
                    return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)
            settlement = self._vault.settle(
                self._primary.vault_id,
                self._corridor.vault_id,
                prefund_zar,
                "ZAR",
            )
            if vault_claim is not None and vault_claim.status == "proceed":
                self._finish_leg_guard(
                    vault_guard, vault_payment_id, vault_instruction,
                    "acknowledged", f"settlement {settlement.settlement_id}",
                )
            seal_phase(
                self._hmac_key,
                pack_dir,
                "hub-to-corridor-settle",
                {
                    "settlement_id": settlement.settlement_id,
                    "source": self._primary.vault_id,
                    "destination": self._corridor.vault_id,
                    "amount_zar": prefund_zar,
                    "reason": prefund_reason,
                    "direction": hub_def.direction if hub_def else "HUB_TO_CORRIDOR",
                    "sender_bic": (hub_def.sender_bic if hub_def else None) or self._primary.bic,
                    "receiver_bic": (hub_def.receiver_bic if hub_def else None) or self._corridor.bic,
                },
            )
            wp_hub = self._waypoints.run(
                "HUB_TO_CORRIDOR",
                pack_dir,
                {
                    "runbook_id": result.runbook_id,
                    "settlement_id": settlement.settlement_id,
                    "amount_zar": prefund_zar,
                    "prefund_mode": hub_def.prefund_mode if hub_def else "PAYROLL_TOTAL",
                    "sender_bic": (hub_def.sender_bic if hub_def else None) or self._primary.bic,
                    "receiver_bic": (hub_def.receiver_bic if hub_def else None) or self._corridor.bic,
                    "pasa_payload": build_hub_to_corridor_pasa_payload(
                        runbook_id=result.runbook_id,
                        settlement_id=settlement.settlement_id,
                        amount_zar=prefund_zar,
                        sender_bic=(hub_def.sender_bic if hub_def else None) or self._primary.bic or "FIRNZAJJ",
                        receiver_bic=(hub_def.receiver_bic if hub_def else None) or self._corridor.bic or "SBZAZAJJ",
                        source_account=str(self._primary.account_ref or ""),
                        destination_account=str(self._corridor.account_ref or ""),
                    ),
                },
            )
            phases.append("HUB_TO_CORRIDOR")
            wp_ids.append(wp_hub.waypoint_id)

        result.mt199_reference = f"MT199-{result.runbook_id}"
        mt199_text = self._build_mt199_text(
            result, total_zar, len(roster.get("employees", [])), za_employees, intl_employees
        )
        wp = self._waypoints.run(
            "MT199_ADVICE",
            pack_dir,
            {
                "runbook_id": result.runbook_id,
                "mt199_reference": result.mt199_reference,
                "mt199_text": mt199_text,
                "sender_bic": self._primary.bic or "FIRNZAJJ",
                "receiver_bic": self._corridor.bic or "SBZAZAJJ",
            },
        )
        phases.append("MT199_ADVICE")
        wp_ids.append(wp.waypoint_id)

        ack_ok, corridor_ack, ack_detail = assert_corridor_bank_channel_ack(
            config=self._config,
            corridor=self._corridor,
            pack_dir=pack_dir,
            env=self._env,
        )
        if corridor_ack:
            result.corridor_bank_channel_ack = corridor_ack.ack_reference
            result.corridor_bank_channel_ack_by = corridor_ack.acknowledged_by
            seal_phase(
                self._hmac_key,
                pack_dir,
                "corridor-bank-channel-ack-gate",
                {
                    "ack_reference": corridor_ack.ack_reference,
                    "acknowledged_by": corridor_ack.acknowledged_by,
                    "channel": corridor_ack.channel,
                    "source": corridor_ack.source,
                    "detail": ack_detail,
                },
            )
        wp = self._waypoints.run(
            "BANK_CHANNEL_ACK",
            pack_dir,
            {
                "runbook_id": result.runbook_id,
                "corridor_vault_id": self._corridor.vault_id,
                "ack_reference": result.corridor_bank_channel_ack,
                "mt199_reference": result.mt199_reference,
                "sender_bic": self._primary.bic or "FIRNZAJJ",
                "receiver_bic": self._corridor.bic or "SBZAZAJJ",
            },
            require_api=self._env_bool("PAYROLL_REQUIRE_LIVE_API", False),
        )
        phases.append("BANK_CHANNEL_ACK")
        wp_ids.append(wp.waypoint_id)
        if not ack_ok:
            result.blocked_reason = ack_detail
            self._finish_run_claim("rejected", "halted before dispatch: corridor bank channel ACK gate failed")
            return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)

        phases.append("DISPATCH")
        result.parallel_tier = self._parallel_tier()
        pay_by_id = {p.beneficiary_id: p for p in result.employee_payments}
        dispatch_records, parallel_batches, failures = self._dispatch_multi_rail_parallel(
            za_employees, intl_employees, iban_amd_employees, result, pay_by_id, pack_dir
        )
        result.parallel_batch_id = (
            parallel_batches[0].batch_id if parallel_batches else ""
        )

        if za_employees:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "rtgs-samos-batch-manifest",
                batch_manifest(
                    result.pasa_batch_reference,
                    RAIL_PASA,
                    za_employees,
                    result.runbook_id,
                ),
            )
        if intl_employees:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "swift-mx-batch-manifest",
                batch_manifest(
                    result.swift_mx_batch_reference,
                    RAIL_SWIFT_MX,
                    intl_employees,
                    result.runbook_id,
                ),
            )

        seal_phase(
            self._hmac_key,
            pack_dir,
            "dispatch-batch",
            {
                "pasa_batch_ref": result.pasa_batch_reference,
                "swift_mx_batch_ref": result.swift_mx_batch_reference,
                "iban_amd_batch_ref": result.iban_amd_batch_reference,
                "parallel_tier": result.parallel_tier,
                "parallel_batch_id": result.parallel_batch_id,
                "payments": dispatch_records,
            },
        )
        wp = self._waypoints.run(
            "DISPATCH",
            pack_dir,
            {
                "runbook_id": result.runbook_id,
                "pasa_batch_ref": result.pasa_batch_reference,
                "swift_mx_batch_ref": result.swift_mx_batch_reference,
                "iban_amd_batch_ref": result.iban_amd_batch_reference,
                "parallel_tier": result.parallel_tier,
                "parallel_batch_id": result.parallel_batch_id,
                "payment_count": len(dispatch_records),
                "za_count": len(za_employees),
                "intl_count": len(intl_employees),
                "iban_amd_count": len(iban_amd_employees),
            },
        )
        wp_ids.append(wp.waypoint_id)

        if failures:
            override = evaluate_sovereign_stack_override(self._env)
            ack_only = all("missing bank ACK" in f for f in failures)
            if (
                override.active
                and ack_only
                and self._env_bool("PAYROLL_SOVEREIGN_OVERRIDE_ACKS", False)
            ):
                failures = [f for f in failures if "missing bank ACK" not in f]
        if failures:
            result.blocked_reason = f"Automated dispatch failed: {'; '.join(failures)}"
            # Legs may have partially dispatched — outcome ambiguous.
            self._finish_run_claim("indeterminate", f"dispatch failures: {'; '.join(failures)[:300]}")
            return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)

        wp = self._waypoints.run(
            "SETTLEMENT",
            pack_dir,
            {
                "pasa_batch_ref": result.pasa_batch_reference,
                "swift_mx_batch_ref": result.swift_mx_batch_reference,
                "iban_amd_batch_ref": result.iban_amd_batch_reference,
                "bank_ack": result.corridor_bank_channel_ack or "PENDING",
                "corridor_ack_by": result.corridor_bank_channel_ack_by,
                "mode": "AUTOMATED",
            },
        )
        phases.append("SETTLEMENT")
        wp_ids.append(wp.waypoint_id)

        wp = self._waypoints.run(
            "RECONCILE",
            pack_dir,
            {"runbook_id": result.runbook_id, "kip_session_id": kip.kip_session_id},
            require_api=self._env_bool("PAYROLL_REQUIRE_LIVE_API", False),
        )
        phases.append("RECONCILE")
        wp_ids.append(wp.waypoint_id)
        if not wp.success:
            result.blocked_reason = f"KIP reconcile failed: {wp.detail}"
            self._finish_run_claim("indeterminate", f"post-dispatch reconcile failed: {wp.detail}")
            return self._halt(result, phases, wp_ids, roster, approvals, pack_dir)

        local_anchor = self._anchor_korechain(result, phases)
        wp = self._waypoints.run(
            "AUDIT",
            pack_dir,
            {
                "runbook_id": result.runbook_id,
                "audit_reference": result.audit_reference,
                "uetr": result.runbook_id,
                "local_anchor": local_anchor,
                "artifacts": {
                    "pasa_batch_ref": result.pasa_batch_reference,
                    "swift_mx_batch_ref": result.swift_mx_batch_reference,
                    "employee_count": len(result.employee_payments),
                    "crm_case_id": result.crm_case_id,
                },
            },
        )
        phases.append("AUDIT")
        wp_ids.append(wp.waypoint_id)

        result.korechain_anchor = wp.api_response.get("anchorHash") or local_anchor
        if result.crm_case_id:
            payment_rows = [
                {
                    "beneficiaryId": p.beneficiary_id,
                    "amount": p.amount,
                    "currency": p.currency,
                    "rail": p.rail,
                    "status": p.status,
                    "eftReference": p.eft_reference,
                    "bankAck": p.bank_ack,
                }
                for p in result.employee_payments
            ]
            self._crm.update_case_status(
                result.crm_case_id,
                runbook_id=result.runbook_id,
                phase="EXECUTED",
                execution_status=EXECUTION_STATUS_READY,
                employee_payments=payment_rows,
                korechain_anchor=result.korechain_anchor,
                pasa_batch=result.pasa_batch_reference,
                swift_mx_batch=result.swift_mx_batch_reference,
            )
            phases.append("CRM_FINAL_UPDATE")

        result.execution_status = EXECUTION_STATUS_READY
        result.blocked_reason = None
        result.human_bank_submission_required = False
        result.dispatch_halted = False
        result.phases_completed = phases
        result.waypoints_completed = wp_ids
        self._finish_run_claim("acknowledged", f"runbook {result.runbook_id} reached READY")

        self._generate_evidence_artifacts(result, roster, approvals)
        self._finalize_pack(result, phases, approvals, wp_ids)
        self._publish_success(result)
        return result

    def _parallel_tier(self) -> str:
        return self._env.get("PAYROLL_PARALLEL_TIER", self._config.parallel_tier)

    def _parallel_fail_fast(self) -> bool:
        if self._env.get("PAYROLL_PARALLEL_FAIL_FAST", "").strip():
            return self._env_bool("PAYROLL_PARALLEL_FAIL_FAST", True)
        return self._config.parallel_fail_fast

    def _dispatch_multi_rail_parallel(
        self,
        za_employees: List[Dict[str, Any]],
        intl_employees: List[Dict[str, Any]],
        iban_amd_employees: List[Dict[str, Any]],
        result: EmergencyPayrollOrchestrationResult,
        pay_by_id: Dict[str, EmployeePaymentSummary],
        pack_dir: Path,
    ) -> tuple[List[Dict[str, Any]], List[Any], List[str]]:
        all_records: List[Dict[str, Any]] = []
        all_batches: List[Any] = []
        failures: List[str] = []

        if za_employees:
            recs, batch, fails = self._dispatch_parallel_rail(
                za_employees,
                result.pasa_batch_reference,
                result,
                pay_by_id,
                pack_dir,
                RAIL_SAMOS_RTGS,
            )
            all_records.extend(recs)
            if batch:
                all_batches.append(batch)
            failures.extend(fails)

        if intl_employees:
            recs, batch, fails = self._dispatch_parallel_rail(
                intl_employees,
                result.swift_mx_batch_reference,
                result,
                pay_by_id,
                pack_dir,
                RAIL_SWIFT_MX,
            )
            all_records.extend(recs)
            if batch:
                all_batches.append(batch)
            failures.extend(fails)

        if iban_amd_employees:
            recs, batch, fails = self._dispatch_parallel_rail(
                iban_amd_employees,
                result.iban_amd_batch_reference,
                result,
                pay_by_id,
                pack_dir,
                RAIL_IBAN_AMD,
            )
            all_records.extend(recs)
            if batch:
                all_batches.append(batch)
            failures.extend(fails)

        return all_records, all_batches, failures

    def _dispatch_dual_rail_parallel(
        self,
        za_employees: List[Dict[str, Any]],
        intl_employees: List[Dict[str, Any]],
        result: EmergencyPayrollOrchestrationResult,
        pay_by_id: Dict[str, EmployeePaymentSummary],
        pack_dir: Path,
    ) -> tuple[List[Dict[str, Any]], List[Any], List[str]]:
        all_records: List[Dict[str, Any]] = []
        all_batches: List[Any] = []
        failures: List[str] = []

        if za_employees:
            recs, batch, fails = self._dispatch_parallel_rail(
                za_employees,
                result.pasa_batch_reference,
                result,
                pay_by_id,
                pack_dir,
                RAIL_SAMOS_RTGS,
            )
            all_records.extend(recs)
            if batch:
                all_batches.append(batch)
            failures.extend(fails)

        if intl_employees:
            recs, batch, fails = self._dispatch_parallel_rail(
                intl_employees,
                result.swift_mx_batch_reference,
                result,
                pay_by_id,
                pack_dir,
                RAIL_SWIFT_MX,
            )
            all_records.extend(recs)
            if batch:
                all_batches.append(batch)
            failures.extend(fails)

        return all_records, all_batches, failures

    def _dispatch_parallel_rail(
        self,
        employees: List[Dict[str, Any]],
        batch_ref: str,
        result: EmergencyPayrollOrchestrationResult,
        pay_by_id: Dict[str, EmployeePaymentSummary],
        pack_dir: Path,
        rail: str,
    ) -> tuple[List[Dict[str, Any]], Any, List[str]]:
        from korenet_infrastructure.engines.parallel_engine import ParallelEngine

        tier = self._parallel_tier()
        engine = ParallelEngine(tier=tier, fail_fast=self._parallel_fail_fast())

        task_specs = []
        emp_by_name: Dict[str, Dict[str, Any]] = {}
        for emp in employees:
            bid = str(emp.get("beneficiaryId", ""))
            if bid not in pay_by_id:
                continue
            emp_by_name[f"PAYROLL-{bid}"] = emp
            task_specs.append(
                (
                    f"PAYROLL-{rail}-{bid}",
                    self._dispatch_payment_task,
                    (emp, batch_ref, result, rail),
                    {},
                )
            )

        if not task_specs:
            return [], None, []

        parallel_batch = engine.execute_batch(task_specs)
        dispatch_records: List[Dict[str, Any]] = []
        failures: List[str] = []

        for pt in parallel_batch.tasks:
            if pt.status.value != "COMPLETED" or not pt.result:
                failures.append(f"{pt.task_name}: {pt.error or 'parallel task failed'}")
                # A task that raised may have dispatched before failing —
                # mark the leg INDETERMINATE, never leave it PENDING/SETTLED.
                task_prefix = f"PAYROLL-{rail}-"
                fail_bid = (
                    pt.task_name[len(task_prefix):]
                    if pt.task_name.startswith(task_prefix)
                    else pt.task_name
                )
                fail_pay = pay_by_id.get(fail_bid)
                if fail_pay is not None:
                    fail_pay.status = "INDETERMINATE"
                dispatch_records.append(
                    {
                        "beneficiary_id": fail_bid or pt.task_name,
                        "success": False,
                        "eft_reference": "",
                        "bank_ack": "",
                        "detail": pt.error,
                        "duration_ms": pt.duration_ms,
                        "worker_id": pt.worker_id,
                    }
                )
                continue

            payload = pt.result
            bid = str(payload.get("beneficiary_id", ""))
            pay = pay_by_id.get(bid)
            if pay is None:
                continue
            ok = bool(payload.get("ok"))
            eft_ref = str(payload.get("eft_reference", ""))
            bank_ack = str(payload.get("bank_ack", ""))
            detail = str(payload.get("detail", ""))
            idem_status = str((payload.get("api") or {}).get("idempotency") or "")
            pay.eft_reference = eft_ref
            pay.bank_ack = bank_ack
            dispatch_records.append(
                {
                    "beneficiary_id": bid,
                    "success": ok,
                    "eft_reference": eft_ref,
                    "bank_ack": bank_ack,
                    "detail": detail,
                    "duration_ms": pt.duration_ms,
                    "worker_id": pt.worker_id,
                    "seal_hash": pt.seal_hash,
                    "idempotency": idem_status,
                }
            )
            if ok and is_payment_bank_ack_satisfied(bank_ack, self._env):
                pay.status = "SETTLED"
            elif ok:
                override = evaluate_sovereign_stack_override(self._env)
                if override.active and self._env_bool("PAYROLL_SOVEREIGN_OVERRIDE_ACKS", False):
                    pay.status = "SETTLED"
                    pay.bank_ack = bank_ack or f"ACK-SOVEREIGN-OVERRIDE-{eft_ref}"
                else:
                    pay.status = "SENT_AWAITING_ACK"
                    failures.append(f"{bid}: missing bank ACK")
            else:
                # Honest leg status from the idempotency outcome: a prior
                # acknowledged leg is DUPLICATE_SKIPPED (never re-dispatched),
                # an ambiguous prior attempt is INDETERMINATE, a definitive
                # refusal is REJECTED.
                if idem_status == "duplicate":
                    pay.status = "DUPLICATE_SKIPPED"
                elif idem_status in ("indeterminate", "claim_error", "guard_unavailable"):
                    pay.status = "INDETERMINATE"
                else:
                    pay.status = "REJECTED"
                failures.append(f"{bid}: {detail}")

            emp = emp_by_name.get(pt.task_name)
            if emp is not None:
                rail = resolve_payroll_rail(emp)
                if rail == RAIL_SWIFT_MX:
                    payload_key = "pacs_payload"
                elif rail == RAIL_IBAN_AMD:
                    payload_key = "iban_amd_payload"
                else:
                    payload_key = "eft_payload"
                seal_phase(
                    self._hmac_key,
                    pack_dir,
                    f"dispatch-{bid}",
                    {
                        "beneficiary_id": bid,
                        "rail": rail,
                        "parallel_task_id": pt.task_id,
                        payload_key: self._rail_payload(emp, batch_ref, result, rail),
                        "dispatch_result": payload,
                    },
                )

        return dispatch_records, parallel_batch, failures

    def _dispatch_payment_task(
        self,
        emp: Dict[str, Any],
        batch_ref: str,
        result: EmergencyPayrollOrchestrationResult,
        rail: str,
    ) -> Dict[str, Any]:
        ok, pay_ref, bank_ack, detail, api_data = self._dispatch_payment(
            emp, batch_ref, result, rail
        )
        return {
            "ok": ok,
            "eft_reference": pay_ref,
            "bank_ack": bank_ack,
            "detail": detail,
            "api": api_data,
            "beneficiary_id": str(emp.get("beneficiaryId", "")),
            "rail": rail,
        }

    def _rail_payload(
        self,
        emp: Dict[str, Any],
        batch_ref: str,
        result: EmergencyPayrollOrchestrationResult,
        rail: str,
    ) -> Dict[str, Any]:
        if rail == RAIL_SWIFT_MX:
            return build_swift_mx_payload(
                emp,
                batch_ref,
                result.runbook_id,
                source_holder=self._primary.entity or "The 4one7 Movement NPO",
                source_ssi=self._primary.ssi_ref,
                source_bic=self._primary.bic or "FIRNZAJJ",
                source_account_number=str(self._primary.account_ref or ""),
            )
        if rail == RAIL_IBAN_AMD:
            acct_num = str(
                self._env.get("PAYROLL_SOURCE_ACCOUNT_NUMBER", "")
                or getattr(self._primary, "account_ref", "")
            )
            return build_iban_amd_payload(
                emp,
                batch_ref,
                result.runbook_id,
                # W9: no fabricated account fallback — empty stays empty and
                # the rail/API layer must fail honestly rather than send a
                # hardcoded account number.
                source_account_number=acct_num,
                source_holder=self._primary.entity or "The 4one7 Movement NPO",
                source_ssi=self._primary.ssi_ref,
                source_bic=self._primary.bic or "FIRNZAJJ",
            )
        if rail == RAIL_SAMOS_RTGS:
            return build_samos_rtgs_payload(
                emp,
                batch_ref,
                result.runbook_id,
                source_account=self._primary.account_ref,
                source_holder=self._primary.entity or "The 4one7 Movement NPO",
                source_ssi=self._primary.ssi_ref,
                source_bic=self._primary.bic or "FIRNZAJJ",
            )
        return build_pasa_payload(
            emp,
            batch_ref,
            result.runbook_id,
            source_account=self._primary.account_ref,
            source_holder=self._primary.entity or "The 4one7 Movement NPO",
            source_ssi=self._primary.ssi_ref,
            source_bic=self._primary.bic or "FIRNZAJJ",
        )

    def _dispatch_payment(
        self,
        emp: Dict[str, Any],
        batch_ref: str,
        result: EmergencyPayrollOrchestrationResult,
        rail: str,
    ) -> tuple[bool, str, str, str, Dict[str, Any]]:
        bid = str(emp.get("beneficiaryId", ""))
        pay_ref = f"{batch_ref}-{bid}"
        payload = self._rail_payload(emp, batch_ref, result, rail)
        require_api = self._env_bool("PAYROLL_REQUIRE_LIVE_API", False)

        if self._env_bool("PAYROLL_DRY_RUN", False):
            if production_forbids_payroll_simulation(self._env):
                return False, pay_ref, "", "DRY_RUN_BLOCKED_IN_PRODUCTION", {}
            # Dry-run never touches the idempotency store: a simulated leg
            # must not be recorded as dispatched for a later real run.
            return True, pay_ref, "ACK-DRY-RUN", "DRY_RUN", {}

        # W9-PAYROLL-ORCH: claim the durable (payment_id, instruction) leg
        # BEFORE any rail dispatch. duplicate -> already acknowledged,
        # never re-dispatch; indeterminate/conflict -> fail closed.
        guard = self._payment_guard()
        if guard is None:
            return (
                False,
                pay_ref,
                "",
                "IDEMPOTENCY_GUARD_UNAVAILABLE",
                {"idempotency": "guard_unavailable"},
            )
        leg_payment_id, leg_instruction = self._leg_identity(emp, rail)
        try:
            leg_claim = guard.claim(
                leg_payment_id, leg_instruction, channel="emergency-payroll-rail"
            )
        except Exception as exc:  # noqa: BLE001 - PaymentConflict etc.
            return (
                False,
                pay_ref,
                "",
                f"IDEMPOTENCY_CLAIM_FAILED:{type(exc).__name__}:{exc}",
                {"idempotency": "claim_error"},
            )
        if leg_claim.status == "duplicate":
            return (
                False,
                pay_ref,
                "",
                f"IDEMPOTENT_DUPLICATE:{leg_claim.detail or 'prior identical leg already acknowledged'}",
                {"idempotency": "duplicate"},
            )
        if leg_claim.status == "indeterminate":
            return (
                False,
                pay_ref,
                "",
                f"IDEMPOTENT_INDETERMINATE:{leg_claim.detail or 'prior attempt outcome unknown'}",
                {"idempotency": "indeterminate"},
            )

        if rail == RAIL_SWIFT_MX:
            ok, data, detail = self._waypoints._api_swift_mx(
                {"batch_ref": batch_ref, "beneficiary_id": bid, "pacs_payload": payload},
                require_api=require_api,
            )
            ref_key = "uetr"
        elif rail == RAIL_IBAN_AMD:
            ok, data, detail = self._waypoints._api_iban_amd(
                {"batch_ref": batch_ref, "beneficiary_id": bid, "iban_amd_payload": payload},
                require_api=require_api,
            )
            ref_key = "transactionId"
        elif rail == RAIL_SAMOS_RTGS:
            ok, data, detail = self._waypoints._api_samos_rtgs(
                {"batch_ref": batch_ref, "beneficiary_id": bid, "rtgs_payload": payload},
                require_api=require_api,
            )
            ref_key = "rtgsReference"
        else:
            ok, data, detail = self._waypoints._api_pasa_nodedesk(
                {"batch_ref": batch_ref, "beneficiary_id": bid, "pasa_payload": payload},
                require_api=require_api,
            )
            ref_key = "rtgsReference"

        if ok:
            ref = str(
                data.get(ref_key)
                or data.get("eftReference")
                or data.get("paymentId")
                or data.get("uetr")
                or data.get("transactionId")
                or data.get("messageId")
                or pay_ref
            )
            ack = str(data.get("bankAck") or data.get("ackReference") or "").strip()
            if not ack:
                # Rail accepted the call but returned no bank ACK — the
                # payment may exist bank-side: indeterminate, never resubmit.
                self._finish_leg_guard(
                    guard, leg_payment_id, leg_instruction, "indeterminate",
                    "missing_bank_ack_from_api",
                )
                return False, ref, "", "missing_bank_ack_from_api", {
                    **data, "idempotency": "indeterminate",
                }
            if is_synthetic_ack_reference(ack) and not allow_payroll_synthetic_completion(
                self._env, detail
            ):
                self._finish_leg_guard(
                    guard, leg_payment_id, leg_instruction, "indeterminate",
                    "synthetic_bank_ack_rejected",
                )
                return False, ref, "", "synthetic_bank_ack_rejected", {
                    **data, "idempotency": "indeterminate",
                }
            self._finish_leg_guard(
                guard, leg_payment_id, leg_instruction, "acknowledged",
                detail or "rail accepted dispatch",
            )
            return True, ref, ack, detail, data

        if allow_payroll_synthetic_completion(self._env, detail):
            seal_phase(
                self._hmac_key,
                Path(result.evidence_pack_dir),
                f"dispatch-sovereign-{bid}",
                {"rail": rail, "payload": payload, "fallback_detail": detail},
            )
            # Sovereign fallback performs NO bank transport — record the leg
            # as rejected (retry-safe) rather than acknowledged so a later
            # real run may dispatch it, and never as indeterminate.
            self._finish_leg_guard(
                guard, leg_payment_id, leg_instruction, "rejected",
                f"SOVEREIGN_FALLBACK no transport: {detail}",
            )
            return True, pay_ref, f"ACK-AUTO-{pay_ref}", f"SOVEREIGN_FALLBACK:{detail}", {
                "idempotency": "synthetic_fallback"
            }

        outcome = self._leg_failure_outcome(detail or "dispatch_failed")
        self._finish_leg_guard(
            guard, leg_payment_id, leg_instruction, outcome,
            detail or "dispatch_failed",
        )
        return False, pay_ref, "", detail or "dispatch_failed", {
            "idempotency": outcome
        }

    # ------------------------------------------------------------------ #
    # W9-PAYROLL-ORCH: durable per-leg idempotency helpers
    # ------------------------------------------------------------------ #

    def _payment_guard(self):
        """Lazy PaymentGuard backed by the durable JSONL store.

        Store path: ``KORENET_PAYMENT_IDEMPOTENCY_PATH`` env override, else
        ``<evidence_root>/emergency-payroll-leg-idempotency.jsonl`` — the
        evidence root is the durable mounted volume in production and a
        per-test tmp dir under pytest, so legs dedupe across runs/restarts
        on the same host without leaking between environments.
        """
        if self._idem_guard_loaded:
            return self._idem_guard
        self._idem_guard_loaded = True
        mod = _load_payment_idempotency_module()
        guard_cls = getattr(mod, "PaymentGuard", None) if mod is not None else None
        if guard_cls is None:
            self._idem_guard = None
            return None
        store_path = (
            (self._env.get("KORENET_PAYMENT_IDEMPOTENCY_PATH") or "").strip()
            or str(Path(self._evidence_root) / "emergency-payroll-leg-idempotency.jsonl")
        )
        try:
            self._idem_guard = guard_cls(store_path=store_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("PaymentGuard init failed: %s", exc)
            self._idem_guard = None
        return self._idem_guard

    def _resolve_payroll_period(self, roster: Dict[str, Any]) -> str:
        """Payroll period for leg identity: param/env > roster meta > YYYY-MM."""
        if self._payroll_period:
            return self._payroll_period
        meta = roster.get("meta") or {}
        for key in ("payrollPeriod", "payroll_period", "period", "salaryPeriod"):
            val = str(meta.get(key) or "").strip()
            if val:
                return val
        return datetime.now(timezone.utc).strftime("%Y-%m")

    def _leg_identity(
        self, emp: Dict[str, Any], rail: str
    ) -> tuple[str, Dict[str, Any]]:
        """Stable (payment_id, instruction) for one payroll leg.

        payment_id identifies the *obligation* — employee + period only.
        Every economic field (rail, amount, currency, destination
        account/IBAN/BIC/holder, source vault/account) lives in the
        instruction, so ANY mutation of the payment content produces a
        PaymentConflict (fail-closed) rather than a silent second payment.
        Timestamps, runbook ids, batch refs and UUIDs are deliberately
        excluded: a rerun of the same payroll period must collide.
        """
        bid = str(emp.get("beneficiaryId", "")).strip()
        period = self._payroll_period or self._env.get("PAYROLL_PERIOD", "").strip()
        if not period:
            period = datetime.now(timezone.utc).strftime("%Y-%m")
        payment_id = f"EPR-LEG:{period}:{bid}"
        acct = (
            resolve_payroll_destination_account(emp)
            or resolve_employee_iban(emp)
            or str(emp.get("destinationAccountNumber", "") or "")
        )
        instruction = {
            "payroll_period": period,
            "beneficiary_id": bid,
            "rail": str(rail or "").strip().upper(),
            "amount": float(emp.get("amount", 0) or 0),
            "currency": str(emp.get("currency", "ZAR")).strip().upper(),
            "destination_account": acct,
            "destination_bic": str(emp.get("bic", "") or "").strip().upper(),
            "destination_account_holder": str(
                emp.get("destinationAccountHolder", "") or ""
            ).strip(),
            "source_vault_id": self._primary.vault_id,
            "source_account_ref": str(self._primary.account_ref or ""),
            "source_ssi_ref": str(self._primary.ssi_ref or ""),
        }
        return payment_id, instruction

    @staticmethod
    def _leg_failure_outcome(detail: str) -> str:
        """Classify a failed leg: only an explicit HTTP 4xx is a definitive
        bank-side refusal (safe retry). Everything else — 5xx, transport
        errors, missing ACKs, unknown detail — is indeterminate."""
        d = (detail or "").strip().lower()
        if re.match(r"^http\s+4\d\d\b", d):
            return "rejected"
        return "indeterminate"

    def _finish_leg_guard(
        self,
        guard,
        payment_id: str,
        instruction: Dict[str, Any],
        outcome: str,
        detail: str = "",
    ) -> None:
        if guard is None:
            return
        try:
            guard.finish(payment_id, instruction, outcome, detail=detail[:500])
        except Exception as exc:  # noqa: BLE001
            logger.warning("leg idempotency finish failed for %s: %s", payment_id, exc)

    def _finish_run_claim(self, outcome: str, detail: str = "") -> None:
        claim = self._run_claim
        if not claim:
            return
        self._run_claim = None
        guard, payment_id, instruction = claim
        try:
            guard.finish(payment_id, instruction, outcome, detail=detail[:500])
        except Exception as exc:  # noqa: BLE001
            logger.warning("run idempotency finish failed for %s: %s", payment_id, exc)

    def _build_mt199_text(
        self,
        result: EmergencyPayrollOrchestrationResult,
        total_zar: float,
        count: int,
        za_employees: List[Dict[str, Any]],
        intl_employees: List[Dict[str, Any]],
    ) -> str:
        return (
            f"NON-VALUE PAYROLL PRE-ADVICE - EMERGENCY BATCH {result.runbook_id}\n"
            f"Payments: {count} | Total ZAR: {total_zar:.2f}\n"
            f"ZA PASA (sender pays, value today): {len(za_employees)} | SWIFT MX intl: {len(intl_employees)}\n"
            f"Source: {self._primary.entity} FNB {self._primary.account_ref} ({self._primary.ssi_ref})\n"
            f"PASA batch: {result.pasa_batch_reference} | SWIFT batch: {result.swift_mx_batch_reference}\n"
            f"Value date: T+0"
        )

    def record_corridor_bank_channel_ack(
        self,
        runbook_id: str,
        *,
        ack_reference: str,
        acknowledged_by: str,
        channel: str = "standard-bank-zar",
        mt199_reference: str = "",
        hub_to_corridor_settlement_id: str = "",
    ) -> CorridorBankChannelAck:
        """Record Standard Bank corridor bank channel ACK into runbook evidence pack."""
        pack_dir = Path(self._evidence_root) / "emergency_payroll" / runbook_id
        if not pack_dir.exists():
            raise FileNotFoundError(f"Runbook evidence pack not found: {pack_dir}")
        self._env["PAYROLL_RUNBOOK_ID"] = runbook_id
        return record_corridor_bank_channel_ack(
            hmac_key=self._hmac_key,
            pack_dir=pack_dir,
            runbook_id=runbook_id,
            corridor_vault_id=self._corridor.vault_id,
            ack_reference=ack_reference,
            acknowledged_by=acknowledged_by,
            channel=channel,
            mt199_reference=mt199_reference,
            hub_to_corridor_settlement_id=hub_to_corridor_settlement_id,
        )

    def _anchor_korechain(self, result: EmergencyPayrollOrchestrationResult, phases: List[str]) -> str:
        payload = {
            "runbook_id": result.runbook_id,
            "audit_reference": result.audit_reference,
            "phases": phases,
            "pairing_chain": result.vault_pairing_chain,
            "kip_session_id": result.kip_session_id,
            "batch_ref": result.eft_batch_reference,
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        return f"KORECHAIN-EPR-{digest[:40].upper()}"

    def _halt(
        self,
        result: EmergencyPayrollOrchestrationResult,
        phases: List[str],
        wp_ids: List[str],
        roster: Optional[Dict[str, Any]],
        approvals: List[HumanApproval],
        pack_dir: Path,
    ) -> EmergencyPayrollOrchestrationResult:
        result.execution_status = EXECUTION_STATUS_BLOCKED
        result.phases_completed = phases
        result.waypoints_completed = wp_ids
        if roster is not None:
            self._generate_evidence_artifacts(result, roster, approvals)
        self._finalize_pack(result, phases, approvals, wp_ids)
        self._notify_sentinel(result)
        return result

    def _validate_compliance(self, roster: Dict[str, Any]) -> Dict[str, Any]:
        failures = []
        for emp in roster.get("employees", []):
            bid = emp.get("beneficiaryId", "")
            if not bid:
                failures.append("Missing beneficiaryId")
            if not emp.get("ssiRef"):
                failures.append(f"Missing SSI for {bid}")
            rail = resolve_payroll_rail(emp)
            acct = emp.get("destinationAccountNumber", "")
            if is_za_domestic_rail(rail) and not acct:
                failures.append(f"ZA account required for {bid}")
            if rail == RAIL_SWIFT_MX and not emp.get("bic"):
                failures.append(f"BIC required for international payment {bid}")

        sanctions = self._env.get("COMPLIANCE_SANCTIONS_STATUS", "CLEAR").upper() == "CLEAR"
        aml = self._env.get("COMPLIANCE_AML_STATUS", "CLEAR").upper() == "CLEAR"
        kyc = self._env.get("COMPLIANCE_KYC_STATUS", "CLEAR").upper() == "CLEAR"

        if failures:
            return {"status": "HALTED", "reason": failures[0], "employee_checks": failures}
        if not (sanctions and aml and kyc):
            return {
                "status": "HALTED",
                "reason": "AML/KYC/sanctions screening failed",
                "aml": "CLEAR" if aml else "FAIL",
                "kyc": "CLEAR" if kyc else "FAIL",
                "sanctions": "CLEAR" if sanctions else "FAIL",
            }
        return {"status": "CLEAR", "aml": "CLEAR", "kyc": "CLEAR", "sanctions": "CLEAR"}

    def _check_authorisation(
        self,
        approvals: List[HumanApproval],
        emergency_override: bool,
        justification: str,
    ) -> tuple[bool, str]:
        override = evaluate_sovereign_stack_override(self._env)
        if override.active:
            return True, override.reason

        refs = {self._norm(a.authority_ref) for a in approvals}
        ceo_ok = any("BRYANMAIDEN" in r and "CEO" in r for r in refs)
        cfo_ok = any(
            ("ZAHEERSHEIKH" in r and "CFO" in r) or ("BUDDYFORD" in r and "CFO" in r)
            for r in refs
        )
        stmt_ok = all(
            REQUIRED_APPROVAL_STATEMENT.upper() in (a.approval_statement or "").upper()
            for a in approvals
            if a.authority_ref
        ) if approvals else False

        if ceo_ok and cfo_ok and stmt_ok:
            return True, "Quorum satisfied (CEO + CFO)"
        if emergency_override and justification.strip() and (ceo_ok or cfo_ok):
            return True, f"Emergency override logged: {justification[:120]}"
        missing = []
        if not ceo_ok:
            missing.append(CEO_AUTHORITY)
        if not cfo_ok:
            missing.append(f"{CFO_AUTHORITY} or {CFO_ALT_AUTHORITY}")
        return False, f"Missing quorum approval: {', '.join(missing)}"

    def _load_roster(self) -> Dict[str, Any]:
        source = (self._env.get("PAYROLL_ROSTER_SOURCE") or "file").strip().lower()
        default_ssi = self._env.get("PnrEmergencyPayroll:CorridorSsiRef", "KORE-STD-SETTLEMENT-ZAR-001")

        if source in ("crm", "crm_payroll", "crm-database", "database"):
            payable_only = self._env_bool("PAYROLL_CRM_PAYABLE_ONLY", True)
            try:
                roster = self._crm.fetch_payroll_roster_from_crm(
                    payable_only=payable_only,
                    default_ssi_zar=default_ssi,
                )
            except Exception as exc:
                raise SovereignEvidenceError(f"CRM payroll roster load failed: {exc}") from exc
            if not roster.get("employees") and payable_only:
                raise SovereignEvidenceError(
                    "CRM payroll roster has no payable employees (bank + salary required). "
                    "Set PAYROLL_CRM_PAYABLE_ONLY=0 to include all ACTIVE rows."
                )
            seal_phase(
                self._hmac_key,
                Path(self._evidence_root),
                "crm-payroll-roster-loaded",
                {"meta": roster.get("meta", {}), "path": "crm.korenet.cloud/api/payroll"},
            )
            if self._env_bool("PAYROLL_RERUN_IBAN_AMD", False):
                return self._filter_iban_amd_resend_roster(roster)
            return self._filter_rerun_roster(roster)

        path = Path(self._roster_path)
        if not path.exists():
            raise SovereignEvidenceError(f"Roster not found: {path}")
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        employees = data.get("employees", [])
        return self._filter_rerun_roster(
            {
                "employees": employees,
                "all_employees": data.get("all_employees", employees),
                "meta": {"source": str(path), "total_in_crm": len(employees)},
            }
        )

    def _prior_payment_index(self) -> Dict[str, Dict[str, Any]]:
        """Load beneficiary_id -> prior payment summary from evidence runbooks."""
        index: Dict[str, Dict[str, Any]] = {}
        runbooks: List[str] = []
        for key in ("PAYROLL_PRIOR_RUNBOOK_ID", "PAYROLL_SETTLED_BASELINE_RUNBOOK"):
            rb = self._env.get(key, "").strip()
            if rb and rb not in runbooks:
                runbooks.append(rb)
        repo_root = Path(__file__).resolve().parents[2]
        last_run_path = repo_root / "artifacts" / "emergency_payroll" / "last-run.json"
        if last_run_path.exists():
            try:
                last = json.loads(last_run_path.read_text(encoding="utf-8"))
                rb = str(last.get("6_runbook_id", ""))
                if rb and rb not in runbooks:
                    runbooks.append(rb)
            except Exception:
                pass
        for runbook_id in runbooks:
            pack = Path(self._evidence_root) / "emergency_payroll" / runbook_id / "orchestration_summary.json"
            if not pack.exists():
                continue
            try:
                summary = json.loads(pack.read_text(encoding="utf-8"))
                for row in summary.get("employee_payments", []):
                    bid = str(row.get("beneficiary_id", ""))
                    if bid:
                        index[bid] = row
            except Exception:
                pass
        return index

    def _filter_iban_amd_resend_roster(self, roster: Dict[str, Any]) -> Dict[str, Any]:
        """Select all IBAN_AMD payable employees; resend amended + dispatch new."""
        prior = self._prior_payment_index()
        all_emps = roster.get("all_employees") or roster.get("employees", [])
        candidates = [
            emp
            for emp in roster.get("employees", [])
            if resolve_payroll_rail(emp) == RAIL_IBAN_AMD and emp.get("payable", True)
        ]
        selected: List[Dict[str, Any]] = []
        new_count = 0
        amended_count = 0
        resend_count = 0
        for emp in candidates:
            bid = str(emp.get("beneficiaryId", ""))
            iban = resolve_employee_iban(emp)
            prior_row = prior.get(bid)
            tag = "NEW"
            if prior_row:
                prior_rail = str(prior_row.get("rail", "")).upper()
                prior_iban = str(
                    (prior_row.get("railPayload") or {}).get("beneficiaryIban")
                    or (prior_row.get("railPayload") or {}).get("beneficiaryAccount")
                    or ""
                ).replace(" ", "").upper()
                if prior_rail != RAIL_IBAN_AMD:
                    tag = "AMENDED_RESEND_WRONG_RAIL"
                    amended_count += 1
                elif prior_iban and iban and prior_iban != iban:
                    tag = "AMENDED_RESEND_IBAN_CHANGED"
                    amended_count += 1
                elif str(prior_row.get("status", "")).upper() == "SETTLED":
                    tag = "AMENDED_RESEND"
                    resend_count += 1
                else:
                    tag = "PENDING_RETRY"
            else:
                new_count += 1
            enriched = dict(emp)
            enriched["resendTag"] = tag
            enriched["resendRequired"] = True
            selected.append(enriched)

        filtered = dict(roster)
        filtered["employees"] = selected
        filtered["meta"] = {
            **(roster.get("meta") or {}),
            "rerun_iban_amd": True,
            "iban_amd_count": len(selected),
            "iban_amd_new": new_count,
            "iban_amd_amended": amended_count,
            "iban_amd_resend": resend_count,
            "total_in_crm": len(all_emps),
        }
        seal_phase(
            self._hmac_key,
            Path(self._evidence_root),
            "payroll-iban-amd-resend-filter",
            filtered["meta"],
        )
        return filtered

    def _filter_rerun_roster(self, roster: Dict[str, Any]) -> Dict[str, Any]:
        if not self._env_bool("PAYROLL_RERUN_PENDING_ONLY", False):
            return roster
        settled: set[str] = set()
        prior_runbooks: List[str] = []
        explicit_prior = self._env.get("PAYROLL_PRIOR_RUNBOOK_ID", "").strip()
        if explicit_prior:
            prior_runbooks.append(explicit_prior)
        baseline = self._env.get("PAYROLL_SETTLED_BASELINE_RUNBOOK", "").strip()
        if baseline and baseline not in prior_runbooks:
            prior_runbooks.append(baseline)
        repo_root = Path(__file__).resolve().parents[2]
        last_run_path = repo_root / "artifacts" / "emergency_payroll" / "last-run.json"
        if last_run_path.exists():
            try:
                last = json.loads(last_run_path.read_text(encoding="utf-8"))
                last_rb = str(last.get("6_runbook_id", ""))
                if last_rb and last_rb not in prior_runbooks:
                    prior_runbooks.append(last_rb)
                for row in last.get("4_employee_payment_summary", []):
                    if str(row.get("status", "")).upper() in ("SETTLED", "READY"):
                        settled.add(str(row.get("beneficiary_id", "")))
            except Exception:
                pass
        for prior_runbook in prior_runbooks:
            pack = Path(self._evidence_root) / "emergency_payroll" / prior_runbook / "orchestration_summary.json"
            if pack.exists():
                try:
                    summary = json.loads(pack.read_text(encoding="utf-8"))
                    for row in summary.get("employee_payments", []):
                        if str(row.get("status", "")).upper() == "SETTLED":
                            settled.add(str(row.get("beneficiary_id", "")))
                except Exception:
                    pass
        force_ids = {
            x.strip()
            for x in self._env.get("PAYROLL_RERUN_INCLUDE_IDS", "").split(",")
            if x.strip()
        }
        name_hint = self._env.get("PAYROLL_RERUN_INCLUDE_NAME", "").strip().lower()
        all_emps = roster.get("all_employees") or roster.get("employees", [])
        material_changed_ids: set[str] = set()
        if self._env_bool("PAYROLL_RERUN_MATERIAL_CHANGED", False):
            material_changed_ids = self._material_changed_beneficiary_ids(
                all_emps, prior_runbooks
            )

        def _force_include(emp: Dict[str, Any]) -> bool:
            bid = str(emp.get("beneficiaryId", ""))
            if bid in force_ids:
                return True
            if name_hint:
                holder = str(emp.get("destinationAccountHolder", "")).lower()
                if name_hint in holder:
                    return True
            return False

        employees = roster.get("employees", [])
        pending = [
            e
            for e in employees
            if _force_include(e)
            or str(e.get("beneficiaryId", "")) in material_changed_ids
            or (
                str(e.get("beneficiaryId", "")) not in settled
                or str(e.get("status", "")).upper() in ("PENDING_DISPATCH", "PENDING", "NEW")
            )
        ]
        seen: set[str] = set()
        deduped: List[Dict[str, Any]] = []
        for emp in pending:
            bid = str(emp.get("beneficiaryId", ""))
            if bid in seen:
                continue
            seen.add(bid)
            deduped.append(emp)
        pending = deduped
        if not pending:
            pending = employees
        filtered = dict(roster)
        filtered["employees"] = pending
        filtered["meta"] = {
            **(roster.get("meta") or {}),
            "rerun_pending_only": True,
            "prior_settled_count": len(settled),
            "pending_count": len(pending),
            "forced_include_ids": sorted(force_ids),
            "forced_include_name": name_hint or None,
            "prior_runbooks": prior_runbooks,
            "total_in_crm": len(all_emps),
        }
        seal_phase(
            self._hmac_key,
            Path(self._evidence_root),
            "payroll-rerun-pending-filter",
            filtered["meta"],
        )
        return filtered

    def _material_changed_beneficiary_ids(
        self,
        all_employees: List[Dict[str, Any]],
        prior_runbooks: List[str],
    ) -> set[str]:
        from korenet_infrastructure.sovereign.emergency_payroll_roster_diff import (
            load_payment_record,
            load_payments_index,
            material_change_reason,
        )

        changed: set[str] = set()
        for runbook_id in prior_runbooks:
            payments_root = (
                Path(self._evidence_root) / "emergency_payroll" / runbook_id / "payments"
            )
            if not payments_root.is_dir():
                continue
            index = load_payments_index(payments_root)
            for emp in all_employees:
                bid = str(emp.get("beneficiaryId", ""))
                if not bid or bid not in index:
                    continue
                rec = load_payment_record(payments_root, index[bid])
                if rec and material_change_reason(emp, rec):
                    changed.add(bid)
        return changed

    def _roster_hash(self, roster: Dict[str, Any]) -> str:
        canonical = {
            "employees": roster.get("all_employees") or roster.get("employees", []),
            "meta": roster.get("meta", {}),
        }
        return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()

    def _env_bool(self, key: str, default: bool = False) -> bool:
        raw = self._env.get(key, "").strip().lower()
        if not raw:
            return default
        return raw in ("1", "true", "yes", "on")

    def _env_float(self, key: str) -> Optional[float]:
        raw = self._env.get(key, "").strip()
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    def _api_base(self) -> str:
        return (
            self._env.get("KORENET_API_BASE")
            or self._env.get("KORENET_API_URL")
            or "https://api.korenet.cloud"
        ).rstrip("/")

    @staticmethod
    def _norm(ref: str) -> str:
        return "".join(c for c in ref.upper() if c.isalnum())

    def _generate_evidence_artifacts(
        self,
        result: EmergencyPayrollOrchestrationResult,
        roster: Dict[str, Any],
        approvals: List[HumanApproval],
    ) -> None:
        pack = Path(result.evidence_pack_dir)
        pay_by_id = {p.beneficiary_id: p for p in result.employee_payments}
        evidence = {
            "runbook_id": result.runbook_id,
            "audit_reference": result.audit_reference,
            "execution_status": result.execution_status,
            "vault_pairing_chain": result.vault_pairing_chain,
            "waypoints_completed": result.waypoints_completed,
            "standard_bank_vault_status": result.standard_bank_vault_status,
            "korechain_anchor": result.korechain_anchor,
            "eft_batch_reference": result.eft_batch_reference,
            "mt199_reference": result.mt199_reference,
            "employee_payments": [asdict(p) for p in result.employee_payments],
            "approvals": [asdict(a) for a in approvals],
            "payrollSwiftDocuments": {
                "mt910PayrollConfirmation": {
                    "documentType": "MT910_CONFIRMATION_OF_CREDIT_PAYROLL",
                    "bankBridgePayrollRoute": "/api/v1/BankBridge/payroll/mt910/retrieve",
                    "bankBridgeGenericRoute": "/api/v1/BankBridge/mt910/retrieve",
                    "role": "receiving_bank_stamped_sealed",
                },
                "mt950PayrollStatement": {
                    "documentType": "MT950_STATEMENT_PAYROLL",
                    "bankBridgePayrollRoute": "/api/v1/BankBridge/payroll/mt950/retrieve",
                    "bankBridgeGenericRoute": "/api/v1/BankBridge/mt950/retrieve",
                    "role": "receiving_bank_stamped_sealed",
                },
                "attachedPerPayment": True,
                "payPackRoot": "payments/",
            },
            "generated_at": utcnow(),
        }
        (pack / "evidence_pack.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        (pack / "audit_certificate.txt").write_text(self._audit_certificate_text(result), encoding="utf-8")

        payslips_dir = pack / "payslips"
        payslips_dir.mkdir(exist_ok=True)
        for emp in roster.get("employees", []):
            bid = str(emp.get("beneficiaryId", "UNKNOWN"))
            pay = pay_by_id.get(bid)
            (payslips_dir / f"payslip_{bid}.txt").write_text(
                self._payslip_text(result, emp, pay),
                encoding="utf-8",
            )

        # When PAYROLL_DEFER_DOCUMENTS is set, the payment dispatch run does NOT
        # generate the heavy per-payment PayPacks (ReportLab PDFs, black-screen
        # PNGs, live BankBridge MT910/MT950 fetches, KoreOne card provisioning).
        # Instead it persists a deferred-documents manifest so the documents can
        # be generated afterwards in a separate, controlled pass. This keeps the
        # paying run lightweight and avoids the container cgroup OOM that the
        # concurrent document rendering causes.
        if self._env_bool("PAYROLL_DEFER_DOCUMENTS", False):
            self._write_deferred_documents_manifest(pack, roster, result)
        else:
            try:
                payments_index = generate_per_payment_paypacks(
                    pack,
                    roster,
                    result,
                    pay_by_id,
                    primary_entity=self._primary.entity or "Kore Collective (Pty) Ltd",
                    primary_account=self._primary.account_ref,
                    primary_vault=self._primary.vault_id,
                    corridor_vault=self._corridor.vault_id,
                    env=self._env,
                )
                (pack / "payments_index.json").write_text(
                    json.dumps(payments_index, indent=2), encoding="utf-8"
                )
            except Exception as exc:
                logger.warning("Per-payment PayPack generation failed: %s", exc)

        (pack / "payment_proof_pack.txt").write_text(
            self._payment_proof_text(result, roster),
            encoding="utf-8",
        )

    def _write_deferred_documents_manifest(
        self,
        pack: Path,
        roster: Dict[str, Any],
        result: EmergencyPayrollOrchestrationResult,
    ) -> None:
        """Persist everything required to generate PayPacks in a later pass.

        Consumed by Scripts/generate_payroll_documents_after.py to render the
        per-payment document folders without re-running the live disbursement.
        """
        manifest = {
            "schema": "payroll-deferred-documents/v1",
            "runbook_id": result.runbook_id,
            "evidence_pack_dir": str(pack),
            "generated_at": utcnow(),
            "paypack_kwargs": {
                "primary_entity": self._primary.entity or "Kore Collective (Pty) Ltd",
                "primary_account": self._primary.account_ref,
                "primary_vault": self._primary.vault_id,
                "corridor_vault": self._corridor.vault_id,
            },
            "result": asdict(result),
            "roster": roster,
        }
        (pack / "deferred_documents.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        logger.info(
            "Deferred PayPack generation: manifest written to %s (run "
            "generate_payroll_documents_after.py to render documents)",
            pack / "deferred_documents.json",
        )

    def _payslip_text(
        self,
        result: EmergencyPayrollOrchestrationResult,
        emp: Dict[str, Any],
        pay: Optional[EmployeePaymentSummary],
    ) -> str:
        status = pay.status if pay else "UNKNOWN"
        eft_ref = pay.eft_reference if pay else ""
        return (
            f"EMERGENCY PAYROLL PAYSLIP\n"
            f"Runbook: {result.runbook_id}\n"
            f"Audit: {result.audit_reference}\n"
            f"Beneficiary: {emp.get('beneficiaryId')}\n"
            f"Amount: {emp.get('currency')} {float(emp.get('amount', 0)):.2f}\n"
            f"Source: {self._primary.entity} FNB {self._primary.account_ref} ({self._primary.vault_id})\n"
            f"Corridor: {self._corridor.vault_id}\n"
            f"Status: {status}\n"
            f"EFT Ref: {eft_ref}\n"
            f"KoreChain: {result.korechain_anchor}\n"
        )

    def _audit_certificate_text(self, result: EmergencyPayrollOrchestrationResult) -> str:
        return "\n".join(
            [
                "EMERGENCY PAYROLL - AUDIT CERTIFICATE",
                f"Runbook ID: {result.runbook_id}",
                f"Audit Reference: {result.audit_reference}",
                f"Execution Status: {result.execution_status}",
                f"KoreChain Anchor: {result.korechain_anchor}",
                f"EFT Batch: {result.eft_batch_reference}",
                f"MT199: {result.mt199_reference}",
                "",
                f"Vault Chain: {' -> '.join(result.vault_pairing_chain)}",
                f"Waypoints: {', '.join(result.waypoints_completed)}",
                "",
                "Automated execution - no operator handover.",
            ]
        )

    def _payment_proof_text(self, result: EmergencyPayrollOrchestrationResult, roster: Dict[str, Any]) -> str:
        lines = [
            "EMERGENCY PAYROLL - PAYMENT PROOF PACK",
            f"Runbook ID: {result.runbook_id}",
            f"Audit Reference: {result.audit_reference}",
            f"Source: {self._primary.entity} | FNB {self._primary.account_ref}",
            f"Vault Chain: {' -> '.join(result.vault_pairing_chain)}",
            f"KoreChain Anchor: {result.korechain_anchor}",
            "",
        ]
        for p in result.employee_payments:
            lines.append(f"  - {p.beneficiary_id}: {p.currency} {p.amount:.2f} [{p.status}] ACK={p.bank_ack}")
        return "\n".join(lines)

    def _generate_pdf_payslips(
        self,
        pack: Path,
        roster: Dict[str, Any],
        result: EmergencyPayrollOrchestrationResult,
        pay_by_id: Dict[str, EmployeePaymentSummary],
    ) -> None:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        pdf_dir = pack / "payslips_pdf"
        pdf_dir.mkdir(exist_ok=True)
        for emp in roster.get("employees", []):
            bid = str(emp.get("beneficiaryId", "UNKNOWN"))
            pdf_path = pdf_dir / f"payslip_{bid}.pdf"
            c = canvas.Canvas(str(pdf_path), pagesize=A4)
            y = 800
            for line in self._payslip_text(result, emp, pay_by_id.get(bid)).splitlines():
                c.drawString(50, y, line)
                y -= 16
            c.save()

    def _finalize_pack(
        self,
        result: EmergencyPayrollOrchestrationResult,
        phases: List[str],
        approvals: List[HumanApproval],
        wp_ids: List[str],
    ) -> None:
        summary_path = Path(result.evidence_pack_dir) / "orchestration_summary.json"
        summary_path.write_text(
            json.dumps(
                {
                    "runbook_id": result.runbook_id,
                    "audit_reference": result.audit_reference,
                    "execution_status": result.execution_status,
                    "blocked_reason": result.blocked_reason,
                    "vault_pairing_chain": result.vault_pairing_chain,
                    "waypoints_completed": wp_ids,
                    "standard_bank_vault_status": result.standard_bank_vault_status,
                    "kip_session_id": result.kip_session_id,
                    "korechain_anchor": result.korechain_anchor,
                    "eft_batch_reference": result.eft_batch_reference,
                    "mt199_reference": result.mt199_reference,
                    "phases_completed": phases,
                    "employee_payments": [asdict(p) for p in result.employee_payments],
                    "human_bank_submission_required": result.human_bank_submission_required,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def _notify_sentinel(self, result: EmergencyPayrollOrchestrationResult) -> None:
        self._waypoints._publish_channel(
            self._config.channels.get("compliance", "compliance-channel"),
            {
                "tier": "A",
                "event": "EMERGENCY_PAYROLL_BLOCKED",
                "runbook_id": result.runbook_id,
                "reason": result.blocked_reason,
            },
        )

    def _publish_success(self, result: EmergencyPayrollOrchestrationResult) -> None:
        self._waypoints._publish_channel(
            self._config.channels.get("notification", "notification-channel"),
            {
                "tier": "INFO",
                "event": "EMERGENCY_PAYROLL_READY",
                "runbook_id": result.runbook_id,
                "korechain_anchor": result.korechain_anchor,
            },
        )
