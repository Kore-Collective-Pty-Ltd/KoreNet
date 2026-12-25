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

from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (  # noqa: E402
    EmergencyPayrollOrchestrator,
)


def _latest_blocked_runbook(evidence_root: Path) -> str | None:
    payroll_dir = evidence_root / "emergency_payroll"
    if not payroll_dir.is_dir():
        return None
    candidates: list[tuple[str, Path]] = []
    for pack in payroll_dir.iterdir():
        if not pack.is_dir() or not pack.name.startswith("EPR-RB-"):
            continue
        summary = pack / "orchestration_summary.json"
        if not summary.is_file():
            continue
        try:
            data = json.loads(summary.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if str(data.get("execution_status", "")).upper() == "BLOCKED":
            candidates.append((str(data.get("blocked_at_utc") or pack.name), pack))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1].name


def main() -> int:
    parser = argparse.ArgumentParser(description="Record corridor bank channel ACK")
    parser.add_argument(
        "runbook_id",
        nargs="?",
        default="",
        help="EPR runbook id (evidence pack folder name)",
    )
    parser.add_argument(
        "--latest-blocked",
        action="store_true",
        help="Use newest BLOCKED runbook under deployments/sovereign_evidence/emergency_payroll",
    )
    parser.add_argument(
        "--ack-reference",
        required=True,
        help="Bank ACK ref e.g. MT199-ACK-... or ACK-...",
    )
    parser.add_argument(
        "--acknowledged-by", required=True, help="Bank officer or Guy Vandal Ops"
    )
    parser.add_argument("--channel", default="standard-bank-zar")
    parser.add_argument("--mt199-reference", default="")
    parser.add_argument("--settlement-id", default="")
    args = parser.parse_args()

    evidence_root = Path(
        os.environ.get(
            "KORENET_SOVEREIGN_EVIDENCE_DIR",
            str(REPO / "deployments" / "sovereign_evidence"),
        )
    )
    os.environ.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(evidence_root))

    runbook_id = (args.runbook_id or "").strip()
    if args.latest_blocked:
        runbook_id = _latest_blocked_runbook(evidence_root) or ""
        if not runbook_id:
            print(
                json.dumps(
                    {
                        "error": "no_blocked_runbook",
                        "detail": str(evidence_root / "emergency_payroll"),
                    }
                ),
                file=sys.stderr,
            )
            return 2
    if not runbook_id:
        parser.error("runbook_id required (or use --latest-blocked)")
    if not os.environ.get("LICK_HMAC_KEY"):
        try:
            import base64

            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: E402

            os.environ["LICK_HMAC_KEY"] = base64.b64encode(
                fetch_lick_hmac_key_from_azure()
            ).decode("ascii")
        except Exception as exc:
            print(
                json.dumps({"error": "lick_key_unavailable", "detail": str(exc)}),
                file=sys.stderr,
            )
            return 1

    orch = EmergencyPayrollOrchestrator(env=os.environ)
    ack = orch.record_corridor_bank_channel_ack(
        runbook_id,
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
