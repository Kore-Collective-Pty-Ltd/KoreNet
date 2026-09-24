# -*- coding: utf-8 -*-
"""Standard Bank ZAR corridor provision - hub FNB pairing validation and evidence sealing."""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import evidence_dir, load_hmac_key_from_env, seal_phase
from korenet_infrastructure.sovereign.emergency_payroll_config import (
    EmergencyPayrollConfig,
    HubToCorridorDefinition,
    is_corridor_provisioned,
    is_hub_active,
    load_emergency_payroll_config,
)

STANDBANK_VAULT_ID = "STANDBANK_ZAR_CORRIDOR"
FNB_HUB_VAULT_ID = "FNB_ZAR_NOMFC_PRIMARY"


@dataclass
class CorridorProvisionResult:
    success: bool
    pairing_id: str
    hub_vault_id: str
    corridor_vault_id: str
    hub_state: str
    corridor_state: str
    bank_provision_status: str
    hub_to_corridor_defined: bool
    checks: List[str] = field(default_factory=list)
    failures: List[str] = field(default_factory=list)
    evidence_pack_dir: str = ""
    provision_id: str = ""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_hub_to_corridor(config: EmergencyPayrollConfig) -> tuple[bool, List[str], List[str]]:
    checks: List[str] = []
    failures: List[str] = []
    hub = config.primary_vault()
    corridor = config.corridor_vault()
    hub_def = config.hub_to_corridor

    if hub_def:
        if hub_def.from_vault_id != hub.vault_id:
            failures.append(f"hub_to_corridor.from mismatch: {hub_def.from_vault_id} != {hub.vault_id}")
        else:
            checks.append("hub_to_corridor.from matches FNB hub")
        if hub_def.to_vault_id != corridor.vault_id:
            failures.append(f"hub_to_corridor.to mismatch: {hub_def.to_vault_id} != {corridor.vault_id}")
        else:
            checks.append("hub_to_corridor.to matches Standard Bank corridor")
        if hub_def.direction != "HUB_TO_CORRIDOR":
            failures.append(f"invalid direction: {hub_def.direction}")
        else:
            checks.append("direction HUB_TO_CORRIDOR defined")
    else:
        failures.append("hubToCorridor block missing from pairing config")

    chain = config.pairing_chain
    expected = [hub.vault_id, corridor.vault_id, "EMPLOYEE_ACCOUNT"]
    if chain != expected:
        failures.append(f"pairing_chain mismatch: {chain} expected {expected}")
    else:
        checks.append("pairing_chain FNB -> STANDBANK -> EMPLOYEE_ACCOUNT")

    if hub_def and hub_def.require_hub_active and not is_hub_active(hub.state):
        failures.append(f"hub not ACTIVE: {hub.state}")
    elif hub_def and hub_def.require_hub_active:
        checks.append(f"hub {hub.vault_id} ACTIVE")

    if hub_def and hub_def.require_corridor_provisioned:
        if not is_corridor_provisioned(corridor.state, corridor.bank_provision):
            failures.append(f"corridor not provisioned: state={corridor.state}")
        else:
            checks.append(f"corridor {corridor.vault_id} provisioned")

    return len(failures) == 0, checks, failures


def provision_standard_bank_corridor(
    *,
    config_path: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
    evidence_root: Optional[str] = None,
    apply_yaml: bool = False,
) -> CorridorProvisionResult:
    env = dict(env if env is not None else os.environ)
    repo = Path(__file__).resolve().parents[2]
    path = config_path or repo / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    config = load_emergency_payroll_config(path)
    hub = config.primary_vault()
    corridor = config.corridor_vault()
    provision_id = f"CORRIDOR-PROV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

    ok, checks, failures = validate_hub_to_corridor(config)
    root = evidence_root or evidence_dir(env)
    pack_dir = Path(root) / "corridor_provision" / provision_id
    pack_dir.mkdir(parents=True, exist_ok=True)

    hmac_key = load_hmac_key_from_env(env)
    hub_def = config.hub_to_corridor or HubToCorridorDefinition(
        pairing_id=config.pairing_id,
        from_vault_id=hub.vault_id,
        to_vault_id=corridor.vault_id,
    )
    seal_phase(
        hmac_key,
        pack_dir,
        "hub-to-corridor-definition",
        {
            "pairing_id": hub_def.pairing_id,
            "from_vault_id": hub_def.from_vault_id,
            "to_vault_id": hub_def.to_vault_id,
            "direction": hub_def.direction,
            "settlement_mode": hub_def.settlement_mode,
            "sender_bic": hub_def.sender_bic,
            "receiver_bic": hub_def.receiver_bic,
            "prefund_mode": hub_def.prefund_mode,
        },
    )
    seal_phase(
        hmac_key,
        pack_dir,
        "corridor-provision-status",
        {
            "corridor_vault_id": corridor.vault_id,
            "state": corridor.state,
            "bank_provision": (
                {
                    "status": corridor.bank_provision.status,
                    "nostro_ref": corridor.bank_provision.nostro_ref,
                    "evidence_ref": corridor.bank_provision.evidence_ref,
                }
                if corridor.bank_provision
                else {}
            ),
            "provisioned": is_corridor_provisioned(corridor.state, corridor.bank_provision),
        },
    )

    result = CorridorProvisionResult(
        success=ok,
        pairing_id=config.pairing_id,
        hub_vault_id=hub.vault_id,
        corridor_vault_id=corridor.vault_id,
        hub_state=hub.state,
        corridor_state=corridor.state,
        bank_provision_status=corridor.bank_provision.status if corridor.bank_provision else "",
        hub_to_corridor_defined=config.hub_to_corridor is not None,
        checks=checks,
        failures=failures,
        evidence_pack_dir=str(pack_dir),
        provision_id=provision_id,
    )

    summary_path = pack_dir / "corridor_provision_result.json"
    summary_path.write_text(
        json.dumps(
            {
                "provision_id": provision_id,
                "success": result.success,
                "checks": checks,
                "failures": failures,
                "timestamp_utc": _utc_now(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    if apply_yaml and ok:
        _apply_corridor_active(path, corridor.vault_id)

    env["STANDBANK_VAULT_STATE"] = corridor.state
    return result


def _apply_corridor_active(config_path: Path, corridor_vault_id: str) -> None:
    text = config_path.read_text(encoding="utf-8")
    if f"vault_id: {corridor_vault_id}" not in text:
        raise ValueError(f"Corridor vault {corridor_vault_id} not found in {config_path}")
    text = re.sub(
        rf"(vault_id: {re.escape(corridor_vault_id)}\s*\n(?:.*\n)*?\s*state: )\S+",
        rf"\g<1>ACTIVE",
        text,
        count=1,
    )
    config_path.write_text(text, encoding="utf-8")
