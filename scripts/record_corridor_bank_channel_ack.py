#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record Standard Bank corridor bank channel ACK for an emergency payroll runbook."""

from __future__ import annotations

import argparse
import json
import os
import sys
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

from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import EmergencyPayrollOrchestrator  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Record corridor bank channel ACK")
    parser.add_argument("runbook_id", help="EPR runbook id (evidence pack folder name)")
    parser.add_argument("--ack-reference", required=True, help="Bank ACK ref e.g. MT199-ACK-... or ACK-...")
    parser.add_argument("--acknowledged-by", required=True, help="Bank officer or Guy Vandal Ops")
    parser.add_argument("--channel", default="standard-bank-zar")
    parser.add_argument("--mt199-reference", default="")
    parser.add_argument("--settlement-id", default="")
    args = parser.parse_args()

    os.environ.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )
    if not os.environ.get("LICK_HMAC_KEY"):
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: E402
            import base64

            os.environ["LICK_HMAC_KEY"] = base64.b64encode(
                fetch_lick_hmac_key_from_azure()
            ).decode("ascii")
        except Exception as exc:
            print(json.dumps({"error": "lick_key_unavailable", "detail": str(exc)}), file=sys.stderr)
            return 1

    orch = EmergencyPayrollOrchestrator(env=os.environ)
    ack = orch.record_corridor_bank_channel_ack(
        args.runbook_id,
        ack_reference=args.ack_reference,
        acknowledged_by=args.acknowledged_by,
        channel=args.channel,
        mt199_reference=args.mt199_reference,
        hub_to_corridor_settlement_id=args.settlement_id,
    )
    print(
        json.dumps(
            {
                "success": True,
                "runbook_id": ack.runbook_id,
                "ack_reference": ack.ack_reference,
                "acknowledged_by": ack.acknowledged_by,
                "channel": ack.channel,
                "recorded_at_utc": ack.recorded_at_utc,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
