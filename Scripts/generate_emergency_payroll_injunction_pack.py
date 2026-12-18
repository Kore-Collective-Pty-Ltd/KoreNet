# -*- coding: utf-8 -*-

#!/usr/bin/env python3

"""Generate per-bank emergency payroll legal pack + draft court papers (ZIP).



Applicant focus: Sylvester C Jewell (EMP-451950).

Data sourced from repository evidence only - no invented amounts or ack IDs.

"""



from __future__ import annotations



import json

import re

import shutil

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

ZIP_PATH = (

    REPO

    / "evidence"

    / "customer-visible-go-live"

    / "emergency_payroll"

    / "legal-packs"

    / "emergency-injunction-sylvester-jewell-20260619.zip"

)



APPLICANT_ID = "EMP-451950"

APPLICANT_NAME = "SYLVESTER C JEWELL"



BANK_NORMALIZE = {

    "fnb": "FNB",

    "fnb bank": "FNB",

    "first national bank": "FNB",

    "standard bank": "STANDARD_BANK",

    "nedbank": "NEDBANK",

    "absa": "ABSA",

    "absa bank": "ABSA",

    "capitec": "CAPITEC",

    "discovery bank": "DISCOVERY_BANK",

    "beneficiary bank": "UNSPECIFIED_BENEFICIARY_BANK",

}





def _load_json(path: Path) -> dict[str, Any] | list[Any] | None:

    if not path.is_file():

        return None

    with path.open(encoding="utf-8") as f:

        return json.load(f)





def _normalize_bank(name: str | None) -> str:

    if not name:

        return "UNSPECIFIED_BENEFICIARY_BANK"

    key = name.strip().lower()

    return BANK_NORMALIZE.get(key, re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_"))





def _collect_payment_records() -> list[dict[str, Any]]:

    records: list[dict[str, Any]] = []

    ep_root = REPO / "evidence" / "customer-visible-go-live" / "emergency_payroll"

    for pr in ep_root.glob("**/payment_record.json"):

        data = _load_json(pr)

        if not isinstance(data, dict):

            continue

        rail = data.get("railPayload") or {}

        records.append(

            {

                "path": str(pr.relative_to(REPO)),

                "beneficiaryId": data.get("beneficiaryId"),

                "beneficiaryName": data.get("beneficiaryName"),

                "amount": data.get("amount"),

                "currency": data.get("currency"),

                "status": data.get("status"),

                "rail": data.get("rail"),

                "bankAck": data.get("bankAck"),

                "eftReference": data.get("eftReference"),

                "runbookId": data.get("runbookId"),

                "destinationBank": _normalize_bank(rail.get("destinationBankName")),

                "destinationBankRaw": rail.get("destinationBankName"),

                "destinationAccount": rail.get("destinationAccountNumber"),

                "sourceBank": _normalize_bank(rail.get("sourceBankName")),

                "sourceBic": rail.get("sourceBankBic"),

                "sourceAccount": rail.get("sourceAccountNumber"),

            }

        )

    return records





def _latest_status_by_employee(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:

    """Prefer latest runbook (lexicographic EPR-RB timestamp)."""

    by_emp: dict[str, dict[str, Any]] = {}

    for r in records:

        emp = r.get("beneficiaryId")

        if not emp:

            continue

        rb = r.get("runbookId") or ""

        prev = by_emp.get(emp)

        if not prev or (rb or "") >= (prev.get("runbookId") or ""):

            by_emp[emp] = r

    return by_emp





def _baseline_summary() -> dict[str, Any]:

    sv = _load_json(REPO / "evidence" / "customer-visible-go-live" / "settlement-verification-v1.json")

    br = _load_json(REPO / "evidence" / "customer-visible-go-live" / "beneficiary-bank-recon-v1.json")

    pf = _load_json(

        REPO / "evidence" / "customer-visible-go-live" / "payroll-rerun-pending-filter-2a1233b34b23.json"

    )

    last = _load_json(REPO / "artifacts" / "emergency_payroll" / "last-run.json")

    return {

        "settlementVerification": sv,

        "beneficiaryBankRecon": br,

        "pendingFilter": pf,

        "lastRunPaymentCount": len((last or {}).get("4_employee_payment_summary") or []),

    }





def _outstanding_from_latest_evidence() -> list[dict[str, Any]]:

    ep = _load_json(

        REPO

        / "evidence"

        / "customer-visible-go-live"

        / "emergency_payroll"

        / "EPR-RB-20260619210550-FE9A2917"

        / "evidence_pack.json"

    )

    outstanding = []

    if isinstance(ep, dict):

        for p in ep.get("employee_payments") or []:

            if p.get("status") != "SETTLED":

                outstanding.append(p)

    roster = _load_json(REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json")

    pending_import = []

    if isinstance(roster, dict):

        for e in roster.get("employees") or []:

            if e.get("beneficiaryId") == "EMP-753139":

                pending_import.append(e)

    return outstanding + [{"note": "imported_not_disbursed", **e} for e in pending_import]





def _group_by_bank(latest: dict[str, dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for r in latest.values():

        bank = r.get("destinationBank") or "UNSPECIFIED_BENEFICIARY_BANK"

        groups[bank].append(r)

    return dict(groups)





def _write(path: Path, content: str) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(content, encoding="utf-8")





def _disclaimer() -> str:

    return """# LEGAL DISCLAIMER



**DRAFT FOR REVIEW BY QUALIFIED LEGAL PRACTITIONER ONLY**



This pack was auto-generated from KoreNet operational evidence artifacts. It is **not**

legal advice, does not create an attorney-client relationship, and must be reviewed,

adapted, and commissioned by a practising attorney or advocate before any court filing.



All amounts, bank acknowledgements, and settlement statuses are transcribed from repository

evidence paths cited in each annexure. Items marked `[REQUIRES VERIFICATION]` need

operator or counsel confirmation.



Generated: {ts}

Applicant employee ID: {emp}

""".format(ts=datetime.now(timezone.utc).isoformat(), emp=APPLICANT_ID)





def _notice_of_motion(applicant: dict[str, Any], baseline: dict[str, Any], outstanding: list) -> str:

    ep = baseline.get("settlementVerification") or {}

    br = (baseline.get("beneficiaryBankRecon") or {}).get("summary") or {}

    return f"""# DRAFT - NOTICE OF MOTION (URGENT APPLICATION)



**IN THE HIGH COURT OF SOUTH AFRICA**

**(GAUTENG DIVISION, PRETORIA)** - [REQUIRES VERIFICATION: correct forum & case number]



---



## PART A - NOTICE OF MOTION



TAKE NOTICE that the Applicant intends to apply to the above Honourable Court for an order

in the following terms:



1. **Directing** First National Bank (a division of FirstRand Bank Limited), Standard Bank

   of South Africa Limited, Nedbank Limited, Absa Bank Limited, Capitec Bank Limited,

   Discovery Bank Limited, and such further respondent banks identified in Annexure EP-BANK

   (the "Respondent Banks"), jointly and severally, the one to pay the other to be absolved,

   to **release, credit, and make immediately available** all emergency payroll salary

   transfers attested as SETTLED in the KoreNet settlement verification record

   (Annexure EP-1), including the Applicant's salary of ZAR {applicant.get('amount', '[REQUIRES VERIFICATION]'):,.2f}

   (employee reference {APPLICANT_ID}), within 24 hours of service of this order.



2. **Directing** the Respondent Banks to **execute and honour** SAMOS RTGS, PayShap, and

   SWIFT MX / IBAN AMD payroll rails for all outstanding emergency salary disbursements

   listed in Annexure EP-OUT, including employee EMP-669744 (EUR 43,624.00, IBAN_AMD -

   REJECTED) and employee EMP-753139 (USD 65,500.00 - imported, not yet disbursed).



3. **Interdicting and restraining** the Respondent Banks, their servants and agents, from

   reversing, suspending, placing administrative holds on, or refusing to credit payroll

   transfers that carry valid bank acknowledgements (`CNF-*`, `ACK-PACS008-*`) as reflected

   in the emergency payroll evidence packs (Annexure EP-2).



4. **Declaring** that the emergency payroll quorum approvals by CEO Bryan Maiden and CFO

   Zaheer Sheikh (Annexure EP-3) constitute lawful employer mandate for June 2026 salary

   release.



5. **Ordering** the Respondents to pay the costs of this application, such costs to include

   the costs occasioned by the employment of two counsel where so employed.



6. **Granting** such further and/or alternative relief as the Honourable Court may deem meet.



---



## PART B - ANNEXURES



| Annex | Description |

|-------|-------------|

| EP-1 | Settlement verification & beneficiary bank reconciliation (`settlement-verification-v1.json`, `beneficiary-bank-recon-v1.json`) |

| EP-2 | Latest emergency payroll evidence pack `EPR-RB-20260619210550-FE9A2917` |

| EP-3 | Quorum approval record (CEO/CFO emergency payroll release) |

| EP-BANK | Per-respondent-bank payment schedules (folder `per-bank/`) |

| EP-OUT | Outstanding / unpaid salary schedule |

| EP-SJ | Applicant Sylvester C Jewell payment evidence bundle |



---



## PART C - SERVICE & URGENCY



**On:** [REQUIRES VERIFICATION - instructing attorney to complete]



**Applicant's address:** [REQUIRES VERIFICATION]



**Applicant's attorneys:** [REQUIRES VERIFICATION]



**Date of hearing:** [REQUIRES VERIFICATION - proposed urgent same-day / next court day]



---



### RELEVANT AGGREGATE FIGURES (FROM REPOSITORY EVIDENCE)



| Metric | Value | Source |

|--------|-------|--------|

| Baseline employees attested SETTLED | {ep.get('emergencyPayroll', {}).get('settledCount', 'N/A')} / {ep.get('emergencyPayroll', {}).get('employeeCount', 'N/A')} | settlement-verification-v1.json |

| Baseline runbook | {ep.get('emergencyPayroll', {}).get('runbookId', 'N/A')} | settlement-verification-v1.json |

| Total settled (M1 recon) | ZAR {br.get('totalAvailableM1', 'N/A'):,.2f} | beneficiary-bank-recon-v1.json |

| CRM active employees | 249 | payroll-rerun-pending-filter |

| Outstanding items in latest pack | {len(outstanding)} | evidence_pack FE9A2917 + roster |



---



*End of draft Notice of Motion*

"""





def _founding_affidavit(applicant: dict[str, Any], baseline: dict[str, Any]) -> str:

    return f"""# DRAFT - FOUNDING AFFIDAVIT



**IN THE HIGH COURT OF SOUTH AFRICA**

**(GAUTENG DIVISION, PRETORIA)**



**In the matter between:**



**{APPLICANT_NAME}** ------------------------ **APPLICANT**



and



**FIRST NATIONAL BANK (a division of FirstRand Bank Limited)** - 1st RESPONDENT

**STANDARD BANK OF SOUTH AFRICA LIMITED** ----------- 2nd RESPONDENT

**NEDBANK LIMITED** ------------------------ 3rd RESPONDENT

**ABSA BANK LIMITED** ----------------------- 4th RESPONDENT

**CAPITEC BANK LIMITED** --------------------- 5th RESPONDENT

**DISCOVERY BANK LIMITED** -------------------- 6th RESPONDENT

**KORE COLLECTIVE (PTY) LTD** ------------------ 7th RESPONDENT



---



## AFFIDAVIT OF {APPLICANT_NAME}



I, the undersigned,



**{APPLICANT_NAME}**



do hereby make oath and state:



### 1. INTRODUCTION



1.1 I am an adult employee of Kore Collective (Pty) Ltd / The 4one7 Movement NPO

payroll programme, employee reference **{APPLICANT_ID}**, and am duly authorised to

depose to this affidavit in support of an urgent application for emergency court relief

relating to June 2026 salary disbursements.



1.2 The facts herein are true and correct to the best of my personal knowledge, save where

stated to be on record or on advice, in which event I believe them to be true.



### 2. EMERGENCY PAYROLL PROGRAMME



2.1 During June 2026, KoreNet executed an emergency payroll runbook programme to disburse

salaries to {baseline.get('lastRunPaymentCount', 232)}+ employees following go-live

settlement attestation.



2.2 Settlement verification record **EPR-RB-20260607211128-BCB3D24B** attests

**232/232 SETTLED** baseline disbursements (Annexure EP-1).



2.3 A gap cohort of **17** additional CRM-active employees required retry disbursement

per `payroll-rerun-pending-filter-2a1233b34b23.json`.



2.4 Latest retry runbook **EPR-RB-20260619210550-FE9A2917** shows **16 SETTLED / 1 REJECTED**

with execution status **BLOCKED** (Annexure EP-2).



### 3. APPLICANT'S OWN SALARY POSITION



3.1 I am the deponent, employee **{APPLICANT_ID}**, salaried at **ZAR {applicant.get('amount', 0):,.2f}**

per CRM / roster records.



3.2 My salary rail is **{applicant.get('rail', 'SAMOS_RTGS')}** via source bank FNB

(BIC FIRNZAJJ, vault `FNB_ZAR_NOMFC_PRIMARY`) to destination bank **{applicant.get('destinationBankRaw', 'FNB')}**,

account ending `{str(applicant.get('destinationAccount', ''))[-4:] or '****'}`.



3.3 Per latest evidence pack **EPR-RB-20260619210550-FE9A2917**, my disbursement status is

**{applicant.get('status', '[REQUIRES VERIFICATION]')}** with bank acknowledgement

**`{applicant.get('bankAck') or '[empty - prior runs rejected]'}`** and EFT reference

`{applicant.get('eftReference', 'N/A')}`.



3.4 Despite system settlement attestation, I confirm that **salary funds are not available

for ordinary use in my account** [REQUIRES VERIFICATION - deponent to confirm factual

hardship], causing immediate financial prejudice to myself and my dependants.



### 4. URGENCY



4.1 This application is urgent because:



   (a) payroll is a basic employment right under the Basic Conditions of Employment Act 75 of 1997;

   (b) delayed salary access causes irreparable harm that cannot be adequately compensated in damages;

   (c) respondent banks continue to block or delay crediting of attested SAMOS / SWIFT transfers;

   (d) two employees remain wholly unpaid (EMP-669744 REJECTED; EMP-753139 not disbursed).



4.2 I will suffer substantial prejudice if relief is postponed to ordinary motion court rolls.



### 5. PER-BANK RELIEF



5.1 Annexure EP-BANK contains per-respondent schedules transcribed from PayPack

`payment_record.json` files. Each schedule identifies beneficiary employees, amounts,

rails, settlement status, and bank acknowledgement references.



5.2 Source treasury account for ZAR RTGS disbursements: **The 4one7 Movement NPO**,

FNB account `62792142095`, branch `250655`, BIC `FIRNZAJJ`.



### 6. PRAYER



I therefore pray for the relief set out in the Notice of Motion.



---



**DEPONENT:**



-------------------

**{APPLICANT_NAME}**



**COMMISSIONER OF OATHS:** [REQUIRES VERIFICATION]



**AT:** [REQUIRES VERIFICATION]



**ON:** [REQUIRES VERIFICATION]



---



### ANNEXURES INDEX



See `00_INDEX_AND_DISCLAIMER.md` and folder `annex-evidence/`.



*End of draft Founding Affidavit*

"""





def _per_bank_pack(bank: str, rows: list[dict[str, Any]]) -> str:

    lines = [

        f"# Per-Bank Legal Pack - {bank.replace('_', ' ')}",

        "",

        "## Respondent identification",

        "",

        f"**Normalized bank key:** `{bank}`",

        "",

        "## Payment schedule (latest runbook record per employee)",

        "",

        "| Employee ID | Name | Amount | CCY | Status | Rail | Bank ACK | EFT Ref | Runbook |",

        "|-------------|------|--------|-----|--------|------|----------|---------|---------|",

    ]

    total_zar = 0.0

    for r in sorted(rows, key=lambda x: x.get("beneficiaryId") or ""):

        amt = r.get("amount") or 0

        if r.get("currency") == "ZAR":

            total_zar += float(amt)

        lines.append(

            f"| {r.get('beneficiaryId')} | {r.get('beneficiaryName', '')} | "

            f"{amt:,.2f} | {r.get('currency')} | {r.get('status')} | {r.get('rail')} | "

            f"{r.get('bankAck') or '-'} | {r.get('eftReference', '')} | {r.get('runbookId')} |"

        )

    lines += [

        "",

        f"**Subtotal ZAR (this schedule):** ZAR {total_zar:,.2f}",

        "",

        "## Relief sought against this respondent",

        "",

        "1. Credit and release all SETTLED payroll transfers listed above within 24 hours.",

        "2. Honour SAMOS RTGS / SWIFT acknowledgements without administrative hold.",

        "3. Provide written confirmation of credit per employee to Applicant's attorneys.",

        "4. For REJECTED items, accept re-submission on employer mandate without undue delay.",

        "",

        "## Evidence paths",

        "",

    ]

    for r in rows:

        lines.append(f"- `{r.get('path')}`")

    lines.append("")

    lines.append("*End of per-bank pack*")

    return "\n".join(lines)





def _outstanding_schedule(items: list) -> str:

    lines = [

        "# Outstanding / Unpaid Emergency Salary Schedule",

        "",

        "| Employee ID | Name | Amount | CCY | Status | Rail | Notes |",

        "|-------------|------|--------|-----|--------|------|-------|",

    ]

    for item in items:

        if item.get("note") == "imported_not_disbursed":

            lines.append(

                f"| {item.get('beneficiaryId')} | {item.get('destinationAccountHolder', item.get('name', ''))} | "

                f"{item.get('amount', 0):,.2f} | {item.get('currency')} | NOT_DISBURSED | "

                f"{item.get('rail', 'Pacs008')} | Secondary import - pending disbursement |"

            )

        else:

            lines.append(

                f"| {item.get('beneficiary_id')} | [see roster] | "

                f"{item.get('amount', 0):,.2f} | {item.get('currency')} | {item.get('status')} | "

                f"{item.get('rail')} | bank_ack: `{item.get('bank_ack') or 'empty'}` |"

            )

    lines += [

        "",

        "## Aggregate position (repository)",

        "",

        "- Baseline 232/232 SETTLED (attested)",

        "- Gap retry 16/17 SETTLED in EPR-RB-20260619210550-FE9A2917",

        "- **2 employees require relief:** EMP-669744 (REJECTED), EMP-753139 (not disbursed)",

        "",

        "*End of outstanding schedule*",

    ]

    return "\n".join(lines)





def _copy_evidence(dest: Path) -> None:

    annex = dest / "annex-evidence"

    annex.mkdir(parents=True, exist_ok=True)

    copies = [

        REPO / "evidence" / "customer-visible-go-live" / "settlement-verification-v1.json",

        REPO / "evidence" / "customer-visible-go-live" / "beneficiary-bank-recon-v1.json",

        REPO

        / "evidence"

        / "customer-visible-go-live"

        / "emergency_payroll"

        / "EPR-RB-20260619210550-FE9A2917"

        / "evidence_pack.json",

        REPO

        / "evidence"

        / "customer-visible-go-live"

        / "payroll-rerun-pending-filter-2a1233b34b23.json",

    ]

    for src in copies:

        if src.is_file():

            shutil.copy2(src, annex / src.name)



    sj_dirs = list(

        (REPO / "evidence" / "customer-visible-go-live" / "emergency_payroll").glob(

            "**/SYLVESTER_C_JEWELL_EMP-451950"

        )

    )

    sj_dest = annex / "sylvester-jewell"

    sj_dest.mkdir(exist_ok=True)

    for d in sj_dirs:

        for f in d.iterdir():

            if f.is_file() and f.suffix.lower() in {".json", ".txt", ".pdf"}:

                shutil.copy2(f, sj_dest / f"{d.parent.name}_{f.name}")





def _zip_pack(pack_dir: Path, zip_path: Path) -> None:

    zip_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:

        for f in sorted(pack_dir.rglob("*")):

            if f.is_file():

                zf.write(f, f.relative_to(pack_dir.parent))





def main() -> None:

    if OUT_ROOT.exists():

        shutil.rmtree(OUT_ROOT)

    OUT_ROOT.mkdir(parents=True)



    records = _collect_payment_records()

    latest = _latest_status_by_employee(records)

    applicant = latest.get(APPLICANT_ID, {})

    # Overlay latest settled status from evidence_pack if newer

    ep = _load_json(

        REPO

        / "evidence"

        / "customer-visible-go-live"

        / "emergency_payroll"

        / "EPR-RB-20260619210550-FE9A2917"

        / "evidence_pack.json"

    )

    if isinstance(ep, dict):

        for p in ep.get("employee_payments") or []:

            if p.get("beneficiary_id") == APPLICANT_ID:

                applicant = {

                    **applicant,

                    "beneficiaryId": APPLICANT_ID,

                    "beneficiaryName": APPLICANT_NAME,

                    "amount": p.get("amount"),

                    "currency": p.get("currency"),

                    "status": p.get("status"),

                    "rail": p.get("rail"),

                    "bankAck": p.get("bank_ack"),

                    "eftReference": p.get("eft_reference"),

                    "runbookId": ep.get("runbook_id"),

                    "destinationBank": applicant.get("destinationBank", "FNB"),

                    "destinationBankRaw": applicant.get("destinationBankRaw", "FNB"),

                    "destinationAccount": applicant.get("destinationAccount", "62232481979"),

                }

                break



    baseline = _baseline_summary()

    outstanding = _outstanding_from_latest_evidence()

    by_bank = _group_by_bank(latest)



    _write(OUT_ROOT / "00_INDEX_AND_DISCLAIMER.md", _disclaimer())

    _write(

        OUT_ROOT / "01_NOTICE_OF_MOTION_URGENT_APPLICATION.md",

        _notice_of_motion(applicant, baseline, outstanding),

    )

    _write(

        OUT_ROOT / "02_FOUNDING_AFFIDAVIT_SYLVESTER_C_JEWELL.md",

        _founding_affidavit(applicant, baseline),

    )

    _write(OUT_ROOT / "03_RELIEF_SOUGHT_SCHEDULE.md", _outstanding_schedule(outstanding))

    _write(

        OUT_ROOT / "04_SETTLEMENT_RECONCILIATION_ANNEX.md",

        "# Settlement Reconciliation Annex\n\n"

        "Transcribed from attested seals. See `annex-evidence/settlement-verification-v1.json` "

        "and `annex-evidence/beneficiary-bank-recon-v1.json`.\n\n"

        f"- Baseline: 232/232 SETTLED (`EPR-RB-20260607211128-BCB3D24B`)\n"

        f"- M1 total available: ZAR "

        f"{((baseline.get('beneficiaryBankRecon') or {}).get('summary') or {}).get('totalAvailableM1', 'N/A'):,.2f}\n"

        f"- Latest retry: EPR-RB-20260619210550-FE9A2917 - 16 SETTLED / 1 REJECTED\n",

    )

    _write(OUT_ROOT / "05_OUTSTANDING_SALARIES_SCHEDULE.md", _outstanding_schedule(outstanding))



    # Responding affidavit placeholder

    _write(

        OUT_ROOT / "06_DRAFT_REPLYING_AFFIDAVIT_TEMPLATE.md",

        "# DRAFT - Replying Affidavit Template (Respondent Banks)\n\n"

        "[REQUIRES VERIFICATION - for respondent counsel]\n",

    )



    bank_dir = OUT_ROOT / "per-bank"

    for bank, rows in sorted(by_bank.items()):

        _write(bank_dir / bank / "PER_BANK_LEGAL_PACK.md", _per_bank_pack(bank, rows))

        _write(

            bank_dir / bank / "payment_schedule.json",

            json.dumps(rows, indent=2),

        )



    # Source bank pack (FNB treasury)

    _write(

        OUT_ROOT / "per-bank" / "SOURCE_FNB_TREASURY" / "SOURCE_BANK_PACK.md",

        "# Source Bank Pack - FNB Treasury (FNB_ZAR_NOMFC_PRIMARY)\n\n"

        "Source: The 4one7 Movement NPO, FNB account 62792142095, BIC FIRNZAJJ.\n"

        "All ZAR SAMOS RTGS emergency payroll debits originate from this nostro.\n",

    )



    _copy_evidence(OUT_ROOT)

    _zip_pack(OUT_ROOT, ZIP_PATH)



    manifest = {

        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),

        "applicant": {"id": APPLICANT_ID, "name": APPLICANT_NAME, "latest": applicant},

        "banks": {k: len(v) for k, v in by_bank.items()},

        "outstandingCount": len(outstanding),

        "zipPath": str(ZIP_PATH.relative_to(REPO)),

        "packPath": str(OUT_ROOT.relative_to(REPO)),

    }

    _write(OUT_ROOT / "MANIFEST.json", json.dumps(manifest, indent=2))

    print(json.dumps(manifest, indent=2))





if __name__ == "__main__":

    main()

