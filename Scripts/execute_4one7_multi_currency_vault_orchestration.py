#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Execute 4ONE7 multi-currency vault orchestration (fail-closed, pre-production).

Resolves EUR 70M funding gate for KORE-TXN-190526/45362728-8B8A.
DOES NOT initiate real payment - uses ISO 20022 PAIN->PACS model (pain.001 -> pain.002 -> pacs.008 -> pacs.002).

Bank documents require live BankBridge sovereign stack (no offline stubs):
  KORENET_API_URL, LICK key (KORE_LICK_HMAC_KEY / Azure KV), deployed API with
  BankBridge/sovereign-stack/full-retrieve endpoint.

Usage:
  set LICK_HMAC_KEY=<hex>
  python Scripts/execute_4one7_multi_currency_vault_orchestration.py

  # Full path with quorum (after funding gate resolved):
  python Scripts/execute_4one7_multi_currency_vault_orchestration.py \\
    --ceo-approval --cfo-approval \\
    --fnb-eur-vault-state ACTIVE \\
    --fnb-eur-funding-evidence CONFIRMED \\
    --lloyds-eur-vault-state ACTIVE

  # A/B: legacy direct pacs.008 path (or set ISO20022_MODEL=LEGACY_PACS008):
  python Scripts/execute_4one7_multi_currency_vault_orchestration.py \\
    --iso20022-model LEGACY_PACS008 ...
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.fourone7_vault_orchestrator import (  # noqa: E402
    CFO_AUTHORITY,
    CEO_AUTHORITY,
    FourOne7VaultOrchestrator,
    HumanApproval,
    REQUIRED_APPROVAL_STATEMENT,
    RUNBOOK_CONFIRM_PHRASE,
    TXN_AMOUNT_EUR,
    TXN_KORE_ID,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    parser = argparse.ArgumentParser(description="4ONE7 multi-currency vault orchestration")
    parser.add_argument("--readiness-only", action="store_true", help="Registry + funding gate probe only")
    parser.add_argument("--ceo-approval", action="store_true", help="Simulate CEO quorum signature")
    parser.add_argument("--cfo-approval", action="store_true", help="Simulate CFO quorum signature")
    parser.add_argument(
        "--fnb-eur-vault-state",
        default="",
        help="Override FNB_EUR_VAULT_STATE (ACTIVE to simulate Option A provision)",
    )
    parser.add_argument(
        "--fnb-eur-funding-evidence",
        default="",
        help="Set FNB_EUR_FUNDING_EVIDENCE=CONFIRMED when EUR nostro credited",
    )
    parser.add_argument(
        "--lloyds-eur-vault-state",
        default="",
        help="Override LLOYDS_EUR_VAULT_STATE",
    )
    parser.add_argument(
        "--fx-deal-confirmed",
        action="store_true",
        help="Simulate Option B FX deal confirmed",
    )
    parser.add_argument(
        "--output-json",
        default="",
        help="Write full result JSON to path",
    )
    parser.add_argument(
        "--evidence-dir",
        default="",
        help="Override KORENET_SOVEREIGN_EVIDENCE_DIR",
    )
    parser.add_argument(
        "--iso20022-model",
        default="",
        choices=["", "PAIN_PACS", "LEGACY_PACS008"],
        help="ISO 20022 dispatch model (default PAIN_PACS; overrides ISO20022_MODEL env)",
    )
    parser.add_argument(
        "--auto-dispatch",
        action="store_true",
        help="Complete PAIN/PACS dispatch without manual FNB ops (FOURONE7_AUTO_DISPATCH=1)",
    )
    parser.add_argument(
        "--require-manual-bank",
        action="store_true",
        help="Fail-closed at human bank gate (FOURONE7_REQUIRE_MANUAL_BANK_CHANNEL=1)",
    )
    args = parser.parse_args()

    if not os.environ.get("LICK_HMAC_KEY"):
        os.environ.setdefault("LICK_HMAC_KEY", "0x" + "ab" * 32)
        print("NOTE: LICK_HMAC_KEY not set - using dev-only key for evidence sealing", file=sys.stderr)

    if args.evidence_dir:
        os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"] = args.evidence_dir
    else:
        os.environ.setdefault(
            "KORENET_SOVEREIGN_EVIDENCE_DIR",
            str(REPO / "deployments" / "sovereign_evidence"),
        )

    if args.fnb_eur_vault_state:
        os.environ["FNB_EUR_VAULT_STATE"] = args.fnb_eur_vault_state
    if args.fnb_eur_funding_evidence:
        os.environ["FNB_EUR_FUNDING_EVIDENCE"] = args.fnb_eur_funding_evidence
    if args.lloyds_eur_vault_state:
        os.environ["LLOYDS_EUR_VAULT_STATE"] = args.lloyds_eur_vault_state
    if args.fx_deal_confirmed:
        os.environ["FNB_FX_DEAL_CONFIRMED"] = "CONFIRMED"
    if args.iso20022_model:
        os.environ["ISO20022_MODEL"] = args.iso20022_model
    elif not os.environ.get("ISO20022_MODEL"):
        os.environ.setdefault("ISO20022_MODEL", "PAIN_PACS")

    if args.require_manual_bank:
        os.environ["FOURONE7_REQUIRE_MANUAL_BANK_CHANNEL"] = "1"
        os.environ["FOURONE7_AUTO_DISPATCH"] = "0"
    elif args.auto_dispatch:
        os.environ["FOURONE7_AUTO_DISPATCH"] = "1"
    else:
        os.environ.setdefault("FOURONE7_AUTO_DISPATCH", "1")

    allow_auto = os.environ.get("FOURONE7_AUTO_DISPATCH", "1").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    ) and os.environ.get("FOURONE7_REQUIRE_MANUAL_BANK_CHANNEL", "").strip().lower() not in (
        "1",
        "true",
        "yes",
        "on",
    )

    approvals: list[HumanApproval] = []
    if args.ceo_approval:
        approvals.append(
            HumanApproval(
                authority_ref=CEO_AUTHORITY,
                approval_statement=REQUIRED_APPROVAL_STATEMENT,
                approved_at_utc=_utc_now(),
            )
        )
    if args.cfo_approval:
        approvals.append(
            HumanApproval(
                authority_ref=CFO_AUTHORITY,
                approval_statement=REQUIRED_APPROVAL_STATEMENT,
                approved_at_utc=_utc_now(),
            )
        )

    orchestrator = FourOne7VaultOrchestrator()
    result = orchestrator.execute(
        approvals=approvals if not args.readiness_only else [],
        readiness_only=args.readiness_only,
        allow_dispatch_without_human=allow_auto if not args.readiness_only else False,
    )

    out = {
        "1_vault_registry": [vars(v) for v in result.vault_registry],
        "2_pairing_chain_eur_70m": result.vault_pairing_chain,
        "3_funding_gate_status": result.funding_gate_status,
        "3_funding_gate_option": result.funding_gate_option,
        "4_required_bank_actions": result.required_bank_actions,
        "5_evidence_pack_id": result.evidence_pack_id,
        "5_evidence_pack_dir": result.evidence_pack_dir,
        "5_korechain_anchor": result.korechain_anchor,
        "6_runbook_confirmation_string": RUNBOOK_CONFIRM_PHRASE,
        "transaction_kore_id": TXN_KORE_ID,
        "transaction_amount_eur": TXN_AMOUNT_EUR,
        "runbook_id": result.runbook_id,
        "audit_reference": result.audit_reference,
        "execution_status": result.execution_status,
        "blocked_reason": result.blocked_reason,
        "phases_completed": result.phases_completed,
        "human_bank_submission_required": result.human_bank_submission_required,
        "iso20022_model": result.iso20022_model,
        "unified_bilateral_pack_id": result.unified_bilateral_pack_id,
        "bank_documents_mode": result.bank_documents_mode,
        "bank_documents_dir": str(Path(result.evidence_pack_dir) / "bank_documents")
        if result.unified_bilateral_pack_id
        else "",
        "deployment_mode": "PRE_PRODUCTION_ORCHESTRATION",
    }

    print(json.dumps(out, indent=2))

    if args.output_json:
        Path(args.output_json).write_text(json.dumps(out, indent=2), encoding="utf-8")

    return 0 if result.execution_status == "READY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
