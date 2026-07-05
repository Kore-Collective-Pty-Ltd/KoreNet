# -*- coding: utf-8 -*-
"""Load emergency payroll vault pairing config and waypoint definitions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


CORRIDOR_PROVISIONED_STATES = frozenset(
    {"ACTIVE", "BANK_CHANNEL_PROVISIONED", "PROVISIONED", "KIP_SYNCED"}
)


@dataclass
class BankProvision:
    status: str = ""
    nostro_ref: str = ""
    liquidity_pool_id: str = ""
    open_banking_sync: bool = False
    overdraft_limit_zar: float = 0.0
    provisioned_at_utc: str = ""
    evidence_ref: str = ""
    bank_channel_ack_required: bool = True


@dataclass
class HubToCorridorDefinition:
    pairing_id: str
    from_vault_id: str
    to_vault_id: str
    direction: str = "HUB_TO_CORRIDOR"
    settlement_mode: str = "T+0"
    sender_bic: str = ""
    receiver_bic: str = ""
    sender_ssi_ref: str = ""
    receiver_ssi_ref: str = ""
    prefund_mode: str = "PAYROLL_TOTAL"
    require_hub_active: bool = True
    require_corridor_provisioned: bool = True


@dataclass
class VaultConfigEntry:
    vault_id: str
    currency: str
    role: str
    state: str
    ssi_ref: str = ""
    bank_name: str = ""
    bic: str = ""
    account_ref: str = ""
    entity: str = ""
    bank_provision: Optional[BankProvision] = None


def is_corridor_provisioned(state: str, bank_provision: Optional[BankProvision] = None) -> bool:
    if state.upper() in CORRIDOR_PROVISIONED_STATES:
        return True
    if bank_provision and bank_provision.status.upper() in CORRIDOR_PROVISIONED_STATES:
        return True
    return False


def is_hub_active(state: str) -> bool:
    return state.upper() == "ACTIVE"


@dataclass
class WaypointDefinition:
    waypoint_id: str
    phase: str
    agent: str
    channel: str
    api_step: str = ""


@dataclass
class EmergencyPayrollConfig:
    pairing_id: str
    mode: str
    tag: str
    vaults: List[VaultConfigEntry]
    pairing_chain: List[str]
    channels: Dict[str, str]
    waypoints: List[WaypointDefinition]
    operator_handover_required: bool
    execution_mode: str
    hub_to_corridor: Optional[HubToCorridorDefinition] = None
    raw_pairing_steps: List[Dict[str, Any]] = field(default_factory=list)
    parallel_tier: str = "PARALLEL_250"
    parallel_concurrency: int = 250
    parallel_fail_fast: bool = True
    raw_pairing_steps: List[Dict[str, Any]] = field(default_factory=list)

    def vault_by_id(self, vault_id: str) -> Optional[VaultConfigEntry]:
        for v in self.vaults:
            if v.vault_id == vault_id:
                return v
        return None

    def primary_vault(self) -> VaultConfigEntry:
        for v in self.vaults:
            if v.role == "payroll_origin":
                return v
        return self.vaults[0]

    def corridor_vault(self) -> VaultConfigEntry:
        for v in self.vaults:
            if v.role == "payroll_execution_corridor":
                return v
        return self.vaults[-1]


def load_emergency_payroll_config(path: Path) -> EmergencyPayrollConfig:
    if not path.exists():
        raise FileNotFoundError(f"Emergency payroll config not found: {path}")
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
    except ImportError:
        data = _parse_minimal_yaml(text)
    return _from_dict(data)


def _from_dict(data: Dict[str, Any]) -> EmergencyPayrollConfig:
    vaults: List[VaultConfigEntry] = []
    for v in data.get("vaults", []):
        bp_raw = v.get("bankProvision") or v.get("bank_provision")
        bank_provision: Optional[BankProvision] = None
        if isinstance(bp_raw, dict):
            bank_provision = BankProvision(
                status=str(bp_raw.get("status", "")),
                nostro_ref=str(bp_raw.get("nostro_ref", "")),
                liquidity_pool_id=str(bp_raw.get("liquidity_pool_id", "")),
                open_banking_sync=bool(bp_raw.get("open_banking_sync", False)),
                overdraft_limit_zar=float(bp_raw.get("overdraft_limit_zar", 0) or 0),
                provisioned_at_utc=str(bp_raw.get("provisioned_at_utc", "")),
                evidence_ref=str(bp_raw.get("evidence_ref", "")),
                bank_channel_ack_required=bool(bp_raw.get("bank_channel_ack_required", True)),
            )
        vaults.append(
            VaultConfigEntry(
                vault_id=str(v.get("vault_id", "")),
                currency=str(v.get("currency", "")),
                role=str(v.get("role", "")),
                state=str(v.get("state", "")),
                ssi_ref=str(v.get("ssi_ref", "")),
                bank_name=str(v.get("bank_name", "")),
                bic=str(v.get("bic", v.get("swift_bic", ""))),
                account_ref=str(v.get("account_ref", "")),
                entity=str(v.get("entity", "")),
                bank_provision=bank_provision,
            )
        )

    hub_raw = data.get("hubToCorridor") or data.get("hub_to_corridor")
    hub_to_corridor: Optional[HubToCorridorDefinition] = None
    if isinstance(hub_raw, dict):
        hub_to_corridor = HubToCorridorDefinition(
            pairing_id=str(hub_raw.get("pairing_id", data.get("pairingId", ""))),
            from_vault_id=str(hub_raw.get("from_vault_id", "")),
            to_vault_id=str(hub_raw.get("to_vault_id", "")),
            direction=str(hub_raw.get("direction", "HUB_TO_CORRIDOR")),
            settlement_mode=str(hub_raw.get("settlement_mode", "T+0")),
            sender_bic=str(hub_raw.get("sender_bic", "")),
            receiver_bic=str(hub_raw.get("receiver_bic", "")),
            sender_ssi_ref=str(hub_raw.get("sender_ssi_ref", "")),
            receiver_ssi_ref=str(hub_raw.get("receiver_ssi_ref", "")),
            prefund_mode=str(hub_raw.get("prefund_mode", "PAYROLL_TOTAL")),
            require_hub_active=bool(hub_raw.get("require_hub_active", True)),
            require_corridor_provisioned=bool(hub_raw.get("require_corridor_provisioned", True)),
        )

    raw_pairing_steps: List[Dict[str, Any]] = [
        step for step in data.get("pairingChain", []) if isinstance(step, dict)
    ]
    raw_pairing_steps: List[Dict[str, Any]] = []
    pairing_chain: List[str] = []
    for step in data.get("pairingChain", []):
        if isinstance(step, dict):
            raw_pairing_steps.append(step)
            pairing_chain.extend([str(step.get("from", "")), str(step.get("to", ""))])
        else:
            pairing_chain.append(str(step))
    # Deduplicate while preserving order
    seen: set[str] = set()
    chain_ordered: List[str] = []
    for item in pairing_chain:
        if item and item not in seen:
            seen.add(item)
            chain_ordered.append(item)
    if not chain_ordered and vaults:
        primary = next((v for v in vaults if v.role == "payroll_origin"), vaults[0])
        corridor = next((v for v in vaults if v.role == "payroll_execution_corridor"), vaults[-1])
        chain_ordered = [primary.vault_id, corridor.vault_id, "EMPLOYEE_ACCOUNT"]

    channels = dict(data.get("channels", {}))
    execution = data.get("execution", {}) or {}
    parallel_tier = str(execution.get("parallelTier", "PARALLEL_250"))
    parallel_concurrency = int(execution.get("parallelConcurrency", 250))
    parallel_fail_fast = bool(execution.get("parallelFailFast", True))
    waypoints_raw = data.get("waypoints", _default_waypoints())
    waypoints = [
        WaypointDefinition(
            waypoint_id=str(w.get("waypoint_id", w.get("id", ""))),
            phase=str(w.get("phase", "")),
            agent=str(w.get("agent", "")),
            channel=str(w.get("channel", "")),
            api_step=str(w.get("api_step", "")),
        )
        for w in waypoints_raw
    ]

    if hub_to_corridor is None and vaults:
        primary = next((v for v in vaults if v.role == "payroll_origin"), vaults[0])
        corridor = next((v for v in vaults if v.role == "payroll_execution_corridor"), vaults[-1])
        hub_to_corridor = HubToCorridorDefinition(
            pairing_id=str(data.get("pairingId", "")),
            from_vault_id=primary.vault_id,
            to_vault_id=corridor.vault_id,
            sender_bic=primary.bic,
            receiver_bic=corridor.bic,
            sender_ssi_ref=primary.ssi_ref,
            receiver_ssi_ref=corridor.ssi_ref,
        )

    return EmergencyPayrollConfig(
        pairing_id=str(data.get("pairingId", "")),
        mode=str(data.get("mode", "FAIL_CLOSED")),
        tag=str(data.get("tag", "EMERGENCY")),
        vaults=vaults,
        pairing_chain=chain_ordered,
        channels=channels,
        waypoints=waypoints,
        operator_handover_required=bool(execution.get("operatorHandoverRequired", False)),
        execution_mode=str(execution.get("mode", "AUTOMATED")),
        hub_to_corridor=hub_to_corridor,
        raw_pairing_steps=raw_pairing_steps,
        parallel_tier=parallel_tier,
        parallel_concurrency=parallel_concurrency,
        parallel_fail_fast=parallel_fail_fast,
    )


def sync_corridor_env_from_config(config: EmergencyPayrollConfig, env: Dict[str, str]) -> Dict[str, str]:
    """Align STANDBANK_VAULT_STATE with corridor vault config when not explicitly set."""
    if "STANDBANK_VAULT_STATE" not in env:
        corridor = config.corridor_vault()
        env["STANDBANK_VAULT_STATE"] = corridor.state
    return env


def _default_waypoints() -> List[Dict[str, str]]:
    return [
        {"waypoint_id": "WP-KIP", "phase": "KIP_ONBOARDING", "agent": "KIP.Agent", "channel": "vault-channel", "api_step": "kip-onboarding"},
        {"waypoint_id": "WP-INIT", "phase": "INITIATE", "agent": "PayrollOrchestrator.Agent", "channel": "payroll-channel"},
        {"waypoint_id": "WP-COMP", "phase": "VALIDATE", "agent": "Compliance.Agent", "channel": "compliance-channel"},
        {"waypoint_id": "WP-LOCK", "phase": "LOCK", "agent": "PayLockX.Agent", "channel": "vault-channel"},
        {"waypoint_id": "WP-AUTH", "phase": "AUTHORISE", "agent": "PayrollOrchestrator.Agent", "channel": "payroll-channel"},
        {"waypoint_id": "WP-TREAS", "phase": "ORCHESTRATE", "agent": "TreasuryOrchestrator.Agent", "channel": "settlement-channel"},
        {"waypoint_id": "WP-VPAIR", "phase": "VAULT_PAIRING", "agent": "VaultOrchestrator.Agent", "channel": "vault-channel", "api_step": "vault-pairing-verify"},
        {"waypoint_id": "WP-MT199", "phase": "MT199_ADVICE", "agent": "PayrollOrchestrator.Agent", "channel": "settlement-channel", "api_step": "mt199"},
        {"waypoint_id": "WP-BANK-ACK", "phase": "BANK_CHANNEL_ACK", "agent": "KIP.Agent", "channel": "settlement-channel", "api_step": "ack-chain-validate"},
        {"waypoint_id": "WP-DISP", "phase": "DISPATCH", "agent": "PayrollOrchestrator.Agent", "channel": "settlement-channel", "api_step": "pasa-nodedesk"},
        {"waypoint_id": "WP-SETT", "phase": "SETTLEMENT", "agent": "TreasuryOrchestrator.Agent", "channel": "settlement-channel"},
        {"waypoint_id": "WP-RECON", "phase": "RECONCILE", "agent": "KIP.Agent", "channel": "settlement-channel", "api_step": "kip-reconcile"},
        {"waypoint_id": "WP-AUDIT", "phase": "AUDIT", "agent": "Audit.Agent", "channel": "compliance-channel", "api_step": "korechain-anchor"},
    ]


def _parse_minimal_yaml(text: str) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "pairingId": "",
        "mode": "FAIL_CLOSED",
        "tag": "EMERGENCY",
        "vaults": [],
        "pairingChain": [],
        "channels": {},
        "execution": {},
        "waypoints": _default_waypoints(),
    }
    current_vault: Dict[str, Any] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = re.match(r"^pairingId:\s*(.+)$", stripped)
        if m:
            data["pairingId"] = m.group(1).strip()
            continue
        m = re.match(r"^mode:\s*(.+)$", stripped)
        if m:
            data["mode"] = m.group(1).strip()
            continue
        m = re.match(r"^\s*-\s+vault_id:\s*(.+)$", stripped)
        if m:
            if current_vault:
                data["vaults"].append(current_vault)
            current_vault = {"vault_id": m.group(1).strip()}
            continue
        for key in ("currency", "role", "state", "ssi_ref", "bank_name", "bic", "swift_bic", "account_ref", "entity"):
            m = re.match(rf"^\s+{key}:\s*(.+)$", line)
            if m and current_vault:
                val = m.group(1).strip().strip('"')
                if key == "swift_bic":
                    current_vault["bic"] = val
                else:
                    current_vault[key] = val
        m = re.match(r"^\s+from:\s*(.+)$", stripped)
        if m:
            data["pairingChain"].append({"from": m.group(1).strip(), "to": ""})
        m = re.match(r"^\s+to:\s*(.+)$", stripped)
        if m and data["pairingChain"]:
            data["pairingChain"][-1]["to"] = m.group(1).strip()
        m = re.match(r"^(\w+):\s*(.+)$", stripped)
        if m and m.group(1) in ("payroll", "vault", "settlement", "compliance", "notification"):
            data.setdefault("channels", {})[m.group(1)] = m.group(2).strip()
        m = re.match(r"^\s+mode:\s*(.+)$", stripped)
        if m and "execution" in text[: text.find(stripped) + len(stripped)]:
            data.setdefault("execution", {})["mode"] = m.group(1).strip()
        m = re.match(r"^\s+operatorHandoverRequired:\s*(.+)$", stripped)
        if m:
            data.setdefault("execution", {})["operatorHandoverRequired"] = m.group(1).strip().lower() == "true"
    if current_vault:
        data["vaults"].append(current_vault)
    return data
