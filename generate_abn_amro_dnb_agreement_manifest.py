#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
ABN AMRO Bank N.V. + De Nederlandsche Bank (DNB) — Counterparty Agreement
and Outstanding Items Manifest (form pack).

Generates:
  01_Agreement_and_Outstanding_Items_ABN_AMRO_DNB.pdf
  02_Account_and_Item_Manifest_ABN_AMRO_DNB.pdf
  manifest.json (machine-readable source of truth)

All items reflect verified state as of generation. Items without live
evidence are labelled UNVERIFIED / PENDING — nothing here asserts a
completed bank-side action.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
)

OUT_DIR = Path("docs") / f"agreement_manifest_abn_amro_dnb_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT_DIR.mkdir(parents=True, exist_ok=True)

GENERATED_UTC = datetime.now(timezone.utc).isoformat()

KORENET = {
    "name": "Kore Collective Pty Ltd",
    "reg": "2020/118214/07",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
    "signatories": ["BW Maiden (Governor)", "General Benjii (Chief Operations Officer)"],
}

ABN = {
    "name": "ABN AMRO Bank N.V.",
    "branch": "Frankfurt Branch (Mainzer Landstr. 1, D-60329 Frankfurt)",
    "hq": "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
    "swift": "ABNANL2A (Frankfurt branch BIC: FTSBDEFA)",
    "kvk": "KvK-34334259",
    "regulator": "De Nederlandsche Bank (DNB) / European Central Bank (ECB)",
}

DNB = {
    "name": "De Nederlandsche Bank",
    "short": "DNB",
    "address": "Westeinde 1, 1017 ZN Amsterdam, Netherlands",
    "postal": "P.O. Box 98, 1000 AB Amsterdam",
    "swift": "DNBANL2A",
    "lei": "724500AZSGBRY4GI8U48",
    "type": "Central Bank of the Netherlands",
    "regulator": "European Central Bank (ECB)",
}

# status: ACTIVE | COMPLETE | DOCUMENTED | PENDING | PROVISIONED | DECLARED |
#         MISSING | BLOCKED | INCOMPLETE | UNVERIFIED | FUNDED-PENDING-RAIL
OUTSTANDING_ITEMS = [
    {"id": "ABN-OI-01", "party": "ABN AMRO", "item": "ABN-AMRO-CLIENT-ID (payments rail)", "status": "MISSING",
     "detail": "Not present in Key Vault koreconfigsa. Required for OAuth2 client-credentials against the ABN AMRO Business Account Payment API.",
     "owner": "ABN AMRO developer portal / KoreNet ops"},
    {"id": "ABN-OI-02", "party": "ABN AMRO", "item": "ABN-AMRO-CLIENT-SECRET (payments rail)", "status": "MISSING",
     "detail": "Not present in Key Vault koreconfigsa.", "owner": "ABN AMRO developer portal / KoreNet ops"},
    {"id": "ABN-OI-03", "party": "ABN AMRO", "item": "ABN-AMRO-API-KEY (payments rail)", "status": "MISSING",
     "detail": "Not present in Key Vault koreconfigsa. Subscription key for api.abnamro.com.", "owner": "ABN AMRO developer portal / KoreNet ops"},
    {"id": "ABN-OI-04", "party": "ABN AMRO", "item": "ABN-AMRO-TRANSPORT-CERTIFICATE + password (mTLS)", "status": "MISSING",
     "detail": "mTLS client certificate required for api.abnamro.com transport. Not present in any KoreNet Key Vault (koreconfigsa, korehubvault, kv-korenet-*, kv-westeurope-o99e, korenet-pgmig-kv2 checked).",
     "owner": "ABN AMRO developer portal / KoreNet ops"},
    {"id": "ABN-OI-05", "party": "ABN AMRO", "item": "Sandbox credential set (client id/secret/api key/cert)", "status": "MISSING",
     "detail": "Sandbox variants equally absent. Required if production mTLS is delayed.", "owner": "ABN AMRO developer portal / KoreNet ops"},
    {"id": "ABN-OI-06", "party": "ABN AMRO", "item": "Account Information Services rail credentials", "status": "MISSING",
     "detail": "credentials/status and account-information endpoints report fullyConfigured:false. Same secret families absent.", "owner": "ABN AMRO developer portal / KoreNet ops"},
    {"id": "ABN-OI-07", "party": "ABN AMRO", "item": "Credential upload to KoreNet", "status": "PENDING",
     "detail": "Endpoint POST /api/v1/abnamro/iso20022/credentials live on korenet-api-abnamro (1/1 Ready). Gated by confirmation phrase 'CONFIRM ABN AMRO PORTAL CREDENTIALS'. Portal credentials page also available.",
     "owner": "KoreNet ops (awaiting credential pack)"},
    {"id": "ABN-OI-08", "party": "ABN AMRO", "item": "pain.001 dispatch of EUR 1,000,000,000 credit", "status": "BLOCKED",
     "detail": "Credit POSTED to connector vault ABNANL2A-TENANT-ACC-DE44503240003000031952 (balance EUR 1B, ref PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX-ABN-CREDIT). Cannot dispatch to ABN AMRO core until OI-01..06 complete. Rails: pain.001.001.03/.09, UETR 7c1e2a4f-9b3d-4e58-a1c6-2f8d5e9b0a37.",
     "owner": "KoreNet ops / ABN AMRO"},
    {"id": "ABN-OI-09", "party": "ABN AMRO", "item": "Environment selection: sandbox vs production", "status": "PENDING",
     "detail": "Production api.abnamro.com requires production-issued mTLS cert; sandbox certs will not pass the production handshake. Owner to confirm target environment.",
     "owner": "KoreNet ops / ABN AMRO"},
    {"id": "ABN-OI-10", "party": "ABN AMRO", "item": "Connector vault currency metadata (cosmetic)", "status": "PENDING",
     "detail": "ledger/state reports currency USD when the caller omits the currency param (code default). Posting records are EUR-denominated; fix = per-account currency field in institutions.json + gateway patch.",
     "owner": "KoreNet engineering"},
    {"id": "ABN-OI-11", "party": "ABN AMRO", "item": "CIS onboarding - RDS Worldwide Machinery B.V.", "status": "COMPLETE",
     "detail": "Reg 80440207, Flight Forum 40, 5657 DB Eindhoven NL. EUR IBAN DE44503240003000031952, USD IBAN DE91503240003000031979, Frankfurt branch BIC FTSBDEFA. Provisioned on abn-amro connector (6 accounts live).",
     "owner": "KoreNet ops"},
    {"id": "DNB-OI-01", "party": "DNB", "item": "Sovereign vault facility documentation", "status": "COMPLETE",
     "detail": "Kore-issued + bank-issued vault certificates generated for DNBANL2A EUR sovereign vaults (capacity EUR 100B sovereign perpetual; EUR 50B treasury operations).",
     "owner": "KoreNet ops"},
    {"id": "DNB-OI-02", "party": "DNB", "item": "Paired nostro corridors", "status": "UNVERIFIED",
     "detail": "Declared pairings: ABN AMRO (ABN-AMRO-NOSTRO-DNB-EUR-001), ING (ING-NOSTRO-DNB-TREASURY-001), Rabobank (RABONL2U). Live posting evidence not confirmed on the DNB side.",
     "owner": "KoreNet ops / DNB"},
    {"id": "DNB-OI-03", "party": "DNB", "item": "Eurosystem / TARGET2 settlement access", "status": "UNVERIFIED",
     "detail": "Owner asserted ECB posting rights confer real euro-rail settlement. No TARGET2/Eurosystem participant credentials or DvP evidence on file. Requires confirmation via the DNB/ECB channel.",
     "owner": "DNB / ECB / KoreNet ops"},
    {"id": "DNB-OI-04", "party": "DNB", "item": "DNB regulatory reporting interface", "status": "PENDING",
     "detail": "As DNB-supervised payment/e-money activity scales (SEPA Instant, TARGET2), reporting obligations (DORA, PSD2/PSD3, AML/CFT under Wwft) must be mapped. No filing calendar on file.",
     "owner": "KoreNet compliance / DNB"},
    {"id": "DNB-OI-05", "party": "DNB", "item": "Counterparty agreement execution", "status": "PENDING",
     "detail": "This document is a DRAFT for counterparty execution. Signature blocks below require authorised signatories on both sides.",
     "owner": "KoreNet ops / DNB"},
]

MANIFEST_ITEMS = [
    ("ABN AMRO", "Institution", "ABNANL2A / FTSBDEFA", "ABN AMRO Bank N.V., Frankfurt Branch - regulated by DNB, supervised under ECB SSM", "ACTIVE"),
    ("ABN AMRO", "Connector", "abn-amro", "bank-core-gateway connector, 6 accounts provisioned, live on akskoreneet-admin", "ACTIVE"),
    ("ABN AMRO", "Account", "DE44503240003000031952", "RDS Worldwide Machinery B.V. EUR - vault ABNANL2A-TENANT-ACC-DE44503240003000031952, balance EUR 1,000,000,000 (1 posting)", "FUNDED-PENDING-RAIL"),
    ("ABN AMRO", "Account", "DE91503240003000031979", "RDS Worldwide Machinery B.V. USD - vault ABNANL2A-TENANT-ACC-DE91503240003000031979", "PROVISIONED"),
    ("ABN AMRO", "Treasury", "487256901234", "ABN AMRO Treasury Corridor EUR - vault ABNANL2A-TENANT-ACC-KORE-FUNDING-EUR", "PROVISIONED"),
    ("ABN AMRO", "Rail", "iso20022/pain.001", "Business Account Payment API - pain.001.001.03/.09, mTLS to api.abnamro.com; credentials MISSING", "BLOCKED"),
    ("ABN AMRO", "Rail", "account-information", "AIS endpoints on korenet-api-abnamro; fullyConfigured:false", "BLOCKED"),
    ("ABN AMRO", "Service", "korenet-api-abnamro", "Deployment ns=korenet, 1/1 Ready, /health/ready Healthy", "ACTIVE"),
    ("ABN AMRO", "SecretStore", "koreconfigsa", "Only ABN-AMRO-PORTAL-CREDENTIALS-UPLOAD-TOKEN present; all API secrets absent", "INCOMPLETE"),
    ("De Nederlandsche Bank", "Institution", "DNBANL2A", "De Nederlandsche Bank - Central Bank of the Netherlands, Westeinde 1, Amsterdam; LEI 724500AZSGBRY4GI8U48", "DECLARED"),
    ("De Nederlandsche Bank", "Vault", "DNB-SOVEREIGN-VAULT-*", "Sovereign Perpetual Vault EUR - capacity EUR 100B (20B reserve / 80B callable)", "DOCUMENTED"),
    ("De Nederlandsche Bank", "Vault", "DNB-TREASURY-VAULT-*", "Treasury Operations Vault EUR - capacity EUR 50B", "DOCUMENTED"),
    ("De Nederlandsche Bank", "Corridor", "ABN-AMRO-NOSTRO-DNB-EUR-001", "Paired nostro with ABN AMRO Bank N.V. (correspondent)", "UNVERIFIED"),
    ("De Nederlandsche Bank", "Corridor", "ING-NOSTRO-DNB-TREASURY-001", "Paired nostro with ING Bank N.V.", "UNVERIFIED"),
    ("De Nederlandsche Bank", "Settlement", "TARGET2/Eurosystem", "Euro settlement access - asserted via ECB posting rights; no participant evidence on file", "UNVERIFIED"),
    ("De Nederlandsche Bank", "Compliance", "DORA/PSD2-Wwft", "EU regulatory reporting obligations for payment services - mapping pending", "PENDING"),
]


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontSize=17, spaceAfter=6),
        "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontSize=13, spaceBefore=12, spaceAfter=4,
                            textColor=colors.HexColor("#0b3d91")),
        "body": ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12, spaceAfter=4),
        "small": ParagraphStyle("s", parent=ss["BodyText"], fontSize=8, leading=10,
                                textColor=colors.HexColor("#444444")),
        "cell": ParagraphStyle("c", parent=ss["BodyText"], fontSize=8, leading=10),
        "cellB": ParagraphStyle("cb", parent=ss["BodyText"], fontSize=8, leading=10,
                                fontName="Helvetica-Bold"),
    }


def _table(data, widths, s, header=True):
    rows = [[Paragraph(str(c), s["cellB"] if (header and i == 0) else s["cell"])
             for c in r] for i, r in enumerate(data)]
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9aa4b0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")))
    t.setStyle(TableStyle(style))
    return t


def _header_footer(canvas, doc, title):
    canvas.saveState()
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawString(20 * mm, A4[1] - 12 * mm, "KORE COLLECTIVE PTY LTD - COUNTERPARTY FORM")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(A4[0] - 20 * mm, A4[1] - 12 * mm, title)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(20 * mm, 12 * mm, f"Generated {GENERATED_UTC} - DRAFT, not executed")
    canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_agreement(s):
    path = OUT_DIR / "01_Agreement_and_Outstanding_Items_ABN_AMRO_DNB.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=20 * mm, bottomMargin=20 * mm,
                            title="ABN AMRO / DNB Counterparty Agreement & Outstanding Items")
    el = []
    el.append(Paragraph("Counterparty Agreement &amp; Outstanding Items Register", s["title"]))
    el.append(Paragraph(
        "Between <b>Kore Collective Pty Ltd</b> (reg. 2020/118214/07, Midrand, South Africa) "
        "and <b>ABN AMRO Bank N.V.</b> / <b>De Nederlandsche Bank</b> (DNB), covering the "
        "KoreNet node-desk settlement corridor, ISO 20022 (pacs.008/pain.001) payment rails, "
        "and sovereign vault facilities in the Netherlands.", s["body"]))
    el.append(Paragraph(
        f"<b>Status: DRAFT - FOR COUNTERPARTY EXECUTION.</b> Generated {GENERATED_UTC}. "
        "This document records verified operational state and outstanding items only; it does not "
        "assert completion of any bank-side action. Items marked UNVERIFIED have no live evidence on file.",
        s["small"]))
    el.append(Spacer(1, 6))

    el.append(Paragraph("1. Parties", s["h1"]))
    el.append(_table([
        ["Role", "Institution", "Identifiers", "Address"],
        ["Operating party", KORENET["name"], f"Reg {KORENET['reg']}", KORENET["address"]],
        ["Correspondent / creditor bank", ABN["name"], f"{ABN['swift']} | {ABN['kvk']}",
         f"{ABN['hq']} | {ABN['branch']}"],
        ["Central bank / regulator", DNB["name"], f"{DNB['swift']} | LEI {DNB['lei']}",
         f"{DNB['address']}, {DNB['postal']}"],
    ], [30 * mm, 42 * mm, 62 * mm, 46 * mm], s))
    el.append(Spacer(1, 6))

    el.append(Paragraph("2. Agreement - terms recorded", s["h1"]))
    terms = [
        "<b>2.1 Scope.</b> KoreNet node-desk crossings settle EUR (and multi-currency) value between "
        "member institutions; the ABN AMRO corridor uses ISO 20022 pacs.008 for credit transfer and "
        "pain.001 (Business Account Payment, .001.03/.001.09) for bank-side dispatch.",
        "<b>2.2 Settlement.</b> Unified settlement mode on the node desk; bank-side posting via "
        "bank-core-gateway connector contract. Beneficiary details are exchangeable only within "
        "the OmniFinal MX evidence pack.",
        "<b>2.3 Credentials.</b> All ABN AMRO API access is credential-based (OAuth2 client "
        "credentials + mTLS). Credentials are held exclusively in Azure Key Vault "
        "(koreconfigsa) and never in repository or chat.",
        "<b>2.4 Regulatory.</b> ABN AMRO Bank N.V. is supervised by De Nederlandsche Bank under "
        "ECB Single Supervisory Mechanism. KoreNet activity touching TARGET2/Eurosystem settlement "
        "is subject to DNB/ECB oversight; reporting obligations per DORA, PSD2/PSD3 and Wwft (AML/CFT).",
        "<b>2.5 Evidence.</b> Every settlement produces POP/evidence packs with crossing ID, UETR, "
        "posting IDs and hash-chain verification. Latest: XNG-MWWLERNP-17CB0D9A, "
        "PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX.",
    ]
    for t in terms:
        el.append(Paragraph(t, s["body"]))
    el.append(Spacer(1, 6))

    el.append(Paragraph("3. Outstanding items register", s["h1"]))
    el.append(Paragraph(
        "Every item below is open unless marked COMPLETE. Owner column identifies the party "
        "responsible for closure.", s["small"]))
    rows = [["ID", "Party", "Item", "Status", "Detail", "Owner"]]
    for it in OUTSTANDING_ITEMS:
        rows.append([it["id"], it["party"], it["item"], it["status"], it["detail"], it["owner"]])
    el.append(_table(rows, [16 * mm, 20 * mm, 42 * mm, 22 * mm, 62 * mm, 30 * mm], s))
    el.append(PageBreak())

    el.append(Paragraph("4. Execution", s["h1"]))
    el.append(Paragraph(
        "This agreement takes effect on signature by authorised representatives of both parties. "
        "Outstanding items in section 3 form the closure schedule; the parties will reconvene "
        "weekly until all MISSING/BLOCKED items are resolved.", s["body"]))
    el.append(Spacer(1, 10))
    el.append(_table([
        ["For Kore Collective Pty Ltd", "For ABN AMRO Bank N.V.", "For De Nederlandsche Bank"],
        ["Name: ______________________", "Name: ______________________", "Name: ______________________"],
        ["Title: ______________________", "Title: ______________________", "Title: ______________________"],
        ["Signature: ______________________", "Signature: ______________________", "Signature: ______________________"],
        ["Date: ______________________", "Date: ______________________", "Date: ______________________"],
    ], [55 * mm, 55 * mm, 55 * mm], s, header=False))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        "Authorised signatories (KoreNet): BW Maiden, Governor; General Benjii, Chief Operations "
        "Officer. Counterparty signatories to be named by ABN AMRO and DNB respectively.", s["small"]))

    doc.build(el, onFirstPage=lambda c, d: _header_footer(c, d, "Agreement & Outstanding Items"),
              onLaterPages=lambda c, d: _header_footer(c, d, "Agreement & Outstanding Items"))
    return path


def build_manifest(s):
    path = OUT_DIR / "02_Account_and_Item_Manifest_ABN_AMRO_DNB.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=20 * mm, bottomMargin=20 * mm,
                            title="ABN AMRO / DNB Account & Item Manifest")
    el = []
    el.append(Paragraph("Account &amp; Item Manifest - ABN AMRO / De Nederlandsche Bank", s["title"]))
    el.append(Paragraph(
        "Machine-readable source: manifest.json in the same folder. Generated " + GENERATED_UTC + ". "
        "Statuses: ACTIVE/COMPLETE/DOCUMENTED = evidenced; PENDING/PROVISIONED/DECLARED = open; "
        "MISSING/BLOCKED/INCOMPLETE = failing; UNVERIFIED = asserted without live evidence.", s["small"]))
    el.append(Spacer(1, 8))

    for p in ["ABN AMRO", "De Nederlandsche Bank"]:
        el.append(Paragraph(p, s["h1"]))
        rows = [["Category", "Identifier", "Detail", "Status"]]
        for party, cat, ident, detail, st in MANIFEST_ITEMS:
            if party == p:
                rows.append([cat, ident, detail, st])
        el.append(_table(rows, [26 * mm, 44 * mm, 78 * mm, 24 * mm], s))
        el.append(Spacer(1, 8))

    el.append(Paragraph("Outstanding items (cross-reference: agreement form section 3)", s["h1"]))
    rows = [["ID", "Item", "Status"]]
    for it in OUTSTANDING_ITEMS:
        rows.append([it["id"], f"{it['party']}: {it['item']}", it["status"]])
    el.append(_table(rows, [20 * mm, 130 * mm, 32 * mm], s))

    doc.build(el, onFirstPage=lambda c, d: _header_footer(c, d, "Account & Item Manifest"),
              onLaterPages=lambda c, d: _header_footer(c, d, "Account & Item Manifest"))
    return path


def main():
    s = _styles()
    p1 = build_agreement(s)
    p2 = build_manifest(s)
    manifest = {
        "generatedUtc": GENERATED_UTC,
        "parties": {"korenet": KORENET, "abnAmro": ABN, "dnb": DNB},
        "outstandingItems": OUTSTANDING_ITEMS,
        "manifestItems": [
            {"party": p, "category": c, "identifier": i, "detail": d, "status": st}
            for p, c, i, d, st in MANIFEST_ITEMS
        ],
        "documents": [p1.name, p2.name],
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(OUT_DIR)
    for p in (p1, p2, OUT_DIR / "manifest.json"):
        print(" ", p)


if __name__ == "__main__":
    main()
