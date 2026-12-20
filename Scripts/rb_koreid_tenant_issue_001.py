#!/usr/bin/env python3
"""RB-KOREID-TENANT-ISSUE-001: issue the sovereign identity chain for ONE tenant.

Tenant-scoped counterpart to RB-KOREID-WORKFORCE-ISSUE-001. Idempotently mints a
single tenant entity's KoreID + chained biometric (KORE-BIO) + passport
(KORE-PASS) + eSIM sovereign device credential (KORE-ESIM) by delegating to
``Scripts/issue_fleet_koreids.py --issue-tenant``.

Fail-closed: refuses unless the runbook id and confirmation phrase match exactly,
and (for live issuance) refuses dev/volatile mode and requires production LICK +
Postgres configuration. DRY-RUN unless parameters carry {"execute": true}.

The eSIM minted here is a sovereign device credential — it does NOT provision a
carrier profile and never fabricates an ICCID / IMSI / MSISDN / activation code.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-KOREID-TENANT-ISSUE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))
ISSUANCE_SCRIPT = REPO_ROOT / "Scripts" / "issue_fleet_koreids.py"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "koreid.tenant.issuance",
                "timestampUtc": _utcnow(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": False,
                **extra,
            },
            indent=2,
        )
    )


def _truthy(value: object) -> bool:
    return value is True or str(value).strip().lower() in {"1", "true", "yes", "on"}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    try:
        parameters = json.loads(
            os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}") or "{}"
        )
    except json.JSONDecodeError as exc:
        _emit("FAILED", correlation_id, f"Invalid KORENET_RUNBOOK_PARAMETERS: {exc}")
        return 2
    if not isinstance(parameters, dict):
        _emit(
            "FAILED", correlation_id, "KORENET_RUNBOOK_PARAMETERS must be a JSON object"
        )
        return 2
    if runbook_id != RUNBOOK_ID:
        _emit("REJECTED", correlation_id, f"Runbook ID mismatch: {runbook_id!r}")
        return 3
    if phrase != EXPECTED_PHRASE:
        _emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 4
    if not ISSUANCE_SCRIPT.is_file():
        _emit("FAILED", correlation_id, f"Issuance script not found: {ISSUANCE_SCRIPT}")
        return 5

    tenant_slug = str(parameters.get("tenantSlug") or "").strip().lower()
    tenant_name = str(parameters.get("tenantName") or "").strip()
    tenant_email = str(parameters.get("tenantEmail") or "").strip()
    if not tenant_slug or not tenant_name:
        _emit(
            "REJECTED",
            correlation_id,
            "parameters.tenantSlug and parameters.tenantName are required",
        )
        return 6

    execute = _truthy(parameters.get("execute", False))
    env = dict(os.environ)
    if execute:
        if _truthy(env.get("KORENET_DEV_VOLATILE")) or _truthy(
            env.get("KOREID_ALLOW_DEV_KEY")
        ):
            _emit(
                "REJECTED",
                correlation_id,
                "Development or volatile KoreID mode is forbidden for live issuance",
            )
            return 7
        if not env.get("KORENET_SQL_CONNECTION_STRING"):
            _emit(
                "REJECTED",
                correlation_id,
                "KORENET_SQL_CONNECTION_STRING is required for durable issuance",
            )
            return 8
        if not any(
            env.get(name)
            for name in ("KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY")
        ):
            _emit(
                "REJECTED",
                correlation_id,
                "Production LICK signing configuration is required",
            )
            return 9

    command = [
        sys.executable,
        str(ISSUANCE_SCRIPT),
        "--issue-tenant",
        tenant_slug,
        tenant_name,
    ]
    if tenant_email:
        command.append(tenant_email)
    if not execute:
        command.append("--dry-run")
        env.setdefault(
            "KORENET_SCAFFOLD_DATA_DIR", "/tmp/korenet-koreid-dry-run/scaffold"
        )
        env.setdefault("KORENET_EVIDENCE_DIR", "/tmp/korenet-koreid-dry-run/evidence")

    proc = subprocess.run(
        command,
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )
    issuance_result = None
    if proc.returncode == 0:
        try:
            issuance_result = json.loads(proc.stdout)
        except json.JSONDecodeError:
            issuance_result = None
    issuance_summary = None
    if isinstance(issuance_result, dict):
        issuance_summary = {
            "issued": len(issuance_result.get("issued", [])),
            "skippedAlreadyActive": len(
                issuance_result.get("skipped_already_active", [])
            ),
            "biometricsIssued": len(issuance_result.get("biometrics_issued", [])),
            "passportsIssued": len(issuance_result.get("passports_issued", [])),
            "esimsIssued": len(issuance_result.get("esims_issued", [])),
        }
    _emit(
        "COMPLETED" if proc.returncode == 0 else "FAILED",
        correlation_id,
        (
            f"Tenant KoreID issuance completed for '{tenant_slug}'"
            if execute
            else f"Tenant KoreID dry-run completed for '{tenant_slug}'"
        ),
        mode="EXECUTE" if execute else "DRY_RUN",
        tenantSlug=tenant_slug,
        exitCode=proc.returncode,
        issuanceSummary=issuance_summary,
        issuanceResult=issuance_result,
        stdoutTail="" if issuance_result is not None else (proc.stdout or "")[-12000:],
        stderrTail=(proc.stderr or "")[-4000:],
    )
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
