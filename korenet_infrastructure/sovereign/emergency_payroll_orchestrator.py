"""
Emergency Payroll Sovereign Orchestration - fail-closed, human-in-loop.

Agents (logical):
  PayrollOrchestrator, TreasuryOrchestrator, VaultOrchestrator, PayLockX,
  Compliance, KIP (Standard Bank), Audit

Pairing: FNB_ZAR_PRIMARY ? STANDBANK_ZAR_CORRIDOR ? EMPLOYEE_ACCOUNT
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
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
from korenet_infrastructure.sovereign.standard_bank_kip_onboarding import (
    STANDBANK_VAULT_ID,
    StandardBankKipOnboarding,
)
from korenet_infrastructure.sovereign.treasury_orchestrator import TreasuryOrchestrator
from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator

logger = logging.getLogger("KoreNet.Sovereign.EmergencyPayroll")

FNB_ZAR_PRIMARY = "FNB_ZAR_PRIMARY"
EXECUTION_STATUS_READY = "READY"
EXECUTION_STATUS_BLOCKED = "BLOCKED"

CEO_AUTHORITY = "Bryan Maiden CEO"
CFO_AUTHORITY = "Zaheer Sheikh CFO"
CFO_ALT_AUTHORITY = "Buddy Ford CFO"
REQUIRED_APPROVAL_STATEMENT = "APPROVED FOR EMERGENCY PAYROLL RELEASE"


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
    human_bank_submission_required: bool = True
    dispatch_halted: bool = True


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
        self._roster_path = roster_path or str(
            repo / "artifacts" / "emergency_payroll" / "roster-proceed.json"
        )
        self._pairing_path = pairing_config_path or str(
            repo / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
        )
        self._vault = VaultOrchestrator(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)
        self._treasury = TreasuryOrchestrator(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)
        self._kip = StandardBankKipOnboarding(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)

    def execute(
        self,
        *,
        approvals: Optional[List[HumanApproval]] = None,
        emergency_override: bool = False,
        override_justification: str = "",
        payroll_funds_zar: Optional[float] = None,
        allow_dispatch_without_human: bool = False,
    ) -> EmergencyPayrollOrchestrationResult:
        runbook_id = f"EPR-RB-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        audit_ref = hashlib.sha256(runbook_id.encode()).hexdigest()[:24]
        pack_dir = Path(self._evidence_root) / "emergency_payroll" / runbook_id
        pack_dir.mkdir(parents=True, exist_ok=True)

        result = EmergencyPayrollOrchestrationResult(
            runbook_id=runbook_id,
            audit_reference=audit_ref,
            execution_status=EXECUTION_STATUS_BLOCKED,
            blocked_reason=None,
            vault_pairing_chain=[
                FNB_ZAR_PRIMARY,
                STANDBANK_VAULT_ID,
                "EMPLOYEE_ACCOUNT",
            ],
            standard_bank_vault_status=self._env.get("STANDBANK_VAULT_STATE", "PENDING_BANK_PROVISION"),
            kip_session_id="",
            employee_payments=[],
            evidence_pack_dir=str(pack_dir),
            korechain_anchor="",
        )

        phases: List[str] = []

        # 0 - Register corridor vault + KIP onboarding
        kip = self._kip.run(
            ledger_balance_zar=payroll_funds_zar or self._env_float("PAYROLL_VAULT_BALANCE_ZAR"),
            koreledger_balance_zar=payroll_funds_zar or self._env_float("KORELEDGER_BALANCE_ZAR"),
        )
        result.kip_session_id = kip.kip_session_id
        phases.append("KIP_ONBOARDING")
        from dataclasses import asdict as _asdict

        seal_phase(
            self._hmac_key,
            pack_dir,
            "kip-onboarding",
            {
                "success": kip.success,
                "kip_session_id": kip.kip_session_id,
                "halted_reason": kip.halted_reason,
                "korechain_anchor": kip.korechain_anchor,
            },
        )

        if not kip.success:
            result.blocked_reason = kip.halted_reason or "Standard Bank KIP onboarding failed"
            result.standard_bank_vault_status = "KIP_FAILED"
            result.phases_completed = phases
            self._finalize_pack(result, phases, approvals or [])
            return result

        result.standard_bank_vault_status = "KIP_SYNCED"
        result.korechain_anchor = kip.korechain_anchor

        # 1 - INITIATE
        roster = self._load_roster()
        batch_tag = "EMERGENCY"
        total_zar = sum(
            float(e.get("amount", 0))
            for e in roster.get("employees", [])
            if str(e.get("currency", "")).upper() == "ZAR"
        )
        init_payload = {
            "batch_tag": batch_tag,
            "employee_count": len(roster.get("employees", [])),
            "total_zar": total_zar,
            "roster_hash": self._roster_hash(roster),
        }
        seal_phase(self._hmac_key, pack_dir, "initiate", init_payload)
        phases.append("INITIATE")

        # 2 - VALIDATE (Compliance)
        compliance_failures = self._validate_compliance(roster)
        if compliance_failures:
            result.blocked_reason = f"Compliance halt: {compliance_failures[0]}"
            result.phases_completed = phases
            self._finalize_pack(result, phases, approvals or [])
            return result
        phases.append("VALIDATE")

        # 3 - LOCK (PayLockX via VaultOrchestrator)
        funds = payroll_funds_zar if payroll_funds_zar is not None else self._env_float("PAYROLL_VAULT_BALANCE_ZAR")
        if funds is None or funds < total_zar:
            result.blocked_reason = (
                f"Insufficient payroll funds: need ZAR {total_zar:.2f}, "
                f"available {funds if funds is not None else 'unknown'}"
            )
            result.phases_completed = phases
            self._finalize_pack(result, phases, approvals or [])
            return result

        for emp in roster.get("employees", []):
            amt = float(emp.get("amount", 0))
            if amt <= 0:
                continue
            self._vault.lock_funds(FNB_ZAR_PRIMARY, f"PAY-{emp.get('beneficiaryId')}", amt, emp.get("currency", "ZAR"))
        seal_phase(self._hmac_key, pack_dir, "paylockx-lock", {"vault": FNB_ZAR_PRIMARY, "total_locked_zar": total_zar})
        phases.append("LOCK")

        # 4 - AUTHORISE (quorum)
        auth_ok, auth_reason = self._check_authorisation(approvals or [], emergency_override, override_justification)
        seal_phase(
            self._hmac_key,
            pack_dir,
            "authorise",
            {"approved": auth_ok, "reason": auth_reason, "approvals": [asdict(a) for a in (approvals or [])]},
        )
        if not auth_ok:
            result.blocked_reason = auth_reason
            result.phases_completed = phases
            self._finalize_pack(result, phases, approvals or [])
            return result
        phases.append("AUTHORISE")

        # 5 - ORCHESTRATE (Treasury - liquidity + drift)
        self._treasury.record_position("ZAR", funds or total_zar, funds or total_zar, "SAMOS_RTGS", "NOSTRO")
        snap = self._treasury.take_snapshot()
        seal_phase(
            self._hmac_key,
            pack_dir,
            "treasury-snapshot",
            {"snapshot_id": snap.snapshot_id, "positions": snap.positions, "total_zar_equivalent": snap.total_zar_equivalent},
        )
        if kip.ledger_drift_detected:
            result.blocked_reason = "Treasury halt: Standard Bank not reconciled (ledger drift)"
            result.phases_completed = phases
            self._finalize_pack(result, phases, approvals or [])
            return result
        phases.append("ORCHESTRATE")

        # Build employee summary
        for emp in roster.get("employees", []):
            acct = str(emp.get("destinationAccountNumber", ""))
            masked = ("*" * max(0, len(acct) - 4) + acct[-4:]) if len(acct) >= 4 else "****"
            result.employee_payments.append(
                EmployeePaymentSummary(
                    beneficiary_id=str(emp.get("beneficiaryId", "")),
                    amount=float(emp.get("amount", 0)),
                    currency=str(emp.get("currency", "ZAR")).upper(),
                    status="PENDING_DISPATCH",
                    rail=str(emp.get("rail", "EFT")).upper(),
                    masked_account=masked,
                )
            )

        # 6 - DISPATCH (human bank channel required)
        if not allow_dispatch_without_human:
            result.blocked_reason = (
                "Human bank channel submission required - EFT/payment file not transmitted. "
                "Submit via Standard Bank ops channel and record ACK before settlement."
            )
            result.human_bank_submission_required = True
            result.dispatch_halted = True
            result.execution_status = EXECUTION_STATUS_BLOCKED
            phases.append("DISPATCH_HALTED_HUMAN_GATE")
            seal_phase(
                self._hmac_key,
                pack_dir,
                "dispatch-halted",
                {
                    "reason": result.blocked_reason,
                    "corridor": STANDBANK_VAULT_ID,
                    "pairing": result.vault_pairing_chain,
                    "ssi_ref": "KORE-STD-SETTLEMENT-ZAR-001",
                },
            )
            self._generate_evidence_artifacts(result, roster, approvals or [])
            result.phases_completed = phases
            self._finalize_pack(result, phases, approvals or [])
            self._notify_sentinel(result)
            return result

        # Live dispatch path (only when explicitly allowed)
        phases.append("DISPATCH")
        for pay in result.employee_payments:
            pay.status = "SENT_AWAITING_ACK"
        result.blocked_reason = "Missing bank ACK - settlement incomplete (fail-closed)"
        result.phases_completed = phases
        self._finalize_pack(result, phases, approvals or [])
        return result

    def _validate_compliance(self, roster: Dict[str, Any]) -> List[str]:
        failures = []
        for emp in roster.get("employees", []):
            if not emp.get("beneficiaryId"):
                failures.append("Missing beneficiaryId")
            if not emp.get("ssiRef"):
                failures.append(f"Missing SSI for {emp.get('beneficiaryId')}")
            acct = emp.get("destinationAccountNumber", "")
            if str(emp.get("country", "")).upper() == "ZA" and not acct:
                failures.append(f"Employee account mismatch: {emp.get('beneficiaryId')}")
        return failures

    def _check_authorisation(
        self,
        approvals: List[HumanApproval],
        emergency_override: bool,
        justification: str,
    ) -> tuple[bool, str]:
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

        if emergency_override and justification.strip():
            if ceo_ok or cfo_ok:
                return True, f"Emergency override logged: {justification[:120]}"
            return False, "Emergency override requires at least one C-suite authority"

        missing = []
        if not ceo_ok:
            missing.append(CEO_AUTHORITY)
        if not cfo_ok:
            missing.append(f"{CFO_AUTHORITY} or {CFO_ALT_AUTHORITY}")
        return False, f"Missing quorum approval: {', '.join(missing)}"

    def _load_roster(self) -> Dict[str, Any]:
        path = Path(self._roster_path)
        if not path.exists():
            raise SovereignEvidenceError(f"Roster not found: {path}")
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)

    def _roster_hash(self, roster: Dict[str, Any]) -> str:
        raw = json.dumps(roster, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _env_float(self, key: str) -> Optional[float]:
        raw = self._env.get(key, "").strip()
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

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
        # JSON evidence pack
        pack_data = {
            "runbook_id": result.runbook_id,
            "audit_reference": result.audit_reference,
            "execution_status": result.execution_status,
            "vault_pairing_chain": result.vault_pairing_chain,
            "standard_bank_vault_status": result.standard_bank_vault_status,
            "korechain_anchor": result.korechain_anchor,
            "employee_payments": [asdict(p) for p in result.employee_payments],
            "approvals": [asdict(a) for a in approvals],
            "generated_at": utcnow(),
        }
        with (pack / "evidence_pack.json").open("w", encoding="utf-8") as fh:
            json.dump(pack_data, fh, indent=2)

        # Text payslips (PDF when reportlab available)
        payslips_dir = pack / "payslips"
        payslips_dir.mkdir(exist_ok=True)
        for emp in roster.get("employees", []):
            bid = emp.get("beneficiaryId", "UNKNOWN")
            text = self._payslip_text(result, emp)
            (payslips_dir / f"payslip_{bid}.txt").write_text(text, encoding="utf-8")

        try:
            self._generate_pdf_payslips(pack, roster, result)
        except ImportError:
            logger.info("reportlab not installed - text payslips only")

        # Payment proof pack
        (pack / "payment_proof_pack.txt").write_text(
            self._payment_proof_text(result, roster),
            encoding="utf-8",
        )

    def _payslip_text(self, result: EmergencyPayrollOrchestrationResult, emp: Dict[str, Any]) -> str:
        return (
            f"EMERGENCY PAYROLL PAYSLIP\n"
            f"Runbook: {result.runbook_id}\n"
            f"Audit: {result.audit_reference}\n"
            f"Beneficiary: {emp.get('beneficiaryId')}\n"
            f"Amount: {emp.get('currency')} {float(emp.get('amount', 0)):.2f}\n"
            f"Corridor: {STANDBANK_VAULT_ID}\n"
            f"Status: PENDING HUMAN BANK SUBMISSION\n"
            f"KoreChain: {result.korechain_anchor[:32]}-\n"
        )

    def _payment_proof_text(self, result: EmergencyPayrollOrchestrationResult, roster: Dict[str, Any]) -> str:
        lines = [
            "EMERGENCY PAYROLL - PAYMENT PROOF PACK",
            f"Runbook ID: {result.runbook_id}",
            f"Audit Reference: {result.audit_reference}",
            f"Vault Chain: {' ? '.join(result.vault_pairing_chain)}",
            f"Standard Bank Status: {result.standard_bank_vault_status}",
            f"KoreChain Anchor: {result.korechain_anchor}",
            "",
            "FAIL-CLOSED: Awaiting human bank channel submission and bank ACK.",
        ]
        for emp in roster.get("employees", []):
            lines.append(
                f"  - {emp.get('beneficiaryId')}: {emp.get('currency')} {float(emp.get('amount', 0)):.2f}"
            )
        return "\n".join(lines)

    def _generate_pdf_payslips(self, pack: Path, roster: Dict[str, Any], result: EmergencyPayrollOrchestrationResult) -> None:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        pdf_dir = pack / "payslips_pdf"
        pdf_dir.mkdir(exist_ok=True)
        for emp in roster.get("employees", []):
            bid = emp.get("beneficiaryId", "UNKNOWN")
            pdf_path = pdf_dir / f"payslip_{bid}.pdf"
            c = canvas.Canvas(str(pdf_path), pagesize=A4)
            y = 800
            for line in self._payslip_text(result, emp).splitlines():
                c.drawString(50, y, line)
                y -= 16
            c.save()

    def _finalize_pack(
        self,
        result: EmergencyPayrollOrchestrationResult,
        phases: List[str],
        approvals: List[HumanApproval],
    ) -> None:
        summary_path = Path(result.evidence_pack_dir) / "orchestration_summary.json"
        with open(summary_path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "runbook_id": result.runbook_id,
                    "audit_reference": result.audit_reference,
                    "execution_status": result.execution_status,
                    "blocked_reason": result.blocked_reason,
                    "vault_pairing_chain": result.vault_pairing_chain,
                    "standard_bank_vault_status": result.standard_bank_vault_status,
                    "kip_session_id": result.kip_session_id,
                    "korechain_anchor": result.korechain_anchor,
                    "phases_completed": phases,
                    "employee_payments": [asdict(p) for p in result.employee_payments],
                    "human_bank_submission_required": result.human_bank_submission_required,
                },
                fh,
                indent=2,
            )

    def _notify_sentinel(self, result: EmergencyPayrollOrchestrationResult) -> None:
        payload = {
            "tier": "A",
            "event": "EMERGENCY_PAYROLL_BLOCKED",
            "runbook_id": result.runbook_id,
            "reason": result.blocked_reason,
            "notify": ["Bryan Maiden", "Zaheer Sheikh", "Buddy Ford"],
            "channel": "compliance-channel",
        }
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import _publish

            _publish("compliance-channel", payload)
            _publish("notification-channel", payload)
        except Exception as exc:
            logger.warning("Sentinel notification publish skipped: %s", exc)
