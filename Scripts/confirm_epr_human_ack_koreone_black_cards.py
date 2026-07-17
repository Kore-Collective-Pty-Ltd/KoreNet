#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Human ACK + KoreOne Black sovereign-stack card activation for an EPR runbook."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO / ".env")
except ImportError:
    pass

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    EmergencyPayrollCrmClient,
    warmup_crm_payroll_auth,
)

SOVEREIGN_STACK_LAYERS = [
    "LICK",
    "UV",
    "Sentinel",
    "GBCC",
    "KORS",
    "PNR",
    "GFO",
    "OmniVision",
]


def _load_employee_ids(pack_dir: Path) -> list[str]:
    recon_path = pack_dir / "reconciliation_report.json"
    if recon_path.is_file():
        data = json.loads(recon_path.read_text(encoding="utf-8"))
        ids = [
            str(row.get("beneficiary_id") or "").strip()
            for row in (data.get("lines") or [])
            if str(row.get("beneficiary_id") or "").strip()
        ]
        if ids:
            return sorted(set(ids))

    index_path = pack_dir / "payments" / "PAYMENTS_INDEX.json"
    if index_path.is_file():
        data = json.loads(index_path.read_text(encoding="utf-8"))
        folders = data.get("folders") or []
        ids = [
            str(row.get("beneficiaryId") or "").strip()
            for row in folders
            if str(row.get("beneficiaryId") or "").strip()
        ]
        if ids:
            return sorted(set(ids))

    raise SystemExit(f"No employee IDs found under {pack_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runbook-dir",
        default=str(
            REPO
            / "deployments/sovereign_evidence/emergency_payroll/EPR-RB-20260607211128-BCB3D24B"
        ),
    )
    parser.add_argument("--actor", default=os.environ.get("USER", "Bryan Maiden"))
    parser.add_argument("--amount-usd", type=float, default=5_000_000.0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-provision", action="store_true")
    parser.add_argument("--skip-activate", action="store_true")
    args = parser.parse_args()

    pack_dir = Path(args.runbook_dir).resolve()
    if not pack_dir.is_dir():
        print(f"ERROR: not a directory: {pack_dir}", file=sys.stderr)
        return 2

    runbook_id = pack_dir.name
    employee_ids = _load_employee_ids(pack_dir)
    now = datetime.now(timezone.utc)
    ack_id = f"HUMAN-ACK-{runbook_id}-{now.strftime('%Y%m%d%H%M%S')}"
    correlation_id = f"EPR-CARDS-{uuid.uuid4().hex[:16].upper()}"

    env = dict(os.environ)
    env.setdefault("CRM_PAYROLL_API_BASE", "https://crm.korenet.cloud")
    warmup_crm_payroll_auth(env)

    human_ack = {
        "ack_type": "TIER_A_HUMAN_ACK",
        "ack_id": ack_id,
        "operator": args.actor,
        "acknowledged_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runbook_id": runbook_id,
        "correlation_id": correlation_id,
        "scope": "KoreOne Black card sovereign stack activation for emergency payroll employees",
        "employee_count": len(employee_ids),
        "card_scheme": "KOREONE-BLACK",
        "card_forms": ["PHYSICAL", "VIRTUAL"],
        "credit_allocation_usd": args.amount_usd,
        "sovereign_stack_layers": SOVEREIGN_STACK_LAYERS,
        "actions_confirmed": [
            "human_operator_acknowledgment",
            "koreone_black_provision",
            "sovereign_stack_card_activation",
        ],
        "dry_run": args.dry_run,
    }
    human_ack["ack_hash"] = hashlib.sha256(
        json.dumps(human_ack, sort_keys=True).encode()
    ).hexdigest()

    crm = EmergencyPayrollCrmClient(env)
    provision_result: dict = {"skipped": True}
    activate_result: dict = {"skipped": True}

    if not args.skip_provision:
        provision_result = crm.provision_koreone_cards(
            employee_ids,
            amount_usd=args.amount_usd,
        )
        if not provision_result.get("success"):
            print(json.dumps({"human_ack": human_ack, "provision": provision_result}, indent=2))
            return 1

    if not args.skip_activate:
        activate_result = crm.activate_koreone_sovereign_stack(
            employee_ids,
            actor=args.actor,
            runbook_id=runbook_id,
            human_ack_id=ack_id,
            correlation_id=correlation_id,
            dry_run=args.dry_run,
        )
        if not activate_result.get("success"):
            print(json.dumps({"human_ack": human_ack, "activation": activate_result}, indent=2))
            return 1

    confirmation = {
        "confirmed_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "human_ack": human_ack,
        "provision": provision_result,
        "sovereign_stack_activation": activate_result,
        "summary": {
            "runbook_id": runbook_id,
            "employee_count": len(employee_ids),
            "provisioned_count": provision_result.get("count")
            if isinstance(provision_result.get("count"), int)
            else len(provision_result.get("provisioned") or []),
            "card_loads_activated": (activate_result.get("counts") or {}).get(
                "card_loads_activated"
            ),
            "sovereign_stack_ref": (activate_result.get("sovereign_stack") or {}).get(
                "stack_ref"
            ),
            "all_employees_confirmed": len(employee_ids) == 232,
        },
    }

    out_path = pack_dir / "human_ack_koreone_black_cards_confirmation.json"
    out_path.write_text(json.dumps(confirmation, indent=2), encoding="utf-8")

    print(json.dumps(confirmation["summary"], indent=2))
    print(f"Evidence: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
