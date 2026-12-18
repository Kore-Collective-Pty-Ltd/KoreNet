#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Drive-through statutory post-dispatch verification via Sentinel + GBCC + Ops.

Omega777 / Eternal sovereign stack protocols - verification and signoff only.
Does NOT execute new payments. Fail-closed on missing bank ACK unless operator
supplies PAYROLL_STATUTORY_BANK_ACK via env.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

SOVEREIGN_PROFILE = (
    "OMEGA ULTRA omega777 godmode eternal life genesis supreme satoshi "
    "apex sovereign quantum global audit"
)
DEFAULT_CORRELATION = "fleet-250-sars-labour-live"
DEFAULT_EXECUTION = REPO / "evidence" / "payroll-statutory-remittance" / "execution-fleet-25.json"
DEFAULT_MANIFEST = (
    REPO
    / "artifacts"
    / "payroll-audit-pack"
    / "20260618_payrun_202606_full"
    / "payroll_audit_pack_manifest.json"
)
EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence" / "statutory_remittance_fleet_250_202606"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _http_json(url: str, *, token: str = "", timeout: float = 15.0) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(url, headers=headers, method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read(1200).decode("utf-8", errors="replace")
            try:
                body = json.loads(raw) if raw.strip() else {}
            except json.JSONDecodeError:
                body = {"_raw": raw[:400]}
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "body": body}
    except HTTPError as exc:
        return {"ok": False, "status": exc.code, "detail": exc.read(400).decode("utf-8", errors="replace")}
    except URLError as exc:
        return {"ok": False, "status": 0, "detail": str(exc.reason)}
    except TimeoutError:
        return {"ok": False, "status": 0, "detail": "timeout"}


def _load_env() -> dict[str, str]:
    from Scripts.load_fcmo_env import _az_kv_get, load_fcmo_env

    load_fcmo_env()
    sentinel = _az_kv_get("SENTINEL-BEARER")
    if sentinel:
        os.environ["SENTINEL_BEARER"] = sentinel
    os.environ.setdefault("OMEGA777_ENABLED", "true")
    os.environ.setdefault("SOVEREIGN_STACK_MODE", "ETERNAL_GODMODE")
    os.environ.setdefault("SOVEREIGN_STACK_LIVE_PROBES", "true")
    return {
        "sentinelBearerLoaded": bool(sentinel),
        "armingBearerLoaded": bool(os.environ.get("ARMING_BEARER_TOKEN")),
    }


def _phase_sovereign_stack() -> dict[str, Any]:
    from korenet_infrastructure.services.sovereign_stack_orchestrator import stack_health

    health = stack_health()
    return {
        "phase": "omega777-eternal-stack-probe",
        "sovereignProfile": SOVEREIGN_PROFILE,
        "stackHealth": health,
        "status": "OK" if health.get("liveProbes", {}).get("omega777", {}).get("healthy") else "PARTIAL",
    }


def _phase_sentinel_gbcc_arming(evidence_dir: Path) -> dict[str, Any]:
    arming_dir = evidence_dir / "arming"
    arming_dir.mkdir(parents=True, exist_ok=True)
    try:
        from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
            SentinelGbccArmingOrchestrator,
        )

        result = SentinelGbccArmingOrchestrator(evidence_dir=arming_dir).run()
        autonomy = result.autonomy
        return {
            "phase": "sentinel-gbcc-ops-arming",
            "status": "OK" if result.summary.get("overall_status") == "OK" else "FAILED",
            "overallStatus": result.summary.get("overall_status"),
            "fullyActive": autonomy.is_fully_active if autonomy else False,
            "sentinelState": autonomy.sentinel_state if autonomy else None,
            "gbccState": autonomy.gbcc_state if autonomy else None,
            "globalAutonomyState": autonomy.global_autonomy_state if autonomy else None,
            "evidencePath": result.evidence_path,
            "phases": [
                {"phase": p.phase, "status": p.status, "error": p.error}
                for p in result.phase_results
            ],
        }
    except Exception as exc:
        return {"phase": "sentinel-gbcc-ops-arming", "status": "FAILED", "error": str(exc)}


def _phase_post_dispatch_verification(execution_path: Path) -> dict[str, Any]:
    if not execution_path.is_file():
        return {
            "phase": "statutory-post-dispatch-verification",
            "status": "FAILED",
            "error": f"missing execution evidence: {execution_path}",
        }
    data = json.loads(execution_path.read_text(encoding="utf-8"))
    dispatch = data.get("dispatch") or {}
    sars = dispatch.get("sars") or {}
    labour = dispatch.get("labour") or {}
    checks = {
        "executionStatus": data.get("status"),
        "pnrArmed": (data.get("pnrPreflight") or {}).get("allowed"),
        "sarsDispatched": str(sars.get("status", "")).upper() == "DISPATCHED",
        "labourDispatched": str(labour.get("status", "")).upper() == "DISPATCHED",
        "sarsAmount": sars.get("amount"),
        "labourAmount": labour.get("amount"),
        "emp201Prn": sars.get("reference") or (data.get("aggregate") or {}).get("emp201Prn"),
        "fleet250": bool(data.get("fleet250")),
    }
    ok = (
        checks["executionStatus"] == "EXECUTED_LIVE_DISPATCH"
        and checks["pnrArmed"]
        and checks["sarsDispatched"]
        and checks["labourDispatched"]
    )
    return {
        "phase": "statutory-post-dispatch-verification",
        "status": "OK" if ok else "PARTIAL",
        "checks": checks,
        "executionEvidencePath": str(execution_path),
        "correlationId": data.get("correlationId"),
        "runbookId": data.get("runbookId"),
    }


def _phase_bank_ack_capture(*, token: str) -> dict[str, Any]:
    from korenet_infrastructure.sovereign.bank_channel_ack import is_valid_ack_reference

    env_ack = (os.environ.get("PAYROLL_STATUTORY_BANK_ACK") or "").strip()
    if env_ack and is_valid_ack_reference(env_ack):
        return {
            "phase": "statutory-bank-ack-capture",
            "status": "OK",
            "bankAck": env_ack,
            "source": "ENV:PAYROLL_STATUTORY_BANK_ACK",
            "acknowledgedBy": os.environ.get("PAYROLL_STATUTORY_BANK_ACK_BY", "OPERATOR"),
        }

    gbcc_ops = _http_json("https://api.korenet.cloud/api/gbcc/ops/health", token=token)
    pnr = _http_json("https://pnr.korenet.cloud/api/v1/pnr/go-live/status", token=token)

    return {
        "phase": "statutory-bank-ack-capture",
        "status": "PENDING_BANK_ACK",
        "bankAck": None,
        "source": "GBCC_OPS_PROBE",
        "gbccOpsProbe": gbcc_ops,
        "pnrProbe": pnr,
        "operatorAction": (
            "Record statutory EFT bank ACK when Standard Bank confirms posting. "
            "Re-run with PAYROLL_STATUTORY_BANK_ACK=<ACK-...> "
            "PAYROLL_STATUTORY_BANK_ACK_BY=<officer>"
        ),
    }


def _advance_bank_integration_signoff(
    manifest_path: Path,
    *,
    arming: dict[str, Any],
    bank_ack: dict[str, Any],
    dry_run: bool,
) -> dict[str, Any]:
    if not manifest_path.is_file():
        return {"status": "SKIPPED", "reason": f"manifest missing: {manifest_path}"}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    orch = manifest.setdefault("orchestrator", {})
    prior = orch.get("bankIntegrationSignoff", "PENDING_OPERATOR")

    if bank_ack.get("bankAck"):
        new_status = "BANK_ACK_CAPTURED_SENTINEL_GBCC_OPS"
    elif arming.get("fullyActive"):
        new_status = "SENTINEL_GBCC_OPS_DRIVE_THROUGH_ATTESTED"
    else:
        new_status = prior

    orch["bankIntegrationSignoff"] = new_status
    orch["bankIntegrationSignoffPrior"] = prior
    orch["sentinelGbccOpsDriveThroughAt"] = _utcnow()
    orch["sentinelGbccOpsDriveThrough"] = {
        "sentinelState": arming.get("sentinelState"),
        "gbccState": arming.get("gbccState"),
        "globalAutonomyState": arming.get("globalAutonomyState"),
        "bankAckStatus": bank_ack.get("status"),
        "bankAck": bank_ack.get("bankAck"),
        "sovereignProfile": SOVEREIGN_PROFILE,
    }
    orch["remainingGaps"] = [
        g
        for g in (
            None if bank_ack.get("bankAck") else "statutory_eft_bank_ack",
            "bankIntegrationSignoff_operator_confirmation",
            "EMP-518155_contractPending",
        )
        if g
    ]

    if not dry_run:
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    return {
        "status": "OK",
        "manifestPath": str(manifest_path),
        "priorSignoff": prior,
        "newSignoff": new_status,
        "remainingGaps": orch["remainingGaps"],
        "dryRun": dry_run,
    }


def _overall_status(phases: list[dict[str, Any]], signoff: dict[str, Any], bank_ack: dict[str, Any]) -> str:
    if any(p.get("status") == "FAILED" for p in phases):
        return "FAILED"
    if bank_ack.get("bankAck"):
        return "DRIVE_THROUGH_COMPLETE_BANK_ACK_CAPTURED"
    if signoff.get("newSignoff") == "SENTINEL_GBCC_OPS_DRIVE_THROUGH_ATTESTED":
        return "DRIVE_THROUGH_ATTESTED_PENDING_BANK_ACK"
    return "PARTIAL"


def _operator_actions(bank_ack: dict[str, Any], signoff: dict[str, Any]) -> list[str]:
    actions: list[str] = []
    if not bank_ack.get("bankAck"):
        actions.append(bank_ack.get("operatorAction", "Supply PAYROLL_STATUTORY_BANK_ACK and re-run"))
    for gap in signoff.get("remainingGaps") or []:
        if gap == "EMP-518155_contractPending":
            actions.append("Complete employment contract for EMP-518155")
        elif gap == "bankIntegrationSignoff_operator_confirmation":
            actions.append("Operator confirm bankIntegrationSignoff after bank ACK received")
    return actions


def drive_through(
    *,
    correlation_id: str,
    execution_path: Path,
    manifest_path: Path,
    dry_run: bool = False,
) -> dict[str, Any]:
    env_status = _load_env()
    token = os.environ.get("SENTINEL_BEARER") or os.environ.get("ARMING_BEARER_TOKEN") or ""

    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    run_dir = EVIDENCE_ROOT / f"drive-through-{correlation_id[:24]}"
    run_dir.mkdir(parents=True, exist_ok=True)

    phases = [
        _phase_sovereign_stack(),
        _phase_sentinel_gbcc_arming(run_dir),
        _phase_post_dispatch_verification(execution_path),
        _phase_bank_ack_capture(token=token),
    ]
    arming = next(p for p in phases if p.get("phase") == "sentinel-gbcc-ops-arming")
    bank_ack = next(p for p in phases if p.get("phase") == "statutory-bank-ack-capture")
    signoff = _advance_bank_integration_signoff(
        manifest_path,
        arming=arming,
        bank_ack=bank_ack,
        dry_run=dry_run,
    )

    from korenet_infrastructure.sovereign._evidence import load_hmac_key_from_env, seal_phase

    hmac_key = load_hmac_key_from_env()
    payload = {
        "runbookId": "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1",
        "correlationId": correlation_id,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "protocol": "omega777-eternal-sentinel-gbcc-ops-drive-through",
        "executedAt": _utcnow(),
        "envStatus": env_status,
        "phases": phases,
        "bankIntegrationSignoff": signoff,
        "overallStatus": _overall_status(phases, signoff, bank_ack),
        "operatorRemainingActions": _operator_actions(bank_ack, signoff),
    }
    sealed = seal_phase(hmac_key, run_dir, "sentinel-gbcc-ops-drive-through", payload)

    master = EVIDENCE_ROOT / "sentinel-gbcc-ops-drive-through-latest.json"
    customer = REPO / "evidence" / "payroll-statutory-remittance" / f"drive-through-{correlation_id[:8]}.json"
    customer.parent.mkdir(parents=True, exist_ok=True)
    if not dry_run:
        master.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
        customer.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")

    payload["evidencePaths"] = {
        "runDir": str(run_dir),
        "master": str(master),
        "customer": str(customer),
        "lickSignatureHex": sealed.get("lickSignatureHex"),
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Sentinel+GBCC+Ops statutory drive-through (verify only)")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", DEFAULT_CORRELATION))
    parser.add_argument("--execution", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    report = drive_through(
        correlation_id=args.correlation_id,
        execution_path=args.execution,
        manifest_path=args.manifest,
        dry_run=args.dry_run,
    )
    print(json.dumps(report, indent=2))
    return 1 if report.get("overallStatus") == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
