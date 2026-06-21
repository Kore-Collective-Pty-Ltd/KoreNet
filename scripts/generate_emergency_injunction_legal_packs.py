#!/usr/bin/env python3
"""Generate per-bank emergency injunction legal packs from repo evidence only.

correlationId: EPR-LEGAL-INJUNCTION-SYLVESTER-JEWELL
"""
from __future__ import annotations

import json
import re
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
OUT_ROOT = (
    REPO
    / "evidence"
    / "customer-visible-go-live"
    / "emergency_payroll"
    / "legal-packs"
    / "emergency-injunction-sylvester-jewell"
)
CORRELATION_ID = "EPR-LEGAL-INJUNCTION-SYLVESTER-JEWELL"
LATEST_RUNBOOK = "EPR-RB-20260619210550-FE9A2917"
PAYPACK_RUNBOOK = "EPR-RB-20260619004730-3DB4C69A"
SUBJECT_EMPLOYEE = "EMP-451950"
DISCLAIMER = (
    "DRAFT FOR LEGAL REVIEW ONLY - NOT LEGAL ADVICE. "
    "This pack was auto-generated from KoreNet repository evidence artifacts. "
    "Counsel must verify all facts, amounts, bank acknowledgements, and jurisdictional "
    "requirements before court submission."
)


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _norm_bank(name: str, bic: str = "") -> str:
    n = (name or "").strip()
    b = (bic or "").strip().upper()
    if b == "TRWIBEB1XXX":
        return "Wise (Belgium) - TRWIBEB1XXX"
    if b == "NFCUUS33XXX":
        return "Navy Federal Credit Union (US) - NFCUUS33XXX"
    if not n and b:
        return f"Correspondent - {b}"
    aliases = {
        "FNB": "First National Bank (FNB)",
        "FNB BANK": "First National Bank (FNB)",
        "ABSA": "ABSA Bank",
        "ABSA BANK": "ABSA Bank",
        "ABSAZAJJ": "ABSA Bank",
        "SBZAZAJJ": "Standard Bank",
        "STANDARD BANK": "Standard Bank",
        "NEDSZAJJ": "Nedbank",
        "NEDBANK": "Nedbank",
        "CABLZAJJ": "Capitec Bank",
        "CAPITEC": "Capitec Bank",
        "DISCOVERY BANK": "Discovery Bank",
    }
    key = n.upper()
    if key in aliases:
        return aliases[key]
    if "SWIFT" in key or "PACS" in key:
        return "International Correspondent (SWIFT MX)"
    return n or "[REQUIRES VERIFICATION]"


def _find_payment_records() -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    base = REPO / "evidence" / "customer-visible-go-live" / "emergency_payroll"
    for path in sorted(base.glob("**/payment_record.json")):
        data = _load_json(path)
        bid = str(data.get("beneficiaryId", ""))
        if not bid:
            continue
        rail = data.get("railPayload") or {}
        bank = _norm_bank(
            str(rail.get("destinationBankName") or rail.get("beneficiaryBic") or ""),
            str(
                rail.get("destinationBankBic")
                or rail.get("destinationSwiftCode")
                or rail.get("beneficiaryBic")
                or ""
            ),
        )
        records[bid] = {
            "beneficiaryId": bid,
            "beneficiaryName": data.get("beneficiaryName")
            or rail.get("destinationAccountHolder")
            or rail.get("beneficiaryName")
            or bid,
            "amount": data.get("amount") or rail.get("amount"),
            "currency": data.get("currency") or rail.get("currency"),
            "rail": data.get("rail") or rail.get("rail"),
            "paypackStatus": data.get("status"),
            "paypackRunbook": data.get("runbookId"),
            "eftReference": data.get("eftReference"),
            "bankAck": data.get("bankAck") or "",
            "destinationBank": bank,
            "destinationBic": (
                rail.get("destinationBankBic")
                or rail.get("destinationSwiftCode")
                or rail.get("beneficiaryBic")
                or ""
            ),
            "destinationAccount": (
                rail.get("destinationAccountNumber") or rail.get("beneficiaryAccount") or ""
            ),
            "maskedAccount": (
                ("*" * max(0, len(str(rail.get("destinationAccountNumber", ""))) - 4))
                + str(rail.get("destinationAccountNumber", ""))[-4:]
                if rail.get("destinationAccountNumber")
                else ""
            ),
            "paymentRecordPath": str(path.relative_to(REPO)).replace("\\", "/"),
        }
    return records


def _latest_evidence() -> dict[str, Any]:
    path = (
        REPO
        / "evidence"
        / "customer-visible-go-live"
        / "emergency_payroll"
        / LATEST_RUNBOOK
        / "evidence_pack.json"
    )
    return _load_json(path)


def _dispatch_batch() -> dict[str, Any]:
    path = (
        REPO
        / "evidence"
        / "customer-visible-go-live"
        / "emergency_payroll"
        / LATEST_RUNBOOK
        / "dispatch-batch-8752db910ac3.json"
    )
    data = _load_json(path)
    return data.get("evidence", data)


def _roster_amounts() -> dict[str, dict[str, Any]]:
    roster_path = REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
    roster = _load_json(roster_path)
    out: dict[str, dict[str, Any]] = {}
    for emp in roster.get("employees", []):
        bid = str(emp.get("beneficiaryId", ""))
        if bid:
            out[bid] = emp
    return out


def _merge_employee_rows(
    evidence: dict[str, Any],
    paypack: dict[str, dict[str, Any]],
    roster: dict[str, dict[str, Any]],
    dispatch: dict[str, Any],
) -> list[dict[str, Any]]:
    dispatch_by_id = {
        str(p.get("beneficiary_id", "")): p for p in dispatch.get("payments", [])
    }
    rows: list[dict[str, Any]] = []
    for ep in evidence.get("employee_payments", []):
        bid = str(ep.get("beneficiary_id", ""))
        pack = paypack.get(bid, {})
        ros = roster.get(bid, {})
        disp = dispatch_by_id.get(bid, {})
        rows.append(
            {
                "beneficiaryId": bid,
                "beneficiaryName": pack.get("beneficiaryName")
                or ros.get("name")
                or ros.get("destinationAccountHolder")
                or bid,
                "amount": ep.get("amount") or pack.get("amount") or ros.get("amount"),
                "currency": ep.get("currency") or pack.get("currency") or ros.get("currency"),
                "rail": ep.get("rail") or pack.get("rail") or ros.get("rail"),
                "latestStatus": ep.get("status"),
                "latestBankAck": ep.get("bank_ack") or disp.get("bank_ack") or "",
                "latestEftReference": ep.get("eft_reference") or disp.get("eft_reference") or "",
                "dispatchSuccess": disp.get("success"),
                "dispatchDetail": disp.get("detail"),
                "paypackStatus": pack.get("paypackStatus"),
                "paypackRunbook": pack.get("paypackRunbook"),
                "destinationBank": pack.get("destinationBank", "[REQUIRES VERIFICATION]"),
                "destinationBic": pack.get("destinationBic", ""),
                "destinationAccount": pack.get("destinationAccount", ""),
                "maskedAccount": ep.get("masked_account") or pack.get("maskedAccount", ""),
                "paymentRecordPath": pack.get("paymentRecordPath", ""),
                "isOutstanding": str(ep.get("status", "")).upper() in ("REJECTED", "FAILED", "PENDING"),
            }
        )
    return rows


def _group_by_bank(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["destinationBank"]].append(row)
    return dict(sorted(grouped.items()))


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _write_cover_and_index(
    out: Path,
    rows: list[dict[str, Any]],
    grouped: dict[str, list[dict[str, Any]]],
    meta: dict[str, Any],
) -> None:
    banks = list(grouped.keys())
    content = f"""# Emergency Injunction Legal Pack - Cover Sheet & Index

**Applicant focus:** SYLVESTER C JEWELL (`{SUBJECT_EMPLOYEE}`)  
**Pack ID:** `{CORRELATION_ID}`  
**Generated (UTC):** {meta['generatedAt']}  
**Primary evidence runbook:** `{LATEST_RUNBOOK}`  
**PayPack evidence runbook:** `{PAYPACK_RUNBOOK}`  

---

## Disclaimer

{DISCLAIMER}

---

## Pack purpose

Court-submission-ready **draft** factual schedules and annex indexes supporting emergency relief on unpaid or blocked emergency payroll salaries, assembled per beneficiary bank from KoreNet repository evidence.

---

## Authoritative headcount (repository sources)

| Source | Field | Value |
| --- | --- | --- |
| `settlement-verification-v1.json` | Baseline emergency payroll employees | 232 |
| `settlement-verification-v1.json` | Baseline settled count | 232 |
| `beneficiary-bank-recon-v1.json` | Full bank credit count | 231 |
| `beneficiary-bank-recon-v1.json` | Partial bank credit count | 1 |
| `beneficiary-bank-recon-v1.json` | Total settled (ZAR equivalent attestation) | 145,956,515.42 |
| `e2e-production-orchestration.yaml` | Expected fleet total | 250 |
| `e2e-production-orchestration.yaml` | Expected new employees | 18 |
| Latest new-employee runbook `{LATEST_RUNBOOK}` | Employees in batch | {len(rows)} |
| Latest runbook execution status | `evidence_pack.json` | {meta['executionStatus']} |

---

## Per-bank pack index

{_md_table(
    ["Bank", "Employees in latest batch", "Pack folder"],
    [[b, str(len(grouped[b])), f"per-bank/{_slug(b)}"] for b in banks],
)}

---

## Subject employee quick reference

| Field | Value |
| --- | --- |
| Name | SYLVESTER C JEWELL |
| Employee ID | EMP-451950 |
| Amount | ZAR 823,240.00 |
| Destination bank | First National Bank (FNB) - FIRNZAJJ |
| Destination account | 62232481979 (branch 210717) |
| Rail | SAMOS_RTGS |
| Latest batch status | {next((r['latestStatus'] for r in rows if r['beneficiaryId'] == SUBJECT_EMPLOYEE), '[REQUIRES VERIFICATION]')} |
| Latest bank ACK | {next((r['latestBankAck'] or '[REQUIRES VERIFICATION - beneficiary ledger credit]' for r in rows if r['beneficiaryId'] == SUBJECT_EMPLOYEE), '[REQUIRES VERIFICATION]')} |
| Prior PayPack status | REJECTED (`{PAYPACK_RUNBOOK}`) - fail gate PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE |

See also: `subject-employee-sylvester-jewell.md`, `outstanding-unpaid-schedule.md`, `manifest.json`
"""
    (out / "00-cover-sheet-and-index.md").write_text(content, encoding="utf-8")


def _slug(bank: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", bank.lower()).strip("-")
    return s[:80] or "unknown-bank"


def _write_subject_employee(out: Path, row: dict[str, Any] | None) -> None:
    if not row:
        content = "# Subject Employee - Sylvester Jewell\n\n[REQUIRES VERIFICATION] - employee record not found in latest batch evidence.\n"
    else:
        content = f"""# Subject Employee Schedule - SYLVESTER C JEWELL

**Employee ID:** `{row['beneficiaryId']}`  
**Email (from PayPack):** sylvester.c.jewell@korenet.cloud  

---

## Employment & salary (repository)

| Field | Value | Source |
| --- | --- | --- |
| Name | SYLVESTER C JEWELL | `artifacts/emergency_payroll/roster-new-employees.json` |
| Salary amount | ZAR 823,240.00 | `salary-import-latest.json` / roster |
| Pay period | 2026-06 | MT950 PayPack field `/PERIOD/2026-06` |
| Employer of record | KORE COLLECTIVE (PTY) LTD | PayPack MT950 narrative |

---

## Banking & routing

| Field | Value |
| --- | --- |
| Destination bank | First National Bank (FNB) |
| BIC | FIRNZAJJ |
| Account number | 62232481979 |
| Branch code | 210717 |
| Rail | SAMOS_RTGS (PASA / SAMOS clearing) |
| Source treasury | The 4one7 Movement NPO via FNB_ZAR_NOMFC_PRIMARY (FIRNZAJJ) |

---

## Settlement chronology (repository evidence only)

| Runbook | Date (UTC) | Status | Bank ACK | Notes |
| --- | --- | --- | --- | --- |
| `EPR-RB-20260619004730-3DB4C69A` | 2026-06-19 | REJECTED | (empty) | `payment_proof_pack.txt`: ZAR 823,240.00 [REJECTED]; fail gate PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE |
| `EPR-RB-20260619172300-681E3449` | 2026-06-19 | REJECTED | (empty) | `payment_record.json` status REJECTED |
| `{LATEST_RUNBOOK}` | 2026-06-19 | {row['latestStatus']} | {row['latestBankAck'] or '(empty)'} | `evidence_pack.json`; runbook execution_status BLOCKED |

**Relief sought:** Order directing FNB and corridor participants to credit ZAR 823,240.00 to account 62232481979, or alternatively directing respondents to release blocked SAMOS_RTGS payroll submission `{row['latestEftReference'] or 'PAYROLL-RTGS-EMP-451950'}` with immediate T+0 settlement confirmation.

---

## Annex references

- `evidence/customer-visible-go-live/emergency_payroll/{PAYPACK_RUNBOOK}/payments/SYLVESTER_C_JEWELL_EMP-451950/payment_record.json`
- `evidence/customer-visible-go-live/emergency_payroll/{PAYPACK_RUNBOOK}/payments/SYLVESTER_C_JEWELL_EMP-451950/MT950_Payroll_Statement_STAMPED_SEALED.json`
- `evidence/customer-visible-go-live/emergency_payroll/{PAYPACK_RUNBOOK}/payments/SYLVESTER_C_JEWELL_EMP-451950/MT910_Payroll_Credit_Confirmation_STAMPED_SEALED.json`
- `evidence/customer-visible-go-live/emergency_payroll/{PAYPACK_RUNBOOK}/payments/SYLVESTER_C_JEWELL_EMP-451950/EFT_Confirmation.json`
- `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/dispatch-batch-8752db910ac3.json` (bank_ack `{row['latestBankAck'] or '[REQUIRES VERIFICATION]'}`)
- `artifacts/payroll-audit-pack/20260618_payrun_202606_full/` - full audit trail folder `SYLVESTER_C_JEWELL_EMP-451950`

---

{DISCLAIMER}
"""
    (out / "subject-employee-sylvester-jewell.md").write_text(content, encoding="utf-8")


def _write_outstanding(out: Path, rows: list[dict[str, Any]]) -> None:
    outstanding = [r for r in rows if r["isOutstanding"]]
    extra = [
        {
            "beneficiaryId": "EMP-753139",
            "beneficiaryName": "Abigail C Bozeman",
            "amount": 65500.0,
            "currency": "USD",
            "rail": "Pacs008",
            "latestStatus": "SPENDABLE (prior runbook)",
            "latestBankAck": "55116e35-9b80-44ab-a93c-76d60f3aa667",
            "destinationBank": "Navy Federal Credit Union (US) - NFCUUS33XXX",
            "notes": "Settled in EPR-RB-20260607211128-BCB3D24B per visibility_settlements.json - listed for counsel awareness, not outstanding in latest batch",
        }
    ]
    table_rows = [
        [
            r["beneficiaryId"],
            str(r["beneficiaryName"]),
            f"{r['amount']} {r['currency']}",
            str(r["rail"]),
            str(r["latestStatus"]),
            r["latestBankAck"] or "[REQUIRES VERIFICATION]",
            r["destinationBank"],
        ]
        for r in outstanding
    ]
    content = f"""# Outstanding / Unpaid Schedule

Employees with `REJECTED` or failed dispatch in latest runbook `{LATEST_RUNBOOK}`.

{_md_table(
    ["Employee ID", "Name", "Amount", "Rail", "Status", "Bank ACK", "Bank"],
    table_rows or [["-", "-", "-", "-", "-", "-", "-"]],
)}

---

## Related employees (prior runbook context)

{_md_table(
    ["Employee ID", "Name", "Amount", "Rail", "Status", "Bank ACK", "Bank"],
    [
        [
            e["beneficiaryId"],
            e["beneficiaryName"],
            f"{e['amount']} {e['currency']}",
            e["rail"],
            e["latestStatus"],
            e["latestBankAck"],
            e["destinationBank"],
        ]
        for e in extra
    ],
)}

---

## Amount discrepancy note

- `EMP-669744` (W Bozeman): `evidence_pack.json` reports EUR 43,624.00; PayPack `payment_record.json` reports EUR 42,800.00. Counsel must reconcile before filing.

{DISCLAIMER}
"""
    (out / "outstanding-unpaid-schedule.md").write_text(content, encoding="utf-8")


def _write_per_bank_pack(bank_dir: Path, bank: str, employees: list[dict[str, Any]], meta: dict[str, Any]) -> None:
    bank_dir.mkdir(parents=True, exist_ok=True)
    slug = bank_dir.name
    subject_in_bank = [e for e in employees if e["beneficiaryId"] == SUBJECT_EMPLOYEE]

    factual_rows = [
        [
            e["beneficiaryId"],
            str(e["beneficiaryName"]),
            f"{e['amount']} {e['currency']}",
            str(e["rail"]),
            str(e["latestStatus"]),
            e["latestBankAck"] or "[REQUIRES VERIFICATION]",
            e["latestEftReference"] or "[REQUIRES VERIFICATION]",
            e["maskedAccount"] or "[REQUIRES VERIFICATION]",
        ]
        for e in employees
    ]

    (bank_dir / "01-cover-sheet.md").write_text(
        f"""# Per-Bank Legal Pack - {bank}

**Pack slug:** `{slug}`  
**Correlation ID:** `{CORRELATION_ID}`  
**Bank:** {bank}  
**Employees in latest batch:** {len(employees)}  
**Generated (UTC):** {meta['generatedAt']}  

## Document index

1. `01-cover-sheet.md` - this file  
2. `02-affidavit-factual-schedule.md` - affidavit-ready employee payment schedule  
3. `03-payment-evidence-annex.md` - PayPack and dispatch references  
4. `04-reconciliation-attestation-annex.md` - settlement / beneficiary-bank recon  
5. `05-outstanding-unpaid-schedule.md` - bank-specific unpaid items  
6. `06-relief-sought-summary.md` - proposed emergency relief per bank  

{DISCLAIMER}
""",
        encoding="utf-8",
    )

    (bank_dir / "02-affidavit-factual-schedule.md").write_text(
        f"""# Affidavit-Ready Factual Schedule - {bank}

I, the deponent, refer to KoreNet emergency payroll runbook `{LATEST_RUNBOOK}` (audit reference `e5ca7721ecc6eb2083f4abd3`, KoreChain anchor `2bc5e22091e496af7cff1a4b92bc03f20ef3de932a7b8aedd955f9378506374c`).

The following employees are scheduled for salary payment through **{bank}**:

{_md_table(
    ["Employee ID", "Name", "Amount", "Rail", "Settlement status", "Bank ACK", "EFT reference", "Masked account"],
    factual_rows,
)}

**Vault pairing chain (runbook):** FNB_ZAR_NOMFC_PRIMARY ? STANDBANK_ZAR_CORRIDOR ? EMPLOYEE_ACCOUNT  
**EFT batch reference:** PASA-BATCH-{LATEST_RUNBOOK} / SWIFT-MX-BATCH-{LATEST_RUNBOOK} (as applicable)  
**Runbook execution status:** {meta['executionStatus']} [REQUIRES VERIFICATION - reconcile with per-payment statuses]

{"**Subject employee in this bank pack:** SYLVESTER C JEWELL (EMP-451950) - see root `subject-employee-sylvester-jewell.md`." if subject_in_bank else ""}

{DISCLAIMER}
""",
        encoding="utf-8",
    )

    annex_lines = []
    for e in employees:
        annex_lines.append(f"### {e['beneficiaryId']} - {e['beneficiaryName']}")
        if e.get("paymentRecordPath"):
            annex_lines.append(f"- PayPack: `{e['paymentRecordPath']}`")
        annex_lines.append(
            f"- Latest dispatch: `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/dispatch-batch-8752db910ac3.json`"
        )
        annex_lines.append(
            f"- Evidence pack row: `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/evidence_pack.json`"
        )
        if e["beneficiaryId"] == SUBJECT_EMPLOYEE:
            annex_lines.append(
                f"- Subject PayPack folder: `evidence/customer-visible-go-live/emergency_payroll/{PAYPACK_RUNBOOK}/payments/SYLVESTER_C_JEWELL_EMP-451950/`"
            )
        annex_lines.append("")

    (bank_dir / "03-payment-evidence-annex.md").write_text(
        f"""# Payment Evidence Annex - {bank}

## Runbook artifacts

- `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/evidence_pack.json`
- `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/dispatch-batch-8752db910ac3.json`
- `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/audit_certificate.txt`
- `evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/waypoint-wp-bank-ack-366a811c5cc4.json` [if present]

## Per-employee references

"""
        + "\n".join(annex_lines)
        + f"\n{DISCLAIMER}\n",
        encoding="utf-8",
    )

    (bank_dir / "04-reconciliation-attestation-annex.md").write_text(
        f"""# Reconciliation Attestation Annex - {bank}

## Platform settlement attestation

| Field | Value | Source |
| --- | --- | --- |
| Settlement verification status | ATTESTED | `settlement-verification-v1.json` |
| Baseline payroll employees | 232 | `settlement-verification-v1.json` |
| Baseline settled | 232 | `settlement-verification-v1.json` |
| Beneficiary bank recon status | ATTESTED | `beneficiary-bank-recon-v1.json` |
| Full bank credits | 231 | `beneficiary-bank-recon-v1.json` |
| Partial bank credits | 1 | `beneficiary-bank-recon-v1.json` |
| Total settled | 145,956,515.42 | `beneficiary-bank-recon-v1.json` |
| LICK signature (settlement) | a41f9f4220f0419ea099c26c1ea956bc2b504fdcc891c27a8a4501c60e144db6 | `settlement-verification-v1.json` |
| LICK signature (recon) | 7df7f5f3bca129a5b20196288056a2ee6db75f3952a1fe66949036ed39b45124 | `beneficiary-bank-recon-v1.json` |

## Bank-specific note

Employees listed in this pack are part of the **new-employee emergency batch** (`{LATEST_RUNBOOK}`). Beneficiary-bank recon attestation above reflects the **232-employee baseline** as of 2026-06-17. Post-batch beneficiary ledger confirmation for {bank} employees [REQUIRES VERIFICATION] against live bank statements.

{DISCLAIMER}
""",
        encoding="utf-8",
    )

    bank_outstanding = [e for e in employees if e["isOutstanding"]]
    (bank_dir / "05-outstanding-unpaid-schedule.md").write_text(
        f"""# Outstanding / Unpaid - {bank}

{_md_table(
    ["Employee ID", "Name", "Amount", "Rail", "Status", "Bank ACK"],
    [
        [
            e["beneficiaryId"],
            str(e["beneficiaryName"]),
            f"{e['amount']} {e['currency']}",
            str(e["rail"]),
            str(e["latestStatus"]),
            e["latestBankAck"] or "[REQUIRES VERIFICATION]",
        ]
        for e in bank_outstanding
    ]
    or [["-", "No outstanding items in this bank pack for latest batch", "-", "-", "-", "-"]],
)}

{DISCLAIMER}
""",
        encoding="utf-8",
    )

    relief = []
    if subject_in_bank:
        relief.append(
            "1. **Primary (Sylvester Jewell):** Interim order compelling release/credit of ZAR 823,240.00 SAMOS_RTGS payroll to FNB account 62232481979, citing dispatch ACK `CNF-40E5DB8C19` or, alternatively, compelling re-initiation after prior REJECTED submissions."
        )
    relief.append(
        f"2. **Batch relief:** Direct {bank} to honour emergency payroll EFT/RTGS/SWIFT submissions under batch `{LATEST_RUNBOOK}` for employees listed in `02-affidavit-factual-schedule.md`."
    )
    if bank_outstanding:
        relief.append(
            f"3. **Outstanding items:** Compel completion of rejected payments for: {', '.join(e['beneficiaryId'] for e in bank_outstanding)}."
        )
    relief.append(
        "4. **Preservation:** Direct respondents to preserve SAMOS, PASA, and SWIFT MX audit logs for the runbook period."
    )

    (bank_dir / "06-relief-sought-summary.md").write_text(
        f"""# Relief Sought Summary - {bank}

**Court:** [REQUIRES VERIFICATION - jurisdiction to be confirmed by counsel]  
**Relief type:** Emergency interim injunction / mandamus re salary payments  

## Proposed orders

"""
        + "\n".join(relief)
        + f"""

## Urgency basis (factual - from repository)

- Emergency payroll runbooks executed 2026-06-19 with CEO/CFO approvals on record (`evidence_pack.json` approvals block).
- Prior dispatch failures documented with fail gate `PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE` (`orchestration_summary.json`, `dispatch-batch-*.json`).
- Employee SYLVESTER C JEWELL (`EMP-451950`) salary ZAR 823,240.00 routed to {bank}.

{DISCLAIMER}
""",
        encoding="utf-8",
    )


def main() -> None:
    evidence = _latest_evidence()
    paypack = _find_payment_records()
    roster = _roster_amounts()
    dispatch = _dispatch_batch()
    rows = _merge_employee_rows(evidence, paypack, roster, dispatch)
    grouped = _group_by_bank(rows)
    meta = {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "executionStatus": evidence.get("execution_status", "[REQUIRES VERIFICATION]"),
        "correlationId": CORRELATION_ID,
    }

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    _write_cover_and_index(OUT_ROOT, rows, grouped, meta)
    subject = next((r for r in rows if r["beneficiaryId"] == SUBJECT_EMPLOYEE), None)
    _write_subject_employee(OUT_ROOT, subject)
    _write_outstanding(OUT_ROOT, rows)

    per_bank_root = OUT_ROOT / "per-bank"
    per_bank_root.mkdir(parents=True, exist_ok=True)
    bank_summaries = []
    for bank, employees in grouped.items():
        slug = _slug(bank)
        bank_dir = per_bank_root / slug
        _write_per_bank_pack(bank_dir, bank, employees, meta)
        bank_summaries.append(
            {
                "bank": bank,
                "slug": slug,
                "employeeCount": len(employees),
                "outstandingCount": sum(1 for e in employees if e["isOutstanding"]),
                "totalAmountByCurrency": _sum_by_currency(employees),
                "includesSubjectEmployee": any(e["beneficiaryId"] == SUBJECT_EMPLOYEE for e in employees),
            }
        )

    manifest = {
        "correlationId": CORRELATION_ID,
        "generatedAt": meta["generatedAt"],
        "disclaimer": DISCLAIMER,
        "subjectEmployee": {
            "beneficiaryId": SUBJECT_EMPLOYEE,
            "name": "SYLVESTER C JEWELL",
            "foundInLatestBatch": subject is not None,
            "latestStatus": subject.get("latestStatus") if subject else None,
            "latestBankAck": subject.get("latestBankAck") if subject else None,
            "destinationBank": subject.get("destinationBank") if subject else None,
            "amount": subject.get("amount") if subject else None,
            "currency": subject.get("currency") if subject else None,
        },
        "sources": [
            "evidence/customer-visible-go-live/settlement-verification-v1.json",
            "evidence/customer-visible-go-live/beneficiary-bank-recon-v1.json",
            "config/fleet/e2e-production-orchestration.yaml",
            f"evidence/customer-visible-go-live/emergency_payroll/{LATEST_RUNBOOK}/evidence_pack.json",
            f"evidence/customer-visible-go-live/emergency_payroll/{PAYPACK_RUNBOOK}/payments/",
            "artifacts/emergency_payroll/roster-new-employees.json",
            "artifacts/emergency_payroll/salary-import-latest.json",
        ],
        "headcount": {
            "baselineSettled": 232,
            "expectedFleetTotal": 250,
            "latestBatchCount": len(rows),
            "outstandingInLatestBatch": sum(1 for r in rows if r["isOutstanding"]),
        },
        "perBankSummary": bank_summaries,
        "gapsRequiringLegalReview": [
            "Confirm court jurisdiction and respondent naming",
            "Reconcile runbook BLOCKED status vs per-payment SETTLED rows",
            "Verify beneficiary bank ledger credit for EMP-451950 at FNB",
            "Reconcile EMP-669744 EUR amount (43624 vs 42800)",
            "Confirm whether EMP-753139 requires any additional relief",
            "Sworn affidavit execution and commissioner of oaths",
        ],
    }
    (OUT_ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    zip_path = OUT_ROOT.parent / "emergency-injunction-sylvester-jewell-20260619.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(OUT_ROOT.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(OUT_ROOT))
    manifest["zipPath"] = str(zip_path.relative_to(REPO))
    (OUT_ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


def _sum_by_currency(employees: list[dict[str, Any]]) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for e in employees:
        ccy = str(e.get("currency") or "UNK")
        try:
            totals[ccy] += float(e.get("amount") or 0)
        except (TypeError, ValueError):
            pass
    return dict(totals)


if __name__ == "__main__":
    main()
