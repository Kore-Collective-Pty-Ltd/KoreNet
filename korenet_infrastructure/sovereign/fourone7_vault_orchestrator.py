"""
4ONE7 Multi-Currency Vault Orchestration - fail-closed, pre-production.

Agents (logical):
  TreasuryOrchestrator, VaultOrchestrator, PayLockX, FXDesk,
  Compliance, KIP, Audit

Pairing: hub-and-corridor only - no full mesh.
Transaction: KORE-TXN-190526/45362728-8B8A - EUR 70M to Lloyds beneficiary.

DOES NOT initiate real payment or fabricate liquidity.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    canonical_sha256,
    evidence_dir,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.treasury_orchestrator import TreasuryOrchestrator
from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator

logger = logging.getLogger("KoreNet.Sovereign.FourOne7Vault")

TXN_KORE_ID = "KORE-TXN-190526/45362728-8B8A"
TXN_AMOUNT_EUR = 70_000_000.0
TXN_CURRENCY = "EUR"

FNB_ZAR_NOMFC = "FNB_ZAR_NOMFC_PRIMARY"
FNB_EUR_PRIMARY = "FNB_EUR_PRIMARY"
FNB_EUR_FX_LOCK = "FNB_EUR_FX_LOCK"
LLOYDS_EUR = "LLOYDS_EUR_CORRIDOR"
FX_LOCK_STEP = "FX_LOCK_ZAR_EUR"

EXECUTION_STATUS_READY = "READY"
EXECUTION_STATUS_BLOCKED = "BLOCKED"
FUNDING_GATE_RESOLVED = "RESOLVED"
FUNDING_GATE_BLOCKED = "BLOCKED"

CEO_AUTHORITY = "Bryan Maiden CEO"
CFO_AUTHORITY = "Zaheer Sheikh CFO"
CFO_ALT_AUTHORITY = "Buddy Ford CFO"
REQUIRED_APPROVAL_STATEMENT = "APPROVED FOR 4ONE7 MULTI-CURRENCY VAULT RELEASE"
RUNBOOK_CONFIRM_PHRASE = "CONFIRM RUNBOOK EXECUTION: RB-4ONE7-MULTI-VAULT-001"


@dataclass
class HumanApproval:
    authority_ref: str
    approval_statement: str
    approved_at_utc: str
    justification: str = ""


@dataclass
class VaultRegistryEntry:
    vault_id: str
    currency: str
    role: str
    state: str
    ssi_ref: str = ""


@dataclass
class FourOne7OrchestrationResult:
    runbook_id: str
    audit_reference: str
    evidence_pack_id: str
    transaction_kore_id: str
    execution_status: str
    funding_gate_status: str
    funding_gate_option: str
    blocked_reason: Optional[str]
    vault_registry: List[VaultRegistryEntry]
    vault_pairing_chain: List[str]
    required_bank_actions: List[str]
    korechain_anchor: str
    evidence_pack_dir: str
    phases_completed: List[str] = field(default_factory=list)
    human_bank_submission_required: bool = True
    dispatch_halted: bool = True
    runbook_confirmation_string: str = RUNBOOK_CONFIRM_PHRASE


class FourOne7VaultOrchestrator:
    """Fail-closed 4ONE7 multi-currency vault cluster orchestration."""

    def __init__(
        self,
        hmac_key=None,
        env=None,
        evidence_root=None,
        cluster_config_path: Optional[str] = None,
    ):
        self._env = dict(env if env is not None else os.environ)
        self._hmac_key = hmac_key if hmac_key is not None else load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        repo = Path(__file__).resolve().parents[2]
        self._cluster_path = cluster_config_path or str(
            repo / "config" / "vaults" / "4one7-multi-currency-sovereign-vault-cluster.yaml"
        )
        self._cluster = self._load_cluster_config()
        self._vault = VaultOrchestrator(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)
        self._treasury = TreasuryOrchestrator(hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root)

    def execute(
        self,
        *,
        approvals: Optional[List[HumanApproval]] = None,
        readiness_only: bool = False,
        allow_dispatch_without_human: bool = False,
    ) -> FourOne7OrchestrationResult:
        runbook_id = f"4ONE7-RB-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        audit_ref = hashlib.sha256(runbook_id.encode()).hexdigest()[:24]
        pack_dir = Path(self._evidence_root) / "4one7_multi_currency" / runbook_id
        pack_dir.mkdir(parents=True, exist_ok=True)

        registry = self._build_vault_registry()
        pairing_chain = [
            FNB_ZAR_NOMFC,
            FX_LOCK_STEP,
            FNB_EUR_PRIMARY,
            LLOYDS_EUR,
            "BENEFICIARY",
        ]

        result = FourOne7OrchestrationResult(
            runbook_id=runbook_id,
            audit_reference=audit_ref,
            evidence_pack_id=runbook_id,
            transaction_kore_id=TXN_KORE_ID,
            execution_status=EXECUTION_STATUS_BLOCKED,
            funding_gate_status=FUNDING_GATE_BLOCKED,
            funding_gate_option="",
            blocked_reason=None,
            vault_registry=registry,
            vault_pairing_chain=pairing_chain,
            required_bank_actions=[],
            korechain_anchor="",
            evidence_pack_dir=str(pack_dir),
        )

        phases: List[str] = []

        seal_phase(
            self._hmac_key,
            pack_dir,
            "vault-registry",
            {
                "pairing_id": self._cluster.get("pairingId", ""),
                "deployment_mode": "PRE_PRODUCTION_ORCHESTRATION",
                "vault_count": len(registry),
                "vaults": [asdict(v) for v in registry],
                "topology": "hub_and_corridor",
            },
        )
        phases.append("REGISTER")

        compliance = self._validate_compliance()
        seal_phase(self._hmac_key, pack_dir, "compliance-validate", compliance)
        if compliance.get("status") != "CLEAR":
            result.blocked_reason = f"Compliance halt: {compliance.get('reason', 'UNKNOWN')}"
            result.phases_completed = phases
            self._finalize(result, phases, approvals or [])
            return result
        phases.append("VALIDATE")

        gate_status, gate_option, gate_reason, bank_actions = self._resolve_funding_gate(registry)
        result.funding_gate_status = gate_status
        result.funding_gate_option = gate_option
        result.required_bank_actions = bank_actions
        seal_phase(
            self._hmac_key,
            pack_dir,
            "funding-gate",
            {
                "status": gate_status,
                "option": gate_option,
                "reason": gate_reason,
                "transaction_kore_id": TXN_KORE_ID,
                "amount_eur": TXN_AMOUNT_EUR,
                "required_bank_actions": bank_actions,
            },
        )
        phases.append("FUNDING_GATE")

        if gate_status != FUNDING_GATE_RESOLVED:
            result.blocked_reason = gate_reason
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals or [])
            self._finalize(result, phases, approvals or [])
            self._notify_sentinel(result, tier="A")
            return result

        if readiness_only:
            result.blocked_reason = "Readiness-only mode - quorum and dispatch skipped"
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._finalize(result, phases, approvals or [])
            return result

        eur_vault = FNB_EUR_PRIMARY if gate_option == "A" else FNB_EUR_FX_LOCK
        zar_lock = self._vault.lock_funds(FNB_ZAR_NOMFC, TXN_KORE_ID, TXN_AMOUNT_EUR, "ZAR")
        eur_lock = self._vault.lock_funds(eur_vault, TXN_KORE_ID, TXN_AMOUNT_EUR, TXN_CURRENCY)
        seal_phase(
            self._hmac_key,
            pack_dir,
            "paylockx-lock",
            {
                "zar_vault": FNB_ZAR_NOMFC,
                "eur_vault": eur_vault,
                "lock_state": "HARD_LOCKED",
                "zar_lock_id": zar_lock.lock_id,
                "eur_lock_id": eur_lock.lock_id,
                "amount_eur": TXN_AMOUNT_EUR,
            },
        )
        phases.append("LOCK")

        auth_ok, auth_reason = self._check_authorisation(approvals or [])
        seal_phase(
            self._hmac_key,
            pack_dir,
            "authorise",
            {"approved": auth_ok, "reason": auth_reason, "approvals": [asdict(a) for a in (approvals or [])]},
        )
        if not auth_ok:
            result.blocked_reason = auth_reason
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._finalize(result, phases, approvals or [])
            return result
        phases.append("AUTHORISE")

        self._treasury.record_position(TXN_CURRENCY, 0.0, 0.0, "SWIFT", "NOSTRO")
        snap = self._treasury.take_snapshot()
        drift = self._env.get("KIP_LEDGER_DRIFT", "0").strip() not in ("", "0", "false", "False")
        seal_phase(
            self._hmac_key,
            pack_dir,
            "treasury-orchestrate",
            {
                "snapshot_id": snap.snapshot_id,
                "drift_detected": drift,
                "liquidity_confirmed": gate_status == FUNDING_GATE_RESOLVED,
                "fx_coverage": gate_option,
            },
        )
        if drift:
            result.blocked_reason = "Treasury halt: ledger drift detected (drift score != green)"
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._finalize(result, phases, approvals or [])
            self._notify_sentinel(result, tier="A")
            return result
        phases.append("ORCHESTRATE")

        seal_phase(
            self._hmac_key,
            pack_dir,
            "dispatch-prepared",
            {
                "message_type": "pacs.008",
                "kore_id": TXN_KORE_ID,
                "amount": TXN_AMOUNT_EUR,
                "currency": TXN_CURRENCY,
                "corridor": LLOYDS_EUR,
                "transmitted": False,
                "human_bank_approval_required": True,
            },
        )
        phases.append("DISPATCH_PREPARED")

        if not allow_dispatch_without_human:
            result.blocked_reason = (
                "Human bank channel submission required - SWIFT/pacs.008 not transmitted. "
                "Submit via FNB/Lloyds ops channel and record MT103/PACS.008 ACK before settlement."
            )
            result.human_bank_submission_required = True
            result.dispatch_halted = True
            result.execution_status = EXECUTION_STATUS_BLOCKED
            phases.append("DISPATCH_HALTED_HUMAN_GATE")
            seal_phase(
                self._hmac_key,
                pack_dir,
                "dispatch-halted",
                {"reason": result.blocked_reason, "pairing_chain": pairing_chain},
            )
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals or [])
            result.phases_completed = phases
            self._finalize(result, phases, approvals or [])
            return result

        phases.append("DISPATCH")
        result.blocked_reason = "Missing bank ACK - settlement incomplete (fail-closed)"
        result.phases_completed = phases
        result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
        self._finalize(result, phases, approvals or [])
        return result

    def _load_cluster_config(self) -> Dict[str, Any]:
        path = Path(self._cluster_path)
        if not path.exists():
            raise SovereignEvidenceError(f"Cluster config not found: {path}")
        text = path.read_text(encoding="utf-8")
        try:
            import yaml  # type: ignore

            return yaml.safe_load(text) or {}
        except ImportError:
            return self._parse_minimal_yaml(text)

    @staticmethod
    def _parse_minimal_yaml(text: str) -> Dict[str, Any]:
        vaults: List[Dict[str, Any]] = []
        current: Dict[str, Any] = {}
        pairing_id = ""
        for line in text.splitlines():
            m = re.match(r"^pairingId:\s*(.+)$", line.strip())
            if m:
                pairing_id = m.group(1).strip()
            m = re.match(r"^\s*-\s+vault_id:\s*(.+)$", line)
            if m:
                if current:
                    vaults.append(current)
                current = {"vault_id": m.group(1).strip()}
                continue
            for key in ("currency", "role", "state", "ssi_ref"):
                m = re.match(rf"^\s+{key}:\s*(.+)$", line)
                if m and current:
                    current[key] = m.group(1).strip().strip('"')
        if current:
            vaults.append(current)
        return {"pairingId": pairing_id, "vaults": vaults}

    def _build_vault_registry(self) -> List[VaultRegistryEntry]:
        entries: List[VaultRegistryEntry] = []
        for v in self._cluster.get("vaults", []):
            vault_id = str(v.get("vault_id", ""))
            state = str(v.get("state", "PENDING_BANK_PROVISION"))
            if vault_id == FNB_EUR_PRIMARY:
                state = self._env.get("FNB_EUR_VAULT_STATE", state)
            elif vault_id == LLOYDS_EUR:
                state = self._env.get("LLOYDS_EUR_VAULT_STATE", state)
            entries.append(
                VaultRegistryEntry(
                    vault_id=vault_id,
                    currency=str(v.get("currency", "")),
                    role=str(v.get("role", "")),
                    state=state,
                    ssi_ref=str(v.get("ssi_ref", "")),
                )
            )
        return entries

    def _resolve_funding_gate(
        self, registry: List[VaultRegistryEntry]
    ) -> Tuple[str, str, str, List[str]]:
        by_id = {v.vault_id: v for v in registry}
        eur_primary = by_id.get(FNB_EUR_PRIMARY)
        lloyds = by_id.get(LLOYDS_EUR)
        bank_actions: List[str] = []

        if eur_primary and eur_primary.state == "ACTIVE":
            eur_evidence = self._env.get("FNB_EUR_FUNDING_EVIDENCE", "").strip()
            if eur_evidence in ("CONFIRMED", "1", "true", "True"):
                if lloyds and lloyds.state != "ACTIVE":
                    bank_actions.append(
                        "Provision LLOYDS_EUR_CORRIDOR nostro - KORE-LLOYDS-NOSTRO-EUR-001 via Lloyds bank channel"
                    )
                    return (
                        FUNDING_GATE_BLOCKED,
                        "A",
                        "EUR primary vault active but LLOYDS_EUR_CORRIDOR not provisioned",
                        bank_actions,
                    )
                return (FUNDING_GATE_RESOLVED, "A", "FNB EUR subaccount confirmed with funding evidence", [])

        bank_actions.extend([
            "Provision FNB EUR subaccount (FNB_EUR_PRIMARY) - register vault_id with bank ops",
            "Confirm SSI KORE-FNB-NOSTRO-EUR-001 credited with EUR 70,000,000 funding evidence",
            "Complete KIP onboarding handshake for FNB EUR nostro",
        ])

        fx_confirmed = self._env.get("FNB_FX_DEAL_CONFIRMED", "").strip() in ("1", "true", "True", "CONFIRMED")
        if fx_confirmed:
            bank_actions.append(
                "Confirm FNB FX desk ZAR/EUR deal booking for EUR 70M equivalent - vault FNB_EUR_FX_LOCK"
            )
            if lloyds and lloyds.state != "ACTIVE":
                bank_actions.append("Provision LLOYDS_EUR_CORRIDOR for UK settlement")
                return (
                    FUNDING_GATE_BLOCKED,
                    "B",
                    "FX deal confirmed but LLOYDS_EUR_CORRIDOR not provisioned",
                    bank_actions,
                )
            return (
                FUNDING_GATE_RESOLVED,
                "B",
                "FX deal confirmed - synthetic EUR vault FNB_EUR_FX_LOCK ready",
                bank_actions,
            )

        bank_actions.append(
            "Alternative: Execute FNB FX desk ZAR/EUR trade for EUR 70M equivalent (Option B)"
        )
        bank_actions.append(
            "Provision LLOYDS_EUR_CORRIDOR - KORE-LLOYDS-NOSTRO-EUR-001 for beneficiary settlement"
        )

        return (
            FUNDING_GATE_BLOCKED,
            "A",
            "Missing EUR funding evidence - FNB_EUR_PRIMARY PENDING_BANK_PROVISION, no FX deal confirmed",
            bank_actions,
        )

    def _validate_compliance(self) -> Dict[str, Any]:
        sanctions_clear = self._env.get("COMPLIANCE_SANCTIONS_STATUS", "CLEAR").upper() == "CLEAR"
        aml_clear = self._env.get("COMPLIANCE_AML_STATUS", "CLEAR").upper() == "CLEAR"
        kyc_clear = self._env.get("COMPLIANCE_KYC_STATUS", "CLEAR").upper() == "CLEAR"
        if sanctions_clear and aml_clear and kyc_clear:
            return {"status": "CLEAR", "aml": "CLEAR", "kyc": "CLEAR", "sanctions": "CLEAR"}
        return {
            "status": "HALTED",
            "reason": "AML/KYC/sanctions validation failed",
            "aml": "CLEAR" if aml_clear else "FAIL",
            "kyc": "CLEAR" if kyc_clear else "FAIL",
            "sanctions": "CLEAR" if sanctions_clear else "FAIL",
        }

    def _check_authorisation(self, approvals: List[HumanApproval]) -> Tuple[bool, str]:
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
            return True, "Quorum satisfied (CEO + CFO mandatory signatories)"

        missing = []
        if not ceo_ok:
            missing.append(CEO_AUTHORITY)
        if not cfo_ok:
            missing.append(f"{CFO_AUTHORITY} or {CFO_ALT_AUTHORITY}")
        return False, f"Missing quorum approval: {', '.join(missing)}"

    def _anchor_korechain(
        self, runbook_id: str, phases: List[str], result: FourOne7OrchestrationResult
    ) -> str:
        anchor_payload = {
            "runbook_id": runbook_id,
            "transaction_kore_id": TXN_KORE_ID,
            "phases": phases,
            "funding_gate": result.funding_gate_status,
            "pairing_chain": result.vault_pairing_chain,
            "vault_registry_hash": canonical_sha256([asdict(v) for v in result.vault_registry]),
        }
        anchor = hashlib.sha256(json.dumps(anchor_payload, sort_keys=True).encode()).hexdigest()
        return f"KORECHAIN-4ONE7-{anchor[:40].upper()}"

    def _generate_audit_artifacts(
        self, result: FourOne7OrchestrationResult, approvals: List[HumanApproval]
    ) -> None:
        pack = Path(result.evidence_pack_dir)
        evidence = {
            "runbook_id": result.runbook_id,
            "evidence_pack_id": result.evidence_pack_id,
            "audit_reference": result.audit_reference,
            "transaction_kore_id": result.transaction_kore_id,
            "execution_status": result.execution_status,
            "funding_gate_status": result.funding_gate_status,
            "vault_pairing_chain": result.vault_pairing_chain,
            "vault_registry": [asdict(v) for v in result.vault_registry],
            "required_bank_actions": result.required_bank_actions,
            "korechain_anchor": result.korechain_anchor,
            "approvals": [asdict(a) for a in approvals],
            "generated_at": utcnow(),
            "runbook_confirmation_string": RUNBOOK_CONFIRM_PHRASE,
        }
        (pack / "evidence_pack.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        (pack / "audit_certificate.txt").write_text(
            self._audit_certificate_text(result),
            encoding="utf-8",
        )

    def _audit_certificate_text(self, result: FourOne7OrchestrationResult) -> str:
        lines = [
            "4ONE7 MULTI-CURRENCY VAULT ORCHESTRATION - AUDIT CERTIFICATE",
            f"Evidence Pack ID: {result.evidence_pack_id}",
            f"Runbook ID: {result.runbook_id}",
            f"Audit Reference: {result.audit_reference}",
            f"Transaction: {result.transaction_kore_id}",
            f"Amount: EUR {TXN_AMOUNT_EUR:,.2f}",
            "",
            f"Funding Gate: {result.funding_gate_status} (Option {result.funding_gate_option or 'N/A'})",
            f"Execution Status: {result.execution_status}",
            f"KoreChain Anchor: {result.korechain_anchor}",
            "",
            "Vault Pairing Chain (hub-and-corridor):",
            f"  {' -> '.join(result.vault_pairing_chain)}",
            "",
            "FAIL-CLOSED: No real payment initiated. Human bank channel submission required.",
            "",
            f"Runbook Confirmation: {RUNBOOK_CONFIRM_PHRASE}",
        ]
        if result.required_bank_actions:
            lines.append("")
            lines.append("Required Bank Actions:")
            for i, action in enumerate(result.required_bank_actions, 1):
                lines.append(f"  {i}. {action}")
        return "\n".join(lines)

    def _finalize(
        self,
        result: FourOne7OrchestrationResult,
        phases: List[str],
        approvals: List[HumanApproval],
    ) -> None:
        if not result.korechain_anchor:
            result.korechain_anchor = self._anchor_korechain(result.runbook_id, phases, result)
        summary_path = Path(result.evidence_pack_dir) / "orchestration_summary.json"
        summary_path.write_text(
            json.dumps(
                {
                    "runbook_id": result.runbook_id,
                    "evidence_pack_id": result.evidence_pack_id,
                    "audit_reference": result.audit_reference,
                    "transaction_kore_id": result.transaction_kore_id,
                    "execution_status": result.execution_status,
                    "funding_gate_status": result.funding_gate_status,
                    "funding_gate_option": result.funding_gate_option,
                    "blocked_reason": result.blocked_reason,
                    "vault_registry": [asdict(v) for v in result.vault_registry],
                    "vault_pairing_chain": result.vault_pairing_chain,
                    "required_bank_actions": result.required_bank_actions,
                    "korechain_anchor": result.korechain_anchor,
                    "phases_completed": phases,
                    "human_bank_submission_required": result.human_bank_submission_required,
                    "runbook_confirmation_string": RUNBOOK_CONFIRM_PHRASE,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def _notify_sentinel(self, result: FourOne7OrchestrationResult, tier: str = "A") -> None:
        payload = {
            "tier": tier,
            "event": "4ONE7_VAULT_ORCHESTRATION_BLOCKED",
            "runbook_id": result.runbook_id,
            "transaction_kore_id": result.transaction_kore_id,
            "reason": result.blocked_reason,
            "funding_gate": result.funding_gate_status,
            "notify": ["Bryan Maiden", "Zaheer Sheikh", "Buddy Ford"],
            "channel": "compliance-channel",
        }
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import _publish

            _publish("compliance-channel", payload)
            _publish("vault-channel", payload)
        except Exception as exc:
            logger.warning("Sentinel notification publish skipped: %s", exc)

    @staticmethod
    def _norm(ref: str) -> str:
        return "".join(c for c in ref.upper() if c.isalnum())
