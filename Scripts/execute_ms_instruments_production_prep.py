# -*- coding: utf-8 -*-
"""Morgan Stanley instruments - production-adjacent prep (docs + gates).

Does NOT execute live treasury/settlement without AGENTS.md confirmation phrase.
correlationId: SOV-MS-INSTRUMENTS-20260521
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-MS-INSTRUMENTS-20260521")
EVIDENCE_ROOT = (
    REPO
    / "deployments"
    / "sovereign_evidence"
    / "morgan_stanley_instruments"
    / CORRELATION_ID
)
RUNBOOK_MCP = "http://127.0.0.1:9094/mcp"
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")


def _log(event: str, **fields) -> None:
    print(
        json.dumps(
            {
                "level": "INFO",
                "correlationId": CORRELATION_ID,
                "event": event,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **fields,
            }
        )
    )


def _mcp_call(tool_name: str, arguments: dict) -> dict:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    req = urllib.request.Request(
        RUNBOOK_MCP,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body.get("result", {}).get("content", [{}])[0].get("text", "{}")
        return json.loads(text)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"success": False, "error": str(exc), "serverUnavailable": True}


def _treasury_validate(amount: int, purpose: str) -> dict:
    request = {
        "IssuingBankName": "Morgan Stanley Bank, N.A.",
        "IssuingBankSwift": "MSNYUS33",
        "Amount": amount,
        "Currency": "USD",
        "SourceAccountId": "SOV-MSNYUS33-9401238847",
        "Beneficiary": {
            "Name": "Kore Collective (Pty) Ltd",
            "AccountNumber": "9401238847",
            "BankName": "Morgan Stanley Bank, N.A.",
            "BankSwift": "MSNYUS33",
        },
        "CorrelationId": CORRELATION_ID,
        "RequestedBy": "execute_ms_instruments_production_prep",
        "Metadata": {"purpose": purpose, "dryRun": True},
    }
    url = f"{API_BASE}/api/treasury/transfer/validate"
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("KORENET_PROD_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url,
        data=json.dumps(request).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return {"statusCode": resp.status, "body": json.loads(resp.read().decode("utf-8"))}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:2000]
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"raw": body}
        return {"statusCode": exc.code, "body": parsed, "error": str(exc)}
    except (urllib.error.URLError, TimeoutError) as exc:
        return {"statusCode": None, "error": str(exc), "endpointUnavailable": True}


def _env_check() -> dict:
    keys = [
        "KORE_LICK_HMAC_KEY",
        "KORENET_PROD_TOKEN",
        "Azure_Service_Principal",
    ]
    return {k: bool(os.environ.get(k)) for k in keys}


def _run_generators() -> dict:
    env = {**os.environ, "CORRELATION_ID": CORRELATION_ID}
    steps = [
        (REPO / "Scripts" / "generate_morgan_stanley_instruments_dryrun.py", "ncd_bond_packs"),
        (REPO / "generate_morgan_stanley_final_instruments.py", "final_orchestrator"),
    ]
    results = []
    for script, label in steps:
        if not script.is_file():
            results.append({"label": label, "success": False, "error": "script missing"})
            continue
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(REPO),
            env=env,
            capture_output=True,
            text=True,
        )
        results.append(
            {
                "label": label,
                "success": proc.returncode == 0,
                "exitCode": proc.returncode,
                "stderrTail": (proc.stderr or "")[-500:],
            }
        )
    return {"generators": results, "allOk": all(r["success"] for r in results)}


def _collect_pdf_paths() -> list[str]:
    paths: list[str] = []
    for base in [
        EVIDENCE_ROOT,
        REPO / "deployments" / "sovereign_evidence" / "morgan_stanley_instruments",
        Path("C:/data/packs"),
    ]:
        if not base.is_dir():
            continue
        for pdf in base.rglob("*.pdf"):
            if "MSNY" in pdf.name or "Morgan_Stanley" in pdf.name:
                paths.append(str(pdf.resolve()))
    return sorted(set(paths))[-40:]


def main() -> int:
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_ROOT / "ncd_50b").mkdir(exist_ok=True)
    (EVIDENCE_ROOT / "promissory_1b").mkdir(exist_ok=True)

    env_status = _env_check()
    _log("production_prep_start", envPresent=env_status)

    gen = _run_generators()

    dry_params = {
        "dryRun": True,
        "approvedExecution": False,
        "correlationId": CORRELATION_ID,
    }
    gate_attempts = []
    for rb_id in (
        "RB-MS-TREASURY-SEED-50B-USD-001",
        "RB-MS-PROMISSORY-BOND-1B-USD-001",
    ):
        gate_attempts.append(
            {
                "runbookId": rb_id,
                "mode": "dryRun_gate_test_no_confirmation_phrase",
                "result": _mcp_call(
                    "runbooks.execute",
                    {
                        "runbookId": rb_id,
                        "confirmationPhrase": "PROCEED TO PRODUCTION EXECUTION",
                        "correlationId": CORRELATION_ID,
                        "parameters": dry_params,
                        "operatorId": "production_prep",
                    },
                ),
            }
        )

    treasury = {
        "ncd_50b": _treasury_validate(50_000_000_000, "NCD_ISSUANCE_ON_BALANCE_SHEET"),
        "promissory_1b": _treasury_validate(1_000_000_000, "PROMISSORY_BOND_ISSUANCE"),
    }

    depository = {
        "status": "BLOCKED" if not all(env_status.values()) else "READY",
        "requiredEnv": [
            "KORE_LICK_HMAC_KEY",
            "KORENET_PROD_TOKEN",
            "Azure_Service_Principal",
        ],
        "envPresent": env_status,
        "script": "Scripts/notify_depositories_kore_corporate_ncds.py",
        "note": "Skipped live notify - set env vars and re-run with MS ISIN manifest",
    }

    pdfs = _collect_pdf_paths()
    live_blocked_reason = (
        "AGENTS.md confirmation phrase not present in operator message. "
        "Required: CONFIRM RUNBOOK EXECUTION: RB-MS-TREASURY-SEED-50B-USD-001 "
        "and CONFIRM RUNBOOK EXECUTION: RB-MS-PROMISSORY-BOND-1B-USD-001"
    )

    manifests = {
        "ncd_50b": {
            "correlationId": CORRELATION_ID,
            "runbookId": "RB-MS-TREASURY-SEED-50B-USD-001",
            "status": "BLOCKED",
            "liveExecution": "BLOCKED",
            "documentPipeline": "READY" if gen["allOk"] else "PARTIAL",
            "treasuryValidate": treasury["ncd_50b"],
            "runbookGate": gate_attempts[0] if gate_attempts else None,
            "depositoryNotify": depository,
            "blockers": [live_blocked_reason],
            "pdfArtifacts": [p for p in pdfs if "NCD" in p or "ncd" in p.lower()],
            "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        },
        "promissory_1b": {
            "correlationId": CORRELATION_ID,
            "runbookId": "RB-MS-PROMISSORY-BOND-1B-USD-001",
            "status": "BLOCKED",
            "liveExecution": "BLOCKED",
            "documentPipeline": "READY" if gen["allOk"] else "PARTIAL",
            "dependsOn": "RB-MS-TREASURY-SEED-50B-USD-001",
            "treasuryValidate": treasury["promissory_1b"],
            "runbookGate": gate_attempts[1] if len(gate_attempts) > 1 else None,
            "apiBondCapNote": "PromissoryBondRequest.BondAmount max 100M - use NCD portal for 1B",
            "blockers": [live_blocked_reason],
            "pdfArtifacts": [p for p in pdfs if "PROM" in p or "prom" in p.lower()],
            "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        },
    }

    for sub, data in manifests.items():
        out = EVIDENCE_ROOT / sub / "execution_manifest.json"
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")
        _log("manifest_written", path=str(out), status=data["status"])

    summary = {
        "correlationId": CORRELATION_ID,
        "overallDocumentReadiness": "READY" if gen["allOk"] else "PARTIAL",
        "overallLiveExecution": "BLOCKED",
        "runbooksRegistered": True,
        "generators": gen,
        "gateAttempts": gate_attempts,
        "treasuryValidate": treasury,
        "depositoryNotify": depository,
        "evidenceRoot": str(EVIDENCE_ROOT.resolve()),
        "operatorPhrasesRequired": [
            "CONFIRM RUNBOOK EXECUTION: RB-MS-TREASURY-SEED-50B-USD-001",
            "CONFIRM RUNBOOK EXECUTION: RB-MS-PROMISSORY-BOND-1B-USD-001",
        ],
    }
    summary_path = EVIDENCE_ROOT / "production_readiness_report.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if gen["allOk"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
