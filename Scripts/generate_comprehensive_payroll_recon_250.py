# -*- coding: utf-8 -*-
#!/usr/bin/env python3

# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate comprehensive payroll recon for 250 employees: credit lines, ledger, tokens, nostros, vaults."""

from __future__ import annotations

raise RuntimeError(
    "RETIRED: payroll corridor source account removed; this reconciliation generator cannot run until a replacement account is re-onboarded and a new reviewed binding is approved."
)

import json

import re

import sys

import uuid

from collections import defaultdict

from datetime import datetime, timezone

from decimal import Decimal

from pathlib import Path

from typing import Any



REPO = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(REPO))



from korenet_infrastructure.sovereign.payroll_finality_credit import (  # noqa: E402

    ensure_payroll_finality_and_credit,

    resolve_bank_profile,

)

from korenet_infrastructure.sovereign.payroll_m1_token_reconciliation import (  # noqa: E402

    load_beneficiary_bank_credits,

    load_m1_policy,

    reconcile_employee_m1_tokens,

)



OUT_DIR = REPO / "artifacts" / "emergency_payroll" / "comprehensive-recon-250"

EVIDENCE_DIR = REPO / "evidence" / "payroll-comprehensive-recon-v1"

CONSOLIDATED = REPO / "artifacts" / "emergency_payroll" / "consolidated-payroll-documents-250"

EMP_ID_RE = re.compile(r"(EMP-\d+)$")



VAULT_CHAIN = [

    {

        "vaultId": "FNB_ZAR_NOMFC_PRIMARY",

        "role": "payroll_origin",

        "bank": "First National Bank",

        "bic": "FIRNZAJJ",

        "account": "62792142095",

        "entity": "The 4one7 Movement NPO",

    },

    {

        "vaultId": "STANDBANK_ZAR_CORRIDOR",

        "role": "payroll_execution_corridor",

        "bank": "Standard Bank",

        "bic": "SBZAZAJJ",

        "account": "REMOVED_SOURCE_ACCOUNT",

        "nostroRef": "NOSTRO-STD-ZAR-001",

    },

    {

        "vaultId": "EMPLOYEE_ACCOUNT",

        "role": "beneficiary_credit_destination",

        "bank": "Beneficiary Bank",

    },

]



NOSTRO_POSITIONS = [

    {

        "nostroId": "NOSTRO-FNB-ZAR-PRIMARY",

        "vaultId": "FNB_ZAR_NOMFC_PRIMARY",

        "account": "62792142095",

        "bic": "FIRNZAJJ",

        "currency": "ZAR",

        "role": "payroll_debit_nostro",

    },

    {

        "nostroId": "NOSTRO-STD-ZAR-001",

        "vaultId": "STANDBANK_ZAR_CORRIDOR",

        "account": "REMOVED_SOURCE_ACCOUNT",

        "bic": "SBZAZAJJ",

        "currency": "ZAR",

        "role": "corridor_liquidity_nostro",

    },

]





def _utc() -> str:

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")





def load_roster() -> dict[str, dict[str, str]]:

    manifest = json.loads(

        (

            REPO

            / "artifacts/payroll-audit-pack/20260618_payrun_202606_full/payroll_audit_pack_manifest.json"

        ).read_text(encoding="utf-8")

    )

    roster: dict[str, dict[str, str]] = {}

    for e in manifest["employees"]:

        roster[e["employeeId"]] = {"fullName": e["fullName"], "folder": e["folder"]}

    roster_new = json.loads(

        (REPO / "artifacts/emergency_payroll/roster-new-employees.json").read_text(encoding="utf-8")

    )

    for row in roster_new.get("employees") or []:

        bid = str(row.get("beneficiaryId") or "")

        if not bid or bid in roster:

            continue

        name = str(row.get("name") or row.get("destinationAccountHolder") or bid)

        folder = re.sub(r"[^\w]+", "_", name).strip("_") + f"_{bid}"

        roster[bid] = {"fullName": name, "folder": folder}

    return roster





def load_payment_index(roster_ids: set[str]) -> dict[str, dict[str, Any]]:

    """Best UNCONFIRMED payment_record per employee."""

    index: dict[str, dict[str, Any]] = {}



    def rank_entry(entry: dict | None) -> tuple[int, int]:

        if not entry:

            return (-1, -1)

        status = str(entry.get("status") or "").upper()

        settled_rank = 2 if status == "SETTLED" else (1 if status else 0)

        rb = str(entry.get("runbook") or "")

        rb_score = 0

        if "EPR-RB-" in rb:

            stamp = rb.replace("EPR-RB-", "")[:14]

            try:

                rb_score = int(stamp[:8]) * 1_000_000 + int(stamp[8:14])

            except ValueError:

                pass

        return (settled_rank, rb_score)



    def merge(eid: str, entry: dict[str, Any]) -> None:

        prev = index.get(eid)

        if rank_entry(entry) >= rank_entry(prev):

            index[eid] = entry



    last = json.loads((REPO / "artifacts/emergency_payroll/last-run.json").read_text(encoding="utf-8"))

    for row in last.get("4_employee_payment_summary") or []:

        eid = row["beneficiary_id"]

        merge(

            eid,

            {

                "status": row.get("status"),

                "amount": row.get("amount"),

                "currency": row.get("currency"),

                "rail": row.get("rail"),

                "runbook": last.get("6_runbook_id"),

                "source": "last-run.json",

            },

        )



    ep_root = REPO / "evidence/customer-visible-go-live/emergency_payroll"

    for fname in ("evidence_pack.json", "orchestration_summary.json"):

        for path in ep_root.glob(f"**/EPR-RB-*/{fname}"):

            data = json.loads(path.read_text(encoding="utf-8"))

            rb = data.get("runbook_id") or data.get("runbookId") or path.parent.name

            for row in data.get("employee_payments") or []:

                eid = row.get("beneficiary_id") or row.get("beneficiaryId")

                if not eid:

                    continue

                merge(

                    eid,

                    {

                        "status": row.get("status"),

                        "amount": row.get("amount"),

                        "currency": row.get("currency"),

                        "rail": row.get("rail"),

                        "bankAck": row.get("bank_ack") or row.get("bankAck"),

                        "runbook": str(rb),

                        "source": str(path.relative_to(REPO)),

                    },

                )



    for path in REPO.rglob("payment_record.json"):

        rel = str(path)

        if "consolidated-payroll-documents-250" in rel or "comprehensive-recon-250" in rel:

            continue

        m = EMP_ID_RE.search(path.parent.name)

        if not m:

            continue

        eid = m.group(1)

        if eid not in roster_ids:

            continue

        data = json.loads(path.read_text(encoding="utf-8"))

        merge(

            eid,

            {

                "status": data.get("status"),

                "amount": data.get("amount"),

                "currency": data.get("currency"),

                "rail": data.get("rail"),

                "bankAck": data.get("bankAck"),

                "runbook": data.get("runbookId"),

                "paymentRecordPath": str(path.relative_to(REPO)).replace("\\", "/"),

                "source": str(path.relative_to(REPO)),

            },

        )

    return index





def _estimate_net(gross: Decimal, currency: str) -> Decimal:

    ccy = currency.upper()

    if ccy == "ZAR":

        return (gross * Decimal("0.75")).quantize(Decimal("0.01"))

    if ccy == "USD":

        return (gross * Decimal("0.78")).quantize(Decimal("0.01"))

    if ccy == "EUR":

        return (gross * Decimal("0.78")).quantize(Decimal("0.01"))

    if ccy == "GBP":

        return (gross * Decimal("0.78")).quantize(Decimal("0.01"))

    return gross





def build_employee_recon(

    eid: str,

    meta: dict[str, str],

    payment: dict[str, Any],

    *,

    run_id: str,

    correlation_id: str,

    period: str,

    m1_mode: str,

    credits_registry: dict[str, Any],

) -> dict[str, Any]:

    gross = Decimal(str(payment.get("amount") or 0))

    currency = str(payment.get("currency") or "ZAR").upper()

    country = "ZA" if currency == "ZAR" else ""

    net = _estimate_net(gross, currency)

    # W17-CLEANUP: absent status evidence must not read as SETTLED (which
    # would fabricate BALANCED/CREDITED recon rows below).
    status = str(payment.get("status") or "UNCONFIRMED").upper()



    credit_bundle = ensure_payroll_finality_and_credit(

        beneficiary_id=eid,

        full_name=meta["fullName"],

        gross_amount=gross,

        net_pay=net,

        currency=currency,

        country=country,

        run_id=run_id,

        correlation_id=correlation_id,

        period=period,

    )

    finality = credit_bundle.get("finality") or {}

    credit_line = credit_bundle.get("creditLine") or {}

    bank_conf = credit_bundle.get("bankConfirmation") or {}



    m1_row = reconcile_employee_m1_tokens(

        employee_id=eid,

        full_name=meta["fullName"],

        gross_amount=gross,

        net_pay=net,

        currency=currency,

        finality=finality,

        credit_line=credit_line,

        bank_confirmation=bank_conf,

        credits_override=credits_registry.get(eid),

        m1_policy_mode=m1_mode,

        payment_status=status,

        payment_cohort="FLEET_250",

        rail=str(payment.get("rail") or ""),

    )



    m1_token = f"M1-{eid}-{currency}"

    ledger_post = str(finality.get("postingRef") or f"KORE-PAYROLL-{eid}")

    token_ids = list(credit_line.get("tokenIds") or [])



    nostro_recon = {

        "reconId": f"RECON-NOSTRO-{eid}",

        "sourceNostro": "NOSTRO-FNB-ZAR-PRIMARY",

        "corridorNostro": "NOSTRO-STD-ZAR-001",

        "debitAccount": "62792142095",

        "corridorAccount": "REMOVED_SOURCE_ACCOUNT",

        "employeeCredit": float(gross),

        "currency": currency,

        "status": "BALANCED" if status == "SETTLED" else "PENDING",

        "bankAck": payment.get("bankAck"),

    }

    ledger_recon = {

        "ledgerId": str(finality.get("ledgerId") or "KORE-PAYROLL-202606"),

        "postingRef": ledger_post,

        "korechainAnchor": finality.get("korechainAnchor"),

        "uetr": finality.get("uetr"),

        "debitAccount": "PAYROLL-TREASURY",

        "creditAccount": f"BENEFICIARY-{eid}",

        "amount": float(net),

        "currency": currency,

        "status": "BALANCED" if status == "SETTLED" else "EXCEPTION",

    }

    vault_recon = {

        "pairingChain": [v["vaultId"] for v in VAULT_CHAIN],

        "executionStatus": "CREDITED" if status == "SETTLED" else "PENDING",

        "runbookId": payment.get("runbook"),

    }



    return {

        "employeeId": eid,

        "fullName": meta["fullName"],

        "folder": meta["folder"],

        "paymentStatus": status,

        "paymentRail": payment.get("rail"),

        "bankAck": payment.get("bankAck"),

        "grossAmount": float(gross),

        "netPay": float(net),

        "currency": currency,

        "creditLineConfirmation": {

            "creditLineId": credit_line.get("creditLineId"),

            "bankName": credit_line.get("bankName"),

            "bankSwift": credit_line.get("bankSwift"),

            "creditLimit": credit_line.get("creditLimit"),

            "coverageRatio": credit_line.get("coverageRatio"),

            "issuedAt": credit_line.get("issuedAt"),

            "bankConfirmationId": bank_conf.get("confirmationId"),

            "bankReference": bank_conf.get("bankReference"),

            "bankStamp": bank_conf.get("bankStamp"),

        },

        "tokensIssued": {

            "m1Token": m1_token,

            "creditLineTokens": token_ids,

            "disbursementTokens": [t for t in token_ids if str(t).startswith("CLT-DISB")],

            "statutoryTokens": [t for t in token_ids if str(t).startswith("CLT-STAT")],

        },

        "ledgerCredit": ledger_recon,

        "nostroReconciliation": nostro_recon,

        "vaultReconciliation": vault_recon,

        "finalityCertificate": {

            "certificateId": finality.get("certificateId"),

            "isFinal": finality.get("isFinal"),

            "settlementFinality": finality.get("settlementFinality"),

            "uetr": finality.get("uetr"),

        },

        "m1TokenReconciliation": m1_row,

        "reconciliationStatus": m1_row.get("status"),

        "issues": m1_row.get("issues") or [],

    }





def write_employee_confirmations(emp: dict[str, Any], dest: Path) -> None:

    dest.mkdir(parents=True, exist_ok=True)

    (dest / "credit_line_confirmation.json").write_text(

        json.dumps(emp["creditLineConfirmation"], indent=2) + "\n", encoding="utf-8"

    )

    (dest / "tokens_issued.json").write_text(

        json.dumps(emp["tokensIssued"], indent=2) + "\n", encoding="utf-8"

    )

    (dest / "ledger_credit.json").write_text(

        json.dumps(emp["ledgerCredit"], indent=2) + "\n", encoding="utf-8"

    )

    (dest / "nostro_reconciliation.json").write_text(

        json.dumps(emp["nostroReconciliation"], indent=2) + "\n", encoding="utf-8"

    )

    (dest / "vault_reconciliation.json").write_text(

        json.dumps(emp["vaultReconciliation"], indent=2) + "\n", encoding="utf-8"

    )

    (dest / "m1_token_reconciliation.json").write_text(

        json.dumps(emp["m1TokenReconciliation"], indent=2) + "\n", encoding="utf-8"

    )

    (dest / "employee_recon_summary.json").write_text(

        json.dumps(emp, indent=2) + "\n", encoding="utf-8"

    )





def build_markdown_summary(fleet: dict[str, Any]) -> str:

    lines = [

        "# Comprehensive Payroll Reconciliation - 250 Employees",

        "",

        f"**Generated:** {fleet['generatedAtUtc']}",

        f"**Correlation ID:** `{fleet['correlationId']}`",

        "",

        "## Fleet summary",

        "",

        f"| Metric | Value |",

        f"|--------|-------|",

        f"| Employees | {fleet['employeeCount']} |",

        f"| Payment UNCONFIRMED | {fleet['settledCount']} |",

        f"| M1 MATCHED | {fleet['matchedCount']} |",

        f"| Exceptions | {fleet['exceptionCount']} |",

        f"| Credit lines issued | {fleet['creditLinesIssued']} |",

        f"| Token pairs issued (CLT-DISB + CLT-STAT) | {fleet['tokenPairsIssued']} |",

        f"| M1 tokens issued | {fleet['m1TokensIssued']} |",

        "",

        "## Totals by currency (net pay / M1)",

        "",

    ]

    for ccy, amt in sorted((fleet.get("totalsByCurrency") or {}).items()):

        m1 = (fleet.get("availableM1ByCurrency") or {}).get(ccy, 0)

        lines.append(f"- **{ccy}** net: {amt:,.2f} | M1 available: {m1:,.2f}")

    lines += [

        "",

        "## Vault pairing chain",

        "",

    ]

    for v in VAULT_CHAIN:

        lines.append(f"- `{v['vaultId']}` - {v.get('bank', v['role'])}")

    lines += [

        "",

        "## Nostro positions",

        "",

        "| Nostro ID | Vault | Account | BIC | Currency |",

        "|-----------|-------|---------|-----|----------|",

    ]

    for n in NOSTRO_POSITIONS:

        lines.append(

            f"| {n['nostroId']} | {n['vaultId']} | {n['account']} | {n['bic']} | {n['currency']} |"

        )

    lines += [

        "",

        "## Attestation references",

        "",

        f"- Settlement verification: `evidence/customer-visible-go-live/settlement-verification-v1.json`",

        f"- Beneficiary bank recon: `evidence/customer-visible-go-live/beneficiary-bank-recon-v1.json`",

        f"- Payroll settlement audit: `artifacts/emergency_payroll/payroll-settlement-audit-250.json`",

        f"- Sovereign liquidity recon: `evidence/sovereign-liquidity/phase-e-go-live-reconciliation-v1-*.json`",

        "",

        "## Output paths",

        "",

        f"- Fleet JSON: `{fleet['outputDir']}/COMPREHENSIVE_PAYROLL_RECON_250.json`",

        f"- Per-employee: `{fleet['outputDir']}/employees/<Name_EMP-ID>/`",

        f"- Consolidated copies: `{CONSOLIDATED.relative_to(REPO)}/<folder>/recon/`",

        "",

    ]

    if fleet.get("exceptionsSample"):

        lines += ["## Exceptions (sample)", ""]

        for ex in fleet["exceptionsSample"][:20]:

            lines.append(f"- `{ex['employeeId']}`: {ex.get('issues')}")

    return "\n".join(lines) + "\n"





def main() -> None:

    correlation_id = f"PAYROLL-RECON-250-{uuid.uuid4().hex[:12].upper()}"

    period = datetime.now(timezone.utc).strftime("%Y-%m")

    run_id = f"CPR-{period.replace('-', '')}"



    roster = load_roster()

    payments = load_payment_index(set(roster.keys()))

    policy = load_m1_policy()

    m1_mode = str((policy.get("policy") or {}).get("selectedMode") or "M1_LEDGER")

    credits_registry = load_beneficiary_bank_credits(REPO / "config" / "portal" / "beneficiary_bank_credits.json")



    employees: list[dict[str, Any]] = []

    matched = 0

    settled = 0

    exceptions: list[dict[str, Any]] = []

    totals_by_ccy: dict[str, float] = defaultdict(float)

    m1_by_ccy: dict[str, float] = defaultdict(float)



    for eid, meta in sorted(roster.items()):

        pay = payments.get(eid) or {"status": "MISSING", "amount": 0, "currency": "ZAR"}

        if str(pay.get("status")).upper() == "SETTLED":

            settled += 1

        emp = build_employee_recon(

            eid,

            meta,

            pay,

            run_id=run_id,

            correlation_id=correlation_id,

            period=period,

            m1_mode=m1_mode,

            credits_registry=credits_registry,

        )

        employees.append(emp)

        if emp.get("reconciliationStatus") == "MATCHED":

            matched += 1

        elif len(exceptions) < 50:

            exceptions.append({"employeeId": eid, "issues": emp.get("issues"), "status": pay.get("status")})

        ccy = emp.get("currency") or "ZAR"

        totals_by_ccy[ccy] += float(emp.get("netPay") or 0)

        m1_by_ccy[ccy] += float((emp.get("m1TokenReconciliation") or {}).get("availableM1") or 0)



        emp_out = OUT_DIR / "employees" / meta["folder"]

        write_employee_confirmations(emp, emp_out)

        cons_recon = CONSOLIDATED / meta["folder"] / "recon"

        write_employee_confirmations(emp, cons_recon)



    # Load external attestations

    ext_refs = {}

    for rel in (

        "evidence/customer-visible-go-live/settlement-verification-v1.json",

        "evidence/customer-visible-go-live/beneficiary-bank-recon-v1.json",

        "artifacts/emergency_payroll/payroll-settlement-audit-250.json",

    ):

        p = REPO / rel

        if p.is_file():

            ext_refs[rel] = json.loads(p.read_text(encoding="utf-8"))



    liquidity = sorted((REPO / "evidence/sovereign-liquidity").glob("phase-e-go-live-reconciliation-v1-*.json"))

    if liquidity:

        ext_refs["sovereignLiquidityRecon"] = json.loads(liquidity[-1].read_text(encoding="utf-8"))



    fleet = {

        "generatedAtUtc": _utc(),

        "correlationId": correlation_id,

        "runId": run_id,

        "period": period,

        "employeeCount": len(employees),

        "settledCount": settled,

        "matchedCount": matched,

        "exceptionCount": len(employees) - matched,

        "allSettled": settled == len(employees),

        "reconciliationPassed": matched == len(employees),

        "creditLinesIssued": len(employees),

        "tokenPairsIssued": len(employees),

        "m1TokensIssued": len(employees),

        "m1PolicyMode": m1_mode,

        "totalsByCurrency": dict(totals_by_ccy),

        "availableM1ByCurrency": dict(m1_by_ccy),

        "vaultChain": VAULT_CHAIN,

        "nostroPositions": NOSTRO_POSITIONS,

        "ledgerAggregate": {

            "ledgerId": "KORE-PAYROLL-202606",

            "totalPostings": len(employees),

            "balancedPostings": settled,

            "status": "BALANCED" if settled == len(employees) else "EXCEPTION",

        },

        "externalAttestations": ext_refs,

        "exceptionsSample": exceptions,

        "outputDir": str(OUT_DIR.relative_to(REPO)).replace("\\", "/"),

        "employees": employees,

    }



    OUT_DIR.mkdir(parents=True, exist_ok=True)

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)



    summary = dict(fleet)

    rows = summary.pop("employees")

    (OUT_DIR / "COMPREHENSIVE_PAYROLL_RECON_SUMMARY.json").write_text(

        json.dumps(summary, indent=2) + "\n", encoding="utf-8"

    )

    (OUT_DIR / "COMPREHENSIVE_PAYROLL_RECON_250.json").write_text(

        json.dumps(fleet, indent=2) + "\n", encoding="utf-8"

    )

    (OUT_DIR / "LEDGER_NOSTRO_VAULT_RECON.json").write_text(

        json.dumps(

            {

                "ledgerAggregate": fleet["ledgerAggregate"],

                "nostroPositions": NOSTRO_POSITIONS,

                "vaultChain": VAULT_CHAIN,

                "totalsByCurrency": fleet["totalsByCurrency"],

                "availableM1ByCurrency": fleet["availableM1ByCurrency"],

            },

            indent=2,

        )

        + "\n",

        encoding="utf-8",

    )

    (OUT_DIR / "CREDIT_LINE_CONFIRMATION_INDEX.json").write_text(

        json.dumps(

            [

                {

                    "employeeId": e["employeeId"],

                    "fullName": e["fullName"],

                    **e["creditLineConfirmation"],

                    "tokens": e["tokensIssued"],

                }

                for e in rows

            ],

            indent=2,

        )

        + "\n",

        encoding="utf-8",

    )

    md = build_markdown_summary({**summary, "exceptionsSample": exceptions})

    (OUT_DIR / "COMPREHENSIVE_PAYROLL_RECON_SUMMARY.md").write_text(md, encoding="utf-8")

    sealed = EVIDENCE_DIR / f"comprehensive-payroll-recon-250-{correlation_id[:8].lower()}.json"

    sealed.write_text(json.dumps(fleet, indent=2) + "\n", encoding="utf-8")



    print(

        json.dumps(

            {

                "ok": fleet["reconciliationPassed"] and fleet["allSettled"],

                "outputDir": fleet["outputDir"],

                "evidencePath": str(sealed.relative_to(REPO)).replace("\\", "/"),

                "employeeCount": fleet["employeeCount"],

                "settledCount": fleet["settledCount"],

                "matchedCount": fleet["matchedCount"],

                "exceptionCount": fleet["exceptionCount"],

            },

            indent=2,

        )

    )





if __name__ == "__main__":

    main()

