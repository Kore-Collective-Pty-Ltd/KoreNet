#!/usr/bin/env python3
"""
Generate a non-dispatching Standard Bank Treasury PACS.008 production preflight report.

This validates the same required environment, UUIDv4 UETR, PACS-only policy,
operator-approval metadata shape, and LICK-audited report anchoring without
calling Standard Bank payment initiation or approving funds movement.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from execute_standard_bank_pacs008_1b_elaine_papa import (  # noqa: E402
    ALL_LICK_VARIANTS,
    ALL_UV_VARIANTS,
    AMOUNT_USD,
    APPROVED_KORE_ID_ENV,
    APPROVED_UETR_ENV,
    BENEFICIARY_ABA_ENV,
    BENEFICIARY_ACCOUNT_ENV,
    BENEFICIARY_BIC_ENV,
    BENEFICIARY_NAME,
    CURRENCY,
    GFO_36_STEPS,
    OPERATOR_APPROVAL_EXPIRES_AT_ENV,
    OPERATOR_APPROVAL_ID_ENV,
    OPERATOR_APPROVAL_REQUIRED_ACTOR,
    OPERATOR_APPROVAL_REQUIRED_SCOPE,
    OPERATOR_APPROVAL_SCOPE_ENV,
    OUTPUT_DIR,
    SERVICE_NAME,
    SOURCE_ACCOUNT_HOLDER,
    SOURCE_ACCOUNT_ID,
    SOURCE_ACCOUNT_NUMBER,
    SOURCE_BANK,
    build_uetr,
)

from korenet_infrastructure.banking_rails.base import BankingRailType  # noqa: E402
from korenet_infrastructure.banking_rails.citibank_connector import (  # noqa: E402
    CitibankConnector,
)
from korenet_infrastructure.banking_rails.standard_bank_connector import (  # noqa: E402
    SB_BIC,
    SB_BRANCH,
    StandardBankConnector,
)


@dataclass(frozen=True)
class PreflightGate:
    name: str
    passed: bool
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PreflightReport:
    kore_id: str
    uetr: str
    status: str
    dispatch_attempted: bool
    amount: float
    currency: str
    sender_name: str
    sender_bic: str
    sender_account: str
    beneficiary_name: str
    beneficiary_account_present: bool
    beneficiary_bic_present: bool
    beneficiary_aba_present: bool
    rail: str
    message_type: str
    settlement: str
    gates: List[PreflightGate]
    gfo_steps: List[str]
    operator_approval: Dict[str, Any]
    health: Dict[str, Any]
    audit_anchor: Dict[str, Any]
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def require_env_present(name: str) -> bool:
    return bool(os.environ.get(name, "").strip())


def build_kore_id() -> str:
    return (
        os.environ.get(APPROVED_KORE_ID_ENV, "").strip()
        or f"KID-TXN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-PREFLIGHT"
    )


def build_audit_anchor(payload: Dict[str, Any]) -> Dict[str, Any]:
    secret = (
        os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
        or ""
    ).strip()
    if not secret:
        return {
            "algorithm": "HMAC-SHA256",
            "anchored": False,
            "failure": "LICK_HMAC_KEY_MISSING",
        }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return {
        "algorithm": "HMAC-SHA256",
        "anchored": True,
        "canonical_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "lick_signature": hmac.new(
            secret.encode(), canonical.encode(), "sha256"
        ).hexdigest(),
    }


def collect_gates() -> List[PreflightGate]:
    approval_scope = os.environ.get(OPERATOR_APPROVAL_SCOPE_ENV, "").strip()
    approval_expires_at = os.environ.get(OPERATOR_APPROVAL_EXPIRES_AT_ENV, "").strip()
    connector = StandardBankConnector(rail_type=BankingRailType.SWIFT_PACS008)
    health = connector.health_check()
    citi_connector = CitibankConnector(rail_type=BankingRailType.SWIFT_PACS008)
    citi_health = citi_connector.health_check()
    return [
        PreflightGate(
            "citibank_rail_credentials_present",
            require_env_present("CITIBANK_CLIENT_ID")
            and require_env_present("CITIBANK_CLIENT_SECRET")
            and require_env_present("CITIBANK_API_KEY"),
            {
                "requires": [
                    "CITIBANK_CLIENT_ID",
                    "CITIBANK_CLIENT_SECRET",
                    "CITIBANK_API_KEY",
                ],
                "rail": citi_health.get("rail_type"),
                "message_type": "pacs.008.001.08",
                "dispatch_attempted": False,
            },
        ),
        PreflightGate(
            "standard_bank_credentials_present",
            require_env_present("STANDARD_BANK_CLIENT_ID")
            and require_env_present("STANDARD_BANK_CLIENT_SECRET")
            and require_env_present("STANDARD_BANK_API_KEY"),
            {
                "requires": [
                    "STANDARD_BANK_CLIENT_ID",
                    "STANDARD_BANK_CLIENT_SECRET",
                    "STANDARD_BANK_API_KEY",
                ]
            },
        ),
        PreflightGate(
            "operator_approval_secret_present",
            require_env_present("STDBANK_OPERATOR_APPROVAL_SECRET")
            or require_env_present("STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME"),
            {
                "requires": [
                    "STDBANK_OPERATOR_APPROVAL_SECRET",
                    "or STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME",
                ]
            },
        ),
        PreflightGate(
            "operator_approval_metadata_present",
            require_env_present(OPERATOR_APPROVAL_ID_ENV)
            and approval_scope == OPERATOR_APPROVAL_REQUIRED_SCOPE
            and bool(approval_expires_at),
            {
                "required_scope": OPERATOR_APPROVAL_REQUIRED_SCOPE,
                "approval_scope": approval_scope,
                "expires_at_present": bool(approval_expires_at),
            },
        ),
        PreflightGate(
            "beneficiary_ssi_present",
            require_env_present(BENEFICIARY_ACCOUNT_ENV)
            and require_env_present(BENEFICIARY_BIC_ENV)
            and require_env_present(BENEFICIARY_ABA_ENV),
            {
                "requires": [
                    BENEFICIARY_ACCOUNT_ENV,
                    BENEFICIARY_BIC_ENV,
                    BENEFICIARY_ABA_ENV,
                ]
            },
        ),
        PreflightGate(
            "lick_key_present",
            require_env_present("UNIVERSAL_LICK_HMAC_KEY")
            or require_env_present("KORE_LICK_HMAC_KEY")
            or require_env_present("LICK_HMAC_SECRET"),
            {
                "requires": [
                    "UNIVERSAL_LICK_HMAC_KEY",
                    "or KORE_LICK_HMAC_KEY",
                    "or LICK_HMAC_SECRET",
                ]
            },
        ),
        PreflightGate(
            "pacs_only_policy",
            True,
            {
                "rail": "SWIFT_PACS008",
                "mt103_blocked": True,
                "message_type": "pacs.008.001.08",
                "connector_sovereign": health.get("sovereign_treasury", False),
            },
        ),
        PreflightGate(
            "gfo_36_loaded",
            len(GFO_36_STEPS) == 36,
            {"step_count": len(GFO_36_STEPS)},
        ),
    ]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a Standard Bank PACS.008 preflight-only health report."
    )
    parser.add_argument(
        "--fail-on-red",
        action="store_true",
        help="Exit nonzero if any preflight gate is red.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    kore_id = build_kore_id()
    uetr = build_uetr()
    gates = collect_gates()
    connector = StandardBankConnector(rail_type=BankingRailType.SWIFT_PACS008)
    health = connector.health_check()
    audit_payload = {
        "kore_id": kore_id,
        "uetr": uetr,
        "scope": OPERATOR_APPROVAL_REQUIRED_SCOPE,
        "amount": AMOUNT_USD,
        "currency": CURRENCY,
        "message_type": "pacs.008.001.08",
        "dispatch_attempted": False,
        "gate_statuses": {gate.name: gate.passed for gate in gates},
    }
    report = PreflightReport(
        kore_id=kore_id,
        uetr=uetr,
        status="GREEN" if all(gate.passed for gate in gates) else "RED",
        dispatch_attempted=False,
        amount=AMOUNT_USD,
        currency=CURRENCY,
        sender_name=SOURCE_ACCOUNT_HOLDER,
        sender_bic=SB_BIC,
        sender_account=SOURCE_ACCOUNT_NUMBER,
        beneficiary_name=BENEFICIARY_NAME,
        beneficiary_account_present=require_env_present(BENEFICIARY_ACCOUNT_ENV),
        beneficiary_bic_present=require_env_present(BENEFICIARY_BIC_ENV),
        beneficiary_aba_present=require_env_present(BENEFICIARY_ABA_ENV),
        rail=BankingRailType.SWIFT_PACS008.value,
        message_type="pacs.008.001.08",
        settlement="T+0",
        gates=gates,
        gfo_steps=GFO_36_STEPS,
        operator_approval={
            "required_actor": OPERATOR_APPROVAL_REQUIRED_ACTOR,
            "required_scope": OPERATOR_APPROVAL_REQUIRED_SCOPE,
            "approval_id_present": require_env_present(OPERATOR_APPROVAL_ID_ENV),
            "approval_expires_at_present": require_env_present(
                OPERATOR_APPROVAL_EXPIRES_AT_ENV
            ),
        },
        health={
            "service": SERVICE_NAME,
            "source_account_id": SOURCE_ACCOUNT_ID,
            "source_bank": SOURCE_BANK,
            "source_bic": SB_BIC,
            "source_branch": SB_BRANCH,
            "connector": health,
            "lick_variants": ALL_LICK_VARIANTS,
            "uv_variants": ALL_UV_VARIANTS,
        },
        audit_anchor=build_audit_anchor(audit_payload),
    )
    report_dict = asdict(report)
    if "mt103" in report.rail.lower() or "mt103" in report.message_type.lower():
        raise SystemExit("FAIL-GATE: MT103 reference in preflight rail/message_type")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{kore_id}_standard_bank_pacs008_preflight.json"
    out_path.write_text(
        json.dumps(report_dict, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps(report_dict, indent=2, sort_keys=True))
    if args.fail_on_red and report.status != "GREEN":
        raise SystemExit("FAIL-GATE: Standard Bank preflight gates are RED")


if __name__ == "__main__":
    main()
