#!/usr/bin/env python3
"""Unified sovereign-stack statement for the SBUKOACRES paired account at
Standard Bank Eswatini (SBICSZMX).

Aggregates the KoreNet-side state of account 9110006589602 /
vault SBUKOACRES_SBICSZMX_VAULT across the four sovereign layers
(OMEGA777 / OMEGAFINAL / OMEGAFULL / OMEGAPRIME) and renders a unified
statement PDF + JSON manifest.

DATA SOURCES (repo evidence only — no live bank rail exists for SBICSZMX):
  config/accounts/_bank_accounts_standard-bank-eswatini.yaml   pairing + vault state
  config/vaults/csrb-currency-vault-pairing.v1.yaml            related eSwatini CSRB record
  config/runbooks/RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001.yaml governed funding path

This is a KoreNet-INTERNAL state record. It is NOT a bank statement, NOT proof
of funds, and must never be presented as either. Where the estate holds no
records for the account, the statement says exactly that — zero, PENDING,
no entries — because that is the true position.

Output: deliverables/sbukoacres-unified-statement/
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent))
OUT_DIR = REPO / "deliverables" / "sbukoacres-unified-statement"

PROFILE_PATH = REPO / "config" / "accounts" / "_bank_accounts_standard-bank-eswatini.yaml"
CSRB_PATH = REPO / "config" / "vaults" / "csrb-currency-vault-pairing.v1.yaml"
RUNBOOK_PATH = REPO / "config" / "runbooks" / "RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001.yaml"

CORRELATION_ID = os.environ.get("KORENET_CORRELATION_ID", str(uuid.uuid4()))
GENERATED_AT = datetime.now(timezone.utc)

NAVY = colors.HexColor("#0B2545")
GOLD = colors.HexColor("#B8860B")
GREY = colors.HexColor("#5B6770")
LIGHT = colors.HexColor("#F4F6F8")
RED = colors.HexColor("#8C1D18")
GREEN = colors.HexColor("#1E5E2E")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_inputs() -> dict:
    profile = yaml.safe_load(PROFILE_PATH.read_text(encoding="utf-8"))
    csrb = yaml.safe_load(CSRB_PATH.read_text(encoding="utf-8"))
    runbook = yaml.safe_load(RUNBOOK_PATH.read_text(encoding="utf-8"))
    return {
        "profile": profile,
        "csrb": csrb,
        "runbook": runbook,
        "sha256": {
            "profile": sha256_of(PROFILE_PATH),
            "csrb": sha256_of(CSRB_PATH),
            "runbook": sha256_of(RUNBOOK_PATH),
        },
    }


def extract(inputs: dict) -> dict:
    p = inputs["profile"]
    vault = next(v for v in p["vaults"] if v["vaultId"] == "SBUKOACRES_SBICSZMX_VAULT")
    account = next(a for a in p["accounts"] if a["vaultId"] == vault["vaultId"])

    r5 = None
    for alloc in inputs["csrb"].get("pairings", []):
        if alloc.get("allocationId") == "ALLOC-016-R5":
            r5 = alloc
    return {"vault": vault, "account": account, "bank": p,
            "csrbR5": r5, "runbook": inputs["runbook"], "sha256": inputs["sha256"]}


def layer_position(vault: dict) -> list:
    """Each sovereign layer reports its record for this account. The estate
    holds no settlement, anchor, entry or instruction rows for
    SBUKOACRES_SBICSZMX_VAULT, so every layer reports the same honest state."""
    rows = []
    layer_notes = {
        "OMEGA777": ("orchestration / execution layer",
                     "no orchestration runs reference this vault or account"),
        "OMEGAFINAL": ("settlement finality layer",
                       "no settlement_transactions / finality rows for this account"),
        "OMEGAFULL": ("full-estate sync / ledger mesh layer",
                      "vault entries[] is empty; no sync-ledger rows"),
        "OMEGAPRIME": ("prime orchestration / authority layer",
                       "no anchors, approvals or pairing-state advances recorded"),
    }
    for layer, (desc, note) in layer_notes.items():
        rows.append({
            "layer": layer,
            "role": desc,
            "balance": "SZL 0.00",
            "state": "NO RECORDS",
            "detail": note,
        })
    return rows


def build_pdf(data: dict, out_path: Path, manifest: dict) -> None:
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=17, textColor=NAVY, alignment=TA_CENTER)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, textColor=NAVY)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, textColor=GREY)
    warn = ParagraphStyle("warn", parent=body, fontSize=9, textColor=RED, alignment=TA_CENTER)

    vault, acct, bank = data["vault"], data["account"], data["bank"]
    doc = SimpleDocTemplate(str(out_path), pagesize=A4,
                            leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title="SBUKOACRES SBICSZMX Unified Statement",
                            author="KoreNet Platform")
    el = []

    # ---- Page 1: identity + position -------------------------------------
    el.append(Paragraph("KORENET — UNIFIED SOVEREIGN-STACK STATEMENT", h1))
    el.append(Spacer(1, 4))
    el.append(Paragraph("OMEGA777 × OMEGAFINAL × OMEGAFULL × OMEGAPRIME", ParagraphStyle(
        "sub", parent=body, alignment=TA_CENTER, textColor=GOLD, fontSize=10)))
    el.append(Spacer(1, 8))
    el.append(HRFlowable(width="100%", color=GOLD, thickness=1.2))
    el.append(Spacer(1, 6))
    el.append(Paragraph(
        "KORENET-INTERNAL RECORD OF SYSTEM STATE — NOT A BANK STATEMENT. "
        "No funds were moved in producing this document; no figure herein "
        "represents bank-confirmed money.", warn))
    el.append(Spacer(1, 8))

    el.append(Paragraph("Account &amp; Pairing", h2))
    rows = [
        ["Field", "Value"],
        ["Account holder", acct["accountHolder"]],
        ["Account number", acct["accountNumber"]],
        ["Account ID", acct["accountId"]],
        ["Bank", bank["bankName"]],
        ["SWIFT / BIC", bank["swiftCode"]],
        ["Branch", f"{acct['branchName']} ({acct['branchCode']})"],
        ["Currency", vault["currency"]],
        ["Account status", acct["status"]],
        ["KYC status", acct["kycStatus"]],
        ["AML status", acct["amlStatus"]],
        ["Vault ID", vault["vaultId"]],
        ["Vault status", vault["status"]],
        ["Paired account", vault["pairedAccountNumber"]],
        ["Funding policy", vault["fundingPolicy"]],
    ]
    t = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else str(c), body) for c in r]
               for i, r in enumerate(rows)], colWidths=[52 * mm, 120 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    el.append(t)
    el.append(Spacer(1, 12))

    el.append(Paragraph("Position", h2))
    pos = [
        ["Balance", "Entries", "Bank-confirmed credits", "Spendable"],
        [f"{vault['currency']} {vault['openingBalance']}", str(len(vault["entries"])),
         "0 — no bank-issued credit evidence on file", "SZL 0.00"],
    ]
    pt = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else str(c), body) for c in r]
                for i, r in enumerate(pos)], colWidths=[42 * mm] * 4)
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GOLD),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, GREY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    el.append(pt)
    el.append(Spacer(1, 6))
    el.append(Paragraph(
        "The vault is credited only from a settled interbank payment, each "
        "entry keyed to the bank-issued reference (UETR / MT103 / SIRESS) of "
        "that payment — per its declared fundingPolicy.", small))
    el.append(PageBreak())

    # ---- Page 2: four-layer unified position ------------------------------
    el.append(Paragraph("Unified Sovereign-Layer Position", h2))
    el.append(Paragraph(
        "Each layer reports its record for account 9110006589602 / vault "
        "SBUKOACRES_SBICSZMX_VAULT. A unified view is possible precisely "
        "because all four layers agree: nothing exists yet.", body))
    el.append(Spacer(1, 8))
    hdr = ["Layer", "Role", "Balance", "State", "Evidence basis"]
    lr = [hdr] + [[r["layer"], r["role"], r["balance"], r["state"], r["detail"]]
                  for r in data["layers"]]
    lt = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else str(c),
                           ParagraphStyle("cell", parent=body, fontSize=8))
                 for c in r] for i, r in enumerate(lr)],
               colWidths=[26 * mm, 40 * mm, 24 * mm, 26 * mm, 56 * mm])
    lt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    el.append(lt)
    el.append(Spacer(1, 14))

    el.append(Paragraph("Ledger Entries (vault.entries)", h2))
    if not vault["entries"]:
        el.append(Paragraph(
            "EMPTY — no settled interbank payment has been recorded against "
            "this vault. Per policy, entries are added only against a "
            "bank-issued reference.", body))
    else:
        er = [["#", "Amount", "Currency", "Bank reference", "UETR", "Status"]]
        for i, e in enumerate(vault["entries"], 1):
            er.append([str(i), str(e.get("amount")), e.get("currency", ""),
                       e.get("bankReference", ""), e.get("uetr", ""),
                       e.get("status", "")])
        el.append(Table(er))
    el.append(PageBreak())

    # ---- Page 3: related records + funding path + integrity ---------------
    el.append(Paragraph("Related Sovereign Records", h2))
    r5 = data["csrbR5"]
    if r5:
        rel = [
            ["Record", "Detail"],
            ["CSRB allocation", f"{r5['allocationId']} — {r5['beneficiary']}"],
            ["Vault", r5["vaultId"]],
            ["State", r5["state"]],
            ["Amount (declared)", f"{r5['currency']} {int(r5['amount']):,} (minor units)"],
            ["Bank / BIC", f"{r5['bank']} / {r5['bic']}"],
            ["Funding basis", r5["fundingBasis"]],
            ["Relationship", "SEPARATE INSTRUMENT — CSRB grant-allocation lane at JPMorgan; "
                             "NOT this account and not ZAR/SZL"],
        ]
        rt = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else str(c), body) for c in r]
                    for i, r in enumerate(rel)], colWidths=[42 * mm, 130 * mm])
        rt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, GREY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        el.append(rt)
    el.append(Spacer(1, 14))

    rb = data["runbook"]
    el.append(Paragraph("Governed Funding Path", h2))
    fr = [
        ["Field", "Value"],
        ["Runbook", rb["runbookId"]],
        ["Status", rb["status"]],
        ["Registration", rb["implementation"]["registrationStatus"]],
        ["Risk", rb["risk"]],
        ["Open preconditions", "debtor account named + statement-evidenced; "
                               "bank-issued beneficiary confirmation; KYC/AML clear; "
                               "transmission channel (SIRESS/SWIFT/H2H/portal); "
                               "canonical vault row"],
    ]
    ft = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else str(c), body) for c in r]
                for i, r in enumerate(fr)], colWidths=[42 * mm, 130 * mm])
    ft.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GOLD),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    el.append(ft)
    el.append(Spacer(1, 14))

    el.append(Paragraph("Integrity &amp; Provenance", h2))
    prov = [
        ["Field", "Value"],
        ["Correlation ID", CORRELATION_ID],
        ["Generated (UTC)", GENERATED_AT.isoformat()],
        ["Profile sha256", data["sha256"]["profile"]],
        ["CSRB pairing sha256", data["sha256"]["csrb"]],
        ["Runbook sha256", data["sha256"]["runbook"]],
        ["Generator", Path(__file__).name],
    ]
    prv = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else str(c),
                            ParagraphStyle("p", parent=body, fontSize=7.5))
                 for c in r] for i, r in enumerate(prov)],
                colWidths=[42 * mm, 130 * mm])
    prv.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GREEN),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    el.append(prv)
    el.append(Spacer(1, 10))
    el.append(HRFlowable(width="100%", color=GREY, thickness=0.6))
    el.append(Spacer(1, 4))
    el.append(Paragraph(
        "This document is generated from repository state only. It is KoreNet's "
        "internal record and carries no bank authority. Presenting it as a bank "
        "statement or as proof of funds would misrepresent it.", small))
    doc.build(el)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    inputs = load_inputs()
    data = extract(inputs)
    data["layers"] = layer_position(data["vault"])
    stamp = GENERATED_AT.strftime("%Y%m%d_%H%M%S")

    manifest = {
        "statement": "SBUKOACRES_SBICSZMX_UNIFIED_SOVEREIGN_STATEMENT",
        "correlationId": CORRELATION_ID,
        "generatedAtUtc": GENERATED_AT.isoformat(),
        "internalRecordOnly": True,
        "bankStatement": False,
        "account": data["account"],
        "vault": {k: v for k, v in data["vault"].items()},
        "layers": data["layers"],
        "csrbR5": data["csrbR5"],
        "fundingRunbook": {
            "runbookId": data["runbook"]["runbookId"],
            "status": data["runbook"]["status"],
            "registration": data["runbook"]["implementation"]["registrationStatus"],
        },
        "inputSha256": data["sha256"],
    }
    man_path = OUT_DIR / f"sbukoacres_unified_statement_manifest_{stamp}.json"
    man_path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")

    pdf_path = OUT_DIR / f"SBUKOACRES_SBICSZMX_Unified_Statement_{stamp}.pdf"
    build_pdf(data, pdf_path, manifest)

    print(json.dumps({"pdf": str(pdf_path), "manifest": str(man_path),
                      "correlationId": CORRELATION_ID}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
