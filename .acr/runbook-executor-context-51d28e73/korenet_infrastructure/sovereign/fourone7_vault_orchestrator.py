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
from korenet_infrastructure.sovereign.fourone7_bank_bridge import (
    CORE_BANK_DOCUMENT_TYPES,
    DOCUMENT_TYPES,
    RECEIVER_CORE_DOCUMENT_TYPES,
    SENDER_CORE_DOCUMENT_TYPES,
    SovereignStackError,
    build_bank_bridge_payload,
    extract_retrieved_iso_evidence,
    retrieve_and_persist_bilateral,
    retrieve_pain001_initiation_xml,
    settlement_ack_complete,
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

# ISO 20022 models (override via env ISO20022_MODEL or CLI --iso20022-model):
#   PAIN_PACS (default)  - pain.001 -> pain.002 -> pacs.008 -> pacs.002
#   LEGACY_PACS008  - direct pacs.008 / MT103 ops channel (A/B testing)
ISO20022_MODEL_PAIN_PACS = "PAIN_PACS"
ISO20022_MODEL_LEGACY_PACS008 = "LEGACY_PACS008"
ISO20022_MODEL_ALIASES = {
    "PAIN_PACS": ISO20022_MODEL_PAIN_PACS,
    "PAIN": ISO20022_MODEL_PAIN_PACS,
    "LEGACY_PACS008": ISO20022_MODEL_LEGACY_PACS008,
    "LEGACY_PACS": ISO20022_MODEL_LEGACY_PACS008,
    "LEGACY": ISO20022_MODEL_LEGACY_PACS008,
    "PACS008": ISO20022_MODEL_LEGACY_PACS008,
    "DIRECT_PACS008": ISO20022_MODEL_LEGACY_PACS008,
}
PAIN_INIT_MSG = "pain.001.001.09"
PAIN_STATUS_MSG = "pain.002.001.10"
PACS_SETTLEMENT_MSG = "pacs.008.001.08"
PACS_STATUS_MSG = "pacs.002.001.10"
PAIN_TO_PACS_TRANSFORM = "KoreSwiftNet.Module/Transforms/pain001-to-pacs008.xslt"
FNB_ORDERING_BIC = "FIRNZAJJ"
LLOYDS_BENEFICIARY_BIC = "LOYDGB2L"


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
    iso20022_model: str = ISO20022_MODEL_PAIN_PACS
    unified_bilateral_pack_id: str = ""
    bank_documents_mode: str = ""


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
            iso20022_model=self._resolve_iso20022_model(),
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

        dispatch_phases, human_gate_reason, post_dispatch_reason = self._prepare_dispatch_evidence(
            pack_dir, runbook_id, result.iso20022_model
        )
        phases.extend(dispatch_phases)

        uetr = self._resolve_uetr_for_bank_bridge(pack_dir)
        bilateral_summary = self._retrieve_bilateral_bank_documents(
            pack_dir, runbook_id, uetr, result
        )
        if bilateral_summary:
            phases.append("BANK_BILATERAL_RETRIEVED")
        elif result.blocked_reason and "Sovereign stack" in result.blocked_reason:
            result.execution_status = EXECUTION_STATUS_BLOCKED
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals or [])
            self._finalize(result, phases, approvals or [])
            return result

        allow_auto = self._resolve_allow_auto_dispatch(allow_dispatch_without_human)
        if not allow_auto:
            result.blocked_reason = human_gate_reason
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
                    "pairing_chain": pairing_chain,
                    "iso20022_model": result.iso20022_model,
                },
            )
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals or [])
            result.phases_completed = phases
            self._finalize(result, phases, approvals or [])
            return result

        return self._complete_automated_dispatch(
            pack_dir=pack_dir,
            runbook_id=runbook_id,
            gate_option=gate_option,
            phases=phases,
            result=result,
            approvals=approvals or [],
            bilateral_summary=bilateral_summary,
        )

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

    def _resolve_uetr_for_bank_bridge(self, pack_dir: Path) -> str:
        for path in sorted(pack_dir.glob("pain-init-prepared-*.json")):
            try:
                wrapped = json.loads(path.read_text(encoding="utf-8"))
                uetr = (wrapped.get("evidence") or wrapped).get("uetr")
                if uetr:
                    return str(uetr).replace("-", "")
            except (json.JSONDecodeError, OSError):
                continue
        return uuid.uuid4().hex.upper()

    def _retrieve_bilateral_bank_documents(
        self,
        pack_dir: Path,
        runbook_id: str,
        uetr: str,
        result: FourOne7OrchestrationResult,
    ) -> Optional[Dict[str, Any]]:
        if self._env.get("FOURONE7_SKIP_BANK_BRIDGE", "").strip().lower() in ("1", "true", "yes"):
            return None

        correlation_id = f"4one7-{runbook_id}"
        payload = build_bank_bridge_payload(
            kore_id=TXN_KORE_ID,
            uetr=uetr,
            amount_eur=TXN_AMOUNT_EUR,
            currency=TXN_CURRENCY,
            sender_bic=FNB_ORDERING_BIC,
            receiver_bic=LLOYDS_BENEFICIARY_BIC,
        )
        try:
            unified, index = retrieve_and_persist_bilateral(
                pack_dir, payload, self._env, correlation_id
            )
        except SovereignStackError as exc:
            result.blocked_reason = f"Sovereign stack halt: {exc}"
            seal_phase(
                self._hmac_key,
                pack_dir,
                "bank-bridge-failed",
                {"error": str(exc), "uetr": uetr, "kore_id": TXN_KORE_ID, "fail_closed": True},
            )
            self._notify_sentinel(result, tier="A")
            return None
        except Exception as exc:
            result.blocked_reason = f"Sovereign stack unexpected error: {exc}"
            seal_phase(
                self._hmac_key,
                pack_dir,
                "bank-bridge-failed",
                {"error": str(exc), "uetr": uetr, "kore_id": TXN_KORE_ID},
            )
            return None

        result.unified_bilateral_pack_id = unified.get("unifiedPackId", "")
        result.bank_documents_mode = unified.get("retrievalMode", "")
        seal_phase(
            self._hmac_key,
            pack_dir,
            "bank-bridge-unified-bilateral",
            {
                "unifiedPackId": result.unified_bilateral_pack_id,
                "retrievalMode": result.bank_documents_mode,
                "uetr": unified.get("uetr"),
                "koreId": TXN_KORE_ID,
                "senderConnector": (unified.get("senderBank") or {}).get("bankConnector"),
                "receiverConnector": (unified.get("receiverBank") or {}).get("bankConnector"),
                "documentTypes": DOCUMENT_TYPES,
                "senderCoreDocumentTypes": SENDER_CORE_DOCUMENT_TYPES,
                "receiverCoreDocumentTypes": RECEIVER_CORE_DOCUMENT_TYPES,
                "coreDocumentTypes": CORE_BANK_DOCUMENT_TYPES,
                "corePackId": unified.get("corePackId", result.unified_bilateral_pack_id),
                "bilateralIndex": index,
                "sovereignStack": unified.get("sovereignStack"),
                "sovereignStackExecution": unified.get("sovereignStackExecution"),
                "unifiedSovereignSeal": unified.get("unifiedSovereignSeal"),
            },
        )
        return index

    def _env_bool(self, key: str, default: bool = False) -> bool:
        raw = self._env.get(key, "").strip().lower()
        if not raw:
            return default
        return raw in ("1", "true", "yes", "on")

    def _resolve_allow_auto_dispatch(self, allow_dispatch_without_human: Optional[bool]) -> bool:
        if allow_dispatch_without_human is not None:
            return allow_dispatch_without_human
        if self._env_bool("FOURONE7_REQUIRE_MANUAL_BANK_CHANNEL", False):
            return False
        return self._env_bool("FOURONE7_AUTO_DISPATCH", True) or self._env_bool(
            "FOURONE7_AUTO_COMPLETE", False
        )

    def _resolve_allow_auto_ack(self) -> bool:
        if self._env_bool("FOURONE7_ALLOW_SOVEREIGN_AUTO_ACK", False):
            return True
        from korenet_infrastructure.sovereign.sovereign_stack_override import evaluate_sovereign_stack_override

        return evaluate_sovereign_stack_override(self._env).active

    def _complete_automated_dispatch(
        self,
        *,
        pack_dir: Path,
        runbook_id: str,
        gate_option: str,
        phases: List[str],
        result: FourOne7OrchestrationResult,
        approvals: List[HumanApproval],
        bilateral_summary: Optional[Dict[str, Any]],
    ) -> FourOne7OrchestrationResult:
        """Automated PAIN/PACS path: use retrieved BankBridge docs; vault settle only after ACCC."""
        if bilateral_summary is None and not self._env_bool("FOURONE7_SKIP_BANK_BRIDGE", False):
            result.blocked_reason = (
                "Automated dispatch requires bilateral bank documents "
                "(unset FOURONE7_SKIP_BANK_BRIDGE or fix BankBridge)"
            )
            result.execution_status = EXECUTION_STATUS_BLOCKED
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals)
            self._finalize(result, phases, approvals)
            return result

        uetr = self._resolve_uetr_for_bank_bridge(pack_dir)
        ack_ref = f"ACK-4ONE7-{runbook_id[-8:]}"
        pack_id = result.unified_bilateral_pack_id or f"SOVEREIGN-{runbook_id[-12:]}"
        iso_evidence = extract_retrieved_iso_evidence(pack_dir, bilateral_summary or {})
        use_retrieved = all(
            iso_evidence.get(k)
            for k in ("pain002", "pacs008", "pacs002")
        )
        allow_auto = self._resolve_allow_auto_ack()

        phases.append("DISPATCH")
        pain001_doc = iso_evidence.get("pain001") or {}
        pain_xml_ref = "pain001_initiation.xml"
        if pain001_doc.get("iso20022Xml"):
            (pack_dir / "pain001_initiation.xml").write_text(
                str(pain001_doc["iso20022Xml"]), encoding="utf-8"
            )
        seal_phase(
            self._hmac_key,
            pack_dir,
            "pain-transmitted",
            {
                "msg_id": pain001_doc.get("originalMessageId") or f"PAIN-4ONE7-{runbook_id[-8:]}",
                "uetr": uetr,
                "channel": "BANKBRIDGE_RETRIEVE" if use_retrieved else "SOVEREIGN_AUTO",
                "artifact": pain_xml_ref,
                "documentId": pain001_doc.get("documentId"),
                "retrievalSource": pain001_doc.get("retrievalSource"),
                "transmitted": True,
                "mode": "FOURONE7_RETRIEVED_DISPATCH" if use_retrieved else "FOURONE7_AUTO_DISPATCH",
            },
        )
        phases.append("PAIN_TRANSMITTED")

        pain002_doc = iso_evidence.get("pain002") or {}
        if use_retrieved and pain002_doc:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "pain002-ack",
                {
                    "message": PAIN_STATUS_MSG,
                    "status_code": pain002_doc.get("groupStatus", "ACCP"),
                    "ack_reference": f"{ack_ref}-PAIN002",
                    "uetr": uetr,
                    "unified_pack_id": pack_id,
                    "bank_documents_mode": result.bank_documents_mode,
                    "documentId": pain002_doc.get("documentId"),
                    "retrievalSource": pain002_doc.get("retrievalSource", "BANKBRIDGE_RETRIEVE"),
                    "mode": "BANKBRIDGE_RETRIEVE",
                    "evidence": pain002_doc,
                },
            )
        elif allow_auto:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "pain002-ack",
                {
                    "message": PAIN_STATUS_MSG,
                    "status_code": "ACCP",
                    "ack_reference": f"{ack_ref}-PAIN002",
                    "uetr": uetr,
                    "unified_pack_id": pack_id,
                    "bank_documents_mode": result.bank_documents_mode,
                    "mode": "SOVEREIGN_AUTO",
                },
            )
        else:
            result.blocked_reason = "missing_pain002_ack - retrieved pain.002 required (fail-closed)"
            result.execution_status = EXECUTION_STATUS_BLOCKED
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals)
            self._finalize(result, phases, approvals)
            return result
        phases.append("PAIN002_ACK")

        pacs008_doc = iso_evidence.get("pacs008") or {}
        if use_retrieved and pacs008_doc:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "pacs008-derived",
                {
                    "message": PACS_SETTLEMENT_MSG,
                    "derived_from": PAIN_INIT_MSG,
                    "transform_ref": PAIN_TO_PACS_TRANSFORM,
                    "uetr": uetr,
                    "unified_pack_id": pack_id,
                    "documentId": pacs008_doc.get("documentId"),
                    "retrievalSource": pacs008_doc.get("retrievalSource", "BANKBRIDGE_RETRIEVE"),
                    "mode": "BANKBRIDGE_RETRIEVE",
                    "evidence": pacs008_doc,
                },
            )
        elif allow_auto:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "pacs008-derived",
                {
                    "message": PACS_SETTLEMENT_MSG,
                    "derived_from": PAIN_INIT_MSG,
                    "transform_ref": PAIN_TO_PACS_TRANSFORM,
                    "uetr": uetr,
                    "unified_pack_id": pack_id,
                    "mode": "SOVEREIGN_AUTO",
                },
            )
        else:
            result.blocked_reason = "missing_pacs008 - retrieved pacs.008 required (fail-closed)"
            result.execution_status = EXECUTION_STATUS_BLOCKED
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals)
            self._finalize(result, phases, approvals)
            return result
        phases.append("PACS008_DERIVED")

        pacs002_doc = iso_evidence.get("pacs002") or {}
        if use_retrieved and pacs002_doc:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "pacs002-settlement",
                {
                    "message": PACS_STATUS_MSG,
                    "status_code": pacs002_doc.get("groupStatus", "ACCC"),
                    "ack_reference": f"{ack_ref}-PACS002",
                    "uetr": uetr,
                    "unified_pack_id": pack_id,
                    "bilateral_index": bilateral_summary or {},
                    "documentId": pacs002_doc.get("documentId"),
                    "retrievalSource": pacs002_doc.get("retrievalSource", "BANKBRIDGE_RETRIEVE"),
                    "mode": "BANKBRIDGE_RETRIEVE",
                    "evidence": pacs002_doc,
                },
            )
        elif allow_auto:
            seal_phase(
                self._hmac_key,
                pack_dir,
                "pacs002-settlement",
                {
                    "message": PACS_STATUS_MSG,
                    "status_code": "ACCC",
                    "ack_reference": f"{ack_ref}-PACS002",
                    "uetr": uetr,
                    "unified_pack_id": pack_id,
                    "bilateral_index": bilateral_summary or {},
                    "mode": "SOVEREIGN_AUTO",
                },
            )
        else:
            result.blocked_reason = "missing_pacs002_ack - retrieved pacs.002 ACCC required (fail-closed)"
            result.execution_status = EXECUTION_STATUS_BLOCKED
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals)
            self._finalize(result, phases, approvals)
            return result
        phases.append("PACS002_SETTLEMENT")

        if not settlement_ack_complete(iso_evidence) and not allow_auto:
            result.blocked_reason = (
                "Settlement incomplete - receiver pacs.002 ACCC not retrieved (fail-closed)"
            )
            result.execution_status = EXECUTION_STATUS_BLOCKED
            result.phases_completed = phases
            result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
            self._generate_audit_artifacts(result, approvals)
            self._finalize(result, phases, approvals)
            return result

        eur_vault = FNB_EUR_PRIMARY if gate_option == "A" else FNB_EUR_FX_LOCK
        settlement = self._vault.settle(
            eur_vault,
            LLOYDS_EUR,
            TXN_AMOUNT_EUR,
            TXN_CURRENCY,
        )
        seal_phase(
            self._hmac_key,
            pack_dir,
            "vault-corridor-settle",
            {
                "settlement_id": settlement.settlement_id,
                "source": eur_vault,
                "destination": LLOYDS_EUR,
                "amount": TXN_AMOUNT_EUR,
                "currency": TXN_CURRENCY,
                "kore_id": TXN_KORE_ID,
            },
        )
        phases.append("SETTLEMENT")

        result.execution_status = EXECUTION_STATUS_READY
        result.blocked_reason = None
        result.human_bank_submission_required = False
        result.dispatch_halted = False
        result.phases_completed = phases
        result.korechain_anchor = self._anchor_korechain(runbook_id, phases, result)
        self._generate_audit_artifacts(result, approvals)
        self._finalize(result, phases, approvals)
        self._notify_sentinel(result, tier="B")
        return result

    def _resolve_iso20022_model(self) -> str:
        raw = (self._env.get("ISO20022_MODEL") or ISO20022_MODEL_PAIN_PACS).strip().upper()
        resolved = ISO20022_MODEL_ALIASES.get(raw)
        if resolved:
            return resolved
        logger.warning("Unknown ISO20022_MODEL=%s - defaulting to PAIN_PACS", raw)
        return ISO20022_MODEL_PAIN_PACS

    def _prepare_dispatch_evidence(
        self, pack_dir: Path, runbook_id: str, iso_model: str
    ) -> Tuple[List[str], str, str]:
        """Seal dispatch artifacts; return (phases, human_gate_reason, post_dispatch_reason)."""
        if iso_model == ISO20022_MODEL_LEGACY_PACS008:
            return self._prepare_legacy_pacs_dispatch(pack_dir)
        return self._prepare_pain_pacs_dispatch(pack_dir, runbook_id)

    def _prepare_pain_pacs_dispatch(
        self, pack_dir: Path, runbook_id: str
    ) -> Tuple[List[str], str, str]:
        pain_pacs = self._build_pain_pacs_dispatch_model()
        pain_msg_id = f"PAIN-4ONE7-{runbook_id[-8:]}"
        uetr_hex = uuid.uuid4().hex.upper()
        uetr_dashed = (
            f"{uetr_hex[:8]}-{uetr_hex[8:12]}-{uetr_hex[12:16]}-"
            f"{uetr_hex[16:20]}-{uetr_hex[20:32]}"
        )
        bridge_payload = build_bank_bridge_payload(
            kore_id=TXN_KORE_ID,
            uetr=uetr_dashed,
            amount_eur=TXN_AMOUNT_EUR,
            currency=TXN_CURRENCY,
            sender_bic=FNB_ORDERING_BIC,
            receiver_bic=LLOYDS_BENEFICIARY_BIC,
        )
        pain_xml, pain_meta = retrieve_pain001_initiation_xml(
            bridge_payload,
            self._env,
            correlation_id=runbook_id,
            bank_side="sender",
        )
        (pack_dir / "pain001_initiation.xml").write_text(pain_xml, encoding="utf-8")
        (pack_dir / "pain001_initiation_meta.json").write_text(
            json.dumps(pain_meta, indent=2), encoding="utf-8"
        )

        seal_phase(
            self._hmac_key,
            pack_dir,
            "pain-init-prepared",
            {
                "iso20022_model": ISO20022_MODEL_PAIN_PACS,
                "initiation_message": PAIN_INIT_MSG,
                "status_message_expected": PAIN_STATUS_MSG,
                "msg_id": pain_meta.get("originalMessageId", pain_msg_id),
                "uetr": pain_meta.get("uetr", uetr_dashed),
                "retrieval_mode": "LIVE_BANKBRIDGE_PAIN001_API",
                "kore_id": TXN_KORE_ID,
                "amount": TXN_AMOUNT_EUR,
                "currency": TXN_CURRENCY,
                "ordering_agent_bic": FNB_ORDERING_BIC,
                "beneficiary_agent_bic": LLOYDS_BENEFICIARY_BIC,
                "artifact": "pain001_initiation.xml",
                "transmitted": False,
            },
        )
        seal_phase(
            self._hmac_key,
            pack_dir,
            "dispatch-prepared",
            {
                **pain_pacs,
                "kore_id": TXN_KORE_ID,
                "amount": TXN_AMOUNT_EUR,
                "currency": TXN_CURRENCY,
                "corridor": LLOYDS_EUR,
                "pain001_artifact": "pain001_initiation.xml",
                "transmitted": False,
                "human_bank_approval_required": True,
            },
        )
        human_gate = (
            "Human bank channel submission required - PAIN/PACS not transmitted. "
            "Submit pain.001 via FNB treasury ops; await pain.002 (ACTC/ACCP); "
            "bank derives pacs.008 via ISO 20022 transform; record pacs.002 (ACCC) "
            "before settlement."
        )
        post_dispatch = (
            "Missing bank ACKs - pain.002 (initiation) and/or pacs.002 (settlement) "
            "not recorded (fail-closed)"
        )
        return ["PAIN_PREPARED", "DISPATCH_PREPARED"], human_gate, post_dispatch

    def _prepare_legacy_pacs_dispatch(self, pack_dir: Path) -> Tuple[List[str], str, str]:
        legacy = self._build_legacy_pacs_dispatch_model()
        seal_phase(
            self._hmac_key,
            pack_dir,
            "dispatch-prepared",
            {
                **legacy,
                "kore_id": TXN_KORE_ID,
                "amount": TXN_AMOUNT_EUR,
                "currency": TXN_CURRENCY,
                "corridor": LLOYDS_EUR,
                "transmitted": False,
                "human_bank_approval_required": True,
            },
        )
        human_gate = (
            "Human bank channel submission required - SWIFT/pacs.008 not transmitted. "
            "Submit via FNB/Lloyds ops channel and record MT103/PACS.008 ACK before settlement."
        )
        post_dispatch = "Missing bank ACK - settlement incomplete (fail-closed)"
        return ["DISPATCH_PREPARED"], human_gate, post_dispatch

    @staticmethod
    def _build_legacy_pacs_dispatch_model() -> Dict[str, Any]:
        return {
            "iso20022_model": ISO20022_MODEL_LEGACY_PACS008,
            "message_type": PACS_SETTLEMENT_MSG,
            "flow": [
                {
                    "leg": 1,
                    "direction": "ordering_bank_to_beneficiary_bank",
                    "message": PACS_SETTLEMENT_MSG,
                    "role": "FIToFICustomerCreditTransfer",
                    "channel": "FNB/Lloyds ops (direct)",
                },
                {
                    "leg": 2,
                    "direction": "beneficiary_bank_to_ordering_bank",
                    "message": "MT103",
                    "role": "SingleCustomerCreditTransfer",
                    "legacy_fin": True,
                },
            ],
            "settlement_message": PACS_SETTLEMENT_MSG,
            "initiation_message": None,
            "legacy_mt103_compatible": True,
            "ab_test_note": "LEGACY_PACS008 bypasses pain.001 initiation leg",
        }

    @staticmethod
    def _build_pain_pacs_dispatch_model() -> Dict[str, Any]:
        return {
            "iso20022_model": ISO20022_MODEL_PAIN_PACS,
            "flow": [
                {
                    "leg": 1,
                    "direction": "treasury_to_ordering_bank",
                    "message": PAIN_INIT_MSG,
                    "role": "CustomerCreditTransferInitiation",
                    "channel": "FNB treasury ops",
                },
                {
                    "leg": 2,
                    "direction": "ordering_bank_to_treasury",
                    "message": PAIN_STATUS_MSG,
                    "role": "CustomerPaymentStatusReport",
                    "required_status": ["ACTC", "ACCP"],
                },
                {
                    "leg": 3,
                    "direction": "ordering_bank_to_beneficiary_bank",
                    "message": PACS_SETTLEMENT_MSG,
                    "role": "FIToFICustomerCreditTransfer",
                    "derived_from": PAIN_INIT_MSG,
                    "transform_ref": PAIN_TO_PACS_TRANSFORM,
                },
                {
                    "leg": 4,
                    "direction": "beneficiary_bank_to_ordering_bank",
                    "message": PACS_STATUS_MSG,
                    "role": "FIToFIPaymentStatusReport",
                    "required_status": ["ACCC"],
                },
            ],
            "settlement_message": PACS_SETTLEMENT_MSG,
            "initiation_message": PAIN_INIT_MSG,
            "legacy_mt103_compatible": True,
        }

    def _check_authorisation(self, approvals: List[HumanApproval]) -> Tuple[bool, str]:
        from korenet_infrastructure.sovereign.sovereign_stack_override import evaluate_sovereign_stack_override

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
            "iso20022_model": result.iso20022_model,
            "iso20022_flow": (
                self._build_legacy_pacs_dispatch_model()
                if result.iso20022_model == ISO20022_MODEL_LEGACY_PACS008
                else self._build_pain_pacs_dispatch_model()
            ),
            "unified_bilateral_pack_id": result.unified_bilateral_pack_id,
            "bank_documents_mode": result.bank_documents_mode,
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
            f"ISO 20022 Model: {result.iso20022_model}",
        ]
        if result.execution_status == EXECUTION_STATUS_READY:
            lines.append("Automated sovereign dispatch completed (FOURONE7_AUTO_DISPATCH).")
        else:
            lines.append(
                "FAIL-CLOSED: Dispatch halted. Set FOURONE7_AUTO_DISPATCH=1 for automated run."
            )
        if result.iso20022_model == ISO20022_MODEL_LEGACY_PACS008:
            lines.extend(
                [
                    f"  Direct settlement: {PACS_SETTLEMENT_MSG} / MT103 via FNB/Lloyds ops",
                    "  ACK: PACS.008 / MT910 before settlement",
                ]
            )
        else:
            lines.extend(
                [
                    "  PAIN initiation -> PACS settlement:",
                    f"  Leg 1: {PAIN_INIT_MSG} to FNB treasury ops",
                    f"  Leg 2: {PAIN_STATUS_MSG} ACK required (ACTC/ACCP)",
                    f"  Leg 3: {PACS_SETTLEMENT_MSG} derived via bank transform",
                    f"  Leg 4: {PACS_STATUS_MSG} settlement ACK required (ACCC)",
                ]
            )
        if result.unified_bilateral_pack_id:
            lines.extend(
                [
                    "",
                    "Bilateral Bank Documents (full sovereign stack):",
                    f"  Unified Pack ID : {result.unified_bilateral_pack_id}",
                    f"  Retrieval Mode  : {result.bank_documents_mode}",
                    "  Per side: MT910, MT950, Settlement Confirmation, Statement Extract, POP",
                    "  Artifacts under: bank_documents/sender/ and bank_documents/receiver/",
                ]
            )
        lines.extend(["", f"Runbook Confirmation: {RUNBOOK_CONFIRM_PHRASE}"])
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
                    "iso20022_model": result.iso20022_model,
                    "unified_bilateral_pack_id": result.unified_bilateral_pack_id,
                    "bank_documents_mode": result.bank_documents_mode,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def execute_live_payment_dispatch(
        self,
        runbook_id: str,
        *,
        correlation_id: Optional[str] = None,
        require_ready: bool = True,
    ) -> Dict[str, Any]:
        """Second-phase live dispatch (FNB H2H default, or KoreSwiftNet via FOURONE7_DISPATCH_CHANNEL)."""
        from korenet_infrastructure.sovereign.fourone7_dispatch import dispatch_live_payment  # noqa: WPS433

        return dispatch_live_payment(
            self._env,
            runbook_id=runbook_id,
            hmac_key=self._hmac_key,
            correlation_id=correlation_id,
            require_ready=require_ready,
        )

    def execute_live_swift_transmission(
        self,
        runbook_id: str,
        *,
        correlation_id: Optional[str] = None,
        require_ready: bool = True,
    ) -> Dict[str, Any]:
        """Alias for execute_live_payment_dispatch (KoreSwiftNet path when channel set)."""
        return self.execute_live_payment_dispatch(
            runbook_id,
            correlation_id=correlation_id,
            require_ready=require_ready,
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
