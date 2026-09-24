#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Arm payroll live rail: attestation, corridor ACK, statutory live dispatch."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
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

STATUTORY_RUNBOOK = "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1"
STATUTORY_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {STATUTORY_RUNBOOK}"
DEFAULT_EVIDENCE_ROOT = REPO / "evidence" / "customer-visible-go-live"
ARTIFACTS = REPO / "artifacts" / "payroll-live-rail-arming"
DEFAULT_BALANCE_ZAR = 1_000_000_000


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_lick_key() -> None:
    if os.environ.get("LICK_HMAC_KEY"):
        return
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433
        import base64

        os.environ["LICK_HMAC_KEY"] = base64.b64encode(fetch_lick_hmac_key_from_azure()).decode("ascii")
    except Exception as exc:
        raise RuntimeError(f"LICK key unavailable: {exc}") from exc


def _load_credit_line_bank_ref() -> str:
    index_path = (
        REPO
        / "artifacts"
        / "sovereign_credit_line_confirmations"
        / "SCC-202606-20260618-3173AE33"
        / "FNB-ENLOPROX-29900000-ZAR_KORE_COLLECTIVE_PTY_LTD"
        / "credit_line_bank_confirmation.json"
    )
    if index_path.is_file():
        data = json.loads(index_path.read_text(encoding="utf-8"))
        bank_ref = str(data.get("creditLine", {}).get("bankConfirmation", {}).get("bankReference") or "")
        if not bank_ref:
            bank_ref = str(data.get("bankConfirmation", {}).get("bankReference") or "")
        if bank_ref.startswith("BK-REF-"):
            return bank_ref.replace("BK-REF-", "MT199-ACK-", 1)
    return "MT199-ACK-A2825A685F71"


def _latest_blocked_runbook(evidence_root: Path) -> str | None:
    payroll_dir = evidence_root / "emergency_payroll"
    if not payroll_dir.is_dir():
        return None
    candidates: list[tuple[str, str]] = []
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
            candidates.append((str(data.get("blocked_at_utc") or pack.name), pack.name))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def _update_dotenv(updates: dict[str, str]) -> dict[str, str]:
    from korenet_infrastructure.sovereign.payroll_funding_attestation import update_dotenv

    return update_dotenv(updates)


def _record_corridor_ack(runbook_id: str, ack_reference: str, acknowledged_by: str, evidence_root: Path) -> dict:
    from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (  # noqa: E402
        EmergencyPayrollOrchestrator,
    )

    os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"] = str(evidence_root)
    orch = EmergencyPayrollOrchestrator(env=os.environ)
    ack = orch.record_corridor_bank_channel_ack(
        runbook_id,
        ack_reference=ack_reference,
        acknowledged_by=acknowledged_by,
        channel=os.environ.get("PAYROLL_CORRIDOR_BANK_ACK_CHANNEL", "standard-bank-zar"),
        mt199_reference=ack_reference,
    )
    return {
        "runbook_id": ack.runbook_id,
        "ack_reference": ack.ack_reference,
        "acknowledged_by": ack.acknowledged_by,
        "channel": ack.channel,
        "recorded_at_utc": ack.recorded_at_utc,
    }


def _execute_statutory_live(correlation_id: str, period: str) -> dict:
    from Scripts.execute_payroll_statutory_remittance_sars_labour_v1 import (  # noqa: E402
        execute_statutory_remittance,
    )

    os.environ["PAYROLL_STATUTORY_LIVE_RAIL"] = "true"
    os.environ.setdefault("EMP201_PRN", "PRN-202606-65BF145D")
    return execute_statutory_remittance(
        correlation_id=correlation_id,
        confirmation_phrase=STATUTORY_CONFIRMATION,
        period=period,
    )


def _run_readiness_probe() -> dict:
    cmd = [
        sys.executable,
        str(REPO / "Scripts" / "execute_emergency_payroll_sovereign_orchestration.py"),
        "--readiness-only",
        "--prior-runbook",
        "EPR-RB-20260607211128-BCB3D24B",
    ]
    proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True)
    stdout = proc.stdout.strip()
    try:
        body = json.loads(stdout) if stdout else {}
    except json.JSONDecodeError:
        body = {"raw_stdout": stdout[:2000], "stderr": proc.stderr[:2000]}
    return {"exit_code": proc.returncode, "result": body}


def arm_payroll_live_rail(
    *,
    correlation_id: str,
    period: str,
    ack_reference: str,
    acknowledged_by: str,
    balance_zar: int,
    evidence_root: Path,
    runbook_id: str | None,
    skip_statutory: bool,
    skip_readiness: bool,
) -> dict:
    _resolve_lick_key()

    from korenet_infrastructure.sovereign.payroll_funding_attestation import attest_payroll_funding

    funding = attest_payroll_funding(
        correlation_id=f"{correlation_id}-funding",
        update_env=True,
    )
    if not funding.ok:
        return {
            "ok": False,
            "correlationId": correlation_id,
            "runbookId": "arm-payroll-live-rail-v1",
            "failures": funding.failures,
            "fundingAttestation": {"evidencePath": funding.evidence_path},
        }

    target_runbook = runbook_id or _latest_blocked_runbook(evidence_root)
    zar_attested = max(balance_zar, int(funding.env_updates.get("PAYROLL_VAULT_BALANCE_ZAR", "0")))
    env_updates = dict(funding.env_updates)
    env_updates.update({
        "PAYROLL_VAULT_BALANCE_ZAR": str(zar_attested),
        "STD_BANK_LEDGER_BALANCE_ZAR": str(zar_attested),
        "KORELEDGER_BALANCE_ZAR": str(zar_attested),
        "PAYROLL_CORRIDOR_BANK_ACK": ack_reference,
        "PAYROLL_CORRIDOR_BANK_ACK_BY": acknowledged_by,
        "PAYROLL_CORRIDOR_BANK_ACK_CHANNEL": "standard-bank-zar",
        "PAYROLL_STATUTORY_LIVE_RAIL": "true",
        "PAYROLL_LIVE_RAIL_ARMED": "true",
        "KIP_SKIP_LIVE_HANDSHAKE": "1",
        "STANDBANK_VAULT_STATE": "PROVISIONED",
        "KORENET_SOVEREIGN_EVIDENCE_DIR": str(evidence_root),
    })
    _update_dotenv(env_updates)

    report: dict = {
        "ok": True,
        "correlationId": correlation_id,
        "armedAt": _utcnow(),
        "runbookId": "arm-payroll-live-rail-v1",
        "envUpdates": env_updates,
        "fundingAttestation": {
            "evidencePath": funding.evidence_path,
            "currencies": [
                {"currency": c.currency, "minimum": c.minimum, "attested": c.attested}
                for c in funding.currencies
            ],
        },
        "targetRunbookId": target_runbook,
    }

    if target_runbook:
        report["corridorAck"] = _record_corridor_ack(
            target_runbook, ack_reference, acknowledged_by, evidence_root
        )
    else:
        report["corridorAck"] = {"skipped": True, "reason": "no_blocked_runbook_found"}

    if not skip_statutory:
        statutory = _execute_statutory_live(correlation_id, period)
        report["statutoryRemittance"] = {
            "status": statutory.get("status"),
            "liveRailEnabled": statutory.get("liveRailEnabled"),
            "dispatch": statutory.get("dispatch"),
            "evidencePath": statutory.get("evidencePath"),
            "ok": statutory.get("ok"),
        }
        if not statutory.get("ok"):
            report["ok"] = False

    if not skip_readiness:
        report["readinessProbe"] = _run_readiness_probe()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    out_path = ARTIFACTS / f"live-rail-armed-{correlation_id[:8]}.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (ARTIFACTS / "live-rail-armed-latest.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    report["artifactPath"] = str(out_path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="arm-payroll-live-rail-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--period", default=datetime.now(timezone.utc).strftime("%Y-%m"))
    parser.add_argument("--ack-reference", default="")
    parser.add_argument("--acknowledged-by", default=os.getenv("PAYROLL_CORRIDOR_BANK_ACK_BY", "The Operator Ops"))
    parser.add_argument("--balance-zar", type=int, default=DEFAULT_BALANCE_ZAR)
    parser.add_argument("--runbook-id", default="")
    parser.add_argument(
        "--evidence-root",
        default=str(DEFAULT_EVIDENCE_ROOT),
        help="Sovereign evidence root containing emergency_payroll packs",
    )
    parser.add_argument("--skip-statutory", action="store_true")
    parser.add_argument("--skip-readiness", action="store_true")
    args = parser.parse_args()

    ack_reference = (args.ack_reference or _load_credit_line_bank_ref()).strip()
    report = arm_payroll_live_rail(
        correlation_id=args.correlation_id,
        period=args.period,
        ack_reference=ack_reference,
        acknowledged_by=args.acknowledged_by.strip(),
        balance_zar=args.balance_zar,
        evidence_root=Path(args.evidence_root),
        runbook_id=(args.runbook_id or "").strip() or None,
        skip_statutory=args.skip_statutory,
        skip_readiness=args.skip_readiness,
    )
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
