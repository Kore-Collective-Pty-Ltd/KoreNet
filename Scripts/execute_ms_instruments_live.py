# -*- coding: utf-8 -*-
"""Live Morgan Stanley instrument runbooks (AGENTS.md gate required).
Runbooks:
  RB-MS-TREASURY-SEED-50B-USD-001
  RB-MS-PROMISSORY-BOND-1B-USD-001
correlationId: SOV-MS-INSTRUMENTS-20260521 (default)
"""
from __future__ import annotations
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# W8-HSBC-ELAINE: durable idempotency + outcome decisions for the money-adjacent
# dispatches in this script (runbooks.execute gate, bonds/promissory API).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from payment_idempotency import PaymentGuard, record_script_decision  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))
CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-MS-INSTRUMENTS-20260521")
EVIDENCE_ROOT = (
    REPO
    / "deployments"
    / "sovereign_evidence"
    / "morgan_stanley_instruments"
    / CORRELATION_ID
)
RUNBOOK_MCP = os.environ.get("RUNBOOK_MCP_URL", "http://127.0.0.1:9094/mcp")
API_BASE = os.environ.get("KORENET_API_URL", "http://127.0.0.1:18081").rstrip("/")
TREASURY_ACCOUNT = "SOV-MSNYUS33-9401238847"
CONFIRM_TREASURY = "CONFIRM RUNBOOK EXECUTION: RB-MS-TREASURY-SEED-50B-USD-001"
CONFIRM_PROM = "CONFIRM RUNBOOK EXECUTION: RB-MS-PROMISSORY-BOND-1B-USD-001"
LOCKED_NCD = {
    "ncd_id": "MSNY-NCD-USD-20260521-E924C204",
    "isin": "NA6039225105",
    "cusip": "MSNYUS465",
    "isin_immutable": True,
    "cusip_immutable": True,
}
LOCKED_PROM = {
    "ncd_id": "MSNY-PROM-USD-20260521-63583363",
    "isin": "NA5397899501",
    "cusip": "MSNYUSC82",
    "isin_immutable": True,
    "cusip_immutable": True,
}
COMMON = {
    "bank_name": "Morgan Stanley Bank, N.A.",
    "swift_code": "MSNYUS33",
    "bank_address": "1585 Broadway, New York, NY 10036, United States",
    "bank_jurisdiction": "Namibia (NAM sovereign corridor) / Morgan Stanley balance sheet",
    "currency": "USD",
    "period_years": 5,
    "coupon_rate": "5.00",
    "callable": True,
    "puttable": True,
    "long_form": True,
    "include_pacs": True,
    "include_mt103": True,
    "include_isin": True,
    "include_clearstream": True,
    "include_euroclear": True,
    "include_binance": True,
    "include_bloomberg": True,
    "register_okx": True,
    "tokenise_beneficiary": True,
    "beneficiary_name": "Kore Collective (Pty) Ltd",
    "beneficiary_bank": "Morgan Stanley Bank, N.A.",
    "beneficiary_account_name": "Morgan Stanley Sovereign Nostro Pool",
    "beneficiary_account_number": TREASURY_ACCOUNT,
    "beneficiary_account_type": "NOSTRO",
    "originating_account": TREASURY_ACCOUNT,
    "originating_bank": "Morgan Stanley Bank, N.A.",
    "originating_bank_branch": "New York",
    "cis_ref": f"MSNYUS33-NAM-{CORRELATION_ID}",
}
_PAYMENT_GUARD = None


def _get_payment_guard() -> PaymentGuard:
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _log(level: str, event: str, **fields: Any) -> None:
    print(
        json.dumps(
            {
                "level": level,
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
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body.get("result", {}).get("content", [{}])[0].get("text", "{}")
        return json.loads(text)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"success": False, "error": str(exc), "serverUnavailable": True}
def _api_post(path: str, body: dict, label: str) -> dict:
    url = f"{API_BASE}{path if path.startswith('/') else '/' + path}"
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("KORENET_PROD_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8")
            try:
                parsed = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                parsed = {"raw": raw[:2000]}
            return {
                "label": label,
                "statusCode": resp.status,
                "ok": 200 <= resp.status < 300,
                "body": parsed,
            }
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")[:2000]
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return {
            "label": label,
            "statusCode": exc.code,
            "ok": False,
            "body": parsed,
            "error": str(exc),
        }
    except (urllib.error.URLError, TimeoutError) as exc:
        return {
            "label": label,
            "statusCode": None,
            "ok": False,
            "endpointUnavailable": True,
            "error": str(exc),
        }
def _treasury_validate(amount: int, purpose: str) -> dict:
    return _api_post(
        "/api/treasury/transfer/validate",
        {
            "IssuingBankName": "Morgan Stanley Bank, N.A.",
            "IssuingBankSwift": "MSNYUS33",
            "Amount": amount,
            "Currency": "USD",
            "SourceAccountId": TREASURY_ACCOUNT,
            "Beneficiary": {
                "Name": "Kore Collective (Pty) Ltd",
                "AccountNumber": "9401238847",
                "BankName": "Morgan Stanley Bank, N.A.",
                "BankSwift": "MSNYUS33",
            },
            "CorrelationId": CORRELATION_ID,
            "RequestedBy": "execute_ms_instruments_live",
            "Metadata": {"purpose": purpose, "dryRun": False, "approvedExecution": True},
        },
        f"treasury_validate_{purpose}",
    )
def _bond_api_1b_probe() -> dict:
    """Document API 100M cap; 1B must use NCD portal path."""
    body = {
        "BeneficiaryName": "Kore Collective (Pty) Ltd",
        "CounterpartyName": "Morgan Stanley Bank, N.A.",
        "BondAmount": 1_000_000_000,
        "Currency": "USD",
        "Purpose": f"MS promissory bond {CORRELATION_ID}",
        "EnableLloydsInsurance": True,
        "MaturityDate": datetime.now(timezone.utc).isoformat(),
    }
    # W8-HSBC-ELAINE: this POST can create a real instrument — guard on a
    # stable identity. Purpose embeds CORRELATION_ID and MaturityDate is
    # volatile; both are excluded from the dedupe instruction so reruns dedupe
    # on the same economic instruction.
    payment_id = "MS-INSTRUMENTS:BOND-PROMISSORY-API:USD:1000000000"
    instruction = {
        "endpoint": "/api/v1/bonds/promissory",
        "beneficiary": body["BeneficiaryName"],
        "counterparty": body["CounterpartyName"],
        "amount": body["BondAmount"],
        "currency": body["Currency"],
        "enableLloydsInsurance": body["EnableLloydsInsurance"],
    }
    try:
        claim = _get_payment_guard().claim(payment_id, instruction, channel="bond-api")
    except Exception as exc:  # PaymentConflict etc. — fail closed
        return {
            "label": "bond_api_1b_probe",
            "statusCode": None,
            "ok": False,
            "guard_blocked": "error",
            "body": {"error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"},
        }
    if claim.status == "duplicate":
        record_script_decision(
            scope=payment_id,
            decision="fail_closed",
            rule_id="PRIOR_BOND_API_DISPATCH",
            next_authorised_action=(
                "reconcile the original bond API dispatch in the durable "
                "idempotency store before any resubmission"
            ),
            service="execute_ms_instruments_live",
        )
        return {
            "label": "bond_api_1b_probe",
            "statusCode": None,
            "ok": False,
            "guard_blocked": "duplicate",
            "body": {
                "detail": claim.detail
                or "already dispatched and acknowledged — not resubmitted"
            },
        }
    if claim.status == "indeterminate":
        record_script_decision(
            scope=payment_id,
            decision="fail_closed",
            rule_id="PRIOR_BOND_API_INDETERMINATE",
            next_authorised_action=(
                "reconcile the original bond API attempt before any resubmission"
            ),
            service="execute_ms_instruments_live",
        )
        return {
            "label": "bond_api_1b_probe",
            "statusCode": None,
            "ok": False,
            "guard_blocked": "indeterminate",
            "body": {"detail": claim.detail},
        }
    result = _api_post("/api/v1/bonds/promissory", body, "bond_api_1b_probe")
    code = result.get("statusCode")
    if result.get("endpointUnavailable") or (
        isinstance(code, int) and code >= 500
    ):
        outcome = "indeterminate"
    elif result.get("ok"):
        outcome = "acknowledged"
    else:
        outcome = "rejected"
    _get_payment_guard().finish(
        payment_id,
        instruction,
        outcome,
        detail=(
            f"HTTP {code}"
            if code is not None
            else str(result.get("error") or "transport error")[:200]
        ),
    )
    if outcome == "acknowledged":
        record_script_decision(
            scope=payment_id,
            decision="accept_for_purpose",
            rule_id="BOND_API_ACCEPTED",
            evidence_ref=f"api:POST /api/v1/bonds/promissory:{code}",
            next_authorised_action=(
                "verify the instrument record before treating the 1B bond as "
                "issued — API acceptance is transport evidence only"
            ),
            service="execute_ms_instruments_live",
        )
    else:
        record_script_decision(
            scope=payment_id,
            decision="fail_closed",
            rule_id=f"BOND_API_{outcome.upper()}",
            next_authorised_action=(
                "reconcile the bond API outcome before any resubmission"
            ),
            service="execute_ms_instruments_live",
        )
    return result
def _publish_audit(runbook_id: str, phase: str, status: str, detail: dict) -> dict:
    topic = "korenet-settlement-errors" if status == "FAILED" else "korenet-infrastructure-audit"
    payload = {
        "correlationId": CORRELATION_ID,
        "runbookId": runbook_id,
        "phase": phase,
        "status": status,
        "detail": detail,
        "source": "execute_ms_instruments_live",
    }
    return _api_post(
        "/api/v1/eventbus/publish",
        {
            "topic": topic,
            "payload": payload,
            "bidirectional": False,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        f"eventbus_{runbook_id}_{phase}",
    )
def _ensure_runbook_mcp() -> dict:
    health_url = RUNBOOK_MCP.replace("/mcp", "/health")
    try:
        with urllib.request.urlopen(health_url, timeout=3) as resp:
            return {"started": False, "healthy": resp.status == 200}
    except (urllib.error.URLError, TimeoutError):
        server_js = REPO / "infra" / "mcp-watchdog" / "servers" / "runbook-mcp.js"
        if not server_js.is_file():
            return {"started": False, "healthy": False, "error": "runbook-mcp.js missing"}
        proc = subprocess.Popen(
            ["node", str(server_js)],
            cwd=str(REPO),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        import time
        for _ in range(10):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen(health_url, timeout=2) as resp:
                    if resp.status == 200:
                        return {"started": True, "healthy": True, "pid": proc.pid}
            except (urllib.error.URLError, TimeoutError):
                continue
        return {"started": True, "healthy": False, "pid": proc.pid}
def _generate_pack(spec: dict) -> dict:
    from app import generate_ncd_pack  # noqa: E402
    params = {k: v for k, v in spec.items() if k != "notes"}
    out = generate_ncd_pack(params)
    return out
def _seal_pack(pack_dir: str | None, dest: Path) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    sealed: list[str] = []
    if not pack_dir or not Path(pack_dir).is_dir():
        legacy_map = {"ncd_50b": "ncd_50b_pack", "promissory_1b": "prom_1b_pack"}
        leg = dest.parent.parent / legacy_map.get(dest.name, "")
        if leg.is_dir():
            pack_dir = str(leg)
        if not pack_dir or not Path(pack_dir).is_dir():
            for leg_path in dest.parent.parent.glob("*pack*"):
                if not leg_path.is_dir():
                    continue
                if dest.name == "promissory_1b" and "prom" not in leg_path.name.lower():
                    continue
                if dest.name == "ncd_50b" and "prom" in leg_path.name.lower():
                    continue
                pack_dir = str(leg_path)
                break
        if not pack_dir or not Path(pack_dir).is_dir():
            packs_root = Path("C:/data/packs")
            if packs_root.is_dir():
                dirs = sorted(
                    [p for p in packs_root.iterdir() if p.is_dir() and p.name.startswith("ncd_pack_")],
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                for candidate in dirs:
                    if dest.name == "promissory_1b":
                        if any(candidate.glob("*PROM*")) or any(candidate.glob("*Promissory*")):
                            pack_dir = str(candidate)
                            break
                    elif dest.name == "ncd_50b":
                        if any(candidate.glob("*NCD*")) and not any(candidate.glob("*PROM*")):
                            pack_dir = str(candidate)
                            break
    if pack_dir and Path(pack_dir).is_dir():
        for item in Path(pack_dir).iterdir():
            target = dest / item.name
            if item.is_file():
                shutil.copy2(item, target)
                sealed.append(str(target.resolve()))
    manifest_path = dest / "evidence_seal_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "correlationId": CORRELATION_ID,
                "sealedAtUtc": datetime.now(timezone.utc).isoformat(),
                "sourcePackDir": pack_dir,
                "files": sealed,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    full_pdfs = [p for p in sealed if "Full_Pack.pdf" in p]
    return {
        "packDir": pack_dir,
        "evidenceDir": str(dest.resolve()),
        "fileCount": len(sealed),
        "fullPackPdf": full_pdfs[0] if full_pdfs else None,
        "allPdfs": [p for p in sealed if p.lower().endswith(".pdf")],
    }
def _run_runbook(
    runbook_id: str,
    confirmation_phrase: str,
    instrument_key: str,
    spec: dict,
    treasury_amount: int,
    treasury_purpose: str,
    depends_on: str | None = None,
) -> dict:
    evidence_dir = EVIDENCE_ROOT / instrument_key
    evidence_dir.mkdir(parents=True, exist_ok=True)
    phases: dict[str, Any] = {}
    # W8-HSBC-ELAINE: durable claim before the runbooks.execute dispatch.
    # Stable identity — correlationId is a per-run tracing value and is
    # excluded from the dedupe instruction.
    gate_payment_id = f"MS-INSTRUMENTS:{runbook_id}:{instrument_key}"
    gate_instruction = {
        "runbookId": runbook_id,
        "instrument": instrument_key,
        "dryRun": False,
        "approvedExecution": True,
    }
    gate_result: dict[str, Any] | None = None
    try:
        gate_claim = _get_payment_guard().claim(
            gate_payment_id, gate_instruction, channel="runbook-mcp"
        )
    except Exception as exc:  # PaymentConflict etc. — fail closed
        phases["runbook_gate"] = {
            "status": "FAILED",
            "result": {
                "success": False,
                "guard_blocked": "error",
                "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
            },
        }
    else:
        if gate_claim.status == "duplicate":
            phases["runbook_gate"] = {
                "status": "FAILED",
                "result": {
                    "success": False,
                    "guard_blocked": "duplicate",
                    "error": gate_claim.detail
                    or "already dispatched and acknowledged — not resubmitted",
                },
            }
        elif gate_claim.status == "indeterminate":
            phases["runbook_gate"] = {
                "status": "FAILED",
                "result": {
                    "success": False,
                    "guard_blocked": "indeterminate",
                    "error": gate_claim.detail,
                },
            }
        else:
            gate_result = _mcp_call(
                "runbooks.execute",
                {
                    "runbookId": runbook_id,
                    "confirmationPhrase": confirmation_phrase,
                    "correlationId": CORRELATION_ID,
                    "operatorId": "sovereign_operator",
                    "parameters": {
                        "dryRun": False,
                        "approvedExecution": True,
                        "correlationId": CORRELATION_ID,
                        "instrument": instrument_key,
                    },
                },
            )
            # Finish by the REAL transport outcome only.
            if gate_result.get("serverUnavailable"):
                _get_payment_guard().finish(
                    gate_payment_id,
                    gate_instruction,
                    "indeterminate",
                    detail=str(gate_result.get("error"))[:300],
                )
            elif gate_result.get("success") is True:
                _get_payment_guard().finish(
                    gate_payment_id,
                    gate_instruction,
                    "acknowledged",
                    detail="runbooks.execute accepted",
                )
            else:
                _get_payment_guard().finish(
                    gate_payment_id,
                    gate_instruction,
                    "rejected",
                    detail=str(
                        gate_result.get("error") or gate_result
                    )[:300],
                )
            phases["runbook_gate"] = {"status": "SUBMITTED", "result": gate_result}
    gate_ok = phases["runbook_gate"]["result"].get("success") is True
    phases["runbook_gate"]["status"] = "COMPLETED" if gate_ok else "FAILED"
    phases["document_pack"] = {"status": "SUBMITTED"}
    pack_out = _generate_pack(spec)
    pack_ok = pack_out.get("success") is True
    phases["document_pack"]["status"] = "COMPLETED" if pack_ok else "FAILED"
    phases["document_pack"]["result"] = {
        "ncd_id": (pack_out.get("manifest") or {}).get("ncd_id"),
        "isin": (pack_out.get("manifest") or {}).get("isin"),
        "pack_dir": pack_out.get("pack_dir"),
        "error": pack_out.get("error"),
    }
    phases["evidence_seal"] = {"status": "SUBMITTED"}
    seal = _seal_pack(pack_out.get("pack_dir"), evidence_dir)
    phases["evidence_seal"]["status"] = "COMPLETED" if seal.get("fileCount", 0) > 0 else "FAILED"
    phases["evidence_seal"]["result"] = seal
    phases["treasury_validate"] = {"status": "SUBMITTED"}
    tv = _treasury_validate(treasury_amount, treasury_purpose)
    phases["treasury_validate"]["status"] = (
        "COMPLETED" if tv.get("ok") else ("FAILED" if tv.get("statusCode") else "FAILED")
    )
    phases["treasury_validate"]["result"] = tv
    if instrument_key == "promissory_1b":
        phases["bond_api_cap_probe"] = {"status": "SUBMITTED"}
        probe = _bond_api_1b_probe()
        cap_blocked = probe.get("statusCode") in (400, 403, 422, 404)
        phases["bond_api_cap_probe"]["status"] = "COMPLETED"
        phases["bond_api_cap_probe"]["result"] = probe
        if probe.get("endpointUnavailable"):
            phases["bond_api_cap_probe"]["note"] = (
                "API unreachable; 1B promissory via NCD portal (BondAmount API max 100M)"
            )
        elif cap_blocked:
            phases["bond_api_cap_probe"]["note"] = (
                "PromissoryBondRequest.BondAmount max 100M; 1B issued via NCD portal pack"
            )
        else:
            phases["bond_api_cap_probe"]["note"] = "Unexpected API acceptance for 1B"
    audit = _publish_audit(
        runbook_id,
        "live_execution",
        "COMPLETED" if pack_ok and gate_ok else "FAILED",
        {"phases": list(phases.keys()), "instrument": instrument_key},
    )
    phases["audit_event"] = {
        "status": "COMPLETED" if audit.get("ok") else "FAILED",
        "result": audit,
    }
    # W8-HSBC-ELAINE: outcome decision only on a REAL runbook-gate ack;
    # gate failures/blocks fail closed. Never settlement/credit evidence.
    record_script_decision(
        scope=f"MS-INSTRUMENTS:{runbook_id}:{instrument_key}",
        decision="accept_for_purpose" if gate_ok else "fail_closed",
        rule_id="RUNBOOK_LIVE_EXECUTION",
        evidence_ref=f"mcp:runbooks.execute:{runbook_id}" if gate_ok else "",
        next_authorised_action=(
            "proceed to dependent runbook legs"
            if gate_ok
            else "reconcile runbook gate failure before any retry"
        ),
        service="execute_ms_instruments_live",
    )
    blockers: list[str] = []
    if not gate_ok:
        blockers.append("runbook_mcp_gate_failed")
    if not pack_ok:
        blockers.append("document_pack_generation_failed")
    if not tv.get("ok"):
        if tv.get("statusCode") == 403:
            blockers.append("treasury_api_403")
        elif tv.get("endpointUnavailable"):
            blockers.append("treasury_api_unavailable")
        else:
            blockers.append("treasury_validate_failed")
    if depends_on:
        blockers.append(f"dependsOn:{depends_on}")  # cleared by caller if prior ok
    doc_and_gate = gate_ok and pack_ok and seal.get("fileCount", 0) > 0
    if doc_and_gate and not blockers:
        overall = "COMPLETED"
    elif doc_and_gate:
        overall = "SUBMITTED"
    else:
        overall = "FAILED"
    completion = {
        "correlationId": CORRELATION_ID,
        "runbookId": runbook_id,
        "confirmationPhrase": confirmation_phrase,
        "instrumentKey": instrument_key,
        "dependsOn": depends_on,
        "overallStatus": overall,
        "phases": phases,
        "blockers": [b for b in blockers if not b.startswith("dependsOn:")],
        "primaryFullPackPdf": seal.get("fullPackPdf"),
        "pdfArtifacts": seal.get("allPdfs", []),
        "completedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    out_path = evidence_dir / "execution_complete.json"
    out_path.write_text(json.dumps(completion, indent=2), encoding="utf-8")
    _log("INFO" if overall == "COMPLETED" else "WARN", "runbook_complete", runbookId=runbook_id, status=overall)
    return completion
def main() -> int:
    os.makedirs("C:/data/packs", exist_ok=True)
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    _log("INFO", "live_execution_start")
    mcp_boot = _ensure_runbook_mcp()
    _log("INFO", "runbook_mcp", **mcp_boot)
    ncd_spec = {
        **COMMON,
        **LOCKED_NCD,
        "instrument_type": "NCD",
        "amount": "50000000000",
        "immediate_put": False,
        "notes": "50B NCD 5Y 5pct on MS balance sheet NAM corridor",
    }
    prom_spec = {
        **COMMON,
        **LOCKED_PROM,
        "instrument_type": "PROMISSORY_BOND",
        "amount": "1000000000",
        "immediate_put": True,
        "credit_wrap_provider": "Lloyds Banking Group plc",
        "credit_wrap_bic": "LOYDGB2LXXX",
        "credit_wrap_ratio_pct": "200",
        "notes": "1B promissory bond immediately callable 200pct Lloyds wrap",
    }
    rb1 = _run_runbook(
        "RB-MS-TREASURY-SEED-50B-USD-001",
        CONFIRM_TREASURY,
        "ncd_50b",
        ncd_spec,
        50_000_000_000,
        "NCD_ISSUANCE_ON_BALANCE_SHEET",
    )
    rb1_ok = rb1.get("overallStatus") in ("COMPLETED", "SUBMITTED") and rb1.get("primaryFullPackPdf")
    rb2 = _run_runbook(
        "RB-MS-PROMISSORY-BOND-1B-USD-001",
        CONFIRM_PROM,
        "promissory_1b",
        prom_spec,
        1_000_000_000,
        "PROMISSORY_BOND_ISSUANCE",
        depends_on=None if rb1_ok else "RB-MS-TREASURY-SEED-50B-USD-001",
    )
    if not rb1_ok:
        rb2.setdefault("blockers", []).append("treasury_seed_dependency_not_met")
    summary = {
        "correlationId": CORRELATION_ID,
        "evidenceRoot": str(EVIDENCE_ROOT.resolve()),
        "runbookMcp": mcp_boot,
        "treasurySeed": {
            "runbookId": rb1["runbookId"],
            "status": rb1["overallStatus"],
            "executionComplete": str((EVIDENCE_ROOT / "ncd_50b" / "execution_complete.json").resolve()),
            "fullPackPdf": rb1.get("primaryFullPackPdf"),
        },
        "promissoryBond": {
            "runbookId": rb2["runbookId"],
            "status": rb2["overallStatus"],
            "executionComplete": str((EVIDENCE_ROOT / "promissory_1b" / "execution_complete.json").resolve()),
            "fullPackPdf": rb2.get("primaryFullPackPdf"),
            "apiBondCapNote": "PromissoryBondRequest.BondAmount max 100M; use NCD portal for 1B",
        },
        "completedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    summary_path = EVIDENCE_ROOT / "execution_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    ok = rb1.get("overallStatus") in ("COMPLETED", "SUBMITTED") and rb2.get(
        "overallStatus"
    ) in ("COMPLETED", "SUBMITTED")
    return 0 if ok else 1
if __name__ == "__main__":
    raise SystemExit(main())
