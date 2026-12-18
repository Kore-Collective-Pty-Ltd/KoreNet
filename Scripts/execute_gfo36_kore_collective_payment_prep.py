# -*- coding: utf-8 -*-
"""GFO-36 Kore Collective payment batch - dry-run prep only (no live dispatch).

correlationId: SOV-GFO36-KORE-COLLECTIVE-20260521
Evidence: deployments/sovereign_evidence/payment_prep_GFO36_20260521/

Does NOT execute treasury/transfer or CitiConnect without AGENTS.md confirmation phrase.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
CORRELATION_ID = os.environ.get(
    "CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521"
)
EVIDENCE_ROOT = (
    REPO
    / "deployments"
    / "sovereign_evidence"
    / "payment_prep_GFO36_20260521"
)
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
RUNBOOK_MCP = os.environ.get("RUNBOOK_MCP_URL", "http://127.0.0.1:9094/mcp")
TODAY_UTC = datetime.now(timezone.utc).date().isoformat()
SENDER_PAYS_FEE_BEARER = "OUR"

KORE_COLLECTIVE_REF = "Kore Collective"
PURPOSE_ATTORNEY = "SOV-KC-ATTORNEY-DISB"
PURPOSE_LEGAL_TRUST = "SOV-KC-LEGAL-TRUST-IOLTA"

# Canonical Citibank NY treasury operational (config/accounts/citibank.yaml + appsettings)
CITI_SOURCE = {
    "accountId": "CITIUS33-TREASURY-OPERATIONAL",
    "sovereignAccountId": "SOV-CITIUS33-USD-TREASURY",
    "bank": "Citibank, N.A.",
    "swift": "CITIUS33",
    "routing": "021000089",
    "hostAccountNumber": "1095827401",
    "holder": "Kore Collective - Citibank USD Treasury",
    "edgeNodeId": "edge-citibank-ny-eastus",
}

JPM_SOURCE = {
    "vaultId": "JPM-KORE-COLLECTIVE-TREASURY-VAULT",
    "accountId": "JPM-KORE-COLLECTIVE-TREASURY",
    "bank": "JPMorgan Chase Bank, N.A.",
    "swift": "CHASUS33",
    "routing": "021000021",
    "holder": "Kore Collective Treasury Account",
}

PAYMENTS: list[dict[str, Any]] = [
    {
        "key": "pappas_1b",
        "label": "E. Pappas Attorney at Law - USD 1B",
        "amount": 1_000_000_000.00,
        "currency": "USD",
        "runbookId": "RB-CITI-PAPPAS-1B-USD-GFO36-T0",
        "scriptPath": "Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py",
        "preflightScript": "Scripts/citibank/preflight_citibank_pacs008_1b_elaine_papa.py",
        "approvalScript": "Scripts/citibank/approve_citibank_pacs008_1b_elaine_papa.py",
        "purposeCode": PURPOSE_ATTORNEY,
        "gfoProtocol": "GFO-36",
        "settlement": "T+0",
        "rail": "PACS008_FEDWIRE",
        "source": CITI_SOURCE,
        "beneficiary": {
            "name": "Elaine D Papa Attorney at Law",
            "bank": "Beneficiary bank (env: ELAINE_D_PAPA_ATTORNEY_BIC)",
            "accountEnv": "ELAINE_D_PAPA_ATTORNEY_ACCOUNT",
            "bicEnv": "ELAINE_D_PAPA_ATTORNEY_BIC",
            "abaEnv": "ELAINE_D_PAPA_ATTORNEY_ABA",
            "readmeAccountHint": "6877035346",
        },
        "referenceLine": f"{KORE_COLLECTIVE_REF} - Attorney disbursement GFO-36 T+0",
    },
    {
        "key": "mlg_wf_10m",
        "label": "Media Law Group IOLTA - USD 10M @ Wells Fargo",
        "amount": 10_000_000.00,
        "currency": "USD",
        "runbookId": "RB-CITI-MLG-WF-10M-USD-GFO36-T0",
        "scriptPath": "execute_wf_10m_dual_ach_media_law_infinite_power.py",
        "purposeCode": PURPOSE_LEGAL_TRUST,
        "gfoProtocol": "GFO-36",
        "settlement": "T+0",
        "rail": "FEDWIRE",
        "source": CITI_SOURCE,
        "beneficiary": {
            "name": "Media Law Group IOLTA Account",
            "bank": "Wells Fargo Bank, N.A.",
            "swift": "WFBIUS6S",
            "routing": "121000248",
            "account": "2861998850",
            "attention": "Laura Ann Lavi, Esq.",
        },
        "referenceLine": f"{KORE_COLLECTIVE_REF} - MLG IOLTA WF GFO-36 T+0",
    },
    {
        "key": "mlg_bofa_10m",
        "label": "Media Law Group IOLTA - USD 10M @ Bank of America",
        "amount": 10_000_000.00,
        "currency": "USD",
        "runbookId": "RB-CITI-MLG-BOFA-10M-USD-GFO36-T0",
        "scriptPath": "rerun_18_payments_gfo_777_full_t0.py",
        "purposeCode": PURPOSE_LEGAL_TRUST,
        "gfoProtocol": "GFO-36",
        "settlement": "T+0",
        "rail": "BOFA_FEDWIRE",
        "source": CITI_SOURCE,
        "beneficiary": {
            "name": "Media Law Group IOLTA Account",
            "bank": "Bank of America, N.A.",
            "swift": "BOFAUS3N",
            "routing": "026009593",
            "account": "138135116634",
            "altAccountFromRerun": "334067891245",
            "attention": "Laura Ann Lavi, Esq.",
        },
        "referenceLine": f"{KORE_COLLECTIVE_REF} - MLG IOLTA BoA GFO-36 T+0",
    },
    {
        "key": "groth_600m",
        "label": "Groth Attorneys (Groth Law Firm IOLTA) - USD 600M @ JPM",
        "amount": 600_000_000.00,
        "currency": "USD",
        "runbookId": "RB-JPM-GROTH-600M-USD-GFO36-T0",
        "scriptPath": "execute_jpm_groth_iolta_600m_usd_final_pack_t0.py",
        "packGenerator": "generate_groth_iolta_600m_final_pack.py",
        "purposeCode": PURPOSE_ATTORNEY,
        "gfoProtocol": "GFO-36",
        "settlement": "T+0",
        "rail": "FEDWIRE",
        "sovereignStackOverride": True,
        "source": JPM_SOURCE,
        "beneficiary": {
            "name": "Groth Law Firm, Ltd.",
            "bank": "JPMorgan Chase Bank, N.A.",
            "swift": "CHASUS33",
            "routing": "021000021",
            "account": "755201590",
            "address": "Suite 304, 8525 Edinbrook Crossing, Brooklyn Park, MN 55443",
            "forBenefitOf": "Urbyasa - Mr. Jesus Mercado",
        },
        "referenceLine": f"{KORE_COLLECTIVE_REF} - Groth IOLTA escrow GFO-36 T+0 sovereign override",
    },
]


def _log(event: str, **fields: Any) -> None:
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


def _treasury_validate(payment: dict[str, Any]) -> dict[str, Any]:
    src = payment["source"]
    ben = payment["beneficiary"]
    ben_account = ben.get("account") or os.environ.get(ben.get("accountEnv", ""), "")
    request = {
        "IssuingBankName": src["bank"],
        "IssuingBankSwift": src["swift"],
        "Amount": payment["amount"],
        "Currency": payment["currency"],
        "SourceAccountId": src.get("sovereignAccountId") or src.get("accountId"),
        "Beneficiary": {
            "Name": ben["name"],
            "AccountNumber": ben_account or "REDACTED_PENDING_ENV",
            "BankName": ben.get("bank", ben.get("bank", "")),
            "BankSwift": ben.get("swift", ""),
        },
        "CorrelationId": CORRELATION_ID,
        "RequestedBy": "execute_gfo36_kore_collective_payment_prep",
        "Metadata": {
            "purposeCode": payment["purposeCode"],
            "reference": payment["referenceLine"],
            "runbookId": payment["runbookId"],
            "gfoProtocol": payment["gfoProtocol"],
            "dryRun": True,
            "paymentKey": payment["key"],
        },
        "ReferenceLine": payment["referenceLine"],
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
            return {
                "statusCode": resp.status,
                "body": json.loads(resp.read().decode("utf-8")),
            }
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:2000]
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"raw": body}
        return {"statusCode": exc.code, "body": parsed, "error": str(exc)}
    except (urllib.error.URLError, TimeoutError) as exc:
        return {"statusCode": None, "error": str(exc), "endpointUnavailable": True}


def _write_swift_templates(out_dir: Path, payment: dict[str, Any]) -> list[str]:
    """Local SWIFT template stubs for dry-run evidence (no bank dispatch)."""
    uetr = uuid.uuid4().hex
    trn = f"PREP-{payment['key'].upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    execution_date = payment.get("executionDate", TODAY_UTC)
    value_date = payment.get("valueDate", TODAY_UTC)
    value_date_mt103 = value_date.replace("-", "")[2:]
    fee_bearer = payment.get("feeBearer", SENDER_PAYS_FEE_BEARER)
    amount_field = f"{payment['currency']}{payment['amount']:,.2f}".replace(",", "")
    src = payment["source"]
    ben = payment["beneficiary"]
    ben_acct = ben.get("account") or f"<{ben.get('accountEnv', 'BENEFICIARY_ACCOUNT')}>"

    mt103 = f""":20:{trn}
:23B:CRED
:32A:{value_date_mt103}{payment['currency']}{int(payment['amount'])},00
:50K:/{src.get('hostAccountNumber', src.get('accountId'))}
{src['holder']}
:52A:{src['swift']}
:57A:{ben.get('swift', 'BENEFICIARY_SWIFT')}
:59:/{ben_acct}
{ben['name']}
:70:/KORE/{CORRELATION_ID}/{payment['purposeCode']}
:71A:{fee_bearer}
:72:/GFO36/T+0/{KORE_COLLECTIVE_REF}
:121:{uetr}
"""
    pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{trn}</MsgId>
            <CreDtTm>{datetime.now(timezone.utc).isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
            <SttlmInf><SttlmMtd>INDA</SttlmMtd><SttlmDt>{value_date}</SttlmDt></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId><EndToEndId>{trn}</EndToEndId><UETR>{uetr}</UETR></PmtId>
      <IntrBkSttlmAmt Ccy="{payment['currency']}">{payment['amount']:.2f}</IntrBkSttlmAmt>
            <IntrBkSttlmDt>{execution_date}</IntrBkSttlmDt>
            <ChrgBr>DEBT</ChrgBr>
      <Dbtr><Nm>{src['holder']}</Nm></Dbtr>
      <DbtrAcct><Id><Othr><Id>{src.get('hostAccountNumber', '')}</Id></Othr></Id></DbtrAcct>
      <Cdtr><Nm>{ben['name']}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{ben_acct}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>{payment['referenceLine']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
"""
    written = []
    for name, content in (("MT103_TEMPLATE.txt", mt103), ("PACS008_TEMPLATE.xml", pacs008)):
        path = out_dir / name
        path.write_text(content, encoding="utf-8")
        written.append(str(path))
    summary = {
        "correlationId": CORRELATION_ID,
        "uetr": uetr,
        "trn": trn,
        "valueDate": value_date,
        "executionDate": execution_date,
        "feeBearer": fee_bearer,
        "purposeCode": payment["purposeCode"],
        "reference": payment["referenceLine"],
        "dryRun": True,
        "dispatchAttempted": False,
    }
    summary_path = out_dir / "execution_summary_prep.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    written.append(str(summary_path))
    return written


def _run_subprocess(cmd: list[str], cwd: Path) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=600,
            env={**os.environ, "CORRELATION_ID": CORRELATION_ID},
        )
        return {
            "exitCode": proc.returncode,
            "stdoutTail": (proc.stdout or "")[-2000:],
            "stderrTail": (proc.stderr or "")[-1000:],
        }
    except subprocess.TimeoutExpired:
        return {"exitCode": -1, "error": "timeout"}
    except OSError as exc:
        return {"exitCode": -1, "error": str(exc)}


def _assess_blockers(payment: dict[str, Any], validate: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    if validate.get("endpointUnavailable"):
        blockers.append("API: POST /api/treasury/transfer/validate unreachable")
    elif validate.get("statusCode") not in (200, 201):
        blockers.append(
            f"API validate HTTP {validate.get('statusCode')}: "
            f"{str(validate.get('body', validate.get('error')))[:200]}"
        )
    ben = payment["beneficiary"]
    if ben.get("accountEnv") and not os.environ.get(ben["accountEnv"]):
        blockers.append(
            f"Beneficiary KYC/SSI: set {ben['accountEnv']} (and related BIC/ABA env) before live run"
        )
    script = REPO / payment.get("scriptPath", "")
    if payment.get("scriptPath") and not script.is_file():
        blockers.append(f"Script missing on branch: {payment['scriptPath']}")
    if payment["amount"] >= 100_000_000:
        blockers.append(
            "Treasury capacity: confirm sovereign stack balance and corridor limits for amount tier"
        )
    if payment["key"] == "groth_600m":
        blockers.append(
            "Sovereign override: requires full stack + override policy sign-off before execute"
        )
    if payment["key"] == "pappas_1b":
        blockers.append(
            "Citi operator approval HMAC required (approve_citibank_pacs008_1b_elaine_papa.py)"
        )
    if payment["key"] in ("mlg_wf_10m", "mlg_bofa_10m"):
        blockers.append(
            "Script rail mismatch: listed execute scripts default to WF/BoA sources; "
            "re-point to Citibank treasury operational (1095827401) before live run"
        )
    return blockers


def main() -> int:
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    _log("prep_start", evidenceRoot=str(EVIDENCE_ROOT))

    batch: dict[str, Any] = {
        "correlationId": CORRELATION_ID,
        "preparedAt": datetime.now(timezone.utc).isoformat(),
        "mode": "DRY_RUN_PREP_ONLY",
        "liveExecution": False,
        "confirmationGate": "CONFIRM RUNBOOK EXECUTION: <runbookId>",
        "payments": [],
        "operatorCommandsAfterConfirm": [],
    }

    py = sys.executable
    for payment in PAYMENTS:
        pay_dir = EVIDENCE_ROOT / payment["key"]
        pay_dir.mkdir(parents=True, exist_ok=True)
        validate = _treasury_validate(payment)
        artifacts = _write_swift_templates(pay_dir, payment)
        blockers = _assess_blockers(payment, validate)

        preflight_result: dict[str, Any] | None = None
        if payment.get("preflightScript"):
            pf = REPO / payment["preflightScript"]
            if pf.is_file():
                preflight_result = _run_subprocess([py, str(pf)], REPO)
                if preflight_result.get("exitCode") != 0:
                    blockers.append("Citibank preflight did not pass (see preflight stdout)")

        params = {
            "correlationId": CORRELATION_ID,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "valueDate": TODAY_UTC,
            "executionDate": TODAY_UTC,
            "feeBearer": SENDER_PAYS_FEE_BEARER,
            "senderPaysFees": True,
            "purposeCode": payment["purposeCode"],
            "referenceLine": payment["referenceLine"],
            "gfoProtocol": payment["gfoProtocol"],
            "settlement": payment["settlement"],
            "rail": payment["rail"],
            "source": payment["source"],
            "beneficiary": {
                k: v
                for k, v in payment["beneficiary"].items()
                if not k.endswith("Env")
            },
            "koreCollectiveRef": KORE_COLLECTIVE_REF,
        }
        if payment.get("sovereignStackOverride"):
            params["sovereignStackOverride"] = True

        status = "READY" if not blockers else "BLOCKED"
        entry = {
            "paymentKey": payment["key"],
            "label": payment["label"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "runbookId": payment["runbookId"],
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {payment['runbookId']}",
            "parameters": params,
            "treasuryValidate": validate,
            "artifacts": artifacts,
            "preflight": preflight_result,
            "blockers": blockers,
            "status": status,
        }
        batch["payments"].append(entry)

        script = payment.get("scriptPath", "")
        batch["operatorCommandsAfterConfirm"].append(
            {
                "runbookId": payment["runbookId"],
                "mcpExecute": (
                    f'runbooks.execute(runbookId="{payment["runbookId"]}", '
                    f'confirmationPhrase="CONFIRM RUNBOOK EXECUTION: {payment["runbookId"]}", '
                    f'correlationId="{CORRELATION_ID}", parameters=<see {payment["key"]}/parameters.json>)'
                ),
                "shellAfterConfirm": (
                    f"# After confirmation only:\n"
                    f"export CORRELATION_ID={CORRELATION_ID}\n"
                    f"python {script}"
                    if script
                    else None
                ),
            }
        )
        (pay_dir / "parameters.json").write_text(
            json.dumps(params, indent=2), encoding="utf-8"
        )
        (pay_dir / "treasury_validate.json").write_text(
            json.dumps(validate, indent=2), encoding="utf-8"
        )
        (pay_dir / "PREP_STATUS.json").write_text(
            json.dumps(
                {"status": status, "blockers": blockers, "runbookId": payment["runbookId"]},
                indent=2,
            ),
            encoding="utf-8",
        )

    index_path = EVIDENCE_ROOT / "PREP_INDEX.json"
    index_path.write_text(json.dumps(batch, indent=2), encoding="utf-8")

    md_lines = [
        "# GFO-36 Kore Collective Payment Prep",
        "",
        f"**correlationId:** `{CORRELATION_ID}`",
        "",
        "**Mode:** DRY-RUN - no live fund movement",
        "",
        "| Payment | Amount | Status | runbookId |",
        "|---------|--------|--------|-----------|",
    ]
    for p in batch["payments"]:
        md_lines.append(
            f"| {p['label']} | {p['currency']} {p['amount']:,.0f} | **{p['status']}** | `{p['runbookId']}` |"
        )
    md_lines.extend(
        [
            "",
            "## Confirmation gate",
            "",
            "Operator must send the exact phrase per payment:",
            "",
            "```",
            "CONFIRM RUNBOOK EXECUTION: <runbookId>",
            "```",
            "",
            "## Global blockers",
            "",
        ]
    )
    all_blockers = sorted({b for p in batch["payments"] for b in p["blockers"]})
    for b in all_blockers:
        md_lines.append(f"- {b}")
    (EVIDENCE_ROOT / "COORDINATOR_PREP.md").write_text("\n".join(md_lines), encoding="utf-8")

    _log("prep_complete", index=str(index_path), paymentCount=len(batch["payments"]))
    blocked = sum(1 for p in batch["payments"] if p["status"] == "BLOCKED")
    print(f"\nEvidence: {EVIDENCE_ROOT}")
    print(f"Payments: {len(batch['payments'])} ({blocked} BLOCKED)")
    return 0 if blocked == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
